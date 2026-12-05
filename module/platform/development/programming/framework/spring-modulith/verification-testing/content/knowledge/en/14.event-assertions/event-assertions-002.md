# Selecting Events by Type or Predicate

## Learning Objectives

After this lesson, you can:

- Distinguish querying events **by type** from querying events **by condition (predicate)** in Spring Modulith tests.
- Use `PublishedEvents.ofType(…)` to retrieve events belonging to a specific domain class.
- Combine `TypedPublishedEvents.matching(…)` with `orderId`, status, sales channel, or transaction amount to select only relevant events.
- Write assertions protecting the event-publishing contract: **event present**, **no event**, **exactly one event**, correct payload, and no duplicate publishing.
- Avoid confusing event publication with listener completion.

## 1. Scenario: A Business Flow with Multiple Events

In a Spring Modulith application, modules should communicate through public APIs or application events rather than directly depending on one another's internal classes. For example, the `checkout` module may publish:

- `OrderSubmitted` when a customer submits a valid order, so the payment and shipping modules can continue processing.
- `OrderRejected` when an order is invalid, so the error-tracking or notification module can react.

A test calling `CheckoutService.submit(…)` may capture multiple Spring application events, yet typically only needs to verify **one specific contract**. Asking only "did the test produce any event?" does not tell us which event was published. Checking only for `OrderSubmitted` still does not tell us whether the event belongs to the order under test.

`PublishedEvents` in `org.springframework.modulith.test` solves this with two main operations: **selecting the event type** and then **filtering the matching instances**. This is part of behavior testing at module boundaries within Spring Modulith Verification & Testing.

## 2. Two Levels of Filtering: Type and Predicate

| Query | Question answered | Example |
| --- | --- | --- |
| `events.ofType(OrderSubmitted.class)` | Which `OrderSubmitted` events were published? | Count all submitted orders in the test |
| `events.ofType(OrderSubmitted.class).matching(event -> …)` | Among `OrderSubmitted` events, which ones satisfy the condition? | Select the order with the `orderId` under test |
| `events.ofType(OrderRejected.class)` | Was an order-rejection event published? | Verify the invalid-data branch |

### 2.1. Filtering by Type with ofType

In an `@ApplicationModuleTest`, Spring Modulith can supply `PublishedEvents` as a test method parameter:

```java
@Test
void checksPublishedEvents(PublishedEvents events) {
    // events provided by the test infrastructure
}
```

Suppose the business execution step published `OrderSubmitted` and `OrderRejected`. We select each group separately:

```java
var submitted = events.ofType(OrderSubmitted.class);
var rejected = events.ofType(OrderRejected.class);

assertThat(submitted).hasSize(1);
assertThat(rejected).hasSize(1);
```

`ofType(Class<T>)` returns `PublishedEvents.TypedPublishedEvents<T>`, which is a collection of events of the requested type and can be used with AssertJ assertions as an `Iterable<T>`. Querying does not require manually casting each event from `Object` to `OrderSubmitted`.

Note: selecting **by event type** only narrows down by Java class. If there are three `OrderSubmitted` events from three different orders, the result still contains all three. When you need data constraints, use a predicate.

### 2.2. Filtering by Condition with matching

`matching(…)` takes a predicate: a function that checks each event and returns `true` if the event should be kept.

```java
UUID expectedOrderId = UUID.randomUUID();

var forThisOrder = events.ofType(OrderSubmitted.class)
        .matching(event -> expectedOrderId.equals(event.orderId()));

assertThat(forThisOrder).hasSize(1);
```

In this expression:

1. `ofType(OrderSubmitted.class)` selects published events of type `OrderSubmitted`.
2. `matching(event -> …)` keeps events whose `orderId` equals `expectedOrderId`.
3. `hasSize(1)` requires **exactly one** event of that type satisfying the predicate.

A predicate can combine multiple conditions:

```java
var mobileOrdersOver100k = events.ofType(OrderSubmitted.class)
        .matching(event ->
                "MOBILE".equals(event.channel())
                && event.total().compareTo(new BigDecimal("100000")) > 0);
```

Here, the result only contains `OrderSubmitted` events published from the `MOBILE` channel with a total **greater than** 100,000. The `> 0` check on `BigDecimal.compareTo` means strictly greater than; use `>= 0` when the requirement includes 100,000.

```mermaid
flowchart TD
    A["Application events published in the test"] --> B["ofType(OrderSubmitted.class)"]
    B --> C{"matching(predicate)"}
    C -->|true| D["Matching events"]
    C -->|false| E["Events excluded from result"]
    D --> F["AssertJ: hasSize, isEmpty, allSatisfy"]
```

**Relationship:** `ofType` determines the set of objects of the matching type, while `matching` inspects properties of each object in that set. A predicate does not replace selecting the event type.

## 3. Complete Example: Testing checkout Module Events

The example uses Java 17+, Spring Boot, JUnit Jupiter, AssertJ, and `spring-modulith-starter-test`. The tests reside in the same package as the `checkout` module so `@ApplicationModuleTest` bootstraps the right module under verification. When a real application persists orders to a database, you can add repository assertions in an integration test; here we focus solely on the event-publishing contract.

### 3.1. Declaring Immutable Events

Create `OrderSubmitted.java`:

```java
package com.example.shop.checkout;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderSubmitted(
        UUID orderId,
        String channel,
        BigDecimal total) {
}
```

Create `OrderRejected.java`:

```java
package com.example.shop.checkout;

import java.util.UUID;

public record OrderRejected(
        UUID orderId,
        String reasonCode) {
}
```

These two `record` types represent the data external modules need to know. In this example, events are POJOs published directly via `ApplicationEventPublisher`; extending `ApplicationEvent` is not required.

### 3.2. Service Publishing Events Based on Business Outcomes

Create `CheckoutService.java`:

```java
package com.example.shop.checkout;

import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final ApplicationEventPublisher events;

    public CheckoutService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void submit(UUID orderId, String channel, BigDecimal total) {
        if (total.signum() <= 0) {
            events.publishEvent(
                    new OrderRejected(orderId, "INVALID_TOTAL"));
            return;
        }

        events.publishEvent(
                new OrderSubmitted(orderId, channel, total));
    }
}
```

The service simplifies business processing to illustrate events. An order with a positive total publishes `OrderSubmitted`; an order with a non-positive total publishes `OrderRejected`. Nothing in `CheckoutService` has to call the receiving module directly.

### 3.3. Test Suite: Select by Type, Filter with Predicate

Create `CheckoutEventTests.java` in `src/test/java/com/example/shop/checkout`:

```java
package com.example.shop.checkout;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class CheckoutEventTests {

    @Autowired
    CheckoutService checkoutService;

    @Test
    void selectsEventsByType(PublishedEvents events) {
        UUID acceptedId = UUID.randomUUID();
        UUID rejectedId = UUID.randomUUID();

        checkoutService.submit(
                acceptedId, "WEB", new BigDecimal("250000"));
        checkoutService.submit(
                rejectedId, "WEB", BigDecimal.ZERO);

        assertThat(events.ofType(OrderSubmitted.class)).hasSize(1);
        assertThat(events.ofType(OrderRejected.class)).hasSize(1);
    }

    @Test
    void selectsEventByOrderIdPredicate(PublishedEvents events) {
        UUID firstId = UUID.randomUUID();
        UUID secondId = UUID.randomUUID();

        checkoutService.submit(
                firstId, "WEB", new BigDecimal("50000"));
        checkoutService.submit(
                secondId, "MOBILE", new BigDecimal("320000"));

        var submittedForSecondOrder =
                events.ofType(OrderSubmitted.class)
                        .matching(event ->
                                secondId.equals(event.orderId()));

        assertThat(events.ofType(OrderSubmitted.class)).hasSize(2);
        assertThat(submittedForSecondOrder).hasSize(1);
        assertThat(submittedForSecondOrder)
                .allSatisfy(event -> {
                    assertThat(event.channel()).isEqualTo("MOBILE");
                    assertThat(event.total())
                            .isEqualByComparingTo("320000");
                });
    }

    @Test
    void selectsEventsWithCompositePredicate(PublishedEvents events) {
        UUID webOrderId = UUID.randomUUID();
        UUID mobileOrderId = UUID.randomUUID();

        checkoutService.submit(
                webOrderId, "WEB", new BigDecimal("150000"));
        checkoutService.submit(
                mobileOrderId, "MOBILE", new BigDecimal("230000"));

        var mobileOrdersAbove200k =
                events.ofType(OrderSubmitted.class)
                        .matching(event ->
                                "MOBILE".equals(event.channel())
                                && event.total()
                                        .compareTo(new BigDecimal("200000")) > 0);

        assertThat(mobileOrdersAbove200k).hasSize(1);
        assertThat(mobileOrdersAbove200k)
                .allSatisfy(event ->
                        assertThat(event.orderId())
                                .isEqualTo(mobileOrderId));
    }

    @Test
    void rejectedOrderHasNoSubmittedEvent(PublishedEvents events) {
        UUID invalidId = UUID.randomUUID();
        checkoutService.submit(invalidId, "WEB", BigDecimal.ZERO);

        var submittedForInvalidOrder =
                events.ofType(OrderSubmitted.class)
                        .matching(event ->
                                invalidId.equals(event.orderId()));

        var rejectedForInvalidOrder =
                events.ofType(OrderRejected.class)
                        .matching(event ->
                                invalidId.equals(event.orderId()));

        assertThat(submittedForInvalidOrder).isEmpty();
        assertThat(rejectedForInvalidOrder).hasSize(1);
        assertThat(rejectedForInvalidOrder)
                .allSatisfy(event ->
                        assertThat(event.reasonCode())
                                .isEqualTo("INVALID_TOTAL"));
    }
}
```

Each test method receives a `PublishedEvents` instance provided by Spring Modulith and inspects only the actions of that test. Tests do not share a static `events` variable and do not rely on JUnit execution order.

## 4. Choosing the Right Assertion for Each Goal

"Retrieving the events" is only half the problem. The assertion must express the exact business condition.

| Goal | Assertion example | Conclusion when passing |
| --- | --- | --- |
| At least one `OrderSubmitted` | `assertThat(events.ofType(OrderSubmitted.class)).isNotEmpty()` | At least one event of the type exists |
| No `OrderRejected` | `assertThat(events.ofType(OrderRejected.class)).isEmpty()` | No rejection event was observed in the test |
| Exactly one event for a specific order | `assertThat(forOrder).hasSize(1)` | Exactly one event satisfies the predicate |
| Exactly two events of the type overall | `assertThat(events.ofType(OrderSubmitted.class)).hasSize(2)` | Exactly two events of this type were observed |
| Payloads of all filtered events are correct | `assertThat(forOrder).allSatisfy(event -> …)` | All events in the result satisfy the additional assertions |

Caution: `allSatisfy` on an **empty** collection can still pass because no element violates the condition. If the contract requires **one event with the right payload**, combine `hasSize(1)` with `allSatisfy` or an equivalent assertion to avoid false positives.

### 4.1. Counting After Filtering vs. Counting Before Filtering Are Two Different Statements

Suppose a test publishes two `OrderSubmitted` events:

```java
var allSubmitted = events.ofType(OrderSubmitted.class);
var forOrderA = allSubmitted.matching(event ->
        orderA.equals(event.orderId()));

assertThat(allSubmitted).hasSize(2);
assertThat(forOrderA).hasSize(1);
```

The first `hasSize(2)` states there are two events of the same type in the test. The second `hasSize(1)` states there is exactly one event for `orderA`. If you only filter by `orderA`, the test does not know whether extra events were published for other orders. This is an intentional choice based on the business contract, not a limitation of the filter.

When an operation **must publish only one** `OrderSubmitted` across the entire test, the assertion should target the unfiltered set. When a flow involves multiple orders publishing events, filter by a correlation key such as `orderId` and then assert the count.

### 4.2. Detecting Duplicate Events

If a code change accidentally calls `publishEvent(new OrderSubmitted(…))` twice with the same `orderId`, an assertion that only checks `isNotEmpty()` will still pass. In contrast:

```java
var forOrder = events.ofType(OrderSubmitted.class)
        .matching(event -> orderId.equals(event.orderId()));

assertThat(forOrder).hasSize(1);
```

This assertion fails when 0 or 2 matching events are found. Therefore, choosing `hasSize(1)` is valuable whenever the business rule requires publishing the event exactly once.

However, checking only published events does not guarantee *exactly-once* downstream processing. That also involves listeners, transactions, idempotency, and event storage/delivery infrastructure.

## 5. Designing Readable and Reliable Predicates

Predicates are usually written inline as lambdas, and a few principles make tests clearer.

**Use a specific correlation key.** `orderId`, `paymentId`, or `customerId` helps distinguish events across transactions. Filtering only by `channel == "WEB"` is too broad if the test has multiple orders on the same channel.

**Compare monetary values properly.** With `BigDecimal`, `equals` compares scale as well: `new BigDecimal("10.0")` is not equal to `new BigDecimal("10.00")` under `equals`. If the contract only cares about numeric value, use `compareTo(…) == 0`. If scale is part of the data contract, use `equals` and document that expectation.

**Avoid reference comparison.** Two `UUID` or `String` values may be equal by value while being different instances. Use `expectedId.equals(event.orderId())`, never `==`.

**Keep conditions aligned with business behavior.** For example:

```java
UUID expectedOrderId = UUID.randomUUID();
BigDecimal expectedTotal = new BigDecimal("125000.00");

var matchingOrder = events.ofType(OrderSubmitted.class)
        .matching(event ->
                expectedOrderId.equals(event.orderId())
                && expectedTotal.compareTo(event.total()) == 0);
```

This snippet illustrates how to write the predicate, assuming the business operation was called with the same `expectedOrderId` and `expectedTotal` prior to the assertion.

**Do not put side effects inside predicates.** A predicate should be a pure check: no modifying data, no repository writes, no network calls. This keeps filtering deterministic and makes test failures easy to diagnose.

**Keep failure messages readable.** When there are multiple conditions, you can check the count first and then use `allSatisfy` so AssertJ reports clearly which field failed. That is easier to diagnose than a long predicate that both searches for events and tries to express the entire contract.

## 6. When Is PublishedEvents Not Enough?

`PublishedEvents` observes **Spring application events published within the test execution scope**. It does not verify that a listener—especially an asynchronous listener or a `@TransactionalEventListener` in the `AFTER_COMMIT` phase—has finished processing successfully.

For instance, an `OrderSubmitted` may be present in `PublishedEvents` while the `shipment` table still has no corresponding record. This can be completely normal if the listener runs after commit or on another thread. When you need to verify that **an event will arrive** or that **a listener's side effect has appeared**, use Spring Modulith's `Scenario` utility with an appropriate wait condition. When you need to check real persisted data, assert against the repository or database across the proper transaction boundary.

To verify **dependency rules between application modules** (no using internal APIs of other modules, no dependency cycles), use `ApplicationModules.verify()`. This is an architectural verification step that complements event tests; `PublishedEvents.ofType(…)` itself does not analyze the source code dependency graph.

In CI, both types of tests can serve as quality gates:

1. **Architecture verification:** an `ApplicationModules.verify()` test prevents invalid dependencies between modules.
2. **Behavior verification:** `@ApplicationModuleTest` tests with `PublishedEvents` detect missing, extra, mistyped, or malformed events.

Thus, changes that break either architectural boundaries or event contracts have a chance to be caught before code is merged.

## 7. Common Pitfalls and How to Fix Them

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| `ofType(…)` returns empty | Business code did not publish the event, took a different branch, or was invoked outside Spring's context | Verify the execution path that triggers publishing, use a Spring-managed bean |
| Test passes even though the event is for the wrong order | Only asserted `ofType` without filtering `orderId` | Add `matching(event -> expectedId.equals(event.orderId()))` |
| Test passes despite publishing twice | Only used `isNotEmpty()` | Switch to `hasSize(1)` on the contract-matching event set |
| Test passes even with no events | Only used `allSatisfy` on a potentially empty result | Add `hasSize(1)` or `isNotEmpty()` |
| Monetary predicate does not match equal amounts | `BigDecimal.equals` distinguishes scale | Use `compareTo(…) == 0` when appropriate |
| Event test passes but listener has not updated DB | Listener runs asynchronously / waits for commit | Use `Scenario` and assertions for side effects |
| Test picks up events from another transaction | Predicate is too broad | Filter by a correlation key specific to the operation under test |

## 8. Hands-on Exercise

Use the `CheckoutService` example above:

1. Add `customerId` to `OrderSubmitted` and update `submit(…)`. Write a predicate that selects the exact `orderId` **and** `customerId`.
2. Call `submit(…)` for three orders: two valid orders (one `WEB`, one `MOBILE`) and one invalid order. Write assertions counting each event type and filtering one order by `orderId`.
3. Temporarily modify the service to publish a duplicate `OrderSubmitted`. Compare the outcomes when using `isNotEmpty()` versus `hasSize(1)`. Revert the bug after observing the test failure.
4. Write a test for an order with `total = BigDecimal.ZERO`. Verify there is no `OrderSubmitted` for that order and exactly one `OrderRejected` with `reasonCode = "INVALID_TOTAL"`.
5. Try replacing `compareTo(…) == 0` with `equals(…)` when comparing `125000.0` against `125000.00`; explain why the result differs.

**Completion criteria:** Learners actively select the right event type, write a predicate with a correlation key, and choose an appropriate count assertion. Tests must fail on missing events, wrong payloads, or duplicate publishing. When these tests run via `mvn test` or `./gradlew test` in CI, they help prevent regressions in event contracts between modules.

## 9. Knowledge Check

**Question 1.** Does `events.ofType(OrderSubmitted.class)` guarantee that all returned events belong to the same order?

**Answer:** No. That query only narrows down by type; you need `matching(…)` on `orderId` to select the right order.

**Question 2.** In a test, two events have the same `orderId` due to duplicate publishing. Which assertion can catch this?

**Answer:** `assertThat(events.ofType(OrderSubmitted.class).matching(e -> id.equals(e.orderId()))).hasSize(1)` will fail because two matching events exist. `isNotEmpty()` would still pass.

**Question 3.** Why should `allSatisfy` be paired with a count assertion when one event is required?

**Answer:** On an empty set, no element violates `allSatisfy`'s condition; there must be an assertion that the event exists.

**Question 4.** Does an event appearing in `PublishedEvents` mean that `@TransactionalEventListener(AFTER_COMMIT)` has completed?

**Answer:** No. Publishing and post-commit listener processing are two separate points in time. Use `Scenario` or check integration outcomes at the appropriate point.

## Conclusion

In Spring Modulith testing, `ofType(…)` answers **"which kinds of events were published?"**, while `matching(…)` answers **"among that kind, which events match the specific business condition?"**. Add `hasSize(1)`, `isEmpty()`, and payload assertions to turn queries into clear contract verification. Combining them with architectural verification via `ApplicationModules.verify()` and integration tests when needed lets CI quality gates cover both inter-module dependencies and event-publishing behavior.

## References

- [Spring Modulith Reference — Testing application modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with application events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith API — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Modulith API — PublishedEvents.TypedPublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.TypedPublishedEvents.html)
