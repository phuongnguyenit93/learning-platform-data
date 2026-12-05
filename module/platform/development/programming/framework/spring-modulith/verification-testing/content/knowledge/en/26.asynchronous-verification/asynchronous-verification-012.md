# Distinguishing Flaky Tests from Real Production Bugs

> **Chapter:** Async verification  
> **Module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Core Problem:** A Spring Modulith integration test sometimes passes and sometimes fails because it does not observe the side effect of `@ApplicationModuleListener`. How do you determine whether it is a **test flaw**, an **infrastructure incident**, or a **race / contract violation that can happen in production** — using evidence rather than just re-running?

## 1. Redefining “Flaky”: A Symptom, Not an Excuse for the Product

A test is *flaky* when pass/fail outcomes vary despite essentially unchanged inputs and code. That label describes the **test result**; it **does not diagnose the root cause**.

In Spring Modulith, many real business defects involve concurrency and surface only under specific scheduling orders. For example, the `orders` module persists an order in transaction T1 and publishes `OrderPlaced`. The `fulfillment` module creates a projection/fulfillment task upon receiving the event. Occasionally a test fails to see the task within 3 seconds:

~~~java
UUID id = orders.place("CUS-21");

await()
        .atMost(Duration.ofSeconds(3))
        .untilAsserted(() ->
                assertThat(fulfillment.statusFor(id))
                        .isEqualTo(PreparationState.READY));
~~~

There are two opposing explanations:

- **Test/harness flaw:** Data committed properly, yet the test reads through a stale transaction/snapshot, uses the wrong module slice, tears down fixtures too early, or sets a wait deadline incompatible with the contract.
- **Production defect:** The listener dispatched before T1 committed, side effects duplicated, transaction T2 rolled back, events were not recovered, or the system broke a business invariant under a valid execution schedule.

And there is a third category: **unstable infrastructure/environment** (DB/container/external sandbox unavailable, worker starved of resources). A failure occurring only on CI **does not automatically** belong here; higher CI load and concurrency can also expose real races.

### Classify by Invariant, Not by Test Color

| Observed situation | Provisional label | Further proof required |
| --- | --- | --- |
| Passes on rerun | `NON_DETERMINISTIC_OUTCOME` | Insufficient data to assign cause |
| Consumer committed READY yet test sees NOT_FOUND | `SUSPECT_TEST_OBSERVATION` | Inspect query context/cache/replica |
| Consumer runs before producer commits and reads invisible row | `CONFIRMED_PRODUCT_RACE` once violation reproduced | Timeline / independent connection |
| Test context lacks listener due to wrong `@ApplicationModuleTest` scope | `CONFIRMED_TEST_SETUP_DEFECT` | Compare bootstrap and bean registration |
| Two duplicate events create two side effects | `CONFIRMED_BUSINESS_INVARIANT_BREACH` | Unique constraints, provider receipts, replay |
| DB container stops while worker still writing | `LIFECYCLE_FAILURE` | Who closed container/context and when |
| Only know Awaitility expired | `UNCLASSIFIED_TIMEOUT` | Last state, event ID, listener outcome, registry |

**Do not ask “flaky or production?” upfront.** Ask: *which invariant was violated, at which boundary, and what evidence rules out alternative explanations?*

### Invariants in the Example

For a committed `OrderPlaced(id)` event:

1. The consumer must never rely on **uncommitted** producer data.
2. If the system promises durable eventual processing, events must not be lost on listener failure/restart per the defined policy.
3. Fulfillment side effects must match the exact `orderId` and never duplicate on replay.
4. `READY` must only be reported after required side effects commit; for multi-step external workflows, define precisely which step `READY` represents.
5. A passing test must verify **observable business state**, not merely that a listener method was called.

Without knowing SLA/retry contracts, tests must never invent rules like “every order must reach READY in 300 ms”. If the product has a formal latency deadline, verify it with a dedicated SLA test and appropriate telemetry.

## 2. Mapping Evidence from T1 to T2 to Locate the Fault

Below is the typical timeline of a modular event-driven flow:

~~~mermaid
sequenceDiagram
    participant J as JUnit
    participant O as orders T1
    participant EV as Spring events
    participant EX as Async executor
    participant F as fulfillment T2
    participant DB as Database

    J->>O: place(customerId)
    O->>DB: Save order (uncommitted)
    O->>EV: publish OrderPlaced(orderId)
    O->>DB: COMMIT T1
    O-->>J: orderId
    EV-->>EX: Schedule AFTER_COMMIT listener
    EX->>F: Listener entered
    F->>DB: Insert fulfillment_task
    F->>DB: COMMIT T2
    J->>DB: Fresh read fulfillment.statusFor(id)
    DB-->>J: READY
~~~

**Key trap:** The milestones `PUBLISHED`, `LISTENER_ENTERED`, `LISTENER_RETURNED`, and `T2_COMMITTED` are not interchangeable.

| Milestone | How to gather evidence | What is **not** yet proven |
| --- | --- | --- |
| `PUBLISHED` | `PublishedEvents` in producer module test | T1/T2 committed |
| `T1_COMMITTED` | Service call through transaction proxy finished without outer tx; independent read-committed | Listener processed |
| `LISTENER_ENTERED` | Event/correlation log or test-only probe | Handler succeeded |
| `LISTENER_RETURNED` | Probe at end of method body | Transaction T2 committed |
| `T2_COMMITTED` | Fresh public read `FulfillmentQueries.statusFor(id) == READY` | Downstream external steps also DONE |
| `PUBLICATION_PENDING` | Registry adapter if configured | Event definitely lost |
| `PUBLICATION_COMPLETED` | Registry marked complete per target/adapter | Entire downstream workflow completed |
| `RETRY_WAIT` | Persisted work item, `attempt`, `nextAttemptAt` | This is a terminal failure |

`@ApplicationModuleListener` in compatible Spring Modulith versions typically applies an after-commit, asynchronous listener with a new transaction. Yet logging `LISTENER_RETURNED` **inside the body** does not guarantee transaction T2 committed: SQL flush/constraints/commit can fail afterward. Query DB state and the registry separately.

### Minimal Evidence Record When a Test Fails

~~~text
testCase=OrderFulfillmentIT.should_create_task
runId=ci-...
orderId=...
expected=READY
budgetMs=5000
elapsedMs=...
producerOutcome=COMMITTED|ROLLED_BACK|UNKNOWN
publicationCaptured=YES|NO|UNKNOWN
listenerStage=NOT_OBSERVED|ENTERED|RETURNED|FAILED|UNKNOWN
listenerFailureClass=...
lastCommittedView=NOT_FOUND|PENDING|READY|FAILED|QUERY_ERROR
registryState=PENDING|COMPLETED|UNKNOWN
readPath=PRIMARY|REPLICA|CACHE|UNKNOWN
classification=UNCLASSIFIED_TIMEOUT
~~~

This is a **project-instrumented template**, not a log format Spring Modulith emits automatically. Fill `UNKNOWN` when data is missing. Never turn `listenerStage=NOT_OBSERVED` into `listenerNeverRan=true`: the probe might be unconfigured, the async queue still backed up, or data cleaned up.

## 3. Controlled Reproduction Process: Turning “Random Failures” Into Falsifiable Hypotheses

Re-running multiple times helps **collect samples**, not prove root causes. Use small experiments, changing **one variable** at a time.

### Experiment Matrix

| Experiment | Hold constant | Change only | What the result distinguishes |
| --- | --- | --- | --- |
| Run one test in isolation | Same code, DB/schema, event ID policy | No other tests running | Shared fixture / context contamination? |
| Run full suite | Same versions | Add concurrent tests | Data race, shared executor, parallel interference? |
| Fresh context vs. cached context | Same business commands | Context lifecycle | Mutable singleton state / `@DirtiesContext`? |
| PostgreSQL Testcontainers vs. H2 | Same scenario | Database engine | Isolation / locking / constraint behavior? |
| Remove outer test `@Transactional` | Same producer/consumer | Commit boundary | Was `AFTER_COMMIT` blocked by test transaction? |
| Controlled gate vs. natural scheduling | Same handler | Deterministic thread order | Pre-commit ordering bug or cleanup race? |
| Fake clock / controlled gateway vs. real remote | Same policy | Remove network jitter | Retry logic vs. provider/sandbox? |
| Unique IDs vs. fixed shared ID | Same assertions | Data isolation | Cross-test leakage / duplicate fixtures? |
| Query primary DB vs. read replica/cache | Same `orderId` | Read path | Stale read vs. uncommitted T2? |
| Disable auto-replay in test-controlled env | Same event/handler | Recovery scheduling | Does replay cause duplicates or pollute later tests? |

**Never conclude** that “20 consecutive passes = zero bugs”. For rare races, a negative run proves no safety. Conversely, a single reproduction showing an invariant breach and causal timeline **justifies keeping CI red**, even at low probability.

### Short Triage Workflow

1. **Preserve first-failure evidence.** Capture seed/config/build, `orderId`, exception, start/commit timestamps, context ID, DB URL/schema, thread name, worker attempt.
2. **State the invariant clearly.** E.g., “every committed `OrderPlaced` must produce exactly one fulfillment task” differs from “listener must finish in 100 ms”.
3. **Trace control flow.** Did T1 commit? Was the event published? Was the listener scanned? Any T2 error? Is the query using a fresh transaction?
4. **Form two competing hypotheses.** E.g., stale read vs. T2 rollback; design one experiment separating them.
5. **Gather falsifying evidence.** If the primary DB already has the task while the test sees empty, inspect reader/cache. If the primary DB lacks it too, focus on listener/T2/registry.
6. **Pin scheduling when needed.** Latches/test ports, `TransactionTemplate`, controlled schedulers; never raise `Thread.sleep`.
7. **Fix the root cause and keep a regression test.** For product races, the test must fail when restoring buggy code. For test flaws, the new test must await the true outcome without hiding product bugs.
8. **Enforce CI gates.** Never convert failures into “retry test until green”.

### Why Repeat-Run Statistics Cannot Replace Causal Proof

A test can fail 1/100 runs due to a **real business race**, or 50/100 runs due to a broken fixture. Frequency reveals only symptom rates under one set of conditions, not root causes. Worse, automatic test reruns can **discard logs and DB state from the first failure**. If a pipeline permits reruns for diagnostics, preserve first-failure artifacts and report both attempt 1 and reruns.

### Variables to Stabilize During Experiments

- Use unique `UUID`/`testRunId` values; never share one fixed `customerId` across out-of-scope side effects.
- Record JDK/Spring Boot/Spring Modulith versions and profiles, without changing versions simultaneously with test scheduling.
- Separate container startup timeout, producer transaction timeout, Awaitility budget, HTTP timeout, and CI job timeout.
- Never use `@DirtiesContext` as a blanket “cleanup”: context teardown can trigger the very race under investigation.
- Never capture a stale `Optional`/`boolean` outside a predicate and poll that frozen variable.

## 4. Self-Contained Example: Two Modules and Readable Outcomes

Focus on **one invariant**: a committed `orders.place(...)` call must cause `fulfillment` to create a task for that exact `orderId`. The code below uses Java 17+, Spring Boot 3.x/JPA, and a compatible Spring Modulith version. It illustrates core classes; tests require matching datasources/schemas and dependencies.

### Module Structure

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderCommands.java              # Public API
│   ├── OrderPlaced.java                # Public event
│   └── internal/
│       ├── OrderApplicationService.java
│       ├── OrderEntity.java
│       └── OrderRepository.java
└── fulfillment/
    ├── FulfillmentQueries.java         # Public API
    ├── PreparationState.java
    └── internal/
        ├── OrderPlacedListener.java
        ├── FulfillmentQueryService.java
        ├── FulfillmentTask.java
        └── FulfillmentTaskRepository.java
~~~

**`ShopApplication.java`**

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

**Producer public API:**

~~~java
// com/example/shop/orders/OrderCommands.java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderCommands {
    UUID place(String customerId);
}
~~~

~~~java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
~~~

**Producer internal entity/repository:**

~~~java
// com/example/shop/orders/internal/OrderEntity.java
package com.example.shop.orders.internal;

import java.util.UUID;
import jakarta.persistence.*;

@Entity
@Table(name = "customer_orders")
class OrderEntity {

    @Id
    private UUID id;

    @Column(nullable = false)
    private String customerId;

    protected OrderEntity() {}

    OrderEntity(UUID id, String customerId) {
        this.id = id;
        this.customerId = customerId;
    }
}
~~~

~~~java
// com/example/shop/orders/internal/OrderRepository.java
package com.example.shop.orders.internal;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {}
~~~

**Service transaction T1:**

~~~java
// com/example/shop/orders/internal/OrderApplicationService.java
package com.example.shop.orders.internal;

import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.orders.OrderCommands;
import com.example.shop.orders.OrderPlaced;

@Service
class OrderApplicationService implements OrderCommands {

    private final OrderRepository repository;
    private final ApplicationEventPublisher publisher;

    OrderApplicationService(
            OrderRepository repository,
            ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Override
    @Transactional
    public UUID place(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid customerId");
        }

        UUID id = UUID.randomUUID();
        repository.save(new OrderEntity(id, customerId));
        publisher.publishEvent(new OrderPlaced(id));

        return id;
    }
}
~~~

Never put an outer `@Transactional` on integration tests needing `AFTER_COMMIT` listeners to run: the service may join the test transaction and get rolled back before commit.

**Consumer public API:**

~~~java
// com/example/shop/fulfillment/PreparationState.java
package com.example.shop.fulfillment;

public enum PreparationState {
    NOT_OBSERVED,
    READY
}
~~~

~~~java
// com/example/shop/fulfillment/FulfillmentQueries.java
package com.example.shop.fulfillment;

import java.util.UUID;

public interface FulfillmentQueries {
    PreparationState statusFor(UUID orderId);
}
~~~

**Consumer entity/repository and listener:**

~~~java
// com/example/shop/fulfillment/internal/FulfillmentTask.java
package com.example.shop.fulfillment.internal;

import java.util.UUID;
import jakarta.persistence.*;

@Entity
@Table(name = "fulfillment_tasks")
class FulfillmentTask {

    @Id
    private UUID orderId;

    protected FulfillmentTask() {}

    FulfillmentTask(UUID orderId) {
        this.orderId = orderId;
    }
}
~~~

~~~java
// com/example/shop/fulfillment/internal/FulfillmentTaskRepository.java
package com.example.shop.fulfillment.internal;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

interface FulfillmentTaskRepository
        extends JpaRepository<FulfillmentTask, UUID> {}
~~~

~~~java
// com/example/shop/fulfillment/internal/OrderPlacedListener.java
package com.example.shop.fulfillment.internal;

import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

import com.example.shop.orders.OrderPlaced;

@Component
class OrderPlacedListener {

    private final FulfillmentTaskRepository tasks;

    OrderPlacedListener(FulfillmentTaskRepository tasks) {
        this.tasks = tasks;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        tasks.save(new FulfillmentTask(event.orderId()));
    }
}
~~~

~~~java
// com/example/shop/fulfillment/internal/FulfillmentQueryService.java
package com.example.shop.fulfillment.internal;

import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.fulfillment.FulfillmentQueries;
import com.example.shop.fulfillment.PreparationState;

@Service
class FulfillmentQueryService implements FulfillmentQueries {

    private final FulfillmentTaskRepository tasks;

    FulfillmentQueryService(FulfillmentTaskRepository tasks) {
        this.tasks = tasks;
    }

    @Override
    @Transactional(readOnly = true)
    public PreparationState statusFor(UUID id) {
        return tasks.existsById(id)
                ? PreparationState.READY
                : PreparationState.NOT_OBSERVED;
    }
}
~~~

**Caveat to keep in mind:** The handler above illustrates the happy path and **does not prove idempotency under concurrent duplicate delivery**. `JpaRepository.save` with assigned IDs does not substitute for a comprehensive unique-constraint/concurrency/replay strategy. Add dedicated tests if an event registry can redeliver. Use public `FulfillmentQueries` to observe outcomes rather than letting `orders` import `fulfillment.internal`.

### Distinguishing Two Tests of the Same Flow

- `orders` module tests can verify `OrderPlaced` is published without waiting for listeners.
- Cross-module integration tests verify committed tasks via `fulfillment` queries without using `PublishedEvents` as a completion oracle.

When those two tests report different results, that is **fault-isolation evidence**, not a reason to delete one test.
## 5. Splitting Producer and Consumer Tests to Pinpoint Where Faults Live

### Producer Module Test: Was the Event Emitted Properly?

**`src/test/java/com/example/shop/orders/OrderPublicationTest.java`**

~~~java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderPublicationTest {

    @Autowired
    OrderCommands orders;

    @Test
    void publishes_order_placed_with_correct_id(
            PublishedEvents publishedEvents) {

        UUID id = orders.place("CUS-EVENT");

        assertThat(publishedEvents.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }
}
~~~

**Valid evidence:** The producer emitted at least one `OrderPlaced` carrying the generated ID. `anySatisfy` does **not** prove only one unique event was published, T2 committed, or the event survives restarts.

**Scope limit:** `@ApplicationModuleTest` normally bootstraps only the `orders` module and suitable dependencies; the `fulfillment` consumer may not exist in that context. A passing producer test paired with a failing consumer integration test is a **layering signal**, not a contradiction.

If the producer-only test itself flakes, inspect `orders`'s shared fixtures/DB/transactions first. If the producer test is rock-solid while integration occasionally fails, prioritize `AFTER_COMMIT` event dispatch, executors, consumer transactions, retries, and read paths. Still, never infer root causes from correlation alone.

### Cross-Module Integration: Awaiting Committed Data

**`src/test/java/com/example/shop/OrderFulfillmentIT.java`**

~~~java
package com.example.shop;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;

import org.awaitility.core.ConditionTimeoutException;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import com.example.shop.orders.OrderCommands;
import com.example.shop.fulfillment.FulfillmentQueries;
import com.example.shop.fulfillment.PreparationState;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrderFulfillmentIT {

    @Autowired
    OrderCommands orders;

    @Autowired
    FulfillmentQueries fulfillment;

    @Test
    void committed_order_eventually_has_task() {
        UUID id = orders.place("CUS-" + UUID.randomUUID());

        var last = new AtomicReference<>(
                PreparationState.NOT_OBSERVED);

        long started = System.nanoTime();

        try {
            await()
                    .alias("fulfillment READY for " + id)
                    .atMost(Duration.ofSeconds(8))
                    .pollInterval(Duration.ofMillis(100))
                    .untilAsserted(() -> {
                        PreparationState state =
                                fulfillment.statusFor(id);

                        last.set(state);

                        assertThat(state)
                                .isEqualTo(PreparationState.READY);
                    });
        } catch (ConditionTimeoutException timeout) {
            long elapsedMs = Duration.ofNanos(
                    System.nanoTime() - started).toMillis();

            throw new AssertionError(
                    "Outcome not observed: orderId=" + id
                    + ", expected=READY"
                    + ", lastState=" + last.get()
                    + ", elapsedMs=" + elapsedMs
                    + ", next=inspect T1, listener, T2, registry, read path",
                    timeout);
        }
    }
}
~~~

The test application must provide a datasource and JPA schema. This example **does not include SQL migrations**, so configure the project's test database, schema/migrations, and Spring Modulith/JUnit/Awaitility dependencies; for oracles involving PostgreSQL locking/constraints, use Testcontainers from section 6 rather than assuming H2 equivalence.

### Diagnostic Capabilities Missing From Plain Waits

- Unique `orderId` per test links producer and consumer logs.
- `lastState` updates **inside the polling predicate** rather than freezing a snapshot outside the await loop.
- `ConditionTimeoutException` is preserved as `cause`, retaining its stack trace.
- `elapsedMs` uses `System.nanoTime()`, immune to system clock shifts.
- No fixed `Thread.sleep` and no suppressing repository exceptions just to dodge failures.
- When `READY` is only an early step in a workflow, tests must use the **contract's true terminal state** rather than overloading `READY`.

**Crucial limit:** If `lastState=NOT_OBSERVED` after 8 seconds, the report **still does not know the root cause**. T1 might be uncommitted, the listener unscheduled, T2 rolled back, or the reader stale. Next step is adding targeted instrumentation, not raising the timeout blindly.

### Testing a Terminal Failure State

If the consumer exposes terminal `FAILED`, do not wait the full 8 seconds once `FAILED` appears. Design a richer contract:

~~~java
// Pseudocode when public enum includes terminal FAILED:
await()
        .atMost(Duration.ofSeconds(8))
        .untilAsserted(() -> {
            var snapshot = queries.snapshotFor(id);

            if (snapshot.status() == FAILED) {
                throw new TerminalFulfillmentFailure(
                        snapshot.failureCode());
            }

            assertThat(snapshot.status()).isEqualTo(READY);
        });
~~~

`TerminalFulfillmentFailure` must be an exception **not configured as ignored** in Awaitility. `queries.snapshotFor` and these states are APIs to add when an application has terminal workflow failures; do not force them onto the example's two-value `PreparationState` (`NOT_OBSERVED/READY`).

**Never use `Awaitility.ignoreExceptions()` unconditionally.** It turns fail-fast DB/handler errors into generic timeouts.

## 6. Real Product Race: Pinning the Pre-Commit Window With a Latch

A *production race* is often mislabeled as a flaky test: `orders` calls `publishEvent` inside T1; a faulty consumer uses `@Async @EventListener`, runs early before T1 commits, and queries `orders` on another transaction. Sometimes T1 commits first and the test passes; sometimes the consumer reads before commit and sees no row.

### Negative Control: Listener Running Too Early

~~~java
// TEST-ONLY variant reproducing a faulty implementation.
// Never run alongside a production listener in normal suites.
@Component
class UnsafeEarlyOrderListener {

    private final OrderQueries source;
    private final EarlyReadWitness witness;

    UnsafeEarlyOrderListener(
            OrderQueries source,
            EarlyReadWitness witness) {
        this.source = source;
        this.witness = witness;
    }

    @Async
    @EventListener
    void on(OrderPlaced event) {
        boolean committedVisible =
                source.exists(event.orderId());

        witness.record(event.orderId(), committedVisible);
    }
}
~~~

Corresponding test-only witness (placed in the same package as the negative-control listener and registered as a bean in the test context):

~~~java
final class EarlyReadWitness {

    final CountDownLatch observed = new CountDownLatch(1);

    final ConcurrentMap<UUID, Boolean> visibilityByOrder =
            new ConcurrentHashMap<>();

    void record(UUID orderId, boolean visible) {
        visibilityByOrder.put(orderId, visible);
        observed.countDown();
    }
}
~~~

Requires importing `UUID`, `CountDownLatch`, `ConcurrentMap`, `ConcurrentHashMap`, `@Component`, `@Async`, `@EventListener`, and matching public event/query types. The witness uses one latch for **one** scenario; for parallel events, key barriers by ID. In the negative-control test, after the producer reaches the commit gate, await `observed.await(timeout)` **before releasing the gate**, then assert `visibilityByOrder.get(id) == false`.

Because `@Async @EventListener` can schedule right on producer publish without binding to T1 commit, an independent read on PostgreSQL `READ_COMMITTED` can observe `false`. **A thread outrunning the producer is not a test bug**: if a production handler needs committed data yet dispatches early, the product contract itself is broken.

### Adding a Test Seam Strictly for Scheduling Control

Inside `com.example.shop.orders.internal`:

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;

interface CommitWindow {
    void afterPublication(UUID id);
}
~~~

~~~java
package com.example.shop.orders.internal;

import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class NoOpCommitWindow implements CommitWindow {

    @Override
    public void afterPublication(UUID id) {
        // Production: non-blocking.
    }
}
~~~

**Replace** the section 4 producer `OrderApplicationService` implementation with the variant injecting `CommitWindow`, updating the transactional method:

~~~java
@Service
class OrderApplicationService implements OrderCommands {

    private final OrderRepository repository;
    private final ApplicationEventPublisher publisher;
    private final CommitWindow commitWindow;

    OrderApplicationService(
            OrderRepository repository,
            ApplicationEventPublisher publisher,
            CommitWindow commitWindow) {
        this.repository = repository;
        this.publisher = publisher;
        this.commitWindow = commitWindow;
    }

    @Override
    @Transactional
    public UUID place(String customerId) {
        UUID id = UUID.randomUUID();

        repository.saveAndFlush(
                new OrderEntity(id, customerId));

        publisher.publishEvent(new OrderPlaced(id));

        // Still inside @Transactional method:
        // T1 has not committed yet, even though SQL flushed.
        commitWindow.afterPublication(id);

        return id;
    }
}
~~~

This belongs in package `orders.internal` and requires Spring/JPA/API imports as in section 4. It is a **replacement variant**, not a duplicate production service bean. `saveAndFlush` only pushes SQL into T1; **it does not make uncommitted rows visible to other transactions**.

### Public Source Query as an Independent Oracle

To demonstrate the difference before vs. after commit, add a public API in `orders`:

~~~java
// com/example/shop/orders/OrderQueries.java
package com.example.shop.orders;

import java.util.UUID;

public interface OrderQueries {
    boolean exists(UUID orderId);
}
~~~

~~~java
// com/example/shop/orders/internal/OrderQueryService.java
package com.example.shop.orders.internal;

import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.orders.OrderQueries;

@Service
class OrderQueryService implements OrderQueries {

    private final OrderRepository repository;

    OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @Override
    @Transactional(readOnly = true)
    public boolean exists(UUID id) {
        return repository.existsById(id);
    }
}
~~~

The test calls `ordersQuery.exists(id)` on the **test thread**, not on the producer worker thread. On PostgreSQL `READ_COMMITTED`, it reads in an independent transaction rather than seeing T1's dirty state.

### Test Holding Producer Before Commit Then Releasing

**`src/test/java/com/example/shop/orders/internal/CommitWindowIT.java`**

~~~java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import com.example.shop.orders.OrderCommands;
import com.example.shop.orders.OrderQueries;
import com.example.shop.fulfillment.FulfillmentQueries;
import com.example.shop.fulfillment.PreparationState;

@Testcontainers
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE,
        properties = {
            "spring.jpa.hibernate.ddl-auto=create-drop",
            "spring.datasource.hikari.maximum-pool-size=5"
        })
@Import(CommitWindowIT.GateConfig.class)
class CommitWindowIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired OrderCommands commands;
    @Autowired OrderQueries ordersQuery;
    @Autowired FulfillmentQueries fulfillment;
    @Autowired PausingCommitWindow gate;

    @Test
    void distinguishes_precommit_from_aftercommit_visibility()
            throws Exception {

        ExecutorService caller = Executors.newSingleThreadExecutor();

        try {
            Future<UUID> created = caller.submit(
                    () -> commands.place("CUS-" + UUID.randomUUID()));

            assertThat(gate.entered.await(4, TimeUnit.SECONDS))
                    .as("Producer must reach post-publication gate")
                    .isTrue();

            UUID id = gate.orderId.get();
            assertThat(id).isNotNull();

            // Independent reader: T1 still open.
            assertThat(ordersQuery.exists(id)).isFalse();

            // Snapshot only: absent now is NOT proof that
            // a faulty async listener can never run early.
            assertThat(fulfillment.statusFor(id))
                    .isEqualTo(PreparationState.NOT_OBSERVED);

            gate.release.countDown();
            assertThat(created.get(8, TimeUnit.SECONDS))
                    .isEqualTo(id);

            assertThat(ordersQuery.exists(id)).isTrue();

            await()
                    .atMost(Duration.ofSeconds(10))
                    .untilAsserted(() ->
                            assertThat(fulfillment.statusFor(id))
                                    .isEqualTo(PreparationState.READY));

        } finally {
            gate.release.countDown();

            caller.shutdown();

            if (!caller.awaitTermination(
                    8, TimeUnit.SECONDS)) {
                caller.shutdownNow();

                assertThat(caller.awaitTermination(
                        2, TimeUnit.SECONDS))
                        .as("Test-owned caller must terminate")
                        .isTrue();
            }
        }
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class GateConfig {

        @Bean
        @Primary
        PausingCommitWindow commitWindowForTest() {
            return new PausingCommitWindow();
        }
    }

    static final class PausingCommitWindow
            implements CommitWindow {

        final AtomicReference<UUID> orderId =
                new AtomicReference<>();

        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch release = new CountDownLatch(1);

        @Override
        public void afterPublication(UUID id) {
            orderId.set(id);
            entered.countDown();

            try {
                if (!release.await(12, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Commit gate timeout for " + id);
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();

                throw new IllegalStateException(
                        "Producer interrupted before commit",
                        interrupted);
            }
        }
    }
}
~~~

**Preconditions:** Spring Boot 3.1+ for `@ServiceConnection`, Spring Modulith with JPA/transactions, Testcontainers Jupiter/PostgreSQL, PostgreSQL driver, and container runtime; compatible test schema/migrations. `hibernate.ddl-auto=create-drop` is illustrative to keep the lesson self-contained. The connection pool needs enough connections for T1 holding a connection plus the T2/test reader thread. If the project uses Flyway/Liquibase, tests should verify real migrations.

**Never run multiple concurrent tests sharing one `PausingCommitWindow` singleton latch**: build gates per correlation ID or isolated test contexts per scenario so Test A never releases Test B's T1. Always release latches in `finally`; the `ExecutorService` in the test is test-owned, **never shut down the Spring-managed event executor**.

### What This Test Verifies and Leaves Unverified

- **Yes:** Producer published/flushed yet did not commit at the gate; independent reader transaction misses the row; after release T1 commits and the final consumer outcome is observed.
- **No:** That a faulty `@Async @EventListener` definitely ran *before release*. A `NOT_OBSERVED` snapshot does not prove permanent absence.
- **To prove the bug:** Wire `UnsafeEarlyOrderListener` into a **separate negative-control context**, add `EarlyReadWitness` with an `observed` latch, hold T1 at the gate, and **wait for the witness read before releasing**. Assert the witness saw `false` while T1 was uncommitted. With a proper after-commit listener, **never wait for it to run before release** — doing so deadlocks the test itself.

Once an early-read schedule can be forced deterministically like this, you have a **causal reproduction of a production race**, no longer just “CI fails occasionally”.

## 7. Faults Creating Flakiness Only in Tests and How to Rule Them Out

Several anti-patterns make tests fail even when product logic matches its contract. Never “fix” them with `Thread.sleep` or larger timeouts before identifying the cause.

| Harness bug | Symptom | Falsifying experiment | Right fix |
| --- | --- | --- | --- |
| Outer `@Transactional` test rollback | `AFTER_COMMIT` listener never runs | Drop outer tx / commit explicitly; does producer outcome differ? | Let T1 commit for real in after-commit tests |
| Synchronous assertion right after producer return | Task missing even though worker commits soon | Poll fresh state and see READY | Bounded Awaitility per business contract |
| Capturing one boolean snapshot before polling | Test times out even after DB updates | Re-query inside predicate | Call public API on every poll |
| Running producer `@ApplicationModuleTest` yet asserting consumer | Listener not bootstrapped | Full context / slice with consumer | Separate producer tests from integration |
| `@DirtiesContext` / container stops while callback runs | Late connection-closed exception | Inspect context/container lifecycles | Align context, worker, and DB teardown |
| `@AfterEach deleteAll()` while worker retries | Data vanishes / reappears in next test | Temporarily disable destructive cleanup; use unique IDs | Isolation and quiescence |
| Shared static latch / fake counter | Fails only under parallel runs | Run isolated; per-ID probes | Test-scoped state |
| Test reads lagging replica/cache | Primary DB has READY row yet query misses | Query primary / fresh read transaction | Fix read consistency / eventual contract |
| Test uses H2 unlike production engine | Lock/constraint failures diverge | PostgreSQL Testcontainers | Test on DB engine matching the risk |
| Using only `Mockito.verify(..., timeout(...))` | Method invoked yet T2 rolled back | Query committed business effect | Invocation is secondary evidence only |
| Wrong-scoped `@MockBean` / bean override | Real listener/gateway behaves unexpectedly | Inspect bean resolution / test context config | Fake the right port and test profile |
| Awaitility ignores all exceptions | DB errors turn into timeouts | Disable ignore-all; inspect original cause | Ignore only explicit transient exceptions |

### Example Outer Transaction Creating a False Timeout

~~~java
@SpringBootTest
class WrongTransactionIT {

    @Autowired OrderCommands orders;
    @Autowired FulfillmentQueries fulfillment;

    @Transactional
    @Test
    void this_test_cannot_verify_after_commit_yet() {
        UUID id = orders.place("CUS-ROLLBACK");

        await().atMost(Duration.ofSeconds(3))
                .untilAsserted(() ->
                        assertThat(fulfillment.statusFor(id))
                                .isEqualTo(PreparationState.READY));
    }
}
~~~

If `OrderApplicationService.place` uses `REQUIRED` propagation, it joins the outer transaction opened by Spring Test; test transactions normally roll back at method end. The after-commit `@ApplicationModuleListener` does not dispatch as in production. This is a **test transaction boundary bug**, not evidence the product loses events. Remove outer `@Transactional` so the service commits through its proxy before awaiting; for rollback tests, use `TransactionTemplate`/Spring Test transaction controls explicitly.

### Example Stale Snapshot Making Tests “Flaky” or Always Red

~~~java
// Wrong: value captured only once.
PreparationState cached = fulfillment.statusFor(id);

await()
        .atMost(Duration.ofSeconds(5))
        .until(() -> cached == PreparationState.READY);
~~~

~~~java
// Right: fresh query on every poll.
await()
        .atMost(Duration.ofSeconds(5))
        .until(() ->
                fulfillment.statusFor(id) == PreparationState.READY);
~~~

If a read transaction stays open under snapshot isolation or a stale Hibernate session cache, **merely calling the method again** may still be insufficient: ensure every poll uses a fresh read transaction and consistent read path for your goal.

### Product Bugs and Harness Bugs Can Coexist

For example, the test holds a stale snapshot **while** the consumer also lacks idempotency on replay. Fixing the reader turns the test green without eliminating the product race. Keep a dedicated **duplicate/replay** test asserting a single business effect. Avoid declaring a “flake fixed” merely by tweaking await durations without verifying downstream state.
## 8. When You Must Confirm a Production Bug: Replay, Transactions, and Business Invariants

An “intermittently red” test must be treated as a **product investigation** whenever evidence shows a valid execution schedule can break an invariant. In particular, event-driven systems do not promise listeners execute only once across every failure/recovery scenario.

### Three Violation Types to Verify Separately

| Invariant | Real bug encountered | Right evidence |
| --- | --- | --- |
| Consumer never reads uncommitted data | `@Async @EventListener` runs before T1 commits | Latch holding T1 + independent `READ_COMMITTED` reader |
| After T1 commits, event processed per reliability contract | T2 listener fails and publication is forgotten | Pending/recovery registry, committed business state |
| Same event ID never multiplies business effects | Duplicate/replay or ambiguous timeout creates two external actions | Idempotency key, provider effect ledger, DB constraints |

The second and third classes **can be hidden by a test asserting only `READY`**. A task may be created in attempt A while attempt B retries and eventually issues a second external shipment. Distinguish **an outcome exists** from **no duplicates exist**.

### Event Publication Registry: Reading the Right Semantics

Spring Modulith includes an Event Publication Registry and compatible persistence adapters. When a listener fails, a publication can remain incomplete and be resubmitted via the adapter/version's API/policy.

~~~text
T1_COMMITTED OrderPlaced(id)
    -> publication for fulfillment listener tracked
    -> invocation #1: T2 fails
    -> publication may stay PENDING
    -> retry/resubmit invocation #2
    -> T2 succeeds + task committed
    -> registry completed per contract
~~~

Never assume infinite retries, exactly-once delivery, or an identical attempt-count column across every adapter. With Spring Modulith, **one event fanning out to multiple listeners** can have separate publication records per target. When diagnosing, join **event ID + listener target + publication ID**, not merely counting one row per order ID.

| Evidence | Valid conclusion | Invalid conclusion |
| --- | --- | --- |
| `PublishedEvents` has `OrderPlaced` | Producer published | T1 committed and consumer finished |
| Listener probe `ENTERED` | Handler started | T2 committed |
| Listener probe `RETURNED` | Handler body finished | T2 flush/commit succeeded |
| Public `READY` | Business effect visible | No replays remain pending |
| Registry `COMPLETED` | Handler finished per registry semantics | Multi-step external job DONE |
| Registry `PENDING` | Not marked completed per adapter | Event definitely lost |
| Provider saw two requests | Two outbound calls occurred | Two business effects if idempotent |
| Provider saw two shipment IDs | Sign of duplicate effect | Reconcile with idempotency/compensation |

**Preserve evidence before cleanup.** Never wipe pending publications or `deleteAll()` test data while listeners may still retry; that turns a real bug into “could not reproduce”.

### Testing the Difference Between *Request Attempts* and *Side Effects*

A fake gateway can accept multiple calls yet return the **same** resource for the same idempotency key:

~~~java
package com.example.shop.fulfillment.internal;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicInteger;

final class RecordingShippingProvider {

    private final ConcurrentMap<String, String> createdByKey =
            new ConcurrentHashMap<>();

    private final AtomicInteger requests =
            new AtomicInteger();

    String createShippingLabel(String idempotencyKey) {
        requests.incrementAndGet();

        // Same key -> same result; create a new effect
        // only when the key is unseen.
        return createdByKey.computeIfAbsent(
                idempotencyKey,
                key -> "LABEL-" + key);
    }

    int requestCount() {
        return requests.get();
    }

    int distinctEffects() {
        return createdByKey.size();
    }
}
~~~

A unit test of the fake only proves **the fake has idempotency semantics**, not that the production consumer supplies the right key. To test the business invariant, inject the fake behind the consumer's **real port** in an integration test, trigger duplicates/replays with the same `orderId`, and assert:

~~~java
// Pseudocode integration assertions:
assertThat(provider.requestCount())
        .as("Replay may produce multiple requests")
        .isGreaterThanOrEqualTo(2);

assertThat(provider.distinctEffects())
        .as("One business effect per idempotency key")
        .isEqualTo(1);

assertThat(fulfillment.statusFor(id))
        .isEqualTo(PreparationState.READY);

// If using a persistent registry, verify the target publication
// for that event reached its policy-expected state.
~~~

Asserting `requestCount >= 2` is **valid only** after the test has triggered and **confirmed** at least two invocations (via controlled gateway/barrier or recovery receipt). Never send a duplicate event and read the count immediately; the async handler may not have started yet. For retries/concurrency, use latches, adapter hooks, or bounded wait conditions on invocation counts. Especially avoid mocks that bypass transactions/registries when claiming integration reliability.

### Failure Injections Separating Product Defects from Test Artifacts

1. **Producer rollback after publish:** Use `TransactionTemplate` to roll back T1 after publishing; after-commit listeners must not create business tasks from that event. If a misphased callback still causes effects, it is a defect.
2. **Consumer T2 commit failure:** Trigger a DB constraint/transaction failure after the handler body. Tests must observe committed state and pending publications if any; handler body `RETURNED` is insufficient.
3. **Duplicate delivery:** Publish the same event ID again in a valid transaction, await handler/recovery evidence, and measure external **effects** and DB state rather than callback counts alone.
4. **Provider timeout after processing:** Have the fake time out on attempt 1 after creating the label; attempt 2 must reuse the same idempotency key and avoid creating a second label.
5. **Restart / resubmit:** Preserve registry storage and work items across lifecycle restarts; invoke only recovery APIs supported by the adapter rather than inventing API names or sleeping through production maintenance intervals.

**If you can reproduce a valid schedule that drops or duplicates a business effect, it is a product defect** even if other runs pass. If an experiment breaks only test instrumentation while production invariants hold, it is a test-harness defect — though prove it via independent reads/receipts.

## 9. CI Triage: Preserve First Failure, Layer Quality Gates, and Quarantine Responsibly

### Decision Workflow

~~~mermaid
flowchart TD
    A["Unstable red CI test"] --> B["Save first-failure artifact"]
    B --> C{"Invariant breach observed?"}
    C -- "Yes" --> P["Product defect / release risk"]
    C -- "Not yet" --> D{"Test precondition/oracle wrong?"}
    D -- "Proven" --> T["Fix test harness + regression"]
    D -- "Not yet" --> E{"Specific external infra failure?"}
    E -- "Yes" --> I["Infrastructure incident"]
    E -- "Insufficient" --> U["UNCLASSIFIED, keep investigating"]
    P --> G["Keep appropriate gate + fix causal bug"]
    T --> G
    I --> G
    U --> G
~~~

**“Rerun passed” is not a terminal leaf of the decision tree.** It adds one more data point and must retain the first-failure artifact.

### Fields for an Actionable Flake Ticket

~~~text
classification=UNCLASSIFIED_TIMEOUT
buildCommit=...
testCase=OrderFulfillmentIT.committed_order_eventually_has_task
runId=...
orderId=...
producerOutcome=COMMITTED|UNKNOWN
publishedEvents=YES|NO|UNKNOWN
listenerStage=ENTERED|RETURNED|FAILED|UNKNOWN
consumerT2Outcome=COMMITTED|ROLLED_BACK|UNKNOWN
lastReadState=NOT_OBSERVED
lastReadSource=PRIMARY|REPLICA|UNKNOWN
publicationRegistry=PENDING|COMPLETED|UNKNOWN
firstFailureStack=artifact://...
reRunOutcome=PASS|FAIL|NOT_RUN
hypotheses=[stale_read, listener_rollback]
discriminatingExperiment=primary_fresh_read_vs_test_query
owner=...
nextAction=...
~~~

This is a **ticket template**, not built-in telemetry from every app. Record `producerOutcome=COMMITTED` only with evidence; never infer it from method return if an outer transaction stays open.

### Quarantine Does Not Mean Disabling Real Defects

Quarantining may be reasonable for a test **confirmed as a fixture/infrastructure defect**, with an owner, ticket, expiration date, artifact, and another gate protecting the business invariant. Conversely:

- If evidence shows lost events, duplicate shipments, bad data, or transaction races, never rebrand it “flaky test” to bypass release gates.
- While unclassified, `UNCLASSIFIED` is not proof of safety.
- When re-running purely for diagnostics, **never turn the initial run's failure into green** on the quality gate.
- Keep a deterministic regression test after fixing the bug; never leave a bug verifiable only across 100 random runs.
- For tests hitting rate-limited external sandboxes, separate provider incidents from retry/idempotency contracts without deleting all verification.

### Layering CI by Evidence Type

| Gate | Risk | Verification |
| --- | --- | --- |
| Unit logic | Rules and state transitions | Deterministic mocks/fakes, no sleep |
| `ApplicationModules.verify()` | Cycles, wrong module API/dependencies | Architecture validation |
| `@ApplicationModuleTest` + `PublishedEvents` | Producer fails to publish / wrong event shape | Event contract |
| Cross-module integration | T1 commit → listener T2 commit | Public business state, bounded Awaitility |
| Commit race Testcontainers | Consumer reads pre-commit or lock/isolation | Controlled gate, `READ_COMMITTED` |
| Retry/replay reliability | Pending/lost/duplicate events | Persistent registry, idempotency, recovery |
| Critical E2E | Entry points and terminal outcomes | HTTP/API contracts, selected critical paths |

### Architecture Gates Do Not Replace Behavior Tests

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

`ApplicationModules.verify()` validates Spring Modulith rules on dependency cycles, internal access bypassing public APIs, and declared allowed dependencies. It does **not** ensure after-commit listener dispatch or persisted side effects. Keep both architecture and async integration gates.

For example, `fulfillment` may import public `orders.OrderPlaced`, not `orders.internal.OrderRepository`. A module-boundary test can fail even when integration happens to pass; fix the illegal dependency instead of turning off `verify()`.

### Negative Controls That Make Gates Meaningful

- **Remove `publishEvent`:** Producer module test must fail; consumer integration also sees no task.
- **Remove `@ApplicationModuleListener`:** Producer test may pass; cross-module test must fail.
- **Add wrong outer `@Transactional` to integration test:** T1 stays uncommitted; identify harness flaw rather than raising wait times.
- **Use `@Async @EventListener` reading source pre-commit:** Controlled gate must expose the early visibility bug.
- **Drop unique/idempotency policy:** Duplicate/replay test must catch multiple effects or registry errors.
- **Keep query on stale snapshot:** Integration test must show the read path fails the oracle.
- **Import `orders.internal` from `fulfillment`:** Architecture test must fail.

Use these mutations strictly in **deliberate experimental branches**; never leave intentionally failing tests in the main pipeline.

## 10. Practice Classification Exercises, Self-Check Questions, and Checklist

### Practice Exercise A — Test Passes on Rerun Yet Loses Real Events

Make the listener throw an exception after T1 commits while an event registry adapter holds the pending publication. Run the test once and observe `NOT_OBSERVED`; enable recovery and rerun to see a pass. Distinguish **the first run's lack of completion** from **recovery policy**; verify whether publications remained pending and whether business deadlines were met. Never conclude “no bug because rerun passed”.

### Practice Exercise B — Test Transaction Bug

Put `@Transactional` on an integration test and await `AFTER_COMMIT`. Explain why the publisher service can join the outer transaction and suppress callbacks. Fix it by letting the producer commit for real and querying the consumer in its own transaction.

### Practice Exercise C — Pre-Commit Race With Causal Proof

Apply `CommitWindowIT`: pause T1 after `saveAndFlush`/publish and read via public `OrderQueries` over PostgreSQL `READ_COMMITTED`. With a faulty `@Async @EventListener` in another test context, let the worker read while T1 is uncommitted and capture `false`. Fix the listener phase; the post-commit test awaits `READY`.

### Practice Exercise D — Stale-Read Test

Create a committed task while holding a long read transaction or stale cache so `statusFor` reports absent. Compare against a fresh primary DB read. Prove the product's business state is valid while the test oracle is flawed rather than merely raising Awaitility budgets.

### Practice Exercise E — Duplicates / Replay

Deliver `OrderPlaced(id)` again under control while reusing the same idempotency key toward the provider. Assert one committed task and one **distinct external effect**, inspecting event registry target/retry state. Never call producer-only `PublishedEvents` proof of idempotency.

### Practice Exercise F — Testcontainers / Context Lifecycle

Run the full suite with context caching and class-scoped containers. Spot cases where a Spring context stays cached after its container stopped, or `@DirtiesContext` tears down while listeners still run. Fix scope/lifecycle; compare with isolated runs to pinpoint harness/infrastructure issues.

### Practice Exercise G — CI First-Failure Artifact

Deliberately trigger a T2 listener failure and collect `orderId`, producer commit, `FAILED` stage, exception type, registry status, and last state. Run one diagnostic rerun while **preserving the initial failure evidence** in reports.

### Practice Exercise H — Architecture Alongside Async

Make the consumer import `orders.internal.OrderRepository` and run `ApplicationModules.verify()`; verify it fails even if integration still passes. Fix it with public event/query APIs while keeping dedicated race tests.

### Self-Assessment Questions

1. Does “rerun passed” prove the bug was only in the test? Why or why not?
2. Which milestones do `PublishedEvents`, `LISTENER_ENTERED`, `LISTENER_RETURNED`, and `READY` represent?
3. Why does a producer `@ApplicationModuleTest` not guarantee the consumer is bootstrapped?
4. How can an outer `@Transactional` on a JUnit method cause a false timeout?
5. When can a test read `NOT_OBSERVED` even though the DB already committed `READY`?
6. Why can `Thread.sleep` make a product race harder to reproduce?
7. What condition turns an early read in `@Async @EventListener` into a product defect?
8. Why is calling `shutdownNow()` on Spring's executor from `@AfterEach` a dangerous way to “fix flakes”?
9. Why does a listener body returning not guarantee transaction T2 committed?
10. Does a provider receiving two requests necessarily create two side effects?
11. When the registry shows pending while `READY` is already visible, what should you investigate?
12. When should you use PostgreSQL Testcontainers instead of repository mocks?
13. Which class of bugs does `ApplicationModules.verify()` catch that Awaitility misses?
14. Under what conditions is quarantining acceptable?
15. Why can a test with a low failure probability still guard a critical production invariant?

### Checklist Before Closing a “Flaky Test” Ticket

- [ ] Saved **first-failure artifact**, not only rerun results.
- [ ] Test states a clear business invariant and uses its own correlation `orderId`.
- [ ] Distinguished wrong test oracle from broken product invariant.
- [ ] Know whether T1 truly committed/rolled back or remains `UNKNOWN`.
- [ ] Producer event publication verified independently of consumer.
- [ ] Know whether listener bootstrapped/entered/failed or evidence is missing.
- [ ] Never treated listener returned as T2 committed.
- [ ] Last observed state is fetched fresh on every poll.
- [ ] No stale snapshot/cache/replica skewing the oracle unintentionally.
- [ ] No fixed `Thread.sleep` replacing completion criteria.
- [ ] No unconditional `ignoreExceptions` hiding transaction/DB failures.
- [ ] Never equated timeout with worker cancellation.
- [ ] Test-owned executors/latches clean up within deadlines; shared Spring executors are never shut down.
- [ ] `UUID` data/fixtures isolated when suites run in parallel.
- [ ] Spring TestContext cache and Testcontainers lifecycles aligned.
- [ ] Controlled experiments vary only one variable at a time.
- [ ] Suspected production races have scheduling/transaction gates reproducing causal order.
- [ ] Duplicates/replays verified by **business effects**, not merely callback counts.
- [ ] Registry status read per actual adapter/version without inventing retry semantics.
- [ ] Never deleted pending publications or data before capturing diagnostics.
- [ ] Classified as `TEST_DEFECT`, `PRODUCT_DEFECT`, `INFRASTRUCTURE`, or `UNCLASSIFIED` by evidence.
- [ ] CI gates never turn critical failures into passes via reruns alone.
- [ ] If quarantined, has owner, ticket, expiry, and compensating gate.
- [ ] Post-fix includes deterministic regression test and negative control.
- [ ] `ApplicationModules.verify()` and async integration remain in quality gates.

**Key takeaway:** *Flaky* describes unstable test outcomes, not proof the bug is “only in tests”. Distinguish causes via **business invariants and causal evidence**: producer T1 commit, event publication, listener invocation, consumer T2 commit, public read models, and registry/retry state. Fix the test when the oracle/fixture is wrong; fix the product when a valid execution schedule violates an invariant. Preserve first-failure evidence, reproduce races with deterministic scheduling, and keep CI guarding both Spring Modulith boundaries and asynchronous behavior.





