# Testing Event Listeners

## Learning Objectives

In the **Event assertions** chapter of the **Spring Modulith Verification & Testing** module, a test confirming that an event was published only covers the **publishing side (publisher)**. When a receiving module has a listener processing that event, we also need to verify the **receiving side (consumer)**: is the listener invoked under the right conditions, what business outcome does it produce, and does it handle duplicate events safely?

After this lesson, you can:

- Distinguish the **event-publishing** contract from the **listener event-handling** contract.
- Use `@ApplicationModuleTest` to test a listener within a single application module by triggering it with an event from another module's public API.
- Verify listener **side effects**, follow-up event payloads, and business-meaningful execution counts.
- Use `PublishedEvents` for synchronous behavior, and recognize when `Scenario` is needed to wait for asynchronous or post-commit listeners.
- Design tests for duplicate events, mismatched correlation keys, transaction rollbacks, and listener errors.
- Combine listener behavior tests with `ApplicationModules.verify()` and CI quality gates to prevent regressions and improper inter-module dependencies.

## 1. Why Testing Only the Publisher Is Not Enough

Suppose an application has `orders` and `notifications` modules:

1. `orders` finishes confirming an order and publishes `OrderConfirmed`.
2. `notifications` receives `OrderConfirmed` and prepares a notification record.
3. After preparing successfully, `notifications` publishes `NotificationPrepared` to signal the next milestone.

If you only verify:

```java
assertThat(events.ofType(OrderConfirmed.class)).hasSize(1);
```

you only know the initial event was published. That test **does not prove** that the listener in `notifications` exists in the application context, was invoked, created the right data, or avoids creating duplicate records when receiving repeated events.

Conversely, a test checking the state created by the listener can catch bugs such as:

- Listener is not registered because it is outside bootstrap scope or mis-annotated.
- Listener receives the event but uses the wrong `orderId` or `customerId`.
- Listener is invoked but skips the business branch and creates no record.
- Listener publishes `NotificationPrepared` before preparing the notification succeeds.
- Redelivered events cause duplicate records or notifications.
- Post-commit listener never runs because the source transaction rolled back or never committed.

**The right question to ask:** "After the listener receives event X for transaction A, what business state Y must exist, and what result event Z (if any) must be published?"

| Question | Appropriate check |
| --- | --- |
| Did the publisher emit `OrderConfirmed`? | `PublishedEvents.ofType(OrderConfirmed.class)` |
| Did the listener prepare notification data for the right order? | Inspect the state the listener wrote to the store/repository |
| Did the listener emit a result event after processing? | `PublishedEvents.ofType(NotificationPrepared.class)`, filtered by ID |
| Has an asynchronous listener finished? | `Scenario` or wait for side effects with timeout |
| Does a post-commit listener run on rollback? | Explicit transaction commit/rollback test |
| Does the consumer depend on publisher internal packages? | `ApplicationModules.verify()` |

## 2. Three Layers of Evidence in Listener Testing

When treating a listener as a business unit, distinguish:

**Evidence 1 — Input signal.** The test publishes an event with a well-defined type and payload. This is the *stimulus* to test the listener; in a consumer-focused test, running the entire publisher module is unnecessary.

**Evidence 2 — Outcome produced by the listener.** For example, a notification record created for the exact `orderId`. This is the essential proof that the listener performed its job.

**Evidence 3 — Result event, if required by contract.** After preparing the notification, the listener publishes `NotificationPrepared` with accurate details. Result events add observability, though they cannot fully replace database checks when the contract also requires committed persistence.

```mermaid
sequenceDiagram
    participant Test as @ApplicationModuleTest
    participant Pub as ApplicationEventPublisher
    participant Listener as NotificationListener
    participant Store as NotificationStore
    participant Seen as PublishedEvents

    Test->>Pub: publishEvent(OrderConfirmed)
    Pub->>Listener: on(OrderConfirmed)
    Listener->>Store: insertIfAbsent(orderId, ...)
    alt Newly prepared successfully
        Listener->>Pub: publishEvent(NotificationPrepared)
        Pub-->>Seen: captures NotificationPrepared
    else Event delivered repeatedly
        Listener-->>Test: creates no extra record/result event
    end
    Test->>Store: check result by orderId
    Test->>Seen: check result event by orderId
```

In the main example, the listener uses a **synchronous** `@EventListener` and persists results in an in-memory store to separate event-dispatch and listener-processing verification. Later sections address JPA, commits, and production asynchronous execution.

## 3. Organizing Code Along Application Module Boundaries

This Java 17+, Spring Boot, and Spring Modulith example has two modules:

```text
com.example.shop
├── orders
│   └── OrderConfirmed.java          # Public event contract
└── notifications
    ├── NotificationListener.java    # Consumer
    ├── NotificationPrepared.java    # Result event
    ├── NotificationRecord.java      # State data
    ├── NotificationStore.java       # In-memory demo store
    └── NotificationListenerTests.java
```

Place `OrderConfirmed` in the public API of the `orders` module so `notifications` only imports the **public event type**. The consumer does not need to know `orders.internal.OrderRepository`, JPA entities, or how `orders` handles transactions.

### 3.1. Input Event: OrderConfirmed

File `src/main/java/com/example/shop/orders/OrderConfirmed.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderConfirmed(
        UUID orderId,
        UUID customerId,
        String channel) {
}
```

`orderId` is the correlation key; `customerId` is the customer identifier; `channel` is the channel to prepare a notification for. The example uses channel `EMAIL` without **actually sending email**. In a real system, data placed in events must be validated by business rules and include only details consumers are authorized to use.

### 3.2. Business Result and Output Event

File `NotificationRecord.java`:

```java
package com.example.shop.notifications;

import java.util.UUID;

public record NotificationRecord(
        UUID orderId,
        UUID customerId,
        String channel,
        String templateCode) {
}
```

File `NotificationPrepared.java`:

```java
package com.example.shop.notifications;

import java.util.UUID;

public record NotificationPrepared(
        UUID orderId,
        String templateCode) {
}
```

These two outputs mean different things: `NotificationRecord` is the data created by the listener, while `NotificationPrepared` is the business notification that preparation is complete. Never use the presence of `NotificationPrepared` to conclude an external database committed, unless your event-publishing convention and transaction tests genuinely guarantee it.

### 3.3. Deduplicating Demo Store

File `NotificationStore.java`:

```java
package com.example.shop.notifications;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
public class NotificationStore {

    private final ConcurrentMap<UUID, NotificationRecord> records =
            new ConcurrentHashMap<>();

    public boolean insertIfAbsent(NotificationRecord record) {
        return records.putIfAbsent(
                record.orderId(), record) == null;
    }

    public Optional<NotificationRecord> findByOrderId(UUID orderId) {
        return Optional.ofNullable(records.get(orderId));
    }

    public void remove(UUID orderId) {
        records.remove(orderId);
    }
}
```

`putIfAbsent` is an atomic operation on `ConcurrentHashMap`; if the same `orderId` arrives multiple times, the demo store does not overwrite the existing record. The example contract is **one notification prepared per order**, so the result event is published only when `insertIfAbsent` returns `true`.

This is an **in-memory fake store**: it does not participate in database transactions, does not survive restarts, and is insufficient for multi-instance idempotency. In a real application, use a repository with a unique constraint on `orderId` and proper transactions.

### 3.4. Synchronous Listener Performing Business Logic

File `NotificationListener.java`:

```java
package com.example.shop.notifications;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class NotificationListener {

    private final NotificationStore store;
    private final ApplicationEventPublisher publisher;

    public NotificationListener(
            NotificationStore store,
            ApplicationEventPublisher publisher) {
        this.store = store;
        this.publisher = publisher;
    }

    @EventListener
    public void on(OrderConfirmed event) {
        var record = new NotificationRecord(
                event.orderId(),
                event.customerId(),
                event.channel(),
                "ORDER_CONFIRMED");

        if (store.insertIfAbsent(record)) {
            publisher.publishEvent(new NotificationPrepared(
                    event.orderId(),
                    "ORDER_CONFIRMED"));
        }
    }
}
```

Under Spring's default synchronous `ApplicationEventMulticaster`, by the time `publishEvent(new OrderConfirmed(…))` finishes, the listener has already executed on the current thread. Therefore, tests can inspect the store and result event **immediately after the publish call**.

This depends on the actual dispatch configuration: if the application configures an asynchronous multicaster or adds `@Async`, completion timing changes. Never assume all Spring event listeners are always synchronous.

## 4. Testing the Listener with @ApplicationModuleTest

`spring-modulith-starter-test` provides `@ApplicationModuleTest` and `PublishedEvents`. With Maven, add the test dependency (version managed via your project's Spring Modulith BOM):

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Place the test class in package `com.example.shop.notifications` so `@ApplicationModuleTest` bootstraps the `notifications` application module. The test can **directly publish `OrderConfirmed`** via `ApplicationEventPublisher` to trigger the consumer, since the goal is verifying the listener; there is no need to invoke internal services of `orders`.

File `src/test/java/com/example/shop/notifications/NotificationListenerTests.java`:

```java
package com.example.shop.notifications;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderConfirmed;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class NotificationListenerTests {

    @Autowired
    ApplicationEventPublisher publisher;

    @Autowired
    NotificationStore store;

    private final List<UUID> testOrderIds = new ArrayList<>();

    private UUID testOrderId() {
        var orderId = UUID.randomUUID();
        testOrderIds.add(orderId);
        return orderId;
    }

    @AfterEach
    void cleanup() {
        testOrderIds.forEach(store::remove);
    }

    @Test
    void listenerPreparesNotificationAndPublishesResult(
            PublishedEvents events) {

        UUID orderId = testOrderId();
        UUID customerId = UUID.randomUUID();

        // Given + When: publish public event from the orders module.
        publisher.publishEvent(
                new OrderConfirmed(orderId, customerId, "EMAIL"));

        // Then (1): verify listener side effect.
        assertThat(store.findByOrderId(orderId))
                .contains(new NotificationRecord(
                        orderId,
                        customerId,
                        "EMAIL",
                        "ORDER_CONFIRMED"));

        // Then (2): verify result event, not just initial event.
        var prepared = events.ofType(NotificationPrepared.class)
                .matching(event -> orderId.equals(event.orderId()));

        assertThat(prepared)
                .hasSize(1)
                .allSatisfy(event ->
                        assertThat(event.templateCode())
                                .isEqualTo("ORDER_CONFIRMED"));
    }

    @Test
    void duplicateInputDoesNotDuplicateBusinessResult(
            PublishedEvents events) {

        UUID orderId = testOrderId();
        UUID customerId = UUID.randomUUID();
        var input = new OrderConfirmed(
                orderId, customerId, "EMAIL");

        // When source re-publishes the same event.
        publisher.publishEvent(input);
        publisher.publishEvent(input);

        assertThat(store.findByOrderId(orderId))
                .contains(new NotificationRecord(
                        orderId,
                        customerId,
                        "EMAIL",
                        "ORDER_CONFIRMED"));

        // Result event is only published on the first successful creation.
        assertThat(events.ofType(NotificationPrepared.class)
                .matching(event -> orderId.equals(event.orderId())))
                .hasSize(1);

        // Do not confuse source event count with side-effect count.
        assertThat(events.ofType(OrderConfirmed.class)
                .matching(event -> orderId.equals(event.orderId())))
                .hasSize(2);
    }

    @Test
    void listenerKeepsResultsForSeparateOrders(
            PublishedEvents events) {

        UUID orderA = testOrderId();
        UUID orderB = testOrderId();
        UUID customerA = UUID.randomUUID();
        UUID customerB = UUID.randomUUID();

        publisher.publishEvent(
                new OrderConfirmed(orderA, customerA, "EMAIL"));
        publisher.publishEvent(
                new OrderConfirmed(orderB, customerB, "EMAIL"));

        assertThat(store.findByOrderId(orderA))
                .hasValueSatisfying(record ->
                        assertThat(record.customerId())
                                .isEqualTo(customerA));
        assertThat(store.findByOrderId(orderB))
                .hasValueSatisfying(record ->
                        assertThat(record.customerId())
                                .isEqualTo(customerB));

        assertThat(events.ofType(NotificationPrepared.class)
                .matching(event -> orderA.equals(event.orderId())))
                .hasSize(1);
        assertThat(events.ofType(NotificationPrepared.class)
                .matching(event -> orderB.equals(event.orderId())))
                .hasSize(1);
    }
}
```

### 4.1. What Do the Tests Prove?

**First test:** the listener is triggered by the public event; the store holds the exact record with the expected `orderId`, `customerId`, and channel; and there is **exactly one** `NotificationPrepared` for the order. Removing `@EventListener` or omitting the store write will fail the side-effect assertion.

**Second test:** receiving **two input events** must not create **two business results**. This is the *idempotency* requirement modeled in the listener and store. Asserting that the source event count equals 2 distinguishes repeated input events from a single result event.

**Third test:** ensures the listener does not mix data across orders. Checking only a total count of 2 is insufficient, because both result events could belong to the same `orderId`; filtering per ID is necessary.

Tests use fresh UUIDs and delete records afterward to limit interference from other tests in the same Spring context. For parallel test execution, fixtures and stores must be isolated per test; a shared demo store is not suitable for large-scale deployment.

### 4.2. Why Not Use Mockito.verify(listener).on(…) as Primary Verification?

`verify(listener).on(event)` can be useful in a component unit test, yet it only verifies **a method invocation**, not whether the business result is correct. The tests above intentionally observe:

- The data the listener actually created.
- The result event published after the work succeeded.
- Safety when an event is delivered twice.

This keeps tests loosely coupled to the listener's internal implementation. If the listener delegates from one service to several helper services while preserving the side-effect contract, the tests remain valid.

## 5. Separating Unit Tests and Module Integration Tests

Both testing layers are valuable, yet they guard against different risks:

| Layer | Trigger | What it verifies | What it does not yet verify |
| --- | --- | --- | --- |
| Listener unit test | Direct call `listener.on(event)` | Branching rules, mapping, interactions with mocked dependencies | Spring listener registration, dispatch, transactions |
| Synchronous `@ApplicationModuleTest` | `publisher.publishEvent(event)` | Spring-managed listener and in-module side effects | Post-commit/async listeners in unbootstrapped modules |
| Module/integration test with post-commit listener | Trigger real transaction, commit, then await state | Transaction mechanics, async handling, persistence | Cross-process delivery if not using a real broker |
| End-to-end with external infrastructure | Real business request then observe consumer | Configured end-to-end pipeline | Failure modes not simulated |

When you only want to check listener rules, unit tests are fast and easy to diagnose. When you want to protect **integration with Spring's event mechanism**, you need at least one test that initializes an application context and publishes events through the publisher.

## 6. When the Listener Runs Asynchronously

If a listener uses `@Async` or Spring Modulith's `@ApplicationModuleListener`, the publish call can return **before** the listener finishes. Therefore, immediate assertions can cause flaky failures:

```java
publisher.publishEvent(new OrderConfirmed(orderId, customerId, "EMAIL"));

// May be too early if listener runs asynchronously!
assertThat(store.findByOrderId(orderId)).isPresent();
```

In this case, use `Scenario` to tie the **stimulus** to a **wait condition**. Suppose after succeeding, the listener publishes `NotificationPrepared`; the test can be written as:

```java
package com.example.shop.notifications;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderConfirmed;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class AsyncNotificationListenerTests {

    @Autowired
    ApplicationEventPublisher publisher;

    @Test
    void waitsForListenerResult(Scenario scenario) {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        scenario.stimulate(() -> publisher.publishEvent(
                        new OrderConfirmed(orderId, customerId, "EMAIL")))
                .andWaitForEventOfType(NotificationPrepared.class)
                .matching(event -> orderId.equals(event.orderId()))
                .toArriveAndVerify(event ->
                        assertThat(event.templateCode())
                                .isEqualTo("ORDER_CONFIRMED"));
    }
}
```

This is a **template for an asynchronous listener** configured in the Spring context. To genuinely test async behavior, the listener must have async execution enabled (`@Async` requires `@EnableAsync`, while `@ApplicationModuleListener` uses Spring Modulith's semantics), and the test must bootstrap that bean. If run against the synchronous `NotificationListener` from section 3, the test can still pass, yet it only proves the result event arrived—**not that work ran on another thread**.

`Scenario` waits for the right `NotificationPrepared` type and correlation key. Waiting for `OrderConfirmed` would be a false positive if the listener failed, since the initial event was published before the consumer ran.

> `Scenario` observing a result event does not itself prove that a database-writing transaction inside the listener committed. If the listener publishes the event before commit, the test can observe the event while the record is still invisible from another transaction. When the contract requires durable data, wait for committed repository/database state.

## 7. Post-Commit Listeners and Transactions

When `orders` publishes `OrderConfirmed` inside a transaction, a listener can be configured to receive the event **after commit**:

```java
@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
public void on(OrderConfirmed event) {
    // Work after the source transaction commits.
}
```

This is a listener method example; required imports are `org.springframework.transaction.event.TransactionalEventListener` and `org.springframework.transaction.event.TransactionPhase`. An event **published inside a transaction** and a listener **invoked after commit** are two different points in time.

| Case | Source event published? | `AFTER_COMMIT` listener runs? |
| --- | --- | --- |
| Inside transaction, uncommitted | May already be published | Not yet |
| Commit succeeds | Yes | Yes, when callback runs |
| Transaction rolls back | May already be published | No |
| Published outside transaction with `fallbackExecution = false` | Yes | No |

If a test runs inside a transaction that automatically rolls back, the `AFTER_COMMIT` listener may not execute even though the service's business logic reached `publishEvent`. When testing post-commit listeners:

1. Create a real transaction and let it **commit**; use `Scenario` or `TransactionTemplate` with explicit boundaries.
2. Wait for the listener to finish if it is asynchronous.
3. Verify **actual side effects**, not just the presence of the source event.
4. Add a rollback test to confirm **no post-commit side effects occurred**.
5. Clean up committed data appropriately. Never assume all stimulus changes in `Scenario` roll back with the test.

### 7.1. Pattern Example with @ApplicationModuleListener

Spring Modulith provides `@ApplicationModuleListener` to structure module listeners with transactional and asynchronous event handling. A consumer in the `notifications` module can be structured like this:

```java
package com.example.shop.notifications;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PersistentNotificationListener {

    private final NotificationRepository repository;

    PersistentNotificationListener(NotificationRepository repository) {
        this.repository = repository;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        repository.save(new NotificationEntity(
                event.orderId(),
                event.customerId(),
                "ORDER_CONFIRMED"));
    }
}
```

This snippet **illustrates structure**, assuming the project already defines `NotificationRepository`, `NotificationEntity`, and an appropriate datasource/transaction manager. Do not put both the synchronous `NotificationListener` bean from earlier and `PersistentNotificationListener` into the same test context and assume only one consumer exists; when both exist, both can receive the event.

With a real JPA listener, a reliable assertion must check the database record **after the listener's saving transaction finishes**. If `Scenario` supports waiting for state changes in your Spring Modulith version, use that mechanism to wait until the repository returns the record for `orderId` and verify its content.

When waiting with a dedicated library such as Awaitility, you can use the following pattern **after the stimulus has committed**:

```java
await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() -> {
            var saved = repository.findById(orderId);
            assertThat(saved).isPresent();
            assertThat(saved.orElseThrow().getCustomerId())
                    .isEqualTo(expectedCustomerId);
        });
```

This snippet requires `org.awaitility.Awaitility.await` (static import), `java.time.Duration`, and the Awaitility dependency in test scope; `repository`, `orderId`, and `expectedCustomerId` are fixtures from an integration test with a real repository. It is only the **assertion-waiting part**, not a replacement for triggering transactions in the test. Never use arbitrary `Thread.sleep(…)` calls because processing duration varies under CI load.

### 7.2. How to Test Listener Failures?

In a synchronous listener, exceptions can propagate back to `publishEvent(…)` under default multicaster settings; a unit test should verify invalid data, dependency failures, or rollbacks per contract. With `@Async` or `@ApplicationModuleListener`, exceptions can occur on another thread after the stimulus has returned. In that case, tests cannot simply use `assertThatThrownBy(() -> publisher.publishEvent(...))` to conclude the consumer failed.

Instead, inspect error-handling state, retry/dead-letter records, failure events, or side effects per the real application's mechanism. With an Event Publication Registry, publications being recorded and marked completed is an additional observation; **the number of registry records does not automatically equal the number of successful listener executions**, because the registry tracks publications for target listeners.

## 8. Idempotency and Redelivered Events

A listener may receive the same event multiple times due to retries, redeliveries, or client-retried requests. Checking `PublishedEvents` only shows how many times the source event was published in a test; it does not guarantee the consumer produces side effects only once.

In the `NotificationStore.insertIfAbsent` example, the `orderId` key prevents a second call from creating a record or publishing `NotificationPrepared` again. When implementing with a database, keep in mind:

- Define an appropriate unique constraint (`order_id` or a business idempotency key).
- Perform the write and "already processed" check inside an appropriate transaction.
- Handle concurrent workers receiving the same event; do not rely on an `if (!exists) save(...)` pattern without a database constraint.
- When sending external messages/emails outside the DB, clearly define an outbox strategy, delivery status, and retries to reduce duplicate risk.

**Tests should verify the business outcome after sending the event twice**, such as only one record or one successful state transition. "Received only one callback" and "even with multiple callbacks, only one outcome exists" are not the same statement; idempotency contracts usually care about the second statement.

## 9. Verifying Listeners with Independent Source Data

In `listenerPreparesNotificationAndPublishesResult`, we created `orderId` and `customerId` independently before publishing. Assertions compare `NotificationRecord` against those values rather than only comparing the result event against the record created by the listener.

This catches **correlated errors across multiple locations**: if the listener accidentally assigns a different `customerId` to the record and the result event copies from that wrong record, comparing event to record would still pass. Tests need an **oracle** from fixtures or verified source business state.

In real systems, choose the source of truth per field:

| Field used by listener | Authoritative source to verify |
| --- | --- |
| `orderId` | Order ID from stimulus and valid event |
| `customerId` | Business-verified order owner |
| `channel` | Applied channel-selection rule, not blind trust in input |
| `templateCode` | Template-selection rule by event type |
| Processing timestamp | Controllable `Clock` in tests, if part of contract |
| DB write state | Repository across commit boundary |

If an event payload carries a mutable JPA entity, the listener can become coupled to another module's persistence context and weaken architectural boundaries. Prefer public events containing an agreed snapshot of domain data.

## 10. Common Pitfalls

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| `OrderConfirmed` appears yet store is empty | Listener not registered, wrong module bootstrapped, or processing failed | Check listener bean and test side effects |
| Test verifies only `OrderConfirmed` and passes | Only tested the publisher | Assert consumer-created data and result event |
| Listener processes twice on duplicate event | Missing idempotency key or non-atomic insert | Use unique constraint/transaction, test resending the same event |
| Result event is right but DB has no record | Listener published event before save transaction committed | Wait for committed repository state |
| Async test fails intermittently | Asserted immediately after publishing | Use `Scenario` or bounded await condition |
| `AFTER_COMMIT` listener never runs | Test rolled back or had no source transaction | Check transaction boundaries, commit explicitly |
| Test sees record from another transaction | Filtered by type but not by `orderId` | Use correlation key |
| Test passes with wrong customer | Expected values taken from the same buggy object | Use independent fixtures/source data |
| Test calls listener method directly and assumes Spring wiring works | Unit test bypassed dispatch mechanism | Add `@ApplicationModuleTest` publishing through Spring |
| Real listener in another module is never invoked | Consumer module outside bootstrap scope | Pick the right module test or integration test including required modules |

## 11. CI Quality Gates and Module Dependency Rules

The **Spring Modulith Verification & Testing** module combines architectural verification with behavioral testing. Both test types belong in the same test suite:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void respectsApplicationModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` here is an illustrative name for the root Spring Boot application class; replace it with your actual class. `ApplicationModules.verify()` checks inter-module dependencies (including public API boundaries and dependency rules), yet does not verify that a listener created a notification. `@ApplicationModuleTest` checks event behavior and side effects, yet does not replace dependency-graph verification.

In CI, run all tests via `mvn test` or `./gradlew test` depending on the project. Quality gates should fail when:

1. A consuming module starts importing internal types from another module.
2. A listener is unregistered or fails to create business data after an event.
3. A listener produces the wrong payload, uses the wrong correlation key, or processes duplicates.
4. A post-commit listener violates transaction conditions or fails to finish within the defined wait limit.

For tests writing to a database or running asynchronously, configure clear fixtures, cleanup, and timeouts so CI stays stable.

## 12. Hands-on Exercise

Build on `NotificationListener` and `NotificationListenerTests`:

1. **Missing listener:** remove `@EventListener` in the demo. Verify the side-effect test fails, then revert.
2. **Wrong payload:** replace `event.customerId()` with `UUID.randomUUID()` when creating the record. Verify the test catches the wrong customer.
3. **Omitted result event:** remove `publisher.publishEvent(new NotificationPrepared(…))` while keeping the store write. Identify which assertion fails and why.
4. **Redelivered event:** publish the same `OrderConfirmed` twice. Require one record and one `NotificationPrepared`; explain the role of `putIfAbsent`.
5. **Two transactions:** publish events for two different `orderId` values, verifying each record and each result event without counting only the total.
6. **Asynchronous:** switch the listener to handle via `@Async` with `@EnableAsync` or `@ApplicationModuleListener` as appropriate. Write a `Scenario` test waiting for `NotificationPrepared` by `orderId`.
7. **Durable data:** replace the fake store with a JPA repository with a unique constraint. Add a post-commit test waiting for the repository to hold one record, try rolling back the source transaction, and verify the `AFTER_COMMIT` listener creates no data.

**Completion criteria:** tests detect missing listeners, wrong side effects, wrong result events, and duplicate processing; use wait conditions with timeouts when needed; and clearly distinguish publisher, listener, and transaction contracts.

## 13. Knowledge Check

**Question 1.** A test confirms there is exactly one `OrderConfirmed` in `PublishedEvents`. Does that prove `NotificationListener` succeeded?

**Answer:** Not yet. You must check the notification record or result event created by the listener, because `OrderConfirmed` is only the source event.

**Question 2.** Why can a listener test inside the `notifications` module publish `OrderConfirmed` directly instead of calling a service in `orders`?

**Answer:** The test focuses on the consumer contract. Publishing a valid public event is a sufficient stimulus to test the listener while keeping module boundaries clear. Separate end-to-end tests verify the full path from the real publisher.

**Question 3.** Two identical `OrderConfirmed` events are delivered to the listener. What does a single result event prove?

**Answer:** Within the test scope and demo implementation, the listener created only one business outcome and published one `NotificationPrepared`. It does not yet prove distributed exactly-once mechanics or external message delivery.

**Question 4.** Why shouldn't you assert the database immediately after `publishEvent` when a listener runs `@Async`?

**Answer:** Because the listener may not have finished yet. Use `Scenario` or wait on a repository condition with a finite timeout, then assert committed state.

**Question 5.** `@TransactionalEventListener(AFTER_COMMIT)` does not run in a test that rolls back automatically. Can you conclude the listener is broken?

**Answer:** No. The listener is designed to run only after commit, so the test must trigger a transaction that actually commits before evaluating the result.

## Conclusion

**Testing event listeners** must start from the business outcomes the listener produces. In Spring Modulith, `@ApplicationModuleTest` lets you test consumers per module by publishing a public event via `ApplicationEventPublisher`; `PublishedEvents` helps verify result events when listeners run synchronously. For asynchronous or post-commit listeners, use `Scenario` and verify repository state across the proper transaction boundary. Add duplicate-event scenarios and idempotency checks, then combine them with `ApplicationModules.verify()` so CI quality gates protect both consumer behavior and architectural boundaries.

## References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith API — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Modulith API — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Framework Reference — Application events and listeners](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events-annotation)
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
