# Never Use Fixed Sleep for Test Synchronization in Spring Modulith

## 1. Core Rule: Wait for a Condition, Do Not Guess Time

In the **Messaging testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` course, many tests follow this pattern: an event is published in the `ordering` module, a listener in the `shipping` module receives it, and then updates state or publishes another event. With asynchronous processing, **when `publishEvent(...)` returns is not necessarily when the listener finishes**.

The following snippet often produces flaky tests:

```java
events.publishEvent(new OrderPaid(orderId));

Thread.sleep(500);

assertThat(shippingStatus.isScheduled(orderId)).isTrue();
```

`Thread.sleep(500)` only asks **the test thread to pause for at least some duration**; it does not require the listener thread to run, does not guarantee the transaction has committed, and conveys nothing about business state. If the listener finishes in 20 ms, the test wastes time waiting; if CI is busier than expected, the test still checks too early.

**Replacement principle:** trigger the behavior once, define **an observable outcome**, and **wait for that outcome with a finite deadline**. When the condition is met, the test finishes immediately; when the deadline expires, the test fails and leaves diagnostic information.

Lesson goals:

- Explain why `sleep` is not a synchronization mechanism.
- Write tests using Awaitility, `Scenario`, `CompletableFuture`, or `CountDownLatch` in the right scope.
- Distinguish business outcomes, intermediate states, event reception, and broker send results.
- Avoid false-green assertions in negative tests and parallel tests.
- Identify issues with transactions, `@Async`, `@TransactionalEventListener`, and Kafka/RabbitMQ.
- Place these tests into CI alongside `ApplicationModules.verify()`, `@ApplicationModuleTest`, event, database, and integration tests.

## 2. `Thread.sleep` Does Not Create Synchronization Between Two Threads

Suppose JUnit thread A publishes `OrderPaid`, while listener thread B processes it and persists a shipping request.

```mermaid
sequenceDiagram
    participant A as JUnit thread
    participant B as Listener thread
    participant DB as Business state
    A->>B: Publish OrderPaid
    A->>A: Thread.sleep(500)
    Note over B: May still be waiting for executor or resources
    A->>DB: Check if shipping is scheduled?
    DB-->>A: May still be false
    B->>DB: Writes scheduled afterward
```

What is not guaranteed:

1. **Scheduling:** the OS or executor does not commit to giving the listener task CPU time while the test sleeps.
2. **Completion:** the listener may perform multiple steps, call services, or await a transaction; sleeping does not prove those finished.
3. **Memory visibility:** if the result is written to a non-thread-safe shared variable, sleeping does not establish a *happens-before* relationship so the test sees the new value.
4. **Isolation:** in parallel CI runs, other tests may share the executor, database, or consumer group.
5. **Error signaling:** if the listener throws an error on a separate thread, the JUnit thread does not necessarily receive the exception; it merely sees the outcome has not appeared.

Given a variable processing time `T` and fixed sleep milliseconds `S`:

- If `T < S`, the test waits needlessly.
- If `T > S`, the test risks failing even though behavior is right but slow.
- If the listener never runs, the test still sleeps the full `S` before seeing the wrong outcome, without knowing why.

**Sleep can be appropriate to intentionally simulate delay in a controlled performance/fault-injection experiment. It should not be used as an assertion that “the other component has finished processing”.**

## 3. Distinguishing Time-Based Waiting from Waiting for a Real Signal

| Mechanism | Termination Condition | Truly Synchronized with Processing? | Suitable For |
| --- | --- | --- | --- |
| `Thread.sleep(500)` | 500 ms elapsed | **No** | Simulating intentional delay, not waiting for business outcomes |
| `Awaitility.until(...)` | Predicate true or deadline expires | Waits on **observable condition**; needs thread-safe state | Eventual state, DB, or read APIs |
| `Awaitility.untilAsserted(...)` | Assertion block passes or deadline expires | Waits on multiple verification conditions | Records, status, amounts, correlation IDs |
| `Scenario.publish(...).andWaitForEventOfType(...)` | Matching outcome event arrives or timeout | Ties stimulus and expectation in a Spring Modulith scenario | Testing listeners via application events |
| `CompletableFuture.get(timeout, unit)` | Future completes or timeout | Has direct completion signal of the operation itself | Async APIs returning Future |
| `CountDownLatch.await(timeout, unit)` | Enough `countDown` calls or timeout | Has explicit signal from another task/thread | Low-level thread coordination tests |
| Manually controlled test executor | Test actively runs queued tasks | Controls scheduling, no wall-clock waiting needed | Unit testing scheduling/dispatch |

**Key distinction:** Awaitility uses polling to **observe**; `CompletableFuture` and latches can provide **direct completion signals**. Choose based on what you are verifying, not merely out of familiarity with a library.

## 4. Example Model: `ordering` Triggers `shipping`

We have two application modules:

```text
com.example.shop
├── ShopApplication.java
├── ordering
│   └── OrderPaid.java
└── shipping
    ├── ShipmentScheduled.java
    └── internal
        ├── ShipmentOnOrderPaid.java
        └── AsyncListenerConfiguration.java
```

Public event contract:

```java
// src/main/java/com/example/shop/ordering/OrderPaid.java
package com.example.shop.ordering;

import java.util.UUID;

public record OrderPaid(UUID orderId) {
}
```

And the resulting event emitted by `shipping`:

```java
// src/main/java/com/example/shop/shipping/ShipmentScheduled.java
package com.example.shop.shipping;

import java.util.UUID;

public record ShipmentScheduled(UUID orderId) {
}
```

Listener residing in `shipping`'s internal package:

```java
// src/main/java/com/example/shop/shipping/internal/ShipmentOnOrderPaid.java
package com.example.shop.shipping.internal;

import com.example.shop.ordering.OrderPaid;
import com.example.shop.shipping.ShipmentScheduled;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
class ShipmentOnOrderPaid {

    private final ApplicationEventPublisher events;

    ShipmentOnOrderPaid(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Async
    @EventListener
    public void on(OrderPaid event) {
        // In a real system: validation, use case, and transaction.
        events.publishEvent(new ShipmentScheduled(event.orderId()));
    }
}
```

For Spring to execute `@Async`, the application must enable async support and have an appropriate executor:

```java
// src/main/java/com/example/shop/shipping/internal/AsyncListenerConfiguration.java
package com.example.shop.shipping.internal;

import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration
@EnableAsync
class AsyncListenerConfiguration {
}
```

This example illustrates an **asynchronous dispatch path** without needing Kafka or a database. It does not claim `ShipmentScheduled` is equivalent to a committed shipment record or an external carrier accepting the request.

```mermaid
flowchart LR
    TEST["JUnit publishes OrderPaid"] --> BUS["Spring application event"]
    BUS --> LISTENER["shipping.internal listener @Async"]
    LISTENER --> RESULT["Publish ShipmentScheduled"]
    TEST -.->|"Wait for outcome event with matching orderId"| RESULT
```

## 5. The Wrong Way: Sleeping and Then Checking Events or State

A test should not rely on “the listener is surely done after 300 ms”:

```java
@Test
void schedulesShipmentWithFixedSleep() throws InterruptedException {
    UUID orderId = UUID.randomUUID();

    events.publishEvent(new OrderPaid(orderId));
    Thread.sleep(300); // Not a signal that the listener finished.

    assertThat(shipments.isScheduled(orderId)).isTrue();
}
```

In this snippet, `shipments` is a hypothetical status API. The test also lacks proof that Spring created the listener bean, the transaction committed, or the data view was updated. Raising sleep to 1,000 or 5,000 ms **only changes the probability of hitting the race condition** without fixing the root issue.

Another subtle bug is checking a shared boolean variable with an ordinary field:

```java
// Do not use as an inter-thread signal.
private boolean completed = false;
```

If the listener writes `completed = true` on another thread, `Thread.sleep` on the test thread **does not** guarantee the write becomes visible. For in-memory test state, use `AtomicBoolean`, `CountDownLatch`, or thread-safe data structures; for business state, read via an appropriate API/repository.

## 6. The Right Way for Events: `Scenario` Waiting for an Outcome Event

With Spring Modulith, you can test the `shipping` module using `@ApplicationModuleTest` and `Scenario`. The test publishes the input event and **waits for the event produced by the listener**:

```java
// src/test/java/com/example/shop/shipping/ShippingEventTests.java
package com.example.shop.shipping;

import com.example.shop.ordering.OrderPaid;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class ShippingEventTests {

    @Test
    void orderPaidEventuallySchedulesShipment(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderPaid(orderId))
                .andWaitForEventOfType(ShipmentScheduled.class)
                .matching(event -> event.orderId().equals(orderId))
                .toArrive();
    }
}
```

Why is this better than sleep?

- **Clear stimulus:** `Scenario.publish(...)` injects `OrderPaid` into the Spring application context.
- **Clear observable:** waits for `ShipmentScheduled`, a **different** event published by the listener.
- **Guards against mismatches:** `matching(...)` checks the test's exact `orderId`.
- **Deadline:** `Scenario`'s waiting mechanism is bounded and fails if the expected event does not arrive.
- **Auto-terminates:** when a matching event arrives early, there is zero wasted sleep.
- **Preserves encapsulation:** the test does not need to import or call `shipping.internal.ShipmentOnOrderPaid`.

**Note:** the test assumes the listener is registered by Spring in the module test and the Spring Modulith version supports the `Scenario` API chain used. Configure `spring-modulith-starter-test` with compatible dependencies, and set timeouts via your project version's API when needed.

### Do Not Wait for the Same Event Published by the Test

This example is weak:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForEventOfType(OrderPaid.class)
        .toArrive();
```

The test can merely observe **`OrderPaid` emitted by the test itself**, without proving `shipping` produced `ShipmentScheduled`. Wait conditions must bind to the consumer's **reaction** or business state, not only the input event.

## 7. The Right Way for State: Awaitility with a Deadline

Not every listener publishes an outcome event. Many listeners only update a database or a projection with a read API.

Suppose `shipping` has a public query contract:

```java
// src/main/java/com/example/shop/shipping/ShipmentStatusQuery.java
package com.example.shop.shipping;

import java.util.UUID;

public interface ShipmentStatusQuery {
    boolean isScheduled(UUID orderId);
}
```

If the test injects `ApplicationEventPublisher events` and `ShipmentStatusQuery shipments`, it can wait for state:

```java
import static org.awaitility.Awaitility.await;
import java.time.Duration;

UUID orderId = UUID.randomUUID();

events.publishEvent(new OrderPaid(orderId));

await()
        .atMost(Duration.ofSeconds(5))
        .pollInterval(Duration.ofMillis(100))
        .until(() -> shipments.isScheduled(orderId));
```

Or use multiple assertions inside `untilAsserted(...)`:

```java
await()
        .atMost(Duration.ofSeconds(5))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            var shipment = shipments.findByOrderId(orderId).orElseThrow();
            assertThat(shipment.orderId()).isEqualTo(orderId);
            assertThat(shipment.status()).isEqualTo("SCHEDULED");
        });
```

In the second snippet, `findByOrderId` and `ShipmentView` are **different illustrative APIs** from the single-method interface above; to use them, the project must expose and implement the corresponding query API. They are not built-in Spring Modulith methods.

**Rule:** *trigger once* (`publishEvent`), *observe many times* (state). Never place the publish or shipment-creation action inside the polling lambda; doing so can publish multiple events and multiply business effects.

## 8. When Checking Multiple Attributes, Use `untilAsserted(...)`

`until(...)` works well for a single boolean predicate. However, if the outcome includes ID, status, monetary amount, timestamps, and record counts, `untilAsserted(...)` gives clearer failure messages:

```java
await()
        .atMost(Duration.ofSeconds(8))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            var result = shipmentQuery.findByOrderId(orderId)
                    .orElseThrow();

            assertThat(result.orderId()).isEqualTo(orderId);
            assertThat(result.status()).isEqualTo("SCHEDULED");
            assertThat(result.destination()).isEqualTo(expectedDestination);
        });
```

In the example, `shipmentQuery` and `expectedDestination` are fixtures/domain objects supplied in a real test. Awaitility retries **unmet** assertions until all conditions pass or the deadline expires.

One case to watch closely is a system transitioning through multiple states:

```text
NEW -> ACCEPTED -> PROCESSING -> SCHEDULED
```

If the test only requires `SCHEDULED` at the end, wait for `SCHEDULED`. If you need to prove the transition sequence order, record transitions or an event sequence; **polling can miss brief intermediate states**, so it does not by itself prove every transition step.

### Polling Configuration Should Match the Resource Nature

| Resource Being Read | Predicate Design Guidance | Risks to Avoid |
| --- | --- | --- |
| `AtomicBoolean`/in-memory projection | Thread-safe, lightweight state read | Ordinary fields lacking memory visibility |
| Outcome Spring event | Use `Scenario` by event type and correlation ID | Waiting for the test's own input event |
| Database | Query by index/correlation, proper read transaction | Polling too frequently, reading stale snapshots |
| Broker consumer outcome | Query business state or completion signal | Confusing producer ack with consumer completion |
| External HTTP service | Poll endpoint with eventually consistent contract | Infinite retries, causing extra side effects |

There is no universal `pollInterval` or `atMost` for every project. What matters is a **finite deadline, observable data source, and useful failure diagnostics**.

## 9. When an API Returns `CompletableFuture`: Await the Future, Do Not Sleep

Not every async operation needs Awaitility. If the API called by the test returns a `CompletableFuture` representing **completion of the exact work being verified**, await it directly:

```java
CompletableFuture<ShipmentResult> result =
        shippingService.scheduleAsync(orderId);

ShipmentResult shipment = result.get(5, TimeUnit.SECONDS);

assertThat(shipment.orderId()).isEqualTo(orderId);
assertThat(shipment.status()).isEqualTo("SCHEDULED");
```

`ShipmentResult` and `scheduleAsync` are illustrative domain APIs; this snippet fits tests of services with explicit completion contracts.

`get(timeout, unit)` has two advantages over `sleep`:

- It waits for **future completion**, not an arbitrary duration.
- If the task fails, the future propagates the exception to the test thread rather than merely causing a mysterious timeout.

**Careful:** understand what a future's completion represents. If the future only represents **queuing a message send**, it does not prove **the message reached the consumer or data committed**. To verify consumer outcomes, wait on an observable on the consumer side.

With `KafkaTemplate.send(...)`, future completion gives producer/broker information per ack configuration; it **does not** replace checking business effects after the consumer.

## 10. Deterministic Unit Tests with a Manually Controlled Executor

If you need to verify “work is queued before executing”, rather than testing real threads/performance, you can **substitute the executor with a test-controlled executor**.

Example class under test:

```java
// Spring-independent example illustrating dispatch logic.
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

interface ShippingGateway {
    void send(UUID orderId);
}

class ShipmentDispatcher {

    private final Executor executor;
    private final ShippingGateway gateway;

    ShipmentDispatcher(Executor executor, ShippingGateway gateway) {
        this.executor = executor;
        this.gateway = gateway;
    }

    CompletableFuture<Void> dispatch(UUID orderId) {
        return CompletableFuture.runAsync(
                () -> gateway.send(orderId), executor
        );
    }
}
```

A small executor for testing:

```java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.Executor;

class ManualExecutor implements Executor {

    private final Queue<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        tasks.add(command);
    }

    void runOne() {
        tasks.remove().run();
    }

    int pendingCount() {
        return tasks.size();
    }
}
```

JUnit test:

```java
@Test
void dispatchRunsWhenExecutorIsAdvanced() {
    var executor = new ManualExecutor();
    var sent = new java.util.concurrent.atomic.AtomicInteger();
    ShippingGateway gateway = orderId -> sent.incrementAndGet();
    var dispatcher = new ShipmentDispatcher(executor, gateway);

    var future = dispatcher.dispatch(UUID.randomUUID());

    assertThat(executor.pendingCount()).isEqualTo(1);
    assertThat(sent.get()).isZero();
    assertThat(future).isNotDone();

    executor.runOne();

    assertThat(sent.get()).isEqualTo(1);
    assertThat(future).isDone();
}
```

No `Thread.sleep` is needed because the test **decides when the task executes**. This is a highly deterministic unit test for dispatch logic.

**Limitation:** `runOne()` executes the task on the test thread itself, so it does not yet prove `@Async` configuration, real thread pools, concurrency, deadlocks, or Spring proxies work properly. Add Spring context tests for those properties when needed.

## 11. `CountDownLatch`: Synchronizing by Signal Instead of Time

In low-level concurrency tests, a latch can signal that a worker **has reached a specific point**. Example with two latches: one for “started”, one for “allowed to finish”:

```java
@Test
void workerWaitsForReleaseSignal() throws Exception {
    var started = new java.util.concurrent.CountDownLatch(1);
    var release = new java.util.concurrent.CountDownLatch(1);
    var executor = java.util.concurrent.Executors.newSingleThreadExecutor();

    try {
        var future = executor.submit(() -> {
            started.countDown();
            if (!release.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("No release signal");
            }
            return "COMPLETED";
        });

        assertThat(started.await(2, TimeUnit.SECONDS)).isTrue();
        assertThat(future.isDone()).isFalse();

        release.countDown();

        assertThat(future.get(2, TimeUnit.SECONDS))
                .isEqualTo("COMPLETED");
    } finally {
        release.countDown();
        executor.shutdownNow();
    }
}
```

Unlike `Thread.sleep`, `started.await(...)` only proceeds once the worker actively calls `countDown()` or times out. `release` is a **test-controlled barrier** verifying the worker cannot finish before the signal. Latch operations also provide memory synchronization guarantees (*happens-before*) per the Java concurrency contract.

**Do not push test latches into public domain APIs just to make testing easier.** Latches fit intentional low-level coordination tests or explicit test seams. For module-level business behavior, prefer **outcome events and public state**.

### Do Not Turn a Latch into a “New Sleep”

`latch.await(2, TimeUnit.SECONDS)` still has a timeout, yet the difference is **the latch waits for a signal**, while 2 seconds is only a **safety bound**. Never write a latch that is never counted down and treat timeout expiry as successful synchronization.

## 12. Testing After-Commit Listeners: Cannot Be Solved by Sleeping Longer

A listener may declare:

```java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPaid event) {
    // Process after the associated transaction commits.
}
```

This **illustrates a listener method**, not a second annotation to stack onto the `@Async @EventListener` in section 4.

Under default configuration, `@TransactionalEventListener(AFTER_COMMIT)` requires an **associated transaction and a genuine commit**. If a test merely calls `publishEvent` outside a transaction, the listener may not run; if the test has an outer transaction that rolls back, the after-commit phase may not fire. **Sleeping 5 seconds or 50 seconds cannot conjure up a missing commit.**

In a test with `PlatformTransactionManager` and publisher injected, you can set up the stimulus:

```java
import org.springframework.transaction.support.TransactionTemplate;

var tx = new TransactionTemplate(transactionManager);

tx.executeWithoutResult(status -> {
    events.publishEvent(new OrderPaid(orderId));
});
// Callback completes normally => transaction owned by template commits.

await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
                assertThat(shippingQuery.isScheduled(orderId)).isTrue());
```

**Prerequisite:** the template in the example must genuinely own the transaction boundary to commit. If the test is already running inside an outer `@Transactional`, default `REQUIRED` propagation may cause the template to **join the outer transaction**, not committing when the callback ends. When you need to isolate commits, use dedicated/appropriate transaction settings and verify real transactions.

Proper tests should cover both **commit triggering the listener** and **rollback producing no after-commit effects** when that is a business rule. A wait that only checks “no effect for 100 ms” is not enough to prove the negative case absolutely.

## 13. Database: Wait for Committed Data, Not Data in an Old Snapshot

When an async listener writes to the database, the test may begin polling before the listener's transaction commits. That is normal; Awaitility will re-read.

However, if each read **stays inside a long-lived transaction with snapshot isolation**, the test may forever see stale data even after the listener thread commits. Increasing timeouts does not address the root cause.

Recommended workflow:

1. Publish the event or invoke the use case inside the expected transaction.
2. Give the listener task a chance to execute; do not guess completion time.
3. Poll a **query API reading committed state**, using an appropriate read transaction.
4. Filter by a dedicated `orderId` or `eventId`.
5. Assert the final state and related invariants.

Example:

```java
await()
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            var shipment = shippingQueries.findByOrderId(orderId)
                    .orElseThrow();

            assertThat(shipment.status()).isEqualTo("SCHEDULED");
            assertThat(shipment.orderId()).isEqualTo(orderId);
        });
```

`shippingQueries` is a hypothetical application read API. If there are multiple database replicas or replication lag, determine **which data source is the right observable for the SLA**. Do not assume tests querying a replica will immediately see commits.

## 14. Message Brokers: Producer Success Does Not Mean Consumer Completion

With Kafka, RabbitMQ, or similar brokers, distinguish these milestones:

```mermaid
sequenceDiagram
    participant Test as Test
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    participant DB as Database
    Test->>P: Send ShipmentRequested
    P->>B: Publish message
    B-->>P: Producer ack / send result
    Note over Test,P: This milestone is not business completion
    B-->>C: Deliver message
    C->>DB: Execute and commit effect
    Test->>DB: Poll by orderId
    DB-->>Test: Final state is present
```

Illustrative integration test body example (assuming Kafka/database fixtures are configured):

```java
var message = new ShipmentRequestedMessage(eventId, orderId);

kafka.send("shipments.requested.v1", orderId.toString(), message)
        .get(10, TimeUnit.SECONDS); // Wait for producer send result.

await()
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            var shipment = shippingQuery.findByOrderId(orderId)
                    .orElseThrow();

            assertThat(shipment.status()).isEqualTo("SCHEDULED");
        });
```

`ShipmentRequestedMessage` and `shippingQuery` here are **illustrative application fixtures**, not default Spring Modulith APIs. Tests require properly configured brokers, serializers/deserializers, consumer groups, and databases.

Why not use `Thread.sleep` after `kafka.send(...)`?

- The consumer may not have partition assignments yet or may be retrying.
- The message may fail schema/deserialization before the listener is called.
- The consumer may finish processing before the transaction commits.
- Another test sharing the consumer group may steal the message.
- If the consumer crashed, sleeping longer does not explain why.

**Wait at the right endpoint:** the consumer's business outcome or a completion signal emitted by the consumer. If you only need to test the producer boundary, observe the real record with a dedicated test consumer; there is no need to verify full domain state.

## 15. Readiness Is Not Business Completion

Many messaging tests fail because they **start sending before infrastructure is ready**, then slap `Thread.sleep(1000)` hoping the broker and consumer started.

Separate two concepts:

- **Readiness:** broker/topic exists, listener container started, consumer received partition assignments or subscribed properly.
- **Completion:** message was processed by the consumer and business outcome appeared.

A producer-to-broker test should:

1. Start the broker container and await health/readiness via Testcontainers or test infrastructure mechanisms.
2. Create the topic/queue per test configuration.
3. Create a test consumer with a **dedicated group ID**.
4. Wait for partition assignment or configure offsets properly before triggering the producer.
5. Only then publish the message and poll for the record with matching `eventId`.

A broker-to-consumer test should:

1. Ensure the listener container is started and subscribed.
2. Send a valid fixture message.
3. Wait for a consumer-side observable, such as database state.
4. Inspect logs/error handlers if unmet.

Waiting a fixed duration **does not confirm readiness**. When the framework provides `waitUntilAssignment`, readiness probes, or lifecycle signals, prefer those APIs instead of sleeping before sending.

## 16. Correlation IDs and Thread-Safe Data Determine Reliability

A condition like this is very weak:

```java
await().until(() -> shippingQuery.count() > 0);
```

It can pass due to stale records or messages from parallel tests. Instead use:

```java
UUID orderId = UUID.randomUUID();

await()
        .atMost(Duration.ofSeconds(10))
        .until(() -> shippingQuery.existsByOrderId(orderId));
```

**The condition must prove that this test's own event caused the outcome**, not merely that the system has *some* outcome.

For in-memory state, use thread-safe containers or `AtomicBoolean`. For databases, use proper read transactions. For consumer groups, isolate keys/topics or groups depending on the test type.

| Risk | Mitigation |
| --- | --- |
| Leftover data from previous tests | Fresh IDs, controlled fixtures/cleanup |
| Two tests receive the same event type | Predicate matches `eventId`/`orderId` |
| Shared consumer group | Dedicated group for test observer, never competing for partitions with main consumer |
| Ordinary fields shared across threads | `AtomicBoolean`, `ConcurrentHashMap`, latch, future |
| Database state not visible | Fresh read transaction / appropriate isolation |
| Every poll causes side effects | Only read state, never re-publish |

## 17. Negative Tests: “Never Happens” Is Harder Than “Eventually Happens”

Suppose an unpaid order **must not** create a shipment. A test like this is not solid enough:

```java
events.publishEvent(new OrderCancelled(orderId));
Thread.sleep(200);
assertThat(shippingQuery.existsByOrderId(orderId)).isFalse();
```

Because the listener could run at 201 ms, the test passes falsely. **Seeing no effect over a short window does not prove an effect will never happen.**

Better approaches:

- **Unit test the branch:** call the listener with invalid input and `verifyNoInteractions(...)` on the collaborator. If logic is synchronous and pure, no wait is needed.
- **Explicit completion milestone:** if the system has an ack/completion signal, wait for that milestone and then inspect state.
- **Verify database invariants:** unique constraints, invalid states rejected, transaction rollbacks.
- **Observe over a defined window:** Awaitility `during(...)` can verify state stays unchanged during the observation window; this is **bounded** evidence, not a perpetual guarantee.

Bounded observation example:

```java
await()
        .during(Duration.ofMillis(500))
        .atMost(Duration.ofSeconds(2))
        .until(() -> !shippingQuery.existsByOrderId(orderId));
```

If the requirement is **idempotency** or preventing side effects under concurrency, a transaction/database test with explicit invariants matters far more than merely waiting a few hundred milliseconds.

## 18. Conditional Waiting Can Still Be Flaky If the Condition Is Wrong

Switching from `Thread.sleep` to Awaitility **does not automatically make every test deterministic**.

| Mistake After Switching to Polling | Consequence | Fix |
| --- | --- | --- |
| Waiting for the event the test published itself | False green even if listener never runs | Wait for outcome event or state |
| `count() > 0` predicate | Picks up stale data by mistake | Dedicated correlation ID |
| Polling DB every 1 ms | Creates load and contention | Reasonable interval and lightweight query |
| Predicate performs a write | Duplicate sends/saves across polls | Use read-only observables only |
| Reading an old transaction snapshot | Times out despite DB commit | Appropriate read transaction |
| Ignoring all exceptions | Hides config or infrastructure bugs | Ignore only intentional transient exceptions |
| 5-minute deadline for a simple test | Masks real bugs and slows CI | Deadline matched to test SLA |
| Ignoring errors in background threads | Mysterious timeouts | Collect logs, futures/error handlers |
| Checking only one insufficient field | Test passes despite wrong payload | `untilAsserted` across full attributes |
| Waiting for a fleeting intermediate state | Polling can miss transitions | Event logs/traces or assert final state |

If a test only passes when you keep increasing the deadline, re-examine **listener registration, transaction phases, broker readiness, query isolation, and correlation**, rather than treating timeouts as a “cure”.

## 19. Diagnosing Timeouts Layer by Layer

When Awaitility throws `ConditionTimeoutException` or `Scenario` times out waiting for an event, investigate systematically:

```mermaid
flowchart TD
    T["Timeout / expected event did not arrive"] --> E{"Was stimulus actually emitted?"}
    E -->|"No"| PUB["Check use case / publisher"]
    E -->|"Yes"| B{"Is listener registered?"}
    B -->|"No"| WIRING["Bean, component scan, module bootstrap"]
    B -->|"Yes"| TX{"Needs AFTER_COMMIT?"}
    TX -->|"Yes, uncommitted"| COMMIT["Fix transaction boundary"]
    TX -->|"Right"| MSG{"Did event/message reach consumer?"}
    MSG -->|"No"| BROKER["Executor, serializer, topic, group, broker"]
    MSG -->|"Yes"| STATE{"Did business state commit?"}
    STATE -->|"No"| FAILURE["Check exceptions, retries, rollback"]
    STATE -->|"Yes"| PRED["Fix predicate, correlation, read isolation"]
```

Reusable checklist for test reviewers:

1. Did the JUnit test **actually run**, not `@Disabled` or skipped?
2. Did the stimulus invoke the **real use case** or just a stub/mock?
3. Was the event sent to the **right Spring context**, and does the listener have `@Component`/`@EventListener`?
4. Does `@Async` have an executor/proxy, and are exceptions recorded?
5. Does `@TransactionalEventListener` have a genuinely committed transaction?
6. If using a broker, are topic, serializer, consumer group, and partition assignment right?
7. Did the consumer encounter retry/deserialization errors or die before writing results?
8. Does the test-side query filter by the right ID and see committed data?
9. Do assertions compare the right data types, states, and business semantics?
10. Is the deadline appropriate after all other conditions are verified?

**A timeout only says the condition was not satisfied within the configured limit.** It does not specify whether the listener failed to run, the transaction failed to commit, or the predicate was wrong. Logs and step traces must aid diagnosis.

## 20. What Do `ApplicationModules.verify()` and CI Protect?

Conditional messaging testing is **runtime behavior testing**. It differs from `ApplicationModules.verify()`, which checks the static dependency model between application modules.

In the example:

- `shipping.internal.ShipmentOnOrderPaid` uses `ordering.OrderPaid`, creating a static edge **`shipping → ordering`**.
- `OrderPaid` lives in the public API package of `ordering`, not `ordering.internal`.
- If `shipping` declares `allowedDependencies`, the `shipping → ordering` edge must fall within the allowed scope.
- No cycles may be introduced between modules per architectural verification rules.
- `verify()` does not check whether async listeners run, events are published, or DBs commit.

JUnit architecture test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Include both architecture tests and module/event/database tests in quality gates:

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"Violation"| STOP["CI failed"]
    ARCH -->|"Pass"| MODULE["ApplicationModuleTest + Scenario"]
    MODULE -->|"Fail / timeout"| STOP
    MODULE -->|"Pass"| DB["DB / transaction tests"]
    DB -->|"Fail / timeout"| STOP
    DB -->|"Pass"| MQ["Broker integration tests (if any)"]
    MQ -->|"Fail / timeout"| STOP
    MQ -->|"Pass"| GATE["Required checks passed"]
```

Common run commands:

```bash
# Maven Wrapper
./mvnw test

# Gradle Wrapper
./gradlew test
```

Broker integration tests can be configured in a separate task/lifecycle. Confirm that **tests are genuinely discovered and executed**, jobs use Docker/test brokers when needed, and failures/timeouts fail the check. Skipped tests or a CI step with `continue-on-error: true` do not form a reliable quality gate.

## 21. Exercises: Choosing Synchronization Alternatives to Sleep

**Scenario A:** `ordering` emits `OrderPaid`, and `shipping` emits `ShipmentScheduled` upon successful processing. No database is needed.

**Answer:** Use `@ApplicationModuleTest` with `Scenario.publish(OrderPaid)` and wait for `ShipmentScheduled` with the matching `orderId`. Do not use fixed sleeps and do not wait for `OrderPaid` published by the test itself.

**Scenario B:** A listener writes `Shipment` to the database and exits without emitting an outcome event.

**Answer:** Use Awaitility to poll a query API reading **committed** state, filtered by `orderId`; verify both status and data, and never poll a write operation.

**Scenario C:** A service returns `CompletableFuture<ShipmentResult>` upon completion.

**Answer:** Use `future.get(timeout, unit)` or a completion mechanism with a deadline; no `sleep` is needed if the future genuinely represents the outcome to assert.

**Scenario D:** You need to unit test a task that gets queued before running.

**Answer:** Use a manually controlled executor or synchronization latch; the test controls when execution happens instead of relying on scheduler luck.

**Scenario E:** An `AFTER_COMMIT` listener does not run even after raising `Thread.sleep` to 5 seconds.

**Answer:** Check that the transaction genuinely commits; if published outside a transaction or an outer test transaction rolls back, waiting longer cannot fix the root cause.

**Scenario F:** A Kafka producer send future succeeds, yet the consumer's database row has not appeared.

**Answer:** A producer ack does not equal consumer business completion. Wait for consumer-created state with Awaitility and check broker/consumer logs on timeout.

**Scenario G:** A negative test sees no event for 200 ms and treats it as never published.

**Answer:** Insufficient proof. Prefer branch unit tests, invariants, or reliable completion signals; `during(...)` only provides evidence within an observation window.

**Scenario H:** Awaitility waits for `repository.count() > 0` and stays green even while the listener is broken.

**Answer:** The database may contain stale data. Use a unique `orderId`/`eventId` and assert the exact state for the event under test.

**Scenario I:** A `boolean done` field is written by a listener on another thread, and the test sleeps 1 second before reading it.

**Answer:** Sleep does not establish happens-before. Use `AtomicBoolean`, a latch, a future, or appropriate thread-safe state.

**Scenario J:** Tests pass locally yet randomly time out on CI; what should you check before raising timeouts?

**Answer:** Check test isolation, readiness, bean wiring, transactions, async exceptions, consumer groups, and correlation IDs; only then tune deadlines to system characteristics.

## 22. Final Checklist: Eliminating Sleep as a Wait Mechanism

Before merging a messaging test:

- **Never use `Thread.sleep` to guess when a listener/broker finished.**
- **Trigger the stimulus once**; wait via predicates/events/results, never re-triggering inside polling.
- **Business-meaningful observables:** output events or committed state, not merely the input event emitted by the test itself.
- **Finite deadlines:** `atMost(...)`, `Future.get(timeout)`, `CountDownLatch.await(timeout)`, or equivalent mechanisms.
- **Accurate correlation:** use unique `orderId`, `eventId`, and fixture data.
- **Thread safety:** in-memory state accessed safely; database queries see the right transaction.
- **Clear lifecycle:** `@Async`, `@EventListener`, `@TransactionalEventListener`, and broker readiness are properly understood.
- **Appropriate negative tests:** never conclude “never” from a short wait window.
- **Diagnosable failures:** timeouts, background exceptions, and broker/DB logs are never swallowed.
- **Architecture protected separately:** keep `ApplicationModules.verify()` alongside `@ApplicationModuleTest` and integration tests.
- **CI genuinely enforces:** tests run, timeouts fail the job, and required checks block merges.

**Key takeaway:** `Thread.sleep(...)` is a delay, **not proof that work completed**. In Spring Modulith, use `Scenario` when waiting for module events, Awaitility when waiting for observable state, and controlled futures/latches/executors for low-level synchronization. Design waiting around **business outcomes, deadlines, and correlation IDs**, then combine `ApplicationModules.verify()` boundary checks with module, event, data, broker tests, and CI quality gates to eliminate flakiness while still catching real bugs.
