# Using sleep to Wait for Events

In a Spring Modulith `@ApplicationModuleTest`, a developer calls `orderService.confirm(orderId)`, then calls `Thread.sleep(1000)`, and checks whether a listener has updated a projection. The test passes on a local machine yet occasionally goes red in CI. The developer bumps the sleep to 3 seconds; the test becomes slower and still fails at times. Conversely, if the test accidentally reads leftover data from an earlier test case, waiting longer will not expose the false positive either.

The mistake of **“Using sleep to wait for events”** is treating **elapsed wall-clock time** as proof that a business condition has completed. `Thread.sleep(...)` merely pauses the test thread for a duration; it **does not confirm** that the listener was dispatched, the transaction committed, the broker acknowledged, the publication completed, or the consumer applied the business effect.

This lesson belongs to the **Common Mistakes** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module, where learners practice verifying architectural boundaries with `ApplicationModules`/dependency rules, `@ApplicationModuleTest`, events, databases, integrations, and CI quality gates. The content focuses on **replacing sleep with synchronization on observable conditions**, writing bounded-time Java/JUnit tests, checking the right transaction phase, and bounding conclusions to test scope.

## 1. Why `Thread.sleep` Causes Flakiness and Proves Nothing

A very common anti-pattern:

```java
// ANTI-PATTERN: do not use for synchronizing event tests.
@Test
void confirmsOrderEventually() throws InterruptedException {
    UUID id = UUID.randomUUID();

    orderService.confirm(id);
    Thread.sleep(1_000);

    assertThat(orderProjection.contains(id)).isTrue();
}
```

Suppose the event listener runs on a separate executor or is triggered after transaction commit. There are at least four different execution schedules:

```text
Scenario A: listener takes 15 ms
  confirm ---- listener completes ---- 1s sleep ends ---- assert PASS
                         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                         nearly 1 second wasted

Scenario B: CI is overloaded, listener takes 1.4 s
  confirm ---- sleep ends ---- assert FAIL ---- listener completes
                  ^^^^^^^^^
                  false negative from guesswork wait duration

Scenario C: test transaction has not committed yet
  confirm ---- sleep 1s ---- assert FAIL
  (AFTER_COMMIT listener cannot run yet, even if you sleep 10s)

Scenario D: projection still holds state from another test
  confirm ---- sleep ---- assert PASS
  (assert reads stale data, not proving this run's event)
```

**Increasing `sleep` does not fix the root cause.** It only reduces the odds of hitting certain timing races; it does not solve a wrong transaction boundary, dropped events, wrong topics, or unisolated test data.

| Issue | What does `sleep(1000)` cause? | What is actually needed |
| --- | --- | --- |
| Listener finishes quickly | Wastes a fixed duration | Stop waiting as soon as the condition holds |
| Listener is occasionally slow | Spurious timeouts, flaky CI | Polling/condition synchronization with a deadline |
| Listener never runs | Waits first, then yields a vague failure | Clear assertion and diagnostic timeout |
| Event depends on commit | Sleeps while the transaction is still open | Intentional commit/rollback |
| Broker ack is uncertain | Does not alter broker semantics | Observe broker record/adapter completion |
| Shared test state | Can PASS due to leftover data | Correlation IDs and fixture isolation |

**The goal is not to remove all waiting.** Asynchronous tests still need a **finite deadline** so they do not hang forever. The core difference: wait for **an observable fact**, not a fixed millisecond guess followed by hope.

## 2. Choose Waiting Mechanisms by Event Type and Completion Condition

Before using any waiting API, determine **the execution model of the event**.

| Mechanism | When is the work executed? | Appropriate test strategy |
| --- | --- | --- |
| Synchronous `@EventListener`, default synchronous multicaster | Listener normally runs immediately inside the publish call on the same thread | Assert directly after `publishEvent`/service call |
| `@Async @EventListener` | Listener is submitted to an executor and runs on another thread | `Awaitility.untilAsserted(...)` or bounded `CountDownLatch` |
| `@TransactionalEventListener(AFTER_COMMIT)` | Callback only gets a chance to run after transaction commit | End the real transaction, then assert/poll the outcome |
| `@TransactionalEventListener(AFTER_COMMIT)` combined with `@Async` | Asynchronous work is scheduled only after commit | Commit for real, then await the downstream observable result |
| Spring Modulith publication externalization | Depends on transaction-aware registry/adapter, transport, and configuration | Broker/registry integration test matching event/target |
| Kafka/RabbitMQ consumer | Broker delivers record to listener; handler/DB processes per config | Await business state/record with correlation ID; test ACK/retry separately |

**This table describes typical semantics, not a promise that every Spring setup is synchronous:** Spring's event multicaster can be configured with an executor. If a custom multicaster is used, tests must account for the actual configuration. Furthermore, even when a listener runs synchronously, an **external broker send** inside the listener may still be asynchronous.

```mermaid
flowchart TD
    A["Test waiting for event"] --> B{"Which event listener mechanism?"}
    B -->|"Synchronous"| C["Assert immediately<br/>no sleep"]
    B -->|"@Async"| D["Await readable condition<br/>finite deadline"]
    B -->|"AFTER_COMMIT"| E["Commit real transaction"]
    E --> F{"Is listener async?"}
    F -->|"Yes"| D
    F -->|"No"| G["Assert after commit"]
    B -->|"Broker/registry"| H["Test real transport + storage<br/>Await by eventId/target"]
```

### Do Not Confuse “Event Published” with “Event Processed”

With `PublishedEvents` in Spring Modulith, you can verify **that a Spring application event was published within the JVM**. That conclusion differs from:

- An asynchronous listener updated a projection.
- An `AFTER_COMMIT` listener ran.
- A Kafka topic received a record.
- The Event Publication Registry recorded completion.
- A consumer in another application processed the business effect.

Each assertion should clarify **what defines success**. Use tools that wait for the right phase and right observable, instead of a blanket `sleep`.

## 3. Java Example: Producer, Synchronous Assertion, and Async Projection

To distinguish assurance levels clearly, consider an `orders` application module:

```text
com.example.shop
├── ShopApplication.java
└── orders
    ├── OrderConfirmed.java
    └── internal
        ├── ConfirmOrder.java
        └── OrderSummaryProjection.java
```

A simple event:

```java
// orders/OrderConfirmed.java
package com.example.shop.orders;

import java.util.UUID;

public record OrderConfirmed(UUID orderId) {}
```

Service publishing the Spring event:

```java
// orders/internal/ConfirmOrder.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderConfirmed;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class ConfirmOrder {

    private final ApplicationEventPublisher publisher;

    ConfirmOrder(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    void confirm(UUID orderId) {
        publisher.publishEvent(new OrderConfirmed(orderId));
    }
}
```

**Scope note:** `ConfirmOrder` in this example serves only as an event source to teach **how to wait properly**. A real order-confirmation use case must also verify business state and transactions, and must not emit `OrderConfirmed` as a committed business fact without persisting state. Section 6 illustrates after-commit testing with a DB.

Projection receiving the event via an executor:

```java
// orders/internal/OrderSummaryProjection.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderConfirmed;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
class OrderSummaryProjection {

    private final Set<UUID> confirmed =
            ConcurrentHashMap.newKeySet();

    @Async("orderEventsExecutor")
    @EventListener
    public void on(OrderConfirmed event) {
        confirmed.add(event.orderId());
    }

    boolean contains(UUID orderId) {
        return confirmed.contains(orderId);
    }
}
```

`ConcurrentHashMap.newKeySet()` guarantees **memory visibility and thread safety** for the set updated by the async listener. Using a plain `HashSet` across two threads without synchronization can cause races and indeterminate reads even after the listener has executed.

### Separating Event-Publication Tests from Projection Tests

Verifying that the producer publishes an event inside the module **requires no sleep**:

```java
// orders/internal/OrderPublicationTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderConfirmed;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderPublicationTests {

    @Autowired ConfirmOrder service;

    @Test
    void publishesAnOrderConfirmedEvent(PublishedEvents events) {
        UUID id = UUID.randomUUID();

        service.confirm(id);

        assertThat(events.ofType(OrderConfirmed.class)
                .matching(event -> event.orderId().equals(id)))
                .hasSize(1);
    }
}
```

`PublishedEvents` verifies **the event was published**, not that an asynchronous projection processed it. If the question is solely whether the service publishes the right `OrderConfirmed`, this direct assertion is sufficient; **waiting longer does not improve the evidence**.

With a regular synchronous `@EventListener`, once `service.confirm(id)` returns and the listener has finished on the same thread, you can assert state directly if that matches the configuration's semantics. **Do not force an event to be async just to use Awaitility.**

## 4. Awaitility: Waiting for the Right *Assertion* Instead of `sleep`

For the asynchronous projection in Section 3, the fix is to **poll the condition that the event was received**, stopping immediately upon success and reporting clearly if the deadline expires.

Illustrative test dependency (Maven):

```xml
<!-- In the application's pom.xml, not a file to create here. -->
<dependency>
    <groupId>org.awaitility</groupId>
    <artifactId>awaitility</artifactId>
    <scope>test</scope>
</dependency>
```

The exact version should be supplied by dependency management or chosen compatibly by the project; do not assume every Spring Boot BOM manages this version.

JUnit Spring Modulith module test:

```java
// orders/internal/OrderAsyncProjectionTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@ApplicationModuleTest
@Import(OrderAsyncProjectionTests.AsyncTestConfiguration.class)
class OrderAsyncProjectionTests {

    @Autowired ConfirmOrder service;
    @Autowired OrderSummaryProjection projection;

    @Test
    void projectionEventuallySeesTheSpecificEvent() {
        UUID id = UUID.randomUUID();

        service.confirm(id);

        await()
                .atMost(Duration.ofSeconds(5))
                .pollInterval(Duration.ofMillis(50))
                .untilAsserted(() ->
                        assertThat(projection.contains(id)).isTrue());
    }

    @TestConfiguration(proxyBeanMethods = false)
    @EnableAsync
    static class AsyncTestConfiguration {

        @Bean("orderEventsExecutor")
        ThreadPoolTaskExecutor orderEventsExecutor() {
            var executor = new ThreadPoolTaskExecutor();
            executor.setCorePoolSize(1);
            executor.setMaxPoolSize(2);
            executor.setQueueCapacity(16);
            executor.setThreadNamePrefix("orders-test-async-");
            // Spring manages initialization/shutdown of the @Bean executor.
            return executor;
        }
    }
}
```

Requirements to use this example in a project:

1. `ShopApplication` is the root of the Spring Boot/Modulith application, and the `orders` module is recognized from the test's package.
2. Spring Modulith Test, JUnit Jupiter, AssertJ, and Awaitility are present in test dependencies.
3. `@EnableAsync` is enabled via test configuration; the `orderEventsExecutor` bean matches the name in `@Async("orderEventsExecutor")`, with its lifecycle managed as a Spring bean.
4. `ConfirmOrder` and `OrderSummaryProjection` are real beans bootstrapped within module scope.
5. The test uses a **fresh UUID**, never treating an element already present from another test case as proof that the current case ran.

**Why is this better than sleep?** If the listener finishes in 8 ms, the condition passes on an early poll and the test avoids sleeping for seconds. If the listener never runs, Awaitility fails with **a timeout citing the expected assertion**, rather than failing after a meaningless fixed pause.

**Limitation:** this test measures an **in-memory projection**, not a database transaction or broker. A thread-safe Set works well to illustrate synchronization, yet when production writes to PostgreSQL or calls HTTP, await **the real outcome of that adapter** instead of swapping in an in-memory flag that creates false greens.

## 5. Choose Reliable Observables and Design Intentional Timeouts

`Awaitility` is not magic. If the condition reads the wrong source of truth, the test can pass falsely just as easily as with `sleep`.

### Await Business State Rather Than “Callback Started”

Suppose a listener receives `OrderConfirmed` and updates an `order_summary` table. A higher-value assertion:

```java
// Integration test body template, assuming JdbcTemplate and a real DB:
UUID orderId = UUID.randomUUID();
service.confirm(orderId);

await()
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            Integer count = jdbc.queryForObject(
                    """
                    SELECT COUNT(*) FROM order_summary
                    WHERE order_id = ? AND confirmed = TRUE
                    """,
                    Integer.class,
                    orderId);
            assertThat(count).isEqualTo(1);
        });
```

This is a **test body template**: you need a real persistence adapter, migrations/schema, transaction manager, and datasource. Do not create an `order_summary` table based on an example statement from another lesson and assume it already exists in your project. For repeated test runs, use distinct event/order IDs and controlled cleanup.

**Why not poll a `listenerInvoked` flag?** The listener could be invoked and then fail halfway through before the transaction commits. A flag set at the top of the method only proves the callback started, not that the business side effect completed.

### Derive Deadlines from SLOs, Not Guesswork

| Setting | Role | How to choose |
| --- | --- | --- |
| `atMost(5s)` | Upper time bound for the test | Based on real CI latency and business requirements |
| `pollInterval(50ms)` | Condition check cadence | Avoid flooding the DB with excessive queries |
| Unique event ID | Correlation key | Prevent confusing data from earlier tests |
| Fresh DB read | Observe committed state | Avoid stale snapshots / same-transaction reads |
| Timeout failure | Identifies the awaited state | Easier to diagnose than “sleep then assert false” |

**Do not force one universal number onto every team.** In-memory tests can use short deadlines, whereas Testcontainers brokers in CI with startup/rebalance overhead may need a longer cap. Never use an enormous timeout to mask bugs like “no commit occurred” or “adapter was never enabled.”

### Every Poll Must Be Able to See New State

A subtle bug:

```java
// ANTI-PATTERN: captures a snapshot once and polls that stale snapshot forever.
boolean alreadyConfirmed = repository.isConfirmed(orderId);

await().atMost(Duration.ofSeconds(5))
       .untilAsserted(() ->
           assertThat(alreadyConfirmed).isTrue());
```

The fix is to **re-read inside every poll**:

```java
await().atMost(Duration.ofSeconds(5))
       .untilAsserted(() ->
           assertThat(repository.isConfirmed(orderId)).isTrue());
```

If `repository` reads through a persistence context/JPA EntityManager with a first-level cache, or a test transaction holds an old snapshot, merely calling the method again might still not yield newly committed data. You need an **appropriate read boundary**: a fresh transaction/EntityManager, a `JdbcTemplate` query on an appropriate connection, or whatever refresh mechanism the project uses. Do not try to “cure” stale caches by extending sleep.

## 6. `AFTER_COMMIT`: You Must Actually Commit, You Cannot “Sleep Until Commit”

This failure cause is even more common than executor latency. Consider a listener:

```java
// orders/internal/AfterCommitProbe.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderConfirmed;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class AfterCommitProbe {

    private final Set<UUID> observed =
            ConcurrentHashMap.newKeySet();

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        observed.add(event.orderId());
    }

    boolean has(UUID orderId) {
        return observed.contains(orderId);
    }
}
```

This listener **only gets a chance to handle the event once the associated transaction has committed** per Spring's rules. If no transaction is active, a transactional listener normally **does not run** unless an appropriate `fallbackExecution` is configured. Do not confuse it with a regular `@EventListener`.

### Anti-Pattern: Test Holds an Open Transaction and Rolls Back by Default

```java
// ANTI-PATTERN:
@ApplicationModuleTest
@Transactional
class IncorrectAfterCommitTests {

    @Autowired ConfirmOrder commands;
    @Autowired AfterCommitProbe probe;

    @Test
    void incorrectlyTriesToWaitForCommit() throws Exception {
        UUID id = UUID.randomUUID();

        commands.confirm(id);
        Thread.sleep(5_000); // Still inside the test transaction.

        assertThat(probe.has(id)).isTrue(); // Wrong expectation.
    }
}
```

Spring Test's test-managed transaction normally **ends with a rollback after the method**. `Thread.sleep(5_000)` does not commit the transaction and does not trigger `AFTER_COMMIT`. Bumping `sleep` to 30 seconds will not fix this test.

### Fix: `TestTransaction` Controls When Commit/Rollback Happens

Example test with a real transaction manager configured for the module:

```java
// orders/internal/AfterCommitBehaviorTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderConfirmed;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.transaction.TestTransaction;
import org.springframework.transaction.annotation.Transactional;

@ApplicationModuleTest
@Transactional
class AfterCommitBehaviorTests {

    @Autowired ApplicationEventPublisher publisher;
    @Autowired AfterCommitProbe probe;

    @Test
    void afterCommitRunsOnlyWhenTransactionCommits() {
        UUID id = UUID.randomUUID();

        publisher.publishEvent(new OrderConfirmed(id));

        assertThat(probe.has(id)).isFalse();

        TestTransaction.flagForCommit();
        TestTransaction.end();

        // Synchronous probe: the AFTER_COMMIT callback is invoked
        // during commit. No Thread.sleep needed.
        assertThat(probe.has(id)).isTrue();
    }

    @Test
    void rollbackDoesNotTriggerAfterCommitListener() {
        UUID id = UUID.randomUUID();

        publisher.publishEvent(new OrderConfirmed(id));

        TestTransaction.flagForRollback();
        TestTransaction.end();

        assertThat(probe.has(id)).isFalse();
    }
}
```

**Execution requirements:** a real `PlatformTransactionManager` must be present and Spring Test transaction support enabled for this test. The `ConfirmOrder` example in Section 3 does not open a transaction itself; here the transaction is opened **by `@Transactional` on the test**, then ended with `TestTransaction`. A real test can pair this with a matching JDBC/JPA test datasource.

`AfterCommitProbe` here only writes to a thread-safe Set to illustrate **callback ordering**. It is not an example of updating a business database after commit. If an after-commit listener must **write to a database**, check Spring's transaction-resource semantics; it typically needs a new transaction (for example `REQUIRES_NEW`) or asynchronous processing with its own transaction boundary, and you must verify the real commit of that side effect.

### When the After-Commit Listener Is Also Asynchronous

When `AFTER_COMMIT` delegates work to an executor, `TestTransaction.end()` guarantees the test's transaction has completed, **not that the async work has finished**. In that case, the right sequence is:

```text
1. Emit the event inside an active transaction.
2. Assert pre-commit state if needed.
3. TestTransaction.flagForCommit(); TestTransaction.end().
4. Await the completion condition on the projection/DB/broker.
5. Finish when the condition holds or the deadline expires.
```

**Avoid putting `@Transactional` on every test out of habit.** For integration tests where the service itself should create and commit its transaction, it is often better **not to put a transaction on the test**, so the service method finishes its own transaction before Awaitility starts observing.

## 7. `CountDownLatch`: Waiting for a Precise Signal, Placed Correctly

If a test only needs to confirm an event listener was invoked, `CountDownLatch` can replace `sleep` without continuous polling. Conditions: **register the expectation before triggering the event**, use a **finite timeout**, and clean up state after the test.

A standalone probe:

```java
// orders/internal/OrderEventProbe.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderConfirmed;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
class OrderEventProbe {

    private final ConcurrentMap<UUID, CountDownLatch> expected =
            new ConcurrentHashMap<>();

    void expect(UUID id) {
        if (expected.putIfAbsent(id, new CountDownLatch(1))
                != null) {
            throw new IllegalStateException(
                    "Expectation already exists");
        }
    }

    @Async("orderEventsExecutor")
    @EventListener
    public void on(OrderConfirmed event) {
        CountDownLatch latch = expected.get(event.orderId());
        if (latch != null) {
            latch.countDown();
        }
    }

    boolean await(UUID id, Duration timeout)
            throws InterruptedException {
        CountDownLatch latch = expected.get(id);
        if (latch == null) {
            throw new IllegalStateException(
                    "Register expectation before publishing");
        }
        try {
            return latch.await(
                    timeout.toMillis(), TimeUnit.MILLISECONDS);
        } finally {
            expected.remove(id, latch);
        }
    }
}
```

JUnit test (placed inside a module test importing `AsyncTestConfiguration` with `@EnableAsync` and the `orderEventsExecutor` bean as in Section 4):

```java
// The test class must bootstrap the probe and service in the Spring context.
@Test
void listenerReceivesSpecificEvent() throws Exception {
    UUID id = UUID.randomUUID();
    probe.expect(id); // REGISTER before publishing.

    service.confirm(id);

    assertThat(probe.await(id, Duration.ofSeconds(5))).isTrue();
}
```

**Meaning of the assertion:** `OrderEventProbe.on(...)` observed an `OrderConfirmed` with the matching ID. It **does not prove** the projection/DB committed; the probe itself is a sibling listener that may receive the event before the business listener completes.

To use the test body above, inject `@Autowired OrderEventProbe probe` and `@Autowired ConfirmOrder service` in the running module test class. `@Async` only dispatches via the executor when Spring async support is enabled and the executor name matches; if omitted, the test could still PASS because the listener runs synchronously. Therefore, when the goal is **verifying async execution**, inspect actual executor/thread configuration rather than just a green latch.

If you want to wait for business work to finish, emit/mark a **completion signal after work succeeds**, or better yet, assert the **durable business state**. A latch counted down at the first line of a handler can make the test PASS even if the handler subsequently throws an exception.

### Watch Out for Races and Interrupts

- Register `expect(id)` **before** `service.confirm(id)`. Registering afterward risks missing an already-processed event.
- Use a unique `UUID` per test; never use a static global latch shared across all events.
- Always specify a bounded `await(timeout)` rather than an unbounded `await()`.
- If the test thread is interrupted, let `InterruptedException` propagate or restore the interrupt flag per policy; **never swallow the error and treat the test as PASS**.
- If you need the probe to test multiple events with the same ID, use explicit sequences/phases; a single-use latch only proves at least one event arrived.

**When to choose a latch over Awaitility?** A latch fits a **specific signal** where the test controls both emission and observation; Awaitility fits better when you need to **poll committed state** or an out-of-JVM observable that does not invoke a direct test callback.

## 8. Brokers and the Publication Registry: Waiting for the Right Event at the Right Target

When a Spring Modulith event is externalized, delivery timing depends on transactions, the persistence registry, adapters, the broker, and acknowledgements. You cannot run `Thread.sleep(2000)` and conclude the event reached Kafka, especially when CI restarts a Kafka container, the broker retries, or the producer receives a delayed ack.

### Wrong Approach: Measuring Seconds Instead of Messages

```java
// ANTI-PATTERN:
service.acceptOrder(orderId);
Thread.sleep(2_000);
assertThat(testKafkaConsumer.poll(Duration.ofMillis(1))
        .count()).isEqualTo(1);
```

Problems:

1. The record may arrive before or after the 2-second mark.
2. The consumer may not yet have partitions assigned when polling.
3. The topic may contain stale records from other tests, making `count()==1` target the wrong message.
4. A single poll count does not verify payload, key, headers, or event ID.
5. Broker receipt does not equal registry completion or downstream consumer processing.

### Right Condition: A Record Carrying the Current Case's Correlation ID

For broker integration tests, generate a **unique event ID** and use a test consumer/helper subscribed to the right topic/consumer group. An illustrative helper:

```java
// Test body template with a real broker and test consumer.
UUID eventId = UUID.randomUUID();
UUID orderId = UUID.randomUUID();

producer.publishConfirmed(eventId, orderId);

await().atMost(Duration.ofSeconds(15))
       .pollInterval(Duration.ofMillis(100))
       .untilAsserted(() -> {
           var received = brokerProbe.findByEventId(
                   "orders.confirmed.v1", eventId);

           assertThat(received).isPresent();
           assertThat(received.orElseThrow().orderId())
                   .isEqualTo(orderId);
       });
```

`producer.publishConfirmed(...)` and `brokerProbe.findByEventId(...)` are **illustrative helpers**, not built-in Spring Modulith/Kafka APIs. Running the test requires a real adapter and broker, provisioned topics, contract-compliant serializers/decoders, valid consumer offsets/assignments, and deadlines. If tests run concurrently, consumer group/topic isolation and retention must also be explicitly configured.

**The probe must genuinely read from the broker** and filter by the current emission's `eventId`; if it merely reads a local list updated before sending, the assertion proves nothing about transport. When a broker receives duplicate messages due to retries, tests should distinguish **one business event ID** from **delivery count**, never assuming exactly-once delivery.

### Registry Completion Is a Separate Assertion

With Spring Modulith's persistent Event Publication Registry:

```text
event E is published in JVM
     |
     v
publication to target T is tracked by registry
     |
     +----> broker may already have received E
     |
     '---> registry may still be incomplete
           (if completion/ack has not been recorded yet)
```

To await publication completion, read **target publication status via the API/storage of your Spring Modulith version**, then await a condition such as “publication E/T is no longer incomplete.” **Do not invent SQL table names or repository methods** without checking your actual schema and storage module.

The “no longer incomplete” condition also needs a **positive assertion** that publication E/T was registered in the first place. If the registry is disabled or a selector skips the event, an empty incomplete query could cause the test to falsely PASS immediately.

**Warning about crash windows:** if the broker receives E but the producer crashes before recording registry completion, resends and potential duplicates can occur. Awaitility does not fix those semantics; it simply lets the test observe progress until the deadline. Consumer idempotency and recovery policies require separate tests.

## 9. Diagnosing Timeouts and Negative Testing Without Relying on Sleep

An `Awaitility` timeout does not automatically mean “CI is slow.” Before increasing `atMost`, identify **which condition failed to happen** and inspect the matching configuration.

| Symptom | Likely cause | Verification step |
| --- | --- | --- |
| `PublishedEvents` sees the event, yet async projection does not update | Listener missing `@EnableAsync`/executor; listener threw; wrong event type | Check registration, executor, exception handler, and listener logs |
| `AFTER_COMMIT` never runs | Test-managed transaction is still open or rolled back by default | Use `TestTransaction.end()`, check phase and transaction manager |
| DB polling forever sees old state | Test reads within a stale persistence context/transaction snapshot | Re-read in a fresh transaction/EntityManager |
| Kafka has no record | Adapter/selector disabled, wrong topic, broker not ready | Positive control, topic/route/serializer/connection |
| Kafka record exists, yet test cannot read it | Consumer lacks partition assignment, wrong offset/group | Check subscribe/assignment and consumer group isolation |
| Registry stays incomplete forever | Broker error, completion update error, no resubmission | Check target publication, adapter errors, and recovery trigger |
| Test is flaky only in CI | CPU scheduling, executor starvation, overly tight timeout, shared fixture | Measure latency, thread pool, state isolation, and bounded polling |
| Await passes, yet business data is wrong | Assertion checked a “listener started” flag instead of committed state | Assert observable business fact/correlation ID |

### Logging Useful Diagnostics When Waiting Fails

A good test logs:

- The `eventId`/`orderId` of **the current run**, without logging raw payloads containing PII.
- The target condition: `order_summary.confirmed=true`, registry E/T completed, or Kafka record with `eventId=E`.
- The configured deadline and the last observed state.
- Executor/container status, deserialization/handler errors, and transaction phase if applicable.
- Test profile/adapter configuration to distinguish business-logic defects from environment failures.

Avoid this “fix”:

```java
// ANTI-PATTERN: swallows all DB/adapter exceptions,
// turning real errors into a pointless retry loop.
await()
        .ignoreExceptions()
        .atMost(Duration.ofMinutes(2))
        .until(() -> repository.isConfirmed(orderId));
```

`ignoreExceptions()` can be appropriate when you **intentionally** treat specific transient access errors as retryable while a container starts up. However, never use it unconditionally: bad schemas, permission denials, SQL syntax errors, or converter bugs must surface promptly instead of stalling the test until a vague timeout. If you must retry exceptions, **restrict to classified error types** per your Awaitility version's semantics.

### Do Not Use Sleep to “Prove No Event Occurred”

A negative-test anti-pattern:

```java
service.rejectOrder(id);
Thread.sleep(2_000);
assertThat(brokerProbe.findByOrderId(id)).isEmpty();
```

“Not seen within two seconds” only proves **nothing was observed during that window**; a message might arrive later, or the probe might be connected to the wrong broker. For verifying that no Spring event is published upon business rejection, use a synchronous assertion:

```java
// @ApplicationModuleTest template:
assertThatThrownBy(() -> service.rejectOrder(invalidId))
        .isInstanceOf(IllegalStateException.class);

assertThat(published.ofType(OrderConfirmed.class)
        .matching(event -> event.orderId().equals(invalidId)))
        .isEmpty();
```

`service.rejectOrder(...)` is an **illustrative method of another business service test**, not present in the minimal `ConfirmOrder` class from Section 3. Apply this pattern to **a real business method with a rejection branch** in your project.

For `AFTER_COMMIT` rollback, verify **the exact transaction phase** as in Section 6. For events selected for externalization, use a **positive control** confirming the adapter is active plus selection/routing checks, along with a bounded observation window if needed; do not claim that a negative broker test proves “never sent” for all future time.

### Control Races Instead of Adding Arbitrary Delays

If you must test the ordering “listener started but has not yet finished,” use two test-controlled latches/barriers:

```text
Event-handling thread:
  signal(listenerStarted)
  wait(allowCompletion, timeout)
  apply business effect

Test thread:
  trigger event
  await(listenerStarted, bounded timeout)
  assert effect has not occurred yet
  release(allowCompletion)
  await(effect completed, bounded timeout)
```

This creates **intentional synchronization points**, rather than guessing that `Thread.sleep(200)` will pause the worker at the right instant. When exceptions occur in tests, always release latches in a `finally` block to prevent hung threads and cascading failures.

## 10. CI Quality Gate Checklist and Applied Exercises

### Layered Verification Workflow

```text
Pull request
    |
    v
JUnit unit tests
    |-- Business conditions, accurate event IDs
    '-- No Thread.sleep as synchronization
    |
    v
ApplicationModules.verify()
    '-- Boundaries free of cycles/illegal API imports?
    |
    v
@ApplicationModuleTest
    |-- PublishedEvents: event published?
    |-- Async projection: Awaitility / CountDownLatch?
    '-- Isolated test fixtures?
    |
    v
Transaction integration
    |-- Real commit -> AFTER_COMMIT runs
    '-- Real rollback -> no invalid external business fact
    |
    v
Broker / registry integration
    |-- Right eventId, target, payload/headers?
    '-- Completion observed via real API/storage?
    |
    v
Required quality gates PASS -> merge
```

`ApplicationModules.verify()` enforces applicable Spring Modulith architectural rules, such as dependency cycles, API boundaries, and `allowedDependencies` when declared. It **does not prove async events finished**; conversely, a green `Awaitility` test does not replace architecture verification.

`*IT` tests with Kafka/Testcontainers can use Maven Failsafe or a dedicated Gradle integration suite. Verify that **CI executes the right test task**, does not bypass via `skipTests`/`@Disabled`, and **blocks merges when tests fail**. Do not spin up a full broker just to test synchronous Java events, yet do not substitute in-memory mocks/polls for a broker when delivery integration is required.

### Review Checklist Before Accepting an Event Test

| Question | Required evidence |
| --- | --- |
| Does the test have `Thread.sleep` just to wait for an eventual outcome? | Replace with immediate assertion, Awaitility, or conditional synchronization |
| Do you know if the listener is sync or async? | Clear `@EventListener`/`@Async`/multicaster configuration |
| If `AFTER_COMMIT`, did the transaction really commit? | `TestTransaction` or self-completing service transaction |
| Does a test-managed transaction roll back by default? | Distinguish testing publication from testing after-commit |
| Does the condition read **fresh data every poll**? | Never poll a stale snapshot |
| Does the condition verify real business effects? | DB/broker/registry state matching the goal |
| Is there a unique correlation ID per test? | Fresh `eventId`/`orderId`, avoiding stale data |
| Is the deadline finite and infrastructure-appropriate? | No infinite wait; no arbitrary timeout inflation |
| Do async listener errors surface in test results? | Exception handler/logs and clear timeout failures |
| Is the event probe registered before publishing? | Avoid missing signals due to races |
| Are shared mutable fixtures avoided across tests? | Cleanup, unique IDs, isolation for parallel runs |
| Do negative tests avoid “sleep and see nothing” as sole proof? | Check selection/transaction logic and positive control |
| Is the Kafka listener/consumer subscribed to the right offset/group? | Real broker test with deterministic assignment and source |
| Does registry completion distinguish each target? | Assert E/T specifically, not all publications lumped together |
| Does CI have separate architecture and event quality gates? | Test reports and required checks |

### Exercise 1 — Bumping Sleep from 1 to 5 Seconds

An `@Async @EventListener` test occasionally takes 1.2 seconds in CI. A developer changes `Thread.sleep(1000)` to `Thread.sleep(5000)`.

**Question:** Is this the right fix?

**Answer:** **No.** The test becomes slower even when the listener finishes in 10 ms and can still flake if a worker stalls. Use `Awaitility.untilAsserted(...)` with a clear deadline and business state re-read on every poll.

### Exercise 2 — `PublishedEvents` Already Sees the Event

`PublishedEvents` sees `OrderConfirmed` right after `service.confirm(id)`, yet the `@Async` projection does not have that ID yet.

**Question:** Is there a contradiction?

**Answer:** **No.** One assertion checks **that the event was published**; the other checks **that the asynchronous handler completed**. Keep the event-publication test synchronous; use Awaitility for the projection.

### Exercise 3 — Transaction Still Open

`@ApplicationModuleTest @Transactional` calls a service that publishes an event, then sleeps 10 seconds. `@TransactionalEventListener(AFTER_COMMIT)` never runs.

**Question:** What needs to be fixed first?

**Answer:** **Actually commit the transaction** using `TestTransaction.flagForCommit(); TestTransaction.end();` when an appropriate transaction manager exists, or test the service's own transaction independently; do not increase sleep. After commit, await only if the listener performs further asynchronous work.

### Exercise 4 — Latch Signaled Too Early

An async listener calls `latch.countDown()` on its first line, then writes to the database and throws an exception. The test's `await()` on the latch returns true.

**Question:** What does the test prove?

**Answer:** It only proves the listener **started/received the signal**, not that the database committed. Signal after work completes per appropriate semantics, or await **the committed DB state**.

### Exercise 5 — Polling a Stale Variable

`boolean done = repository.isDone(id)` is evaluated before Awaitility; the lambda only asserts `done`.

**Question:** Where is the bug?

**Answer:** The condition never reads new state. Call `repository.isDone(id)` **inside each poll**, and watch out for persistence caching/transaction snapshots.

### Exercise 6 — Event Sent to the Wrong Topic

A test sleeps 2 seconds, polls topic `orders.confirmed.v1`, and sees no message. The team increases the wait time.

**Question:** What should be checked?

**Answer:** Inspect the externalization adapter, selector/route, broker topic provisioning, serializer, consumer subscription/offset, and correlation ID. Waiting longer cannot fix **the wrong destination**.

### Exercise 7 — No Record in DLT or Registry

A developer asserts “incomplete registry is empty” and concludes the publication completed. In reality, the publisher never registered the publication because the module adapter was disabled.

**Question:** How do you prevent a false PASS?

**Answer:** Use a **positive assertion** confirming publication E/T was registered/selected properly, then check completion status and broker outcome. An empty incomplete set alone is not proof of completion.

### Exercise 8 — CI Fails Only Sometimes

Local tests always PASS because `OrderSummaryProjection` retains an ID from an earlier test; CI runs in a different order and FAILs.

**Question:** Will a longer sleep help?

**Answer:** **No.** You need unique IDs, fixture cleanup, and state isolation between tests; if running in parallel, manage mutable beans/probes deliberately.

### Summary

**Using `Thread.sleep` to wait for events replaces a verifiable condition with a time guess.** With Spring Modulith, match the exact semantics: assert immediately for synchronous events; await an observable with **Awaitility or a bounded `CountDownLatch`** for `@Async`; **commit the real transaction** before waiting for `AFTER_COMMIT`; and verify both broker and publication registry by specific `eventId`/target for externalization.

Test quality lies in **the termination condition, the observed data source, the bounded conclusion, and reproducibility on failure** — not the length of a sleep. In `SPRING_MODULITH_VERIFICATION_TESTING`, pair event/transaction integration tests with `ApplicationModules.verify()` and CI quality gates to prevent both flaky tests and module boundary regressions.

## References

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework — Test-managed Transactions](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Framework — Scheduling and Asynchronous Execution](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Awaitility — Usage](https://github.com/awaitility/awaitility/wiki/Usage)
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/)
- [JUnit 5 — User Guide](https://docs.junit.org/current/user-guide/)
