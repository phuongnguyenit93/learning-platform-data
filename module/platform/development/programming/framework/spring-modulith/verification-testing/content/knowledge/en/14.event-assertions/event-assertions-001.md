# How Does PublishedEvents Capture Published Events?

## Learning Objectives

After this lesson, you can:

- Explain why verifying **published events** is an important part of module boundary testing in Spring Modulith.
- Describe the observation scope and event-capturing mechanism of `PublishedEvents` in an `@ApplicationModuleTest`.
- Write assertions to verify the event type, event payload, occurrence count, and cases where no event should be published.
- Distinguish between **publishing an event** and a listener successfully processing it, and choose `Scenario` when you need to wait for asynchronous or post-commit outcomes.

## 1. Context: Why Verify Events?

In a Spring Modulith application, each application module has its own business responsibilities and public interface. For example, the `orders` module handles orders, while `billing` handles payments. Instead of `orders` directly calling internal beans of `billing`, it can publish an `OrderCompleted` event so other modules can react on their own.

A test that only verifies that the order state has changed can still miss a bug: the order is completed, yet `OrderCompleted` is never published, or is published with the wrong `orderId`. This bug breaks the communication contract between modules even though the internal logic of `orders` still runs.

`PublishedEvents` in the `org.springframework.modulith.test` package helps verify **the Spring application events published during a test run**. As a result, the test can assert event-publishing behavior at the module boundary without mocking or directly invoking beans of the receiving module.

> The scope of `PublishedEvents` is observing events in tests. It is not a message broker, not an event history table, and does not prove that another module's listener has successfully processed the event.

## 2. How Does PublishedEvents Capture Events?

In an integration test annotated with `@ApplicationModuleTest`, Spring Modulith provides the ability to capture Spring application events published during test execution. A method parameter of type `PublishedEvents` is supplied by the framework through JUnit support. When business code calls `ApplicationEventPublisher.publishEvent(…)`, the event goes through Spring's application event mechanism and becomes observable to the test capturer.

`PublishedEvents` lets you query the observed events, primarily via `ofType(Class<T>)`. The result is a `PublishedEvents.TypedPublishedEvents<T>` that can be iterated as an `Iterable<T>` and further filtered using `matching(…)` methods.

```mermaid
sequenceDiagram
    participant Test as JUnit + @ApplicationModuleTest
    participant Orders as OrderService
    participant Publisher as ApplicationEventPublisher
    participant Capture as PublishedEvents
    participant Listener as Event listener (if any)

    Test->>Orders: complete(orderId, amount)
    Orders->>Publisher: publishEvent(OrderCompleted)
    Publisher-->>Capture: event captured in test
    Publisher-->>Listener: dispatches event via Spring mechanism
    Orders-->>Test: returns result
    Test->>Capture: ofType(OrderCompleted.class)
    Capture-->>Test: matching-type events
    Test->>Test: matching(...) + assertion
```

Key points in this sequence:

1. **The test triggers real business logic** inside the module's application context, such as calling `OrderService.complete(…)`.
2. **The business logic publishes an event** using Spring's mechanism. The event payload typically carries the identifier and data needed by receiving modules.
3. **The capturer records the events observed within the test execution scope**. Assertions read this set of events after the action has occurred.
4. **The test selects and verifies events** by type, properties, and count. A listener finishing its work is not a condition for an event to appear in `PublishedEvents`.

Do not think of `PublishedEvents` as a "global counter" shared across all tests. When used as a framework-provided test parameter, it serves to inspect events from the current test run. Keep the action under test and its assertions in the same test method, and avoid depending on execution order across tests.

## 3. Preparing the Test Environment

You need the Spring Modulith test starter in test scope. For example, with Maven (the artifact version should be managed consistently with your project's Spring Modulith BOM):

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

With Gradle:

```groovy
dependencies {
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

The examples below assume the project already has Spring Boot, JUnit Jupiter, and AssertJ configured on the test classpath. Place the test inside the package of the application module under test, such as `com.example.shop.orders`, so `@ApplicationModuleTest` identifies which module to bootstrap.

By default, `@ApplicationModuleTest` only bootstraps the current module (`STANDALONE`). If the module directly depends on beans from another module, handle those dependencies appropriately or configure the bootstrap mode intentionally; there is no need to start the entire application just to verify an event.

## 4. Running Example: The orders Module Publishes OrderCompleted

Suppose the `orders` module has an immutable event representing a completed order. The following code snippets are minimal examples; in a real project, the `complete` method typically also updates a repository and validates order status.

**Domain event:**

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderCompleted(UUID orderId, BigDecimal amount) {}
```

**Service publishing the event:**

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher eventPublisher;

    public OrderService(ApplicationEventPublisher eventPublisher) {
        this.eventPublisher = eventPublisher;
    }

    public void complete(UUID orderId, BigDecimal amount) {
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        // Business logic to complete the order succeeds.
        eventPublisher.publishEvent(new OrderCompleted(orderId, amount));
    }
}
```

Here, `OrderService` does not need to know which module listens for `OrderCompleted`. The independently testable contract is: when completing a valid order, the service must publish the exact event corresponding to that order.

### 4.1. Capturing and Asserting Exactly One Event

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderServiceEventTests {

    @Autowired
    OrderService orderService;

    @Test
    void publishesOrderCompletedOnce(PublishedEvents events) {
        // Given
        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("125000.00");

        // When
        orderService.complete(orderId, amount);

        // Then: filter for the exact event and business data
        var matching = events.ofType(OrderCompleted.class)
                .matching(event ->
                        orderId.equals(event.orderId())
                        && amount.compareTo(event.amount()) == 0);

        assertThat(matching).hasSize(1);
    }
}
```

Reading the assertion from left to right:

- `events.ofType(OrderCompleted.class)` retrieves the events of type `OrderCompleted` captured by the test.
- `matching(event -> …)` keeps only events whose `orderId` and `amount` match the order being tested.
- `assertThat(matching).hasSize(1)` requires **exactly one** matching event. If none or two or more events meet the condition, the test fails.

In this case, `BigDecimal.compareTo(…)` is used to compare monetary values without scale differences getting in the way, such as `125000.0` and `125000.00`.

Note on conclusion scope: `hasSize(1)` above counts **events matching the filter**. It does not assert that the entire test published only one Spring event. If you need to forbid publishing additional `OrderCompleted` events for other orders, check the count of all `events.ofType(OrderCompleted.class)`.

### 4.2. Filtering by Property Instead of Checking the Entire Object

`TypedPublishedEvents` supports two commonly used styles:

```java
// Option 1: predicate directly on the event object.
var byPredicate = events.ofType(OrderCompleted.class)
        .matching(event -> expectedOrderId.equals(event.orderId()));

// Option 2: extract a property, then apply a predicate on that property.
var byOrderId = events.ofType(OrderCompleted.class)
        .matching(OrderCompleted::orderId, expectedOrderId::equals);

assertThat(byPredicate).hasSize(1);
assertThat(byOrderId).hasSize(1);
```

Both styles work well when you only care about part of the payload. The first makes it easy to combine multiple conditions; the second highlights "which field" of the event is being verified. The `expectedOrderId` variable in this snippet is assumed to be set up in the Given step.

In Spring Modulith 2.x, the API also provides `matchingValue(OrderCompleted::orderId, expectedOrderId)` to compare the extracted value. Method names and overloads can vary across version branches, so check the Javadoc for your exact dependency version when applying this to a project. The two `matching` forms above are readable and widely used choices.

### 4.3. Verifying That No Event Is Published

A business contract often includes the condition **not to publish an event when an operation fails**. Add the following method to the `OrderServiceEventTests` class:

```java
@Test
void doesNotPublishOnInvalidAmount(PublishedEvents events) {
    UUID orderId = UUID.randomUUID();

    assertThatThrownBy(() -> orderService.complete(orderId, BigDecimal.ZERO))
            .isInstanceOf(IllegalArgumentException.class);

    var forThisOrder = events.ofType(OrderCompleted.class)
            .matching(event -> orderId.equals(event.orderId()));

    assertThat(forThisOrder).isEmpty();
}
```

Add `import static org.assertj.core.api.Assertions.assertThatThrownBy;` to the imports of the test class in section 4.1 if not already present.

Here, `isEmpty()` applies only to `OrderCompleted` events with the same `orderId`. When the business requirement is "absolutely no `OrderCompleted` event may be published in the test", you can use `assertThat(events.ofType(OrderCompleted.class)).isEmpty()`.

## 5. Fluent Assertions with AssertablePublishedEvents

If you want to express "there must be at least one event matching the criteria", you can declare the parameter as `AssertablePublishedEvents`. This is the AssertJ-integrated variant:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.AssertablePublishedEvents;

@ApplicationModuleTest
class OrderEventAssertionTests {

    @Autowired OrderService orderService;

    @Test
    void publishesEventWithExpectedOrderId(AssertablePublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        orderService.complete(orderId, new BigDecimal("99000"));

        assertThat(events)
                .contains(OrderCompleted.class)
                .matching(event -> orderId.equals(event.orderId()));
    }
}
```

Key differences:

| Verification style | Expresses | Suitable when |
| --- | --- | --- |
| `PublishedEvents` + `ofType` + `hasSize(1)` | There is **exactly one** event satisfying the condition | You want to catch duplicate event publishing bugs |
| `PublishedEvents` + `ofType` + `isEmpty()` | There is **no** event satisfying the condition | A business branch must stop before publishing |
| `AssertablePublishedEvents` + `contains` + `matching` | There is **at least one** event of the type satisfying the condition | You want a concise contract for event existence |

Do not confuse "at least one event exists" with "exactly one event". The fluent `contains(…)` check does not automatically guarantee a count of one; when duplicates must be prevented, use a count assertion.

## 6. Limitations: Publishing, Listener Handling, Transactions, and Asynchrony

`PublishedEvents` answers the question: **During the test, which Spring application events did the application publish that the capturer observed?** It does not automatically answer all subsequent integration questions.

| What you want to verify | Appropriate tool / approach |
| --- | --- |
| Service publishes the right event type and payload | `PublishedEvents` with `ofType` and `matching` filters |
| No event is published on invalid input | `PublishedEvents` + `isEmpty()` |
| Published exactly once, no duplicates | `PublishedEvents` + count assertion |
| Asynchronous listener or `AFTER_COMMIT` listener performed the expected behavior | `Scenario`, waiting for the event/state and verifying the outcome |
| State persisted in the database | Repository assertion or integration test with proper transaction setup |
| Module only depends on allowed APIs of other modules | `ApplicationModules.verify()`, i.e., static architecture verification |
| Event is durably stored and completes processing via the Event Publication Registry | Verify the registry mechanism and corresponding publication status |

### 6.1. Why Seeing an Event Is Not Enough to Conclude the Listener Succeeded

When `OrderService` calls `publishEvent`, the event has been published. However, a listener using `@TransactionalEventListener(phase = AFTER_COMMIT)` also depends on commit timing, and an asynchronous listener also depends on scheduling. Therefore, a `PublishedEvents` test can pass while the listener has not yet run, failed, or has not yet updated the database.

In particular, if a test is wrapped in a transaction that rolls back, `AFTER_COMMIT` callbacks may not run as they do in production. To test post-commit behavior, establish clear transaction boundaries and use `Scenario` when you need to wait for the result.

### 6.2. Using Scenario When You Need to Wait for an Event

`Scenario` is also supported by Spring Modulith as a test parameter in `@ApplicationModuleTest`. The following example triggers a business operation and waits for a matching `OrderCompleted` event, which is useful when the event is expected to arrive asynchronously:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class OrderScenarioTests {

    @Autowired OrderService orderService;

    @Test
    void waitsForMatchingOrderCompleted(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.stimulate(() ->
                        orderService.complete(orderId, new BigDecimal("150000")))
                .andWaitForEventOfType(OrderCompleted.class)
                .matching(event -> orderId.equals(event.orderId()))
                .toArriveAndVerify(event ->
                        assertThat(event.amount()).isEqualByComparingTo("150000"));
    }
}
```

`scenario.stimulate(…)` sets up running the action inside `Scenario`'s transaction callback; `andWaitForEventOfType(…)` waits for an event matching the condition, and then `toArriveAndVerify(…)` checks the payload.

Note: `Scenario` opens its own transaction for the stimulus, and the Spring Modulith documentation notes that database changes made by the stimulus **do not automatically roll back with an outer test transaction**; clean up test data appropriately (such as with `andCleanup(…)`) in tests that write real data. When you need to verify **side effects after a listener**, wait for that side effect itself rather than only waiting for the original event to be published.

## 7. Common Pitfalls When Using PublishedEvents

| Symptom | Cause to check | How to handle |
| --- | --- | --- |
| `ofType(…).isEmpty()` even though business logic was called | `publishEvent` was not called, conditional branch did not reach publishing, or an object outside the Spring context was invoked | Trace the business path, use a Spring-managed bean |
| Assertion passes but event data is wrong | Only checked event type existence without filtering payload | Add `matching` for ID, values, and business conditions |
| Multiple identical events | Business method invoked repeatedly or published twice in one flow | Use `hasSize(1)` on the matching subset to detect it |
| Assertion over-counts unrelated events | Filtered only by type while the test publishes multiple events of the same class | Also filter by a correlation key such as `orderId` |
| Event captured but database unchanged | Listener has not finished, is waiting for commit, or is running asynchronously | Check transactions, use `Scenario` to wait for the outcome |
| `@ApplicationModuleTest` fails to bootstrap | Module requires a bean outside the startup scope | Review dependency boundaries, use mocks or an appropriate bootstrap mode |

Do not fix flaky async tests with arbitrary `Thread.sleep(…)`: this slows tests down and causes flakiness on CI. `Scenario`'s conditional waiting and timeout mechanism expresses what needs to be observed much more accurately.

## 8. Hands-on Exercise

Extend the order example to create a contract that can be guarded in CI:

1. Add a `customerId` field to `OrderCompleted` and update `OrderService.complete(…)` to publish that exact value.
2. Write a test asserting that a valid order publishes **exactly one** `OrderCompleted` with the expected `orderId`, `customerId`, and `amount`.
3. Write a test asserting that a zero or negative amount throws an error and **does not publish** `OrderCompleted` for the order under test.
4. Intentionally call `publishEvent` twice in the demo code; verify that the count test fails. Revert the bug and confirm the test passes.
5. If the project has a listener that processes data after commit, write an additional `Scenario` test waiting for the result produced by the listener, then clean up test data.

The completion criterion is that the tests catch **missing events**, **wrong payloads**, and **duplicate publishing**. Once integrated into the build pipeline, `mvn test` or `./gradlew test` can act as a quality gate: changes that break the event contract will fail the build before code is merged. You can combine this with a test calling `ApplicationModules.verify()` to protect both architectural dependency boundaries and the event-publishing contract.

## 9. Knowledge Check

**Question 1.** A test calls `orders.complete(id, amount)`, and then `assertThat(events.ofType(OrderCompleted.class)).hasSize(1)` passes. Is that enough to conclude the event contains the right `id`?

**Answer:** Not yet. That assertion only verifies the count of events of that type; you need to filter or assert the payload against `id`.

**Question 2.** Why is `assertThat(events).contains(OrderCompleted.class)` not enough to catch duplicate publishing bugs?

**Answer:** `contains` asserts that at least one event of the right type exists, whereas the "exactly once" requirement must verify the count after filtering for the right business criteria.

**Question 3.** An `AFTER_COMMIT` listener has not updated the statistics table yet, but `PublishedEvents` already saw `OrderCompleted`. Is this a contradiction?

**Answer:** No. Event publishing and post-commit processing outcomes are two different points in time. You need to check transactions and use `Scenario` or appropriate integration outcome assertions.

## Summary

`PublishedEvents` is a tool for observing Spring application events in Spring Modulith tests. Use `@ApplicationModuleTest`, trigger a business operation, query `events.ofType(…)`, filter with `matching(…)`, and assert existence, payload, or count. This verification style helps protect the communication contract between application modules. For asynchronous behavior, post-commit side effects, persistent data, and architectural dependencies, combine it with `Scenario`, repository tests, and `ApplicationModules.verify()` as appropriate for each goal.

## References

- [Spring Modulith — Working with Application Events: Testing published events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Javadoc — PublishedEvents.TypedPublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.TypedPublishedEvents.html)
- [Javadoc — PublishedEventsAssert](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEventsAssert.html)
