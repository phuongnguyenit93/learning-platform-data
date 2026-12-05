# Awaitility or Conditional Waiting Mechanisms When Testing Messaging in Spring Modulith

## 1. Why Do Asynchronous Tests Need a Proper Waiting Mechanism?

In a Spring Modulith application, the `ordering` module may publish an `OrderPlaced` event. The `payment` module processes the event to create a payment request. If the listener runs asynchronously, is invoked after transaction commit, or receives a message from Kafka/RabbitMQ, **the business outcome may appear after the publish method returns**.

A test that checks immediately can easily fail even though the system works properly:

```java
events.publishEvent(new OrderPlaced(orderId, amount));

// Race condition risk: the listener may not have finished processing yet.
assertThat(paymentStatus.hasRequest(orderId)).isTrue();
```

An unreliable workaround is placing `Thread.sleep(500)` before the assertion. On a developer's machine, the listener might finish in 50 ms; on a heavily loaded CI runner, 500 ms might not be enough. The result is a test that is both **slow** and **flaky**.

A better approach is **waiting until a defined condition is satisfied**, without waiting indefinitely. The **Awaitility** library provides a polling syntax with a deadline; Spring Modulith also provides **`Scenario`** to trigger stimuli and wait for events/states according to a scenario.

This lesson is in the **Messaging testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` course. The goal of the course is to verify architectural boundaries via `ApplicationModules.verify()`, practice `@ApplicationModuleTest`, test events, databases, and integrations, and then place those tests into CI quality gates to prevent invalid dependencies and behavioral regressions.

**After this lesson, you will:**

1. Distinguish **fixed sleeps** from **conditional waiting with a deadline**.
2. Use `Awaitility.await().until(...)` and `untilAsserted(...)` in JUnit.
3. Choose `Scenario.publish(...)` or `Scenario.stimulate(...)` when testing Spring Modulith events.
4. Select the state, event, or business effect that **truly needs to be observed**, avoiding tests that merely verify their own stimulus.
5. Design sensible timeouts/polling intervals and diagnose test timeouts.
6. Properly handle the specifics of `@Async`, `@TransactionalEventListener`, and message brokers.
7. Combine async tests with `ApplicationModules.verify()`, database/integration tests, and CI.

## 2. The Nature of Race Conditions in a Messaging Test

Consider an asynchronous flow:

```mermaid
sequenceDiagram
    participant Test as JUnit test
    participant Pub as Spring event publisher
    participant Listener as Payment listener (async)
    participant State as Payment status
    Test->>Pub: publish OrderPlaced
    Pub-->>Test: publishEvent returns
    Test->>State: Read status immediately
    Note over Test,State: Outcome might not exist yet
    Pub->>Listener: Deliver event
    Listener->>State: Save/update outcome
    Test->>State: Poll again until matched or timeout
    State-->>Test: Expected state observed
```

Key distinction: **`publishEvent(...)` returning** does not automatically mean **all listeners have completed**. With a regular synchronous `@EventListener`, the listener may run directly on the publishing thread. However, with `@Async`, an asynchronous multicaster, after-commit listeners, or broker adapters, the timing of observation changes.

A test needs to specify clearly:

- **Stimulus:** what action starts the flow? E.g., publishing `OrderPlaced` or calling the order confirmation use case.
- **Observable outcome:** what proves the consumer finished? E.g., a `PaymentRequest` record exists with `PENDING` status.
- **Wait deadline:** how long at most before considering the test failed?
- **Observation frequency:** should polling happen every 50 ms, 100 ms, or another interval?
- **Stop condition:** once the right outcome appears, finish immediately; do not sleep unnecessarily.

Not every event requires waiting. If processing is guaranteed to be synchronous and the test needs to check a value right away, direct assertions are simpler. **Conditional waiting solves timing uncertainty**, not replace every JUnit assertion.

## 3. Comparing `Thread.sleep`, Awaitility, and `Scenario`

| Approach | Mechanism | When Suitable | Limitations |
| --- | --- | --- | --- |
| `Thread.sleep(500)` | Fixed 500 ms wait regardless of state | Rarely, when simulating intentional delay | Can be too short or too long; asserts no condition |
| `Awaitility.await().until(...)` | Polls a `boolean` expression until true or expired | Waiting for status flags, record counts, query APIs, broker outcomes | Must pick an accurate, thread-safe condition to observe |
| `Awaitility.await().untilAsserted(...)` | Repeats assertions until all pass | AssertJ/JUnit checks on multi-attribute state | Assertions/exceptions must be appropriate, avoiding masking real bugs |
| `Scenario.publish(...)` | Publishes event into Spring context and waits for reaction | Testing consumers in `@ApplicationModuleTest` | Does not test real Kafka/RabbitMQ by itself |
| `Scenario.stimulate(...)` | Invokes real behavior and tracks outcome | Testing publishers or event-emitting use cases | Requires appropriate Spring context/module bootstrap |
| Latch/future | Synchronizes via completion signal in test | Low-level component tests needing one-shot completion notification | Easily couples tests to implementation details |

**Awaitility** is a general-purpose conditional waiting mechanism. **Scenario** is Spring Modulith's scenario-oriented tool; when testing intra-module events, it often expresses intent more clearly. The two options do not conflict: choose the tool closest to the **type of outcome you want to observe**.

## 4. Adding Awaitility to Tests

A Spring Boot project using JUnit Jupiter can declare Awaitility in test scope.

**Maven (`pom.xml`):**

```xml
<dependency>
    <groupId>org.awaitility</groupId>
    <artifactId>awaitility</artifactId>
    <scope>test</scope>
</dependency>
```

**Gradle Kotlin DSL (`build.gradle.kts`):**

```kotlin
dependencies {
    testImplementation("org.awaitility:awaitility")
}
```

These examples assume the project has configured **dependency management/BOM** providing compatible versions. If the build does not manage Awaitility's version, declare a version compatible with your Java, JUnit, and existing libraries. `spring-boot-starter-test` in many Spring Boot versions already pulls in Awaitility, though **you should check the actual dependency graph** rather than assuming every project includes it.

Common imports:

```java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;
import java.time.Duration;
```

Awaitility requires no special Spring annotations. It can be used in unit tests, `@ApplicationModuleTest`, `@SpringBootTest`, or integration tests with a message broker.

## 5. `until(...)`: Waiting for a Boolean Condition

Suppose there is a status-reading API:

```java
// com/example/shop/payment/PaymentStatusQuery.java
package com.example.shop.payment;

import java.util.UUID;

public interface PaymentStatusQuery {
    boolean hasRequest(UUID orderId);
}
```

The test needs to wait until the listener has created the payment request:

```java
UUID orderId = UUID.randomUUID();

events.publishEvent(new OrderPlaced(orderId, amount));

await()
        .atMost(Duration.ofSeconds(5))
        .pollInterval(Duration.ofMillis(50))
        .until(() -> paymentStatus.hasRequest(orderId));
```

Meaning:

1. `atMost(5 seconds)` sets a **deadline**, avoiding waiting forever.
2. `pollInterval(50 ms)` selects the interval between checks.
3. `until(...)` re-evaluates the condition on subsequent polls.
4. When the condition returns `true`, the call completes early.
5. If the deadline expires before the condition is met, Awaitility throws a timeout error so JUnit fails.

This is a **test body snippet**, assuming `events` and `paymentStatus` are injected and `amount` is prepared. In a later section we write a more complete `@ApplicationModuleTest`.

Avoid writing manual infinite loops with `while (!condition)`; that can burn CPU or hang CI when a listener does not run.

## 6. `untilAsserted(...)`: Waiting Until All Assertions Pass Together

In many cases, checking only `hasRequest(orderId)` is too weak. We also want to verify `amount`, `status`, and correlation keys.

With a status query API returning `Optional<PaymentView>`, we can write:

```java
await()
        .atMost(Duration.ofSeconds(5))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            var payment = payments.findByOrderId(orderId)
                    .orElseThrow();

            assertThat(payment.status()).isEqualTo("PENDING");
            assertThat(payment.amount()).isEqualByComparingTo("125000");
            assertThat(payment.orderId()).isEqualTo(orderId);
        });
```

This is a **domain-adapted example**: `payments.findByOrderId` and `PaymentView` are illustrative APIs that must be provided by your application. Awaitility repeats the assertion block until it succeeds or times out.

`untilAsserted(...)` is useful when state transitions in steps: initially no record exists, then the record exists without the final status, and finally all conditions pass.

However, avoid unreadable predicates or assertion blocks with side effects that mutate the system. **Polling checks should only observe state**, never accidentally create extra payments, resend messages, or alter data.

### `until` or `untilAsserted`?

- Use **`until`** when the condition is a clear `boolean` expression: `repository.countByOrderId(orderId) == 1`.
- Use **`untilAsserted`** when you need multiple assertions with rich failure messages: counts, status, amounts, IDs.
- Avoid turning conditional waiting into a test that “waits for anything to happen”; specify the **exact condition**.

If state consists of a collection of records, remember to filter by the test's `orderId`/`eventId` so you do not accidentally match data from another test.

## 7. Spring Modulith Example: An Asynchronous Listener

Let us build a simple example showing Awaitility working alongside `@ApplicationModuleTest`.

Package layout:

```text
com.acme.shop
├── ShopApplication.java
├── ordering
│   └── OrderPlaced.java
└── payment
    ├── PaymentStatusQuery.java
    └── internal
        ├── PaymentRequests.java
        ├── PaymentOnOrderPlaced.java
        └── AsyncEventsConfiguration.java
```

Public event of the `ordering` module:

```java
// com/acme/shop/ordering/OrderPlaced.java
package com.acme.shop.ordering;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPlaced(UUID orderId, BigDecimal amount) {
}
```

Public read API owned by `payment`:

```java
// com/acme/shop/payment/PaymentStatusQuery.java
package com.acme.shop.payment;

import java.util.UUID;

public interface PaymentStatusQuery {
    boolean hasRequest(UUID orderId);
}
```

An implementation **solely for illustrating conditional waiting**, using a thread-safe data structure:

```java
// com/acme/shop/payment/internal/PaymentRequests.java
package com.acme.shop.payment.internal;

import com.acme.shop.payment.PaymentStatusQuery;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

@Component
class PaymentRequests implements PaymentStatusQuery {

    private final Set<UUID> requested = ConcurrentHashMap.newKeySet();

    void record(UUID orderId) {
        requested.add(orderId);
    }

    @Override
    public boolean hasRequest(UUID orderId) {
        return requested.contains(orderId);
    }
}
```

`ConcurrentHashMap.newKeySet()` keeps state access thread-safe when the listener thread and test thread differ. In a real system, payment data should not live only in process memory; replace it with repositories/databases and appropriate transaction tests.

Asynchronous listener of `payment`:

```java
// com/acme/shop/payment/internal/PaymentOnOrderPlaced.java
package com.acme.shop.payment.internal;

import com.acme.shop.ordering.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
class PaymentOnOrderPlaced {

    private final PaymentRequests requests;

    PaymentOnOrderPlaced(PaymentRequests requests) {
        this.requests = requests;
    }

    @Async
    @EventListener
    public void on(OrderPlaced event) {
        if (event.orderId() == null
                || event.amount() == null
                || event.amount().signum() <= 0) {
            return;
        }

        requests.record(event.orderId());
    }
}
```

For `@Async` to take effect, enable async support in the Spring context:

```java
// com/acme/shop/payment/internal/AsyncEventsConfiguration.java
package com.acme.shop.payment.internal;

import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration
@EnableAsync
class AsyncEventsConfiguration {
}
```

**Important condition:** `@Async` only works when Spring configures the appropriate proxy/task executor mechanism; do not assume merely adding the annotation guarantees asynchronous execution in every environment. `@ApplicationModuleTest` helps catch wiring or async configuration bugs, though observing only the final outcome does not by itself prove the listener ran on a specific thread.

The example intentionally omits `Thread.sleep` inside the listener. A good async test should remain stable even when the listener finishes fast, without injecting artificial delays just to prove Awaitility can poll.

## 8. `@ApplicationModuleTest` Using Awaitility to Wait for State

Place the test in the root package of the `payment` module:

```java
// src/test/java/com/acme/shop/payment/PaymentAsyncEventTests.java
package com.acme.shop.payment;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.acme.shop.ordering.OrderPlaced;
import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class PaymentAsyncEventTests {

    @Autowired
    ApplicationEventPublisher events;

    @Autowired
    PaymentStatusQuery paymentStatus;

    @Test
    void orderPlacedEventuallyCreatesPaymentRequest() {
        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("125000");

        assertThat(paymentStatus.hasRequest(orderId)).isFalse();

        events.publishEvent(new OrderPlaced(orderId, amount));

        await()
                .atMost(Duration.ofSeconds(5))
                .pollInterval(Duration.ofMillis(50))
                .untilAsserted(() ->
                        assertThat(paymentStatus.hasRequest(orderId)).isTrue());
    }
}
```

The test verifies a small end-to-end flow **inside the Spring context of the payment module**:

- The listener is instantiated as a bean, since the test never manually calls `new PaymentOnOrderPlaced(...)`.
- The event is genuinely published via `ApplicationEventPublisher`.
- The observed outcome is state created by the listener, not the input event published by the test itself.
- The test does not rely on a fixed sleep; if the listener finishes early, waiting finishes early.
- If the listener bean is missing or untriggered, the condition is not met and the test times out.

**Limitation:** state is in-memory, so persistence, rollbacks, and brokers are not proven yet. When using a database, replace `PaymentStatusQuery` with an appropriate query API and add integration tests.

### Why Not Assert Thread IDs to Verify Async Execution?

In many tests, the goal is **behavior after the event is processed**, not testing the `@Async` implementation detail. Hardcoding “thread ID must differ” can couple tests to task executor configuration. If the requirement is genuinely that the listener **must not block the publisher**, write a dedicated test measuring or coordinating with controlled synchronization signals, avoiding fragile timing checks.

## 9. Spring Modulith `Scenario`: Waiting for an Output Event

If a listener **publishes an outcome event** such as `PaymentRequested`, `Scenario` can express the test more clearly than setting up Awaitility manually.

Suppose the `payment` module exposes:

```java
// com/acme/shop/payment/PaymentRequested.java
package com.acme.shop.payment;

import java.util.UUID;

public record PaymentRequested(UUID orderId) {
}
```

When the listener is designed to emit `PaymentRequested` after processing, you can write an **illustrative test for that listener variant**:

```java
package com.acme.shop.payment;

import com.acme.shop.ordering.OrderPlaced;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class PaymentEventScenarioTests {

    @Test
    void incomingOrderTriggersPaymentEvent(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.publish(
                    new OrderPlaced(orderId, new BigDecimal("125000"))
                )
                .andWaitForEventOfType(PaymentRequested.class)
                .matching(event -> event.orderId().equals(orderId))
                .toArrive();
    }
}
```

**Note on example consistency:** the listener in section 7 only records state in `PaymentRequests` and **does not yet publish `PaymentRequested`**. Therefore, `PaymentEventScenarioTests` applies only after the application adds emission of the outcome event; do not run it verbatim against section 7's implementation expecting it to pass.

`Scenario` tests are useful when the main observable outcome is **another event**. For database state or business flags, Awaitility and state-query tests are often easier to read.

### Avoid Tests That Observe Their Own Stimulus

A weak test:

```java
scenario.publish(new OrderPlaced(orderId, amount))
        .andWaitForEventOfType(OrderPlaced.class)
        .toArrive();
```

This test can merely observe **`OrderPlaced` published by itself**, without proving the consumer did anything. Wait for the **output event**, or the business state modified by the listener.

## 10. `Scenario.stimulate(...)`: Waiting for Outcomes from Real Behavior

`Scenario.publish(...)` fits **isolating a consumer**: injecting the input event directly without running the full `ordering` flow.

When verifying the **publisher** side, the stimulus should be real business behavior. For example, if the `ordering` module has `OrderApplicationService.confirm(...)` emitting `OrderPlaced`:

```java
// Publisher test example: assumes OrderApplicationService exists.
scenario.stimulate(
            () -> orders.confirm(orderId, amount)
        )
        .andWaitForEventOfType(OrderPlaced.class)
        .matching(event -> event.orderId().equals(orderId))
        .toArrive();
```

Depending on the Spring Modulith version, `Scenario` supports ways to observe events or state. Use the API matching your project's version and pick a **stimulus reflecting what must be proven**:

| Purpose | Stimulus | What to Wait For |
| --- | --- | --- |
| Consumer handles `OrderPlaced` | Publish `OrderPlaced` | `PaymentRequested` or payment state |
| Publisher emits `OrderPlaced` | Call `orders.confirm(...)` | `OrderPlaced` produced by the use case |
| Listener writes to database | Publish event via Spring context | Payment request persisted and committed |
| Kafka consumer receives message | Send message via real broker | Business effect/record persisted by consumer |

**Awaitility and Scenario are not two versions of the same API.** `Scenario` includes Spring Modulith scenario orchestration steps; Awaitility provides general conditional waiting. Pick the tool based on the outcome to observe and the integration level being tested.

## 11. Timeouts and Polling: How to Set Them Reliably?

There is no single magic number right for every test. For in-memory async listeners, a deadline of a few seconds is usually enough; for newly started database/broker containers, it may take longer. More important than the number itself is the **reason for choosing it** and **diagnosable failure conditions**.

Example of an explicit configuration:

```java
await()
        .pollDelay(Duration.ZERO)
        .pollInterval(Duration.ofMillis(100))
        .atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(paymentStatus.hasRequest(orderId))
                        .as("Payment request for order %s", orderId)
                        .isTrue());
```

| Configuration | Effect | Notes |
| --- | --- | --- |
| `atMost(...)` | Maximum wait deadline | Never omit; infinite waiting hangs CI |
| `pollInterval(...)` | Interval between checks | Polling too aggressively wastes CPU/DB |
| `pollDelay(...)` | Delay before the first check | Usually no large delay is needed |
| `until(...)` | Stops when predicate returns true | Predicate should be side-effect-free |
| `untilAsserted(...)` | Stops when assertion block no longer fails | Useful for checking multiple attributes |
| Correlation key | Accepts only events/records belonging to this test | Prevents false greens from old data or other tests |

An `atMost(30 seconds)` threshold is not inherently better than `atMost(5 seconds)`. When a test routinely takes nearly 30 seconds to pass, there may be a performance, transaction, scheduling, or readiness issue that needs addressing.

### What to Watch Out for When Polling a Database?

A predicate like `repository.findByOrderId(orderId)` may query the database many times. Use appropriate indexes/correlation IDs, choose a sensible interval, and ensure each read sees **committed state** under actual isolation levels.

Never put write operations inside a polling lambda:

```java
// Bad idea: every poll creates another payment request.
await().until(() -> paymentService.requestPayment(orderId));
```

Wait conditions must **observe**, never cause side effects or re-trigger business logic.

## 12. Transactions: `AFTER_COMMIT` Requires a Real Commit

A listener using `@TransactionalEventListener(phase = AFTER_COMMIT)` runs only when an associated transaction **commits successfully**, under default configuration.

Annotation example:

```java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPlaced event) {
    // Process after the event-publishing transaction has committed.
}
```

This is an **illustrative listener replacement**, not an annotation to paste onto the in-memory test in section 8. When a listener executes after commit, tests publishing events outside a transaction may **never trigger the listener**; raising `atMost` to several minutes will not solve it.

A clear way to trigger a commit in an integration test with a transaction manager:

```java
// Inside a test with transactionManager and events injected.
TransactionTemplate template = new TransactionTemplate(transactionManager);

template.executeWithoutResult(status -> {
    events.publishEvent(new OrderPlaced(orderId, amount));
}); // Transaction managed by template commits when the callback succeeds.

await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
                assertThat(paymentStatus.hasRequest(orderId)).isTrue());
```

`TransactionTemplate` belongs to `org.springframework.transaction.support.TransactionTemplate`. The example assumes the Spring context has an appropriate `PlatformTransactionManager`. If the test is wrapped in an **outer `@Transactional` transaction**, propagation settings may prevent the intended “commit” from happening as expected; review transaction boundaries.

For `AFTER_COMMIT` tests, test **both commit cases** and **rollback cases**. However, observing no outcome over a short period **is not absolute proof that the behavior will never occur**.

### Read Transactions Also Affect Polling

If the test thread holds a transaction with an old snapshot, queries within that same transaction may fail to see data committed by the listener thread. When verifying asynchronous persistence, use a query API running in a **fresh read transaction** or configure appropriate isolation, rather than repeatedly increasing timeouts.

## 13. Message Brokers: Wait for Consumer Completion, Not Just Producer Send

With Kafka/RabbitMQ, there are at least three distinct milestones:

1. The producer invokes the message-sending API.
2. The broker acknowledges or persists the record per policy.
3. The consumer receives, processes, and commits the business effect.

`KafkaTemplate.send(...)` completing **does not prove milestone 3**. That is why broker integration tests commonly need Awaitility or a state-waiting mechanism.

```mermaid
flowchart LR
    TEST["Test sends message"] --> SEND["KafkaTemplate.send(...)"]
    SEND --> BROKER[("Kafka broker")]
    BROKER --> CONSUMER["Consumer processes"]
    CONSUMER --> STATE["Persist business state"]
    TEST -.->|"Awaitility polls by orderId"| STATE
```

**Illustrative test body** example with a Spring Boot integration test configuring Kafka and a database:

```java
var message = new PaymentRequestedMessage(eventId, orderId, amount);

// Wait for producer send success, not yet business completion.
kafka.send("payment.requested.v1", orderId.toString(), message)
        .get(10, TimeUnit.SECONDS);

// Wait for state after consumer processing and transaction commit.
await()
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            var payment = paymentQuery.findByOrderId(orderId)
                    .orElseThrow();

            assertThat(payment.amount()).isEqualByComparingTo(amount);
            assertThat(payment.status()).isEqualTo("PENDING");
        });
```

`PaymentRequestedMessage`, `paymentQuery`, and `PaymentView` here are **illustrative contracts**, not default Spring Modulith integration classes. Real tests must properly configure serializers/deserializers, topics, groups, broker containers, repositories, and transactions.

If the consumer hits a deserialization error or subscribes to the wrong topic, Awaitility times out. Inspect **consumer logs, topic, group ID, and error handlers**, rather than merely increasing timeouts.

## 14. Wait Conditions Must Distinguish This Test's Data

A common mistake is waiting for “any payment request to exist”:

```java
// Weak assertion: can falsely match old data or another test.
await().until(() -> paymentQuery.count() > 0);
```

The test will turn green even if the listener never processed the emitted event, provided the database already contained an earlier record.

Replace with:

```java
UUID orderId = UUID.randomUUID();

await()
        .atMost(Duration.ofSeconds(10))
        .until(() -> paymentQuery.existsByOrderId(orderId));
```

**Correlation keys** (`orderId`, `eventId`, correlation ID) are part of test design. When multiple events occur concurrently, a predicate checking event type alone can catch another test's message.

Noise-reduction practices:

- Generate fresh IDs for every test.
- Use controlled database fixtures and cleanup.
- Isolate topics/consumer groups in broker integration tests.
- Observe only records matching the right correlation key.
- When reprocessing events, check `eventId` to distinguish the same event from a new event for the same order.

Do not depend on test execution order or leftover data from a previous CI run.

## 15. Waiting for Stable State and Negative Cases: `during(...)`, `atLeast(...)`

Sometimes the requirement is not merely “the condition **was once** true” but “the condition **remains** true over an observation window”.

Awaitility supports continuous waiting over a period, for example:

```java
await()
        .during(Duration.ofMillis(500))
        .atMost(Duration.ofSeconds(2))
        .until(() -> paymentQuery.countByOrderId(orderId) == 1);
```

This example verifies that `count == 1` holds throughout the observation window executed by Awaitility. **It does not prove a second record can never appear after the test finishes.** If duplicate prevention must be guaranteed, use database constraints and proper idempotency/concurrency tests.

`atLeast(...)` can be used in tests meant to detect conditions happening **too early** relative to a specified bound. It is not the default wait style and is usually unnecessary for messaging tests.

### Negative Case: “The Listener Should Not Act”

Suppose an event has amount 0 so the listener must ignore it. Do not simply wait 100 ms, see no record, and conclude you proved no side effects exist.

More reliable ways to test:

1. **Unit test the branch:** call the listener directly with a mocked collaborator and `verifyNoInteractions(...)` on invalid input.
2. **Check state after a clear completion milestone:** if the flow has completion/ack/reconciliation signals, assert only after knowing processing has crossed that boundary.
3. **Transaction and data tests:** verify invariants using unique constraints, rollback rules, or post-commit queries.

For async processing with no completion signal, a “nothing happened” assertion within a finite window provides only **evidence bounded by the observation window**, not an absolute guarantee.

## 16. Mistakes That Make Awaitility Tests Flaky or False-Green

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `Thread.sleep(200)` then assert | Slow CI fails easily; fast machines wait needlessly | Awaitility/Scenario conditional waiting |
| Waiting for `count() > 0` | Data from other tests causes false greens | Filter by dedicated `orderId`/`eventId` |
| Polling with a write command | One test creates multiple side effects | Only read state inside polling |
| Extremely long timeout | Masks non-running listener bugs, slows CI | Risk-based deadline and diagnostic logs |
| 1 ms DB poll interval | Increases load, noise, or contention | Use reasonable interval, lightweight query |
| Catching all exceptions and returning true | Hides serialization/database errors | Handle only expected exceptions |
| Test publishes and waits for same event | Does not prove consumer ran | Wait for output event or business state |
| Waiting for event before transaction commit | `AFTER_COMMIT` listener has not triggered yet | Set up commit at the right boundary |
| Reading in an old snapshot transaction | Fails to see newly committed data | Read in an appropriate transaction |
| Treating Kafka send as business completion | Consumer may not have processed yet | Wait for business effect after consumer |
| Using non-thread-safe state | Test observes inconsistent state | Use thread-safe state or DB |
| Disabling hard tests with `@Disabled` | Green CI with zero verification | Fix environment/flow, keep required check |

In Awaitility, you can proactively ignore **expected transient exceptions** while the system is not ready yet. However, never use broad exception-ignoring to hide configuration, deserialization, or real business bugs.

For example, only ignore `NoSuchElementException` when a query API is intentionally designed to throw it while data is absent. Better yet, if possible, use `Optional` or `existsBy...` APIs to represent “data not present yet” explicitly.

## 17. Diagnosing When `ConditionTimeoutException` Occurs

When Awaitility times out, the root cause can lie in multiple layers. Categorize before changing timeouts.

```mermaid
flowchart TD
    TIMEOUT["Awaitility timeout"] --> B{"Is listener a Spring bean?"}
    B -->|"No"| REGISTER["Check component scan / module bootstrap"]
    B -->|"Yes"| T{"Transaction/time phase right?"}
    T -->|"No"| COMMIT["Check AFTER_COMMIT and rollback"]
    T -->|"Yes"| M{"Did event/message reach consumer?"}
    M -->|"No"| ROUTE["Check publisher, broker, topic, group"]
    M -->|"Yes"| C{"Exception during processing?"}
    C -->|"Yes"| ERROR["Inspect logs, retries, error handler"]
    C -->|"No"| QUERY["Check predicate, correlation, read transaction"]
```

Practical checklist:

1. **Bean/annotation:** does the listener have `@Component`, `@EventListener`/`@KafkaListener`, and get bootstrapped in the test?
2. **Was the event actually emitted:** did you call the real use case or only mock a publisher?
3. **Timing:** is processing synchronous, async, or after-commit? Did the test commit?
4. **Broker:** are topic, serializer, consumer group, partition assignment, and error handler right?
5. **Effect:** did the listener run while the database rolled back or had not flushed/committed yet?
6. **Wait condition:** does the predicate check the right `orderId`, amount, and status?
7. **Test isolation:** was the message or data consumed/overwritten by another test?
8. **Background error logs:** was an exception inside an async executor/listener swallowed by an error handler without reaching the JUnit thread?

**`ConditionTimeoutException` only states the condition was not satisfied within the deadline**, not the root cause. Read Spring, broker, and database logs along with the accompanying assertion message to locate the right layer.

### Do Not Overuse Ignoring Exceptions in Awaitility

When calling `untilAsserted(...)`, Awaitility retries failed assertions automatically. However, if a query API throws connection refused or schema missing, determine whether it is an **expected transient state** or a configuration error. Do not silence it with a broad `ignoreExceptions()` and let the test wait until timeout.

## 18. Relationship Between `verify()`, `@ApplicationModuleTest`, and Awaitility

Three tools address three different aspects:

| Tool | Question | Need to Wait for Async Outcomes? |
| --- | --- | --- |
| `ApplicationModules.verify()` | Are there module cycles, internal API accesses, or out-of-bounds dependencies? | Typically no; static architectural analysis |
| `@ApplicationModuleTest` | Do beans and behavior inside module scope run properly? | Possibly, if listeners/events execute asynchronously |
| `Scenario` | Does the stimulus produce the expected event/state? | Has scenario-based waiting mechanisms |
| `Awaitility` | Does a specific observable condition eventually become true? | This is its primary function |
| Broker/database integration test | Do messages and data traverse real infrastructure? | Usually must wait for consumer/commit |
| CI required check | Do tests run and fail the build when conditions are unmet? | Job and runtime must be properly configured |

Architecture test example:

```java
// src/test/java/com/acme/shop/ModuleArchitectureTests.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

In the example, `payment.internal.PaymentOnOrderPlaced` references `ordering.OrderPlaced`. Spring Modulith can detect the **`payment → ordering`** edge; checking that the event type belongs to the exposed API, the dependency is allowed under `allowedDependencies` if configured, and the graph has no cycles.

However, `verify()` **does not dispatch events**, start executors, or wait on databases. That is the job of module/event/integration tests. Nor does a green async test prove the module graph obeys architectural rules; both verification layers are needed.

## 19. CI Strategy for Reliable Async Tests

Two conditions make async tests valuable: **repeatable results** and **failures causing the pipeline to fail**.

```mermaid
flowchart LR
    PR["Pull request"] --> ARCH["JUnit: ApplicationModules.verify()"]
    ARCH -->|"Fail"| BLOCK["Do not merge"]
    ARCH -->|"Pass"| MOD["Module/Scenario tests"]
    MOD -->|"Fail / timeout"| BLOCK
    MOD -->|"Pass"| DB["DB/event transaction tests"]
    DB -->|"Fail / timeout"| BLOCK
    DB -->|"Pass"| BROKER["Broker integration tests"]
    BROKER -->|"Fail / timeout"| BLOCK
    BROKER -->|"Pass"| PASS["Required checks passed"]
```

Common build commands:

```bash
# Maven Wrapper
./mvnw test

# Gradle Wrapper
./gradlew test
```

For broker integration tests, runners need Docker/Testcontainers or a test broker infrastructure. Because those tests take longer, they can run in a separate job, yet that job should be configured as a **required check** if it is a mandatory quality gate.

Practices that reduce flakiness:

- Generate fresh IDs per event, record, and test.
- Wait on **business conditions**, never arbitrary sleeps.
- Do not share Kafka consumer groups across competing tests.
- Query databases in an appropriate transaction.
- Separate timeouts for in-memory listeners and broker integration tests according to complexity.
- Collect JUnit reports, listener logs, and broker logs on timeout.
- Never enable `continue-on-error: true` or swallow Awaitility exceptions.
- Verify test classes are actually discovered and run, not `@Disabled` or skipped.

**Key verification milestone:** a test whose condition never becomes true must **fail** upon timeout. If the build stays green, check whether the test actually ran, exceptions were swallowed, or the CI job is allowed to ignore failures.

## 20. Practice Exercises

**Scenario:** `ordering` publishes `OrderPlaced(orderId, 125000)`. The `payment` listener runs asynchronously and records a payment request. The test can query `PaymentStatusQuery` or the database.

**Question 1.** Why is `Thread.sleep(500)` before an assertion unreliable?

**Answer:** There is no guaranteed relationship between 500 ms and when the listener finishes. Fast machines wait needlessly; slow CI machines may assert too early. Wait for state with a deadline instead.

**Question 2.** When should you use `await().until(...)` vs. `untilAsserted(...)`?

**Answer:** `until` fits a single boolean expression; `untilAsserted` fits multiple assertions on outcomes such as amount, status, and ID.

**Question 3.** Does a test that publishes `OrderPlaced` and waits for `OrderPlaced` itself verify the listener?

**Answer:** Not necessarily. It may simply observe the event the test itself published. Wait for `PaymentRequested` from the listener or the state created by the listener.

**Question 4.** `@TransactionalEventListener(AFTER_COMMIT)` does not run when published outside a transaction. Will increasing the timeout help?

**Answer:** No. You must emit the event inside a transaction that genuinely commits or intentionally configure fallback behavior; a timeout does not create a commit.

**Question 5.** `KafkaTemplate.send(...).get(...)` returns success. Can you claim the consumer updated the DB?

**Answer:** No. It confirms at the producer/broker send-result level, not the consumer business effect. Wait for DB state or consumer output.

**Question 6.** Why use a unique `orderId` when polling the database?

**Answer:** To avoid data from previous runs or parallel tests turning assertions falsely green.

**Question 7.** To prove a listener creates no record when amount is 0, is waiting 200 ms and seeing an empty DB enough?

**Answer:** Not enough to prove a record can never appear. Unit test the branch with `verifyNoInteractions` and check invariants/state after a well-defined processing milestone when needed.

**Question 8.** An Awaitility test frequently times out on CI while passing locally. What causes should you inspect?

**Answer:** Listener not bootstrapped, transaction differences, broker not ready, competing consumer groups, querying an old snapshot, async errors not propagated to JUnit, wrong correlation, or an unsuitable deadline.

**Question 9.** Does a passing `ApplicationModules.verify()` replace `@ApplicationModuleTest` using Awaitility?

**Answer:** No. `verify()` checks static architecture; Awaitility/module tests check runtime event behavior and state.

**Question 10.** Does `Awaitility` automatically make every async test deterministic?

**Answer:** No. Reliability also depends on accurate observable conditions, isolated data, transactions, listener configuration, brokers, and sensible deadlines. Awaitility only expresses polling with a deadline.

## 21. Pre-Merge Checklist for Conditional-Wait Messaging Tests

- **Choose stimulus:** input event for consumers or real business command for publishers.
- **Choose observable:** outcome event, committed business state, or meaningful effect.
- **Correlation:** the test's `orderId`/`eventId` is unique and included in the predicate.
- **Deadline:** every wait specifies `atMost` or an equivalent timeout mechanism.
- **Polling:** interval is light enough on the database/broker and has no side effects.
- **Async:** executor/listener is genuinely registered; never use `Thread.sleep` to mask logic bugs.
- **Transactions:** distinguish standard events from `@TransactionalEventListener(AFTER_COMMIT)`; produce real commits when needed.
- **Broker:** producer send results do not replace consumer outcomes; test against a real broker when contracts require it.
- **Negative cases:** test non-acting branches with unit/invariant tests, understanding the limits of “nothing observed” over a short window.
- **Architecture:** maintain `ApplicationModules.verify()` to block dependency cycles and internal API access.
- **CI:** module/DB/broker tests genuinely run, and timeouts or assertion failures fail the required check.

**Key takeaway:** Awaitility and conditional waiting help Spring Modulith tests **wait for the right business outcome rather than guessing timing**. Use `until(...)` for predicates, `untilAsserted(...)` for assertions, and `Scenario` when triggering/waiting for events within a module. Choose explicit correlation IDs, transactions, and deadlines; combine `ApplicationModules.verify()`, `@ApplicationModuleTest`, database/broker tests, and CI to protect both architectural boundaries and asynchronous messaging behavior.
