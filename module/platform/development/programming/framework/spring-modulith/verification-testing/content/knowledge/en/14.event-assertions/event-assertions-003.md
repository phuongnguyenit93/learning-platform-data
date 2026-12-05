# Verifying Publication Count

## Learning Objectives

In the **Event assertions** chapter of the **Spring Modulith Verification & Testing** track, this lesson shows how to verify **how many times a domain event is published** when the application performs an action. This is an important verification for the communication contract between application modules: completing a business operation without publishing an event, or publishing an event twice, can both cause errors in consuming modules.

After this lesson, you can:

- Distinguish three contracts: **not published (0)**, **published exactly once (1)**, and **published exactly N times**.
- Use `PublishedEvents` in an `@ApplicationModuleTest` to count published events by type and by business correlation key.
- Write AssertJ assertions to detect missing or duplicate events.
- Choose the right counting scope when a test triggers multiple transactions or multiple event types.
- Distinguish **number of published events** from **listener invocation/processing count**, **records in the Event Publication Registry**, and committed database results.
- Include publication count tests in CI quality gates alongside Spring Modulith architectural checks.

## 1. Why Verify Event Publication Counts?

Suppose the `payments` module processes a payment and then publishes `PaymentAccepted`. The `invoicing`, `notifications`, or `shipping` modules may listen for this event. There are at least three kinds of bugs to catch:

| Scenario | Expectation | Dangerous deviation |
| --- | --- | --- |
| Valid payment is accepted | Publish **1** `PaymentAccepted` for the transaction | Publish **0**: other modules are never notified |
| Invalid payment request is rejected | Publish **0** `PaymentAccepted` | Publish **1**: downstream assumes the transaction succeeded |
| Process two independent payments | Publish **2** `PaymentAccepted`, one per transaction | Publish **1**: one event lost; publish **3**: possible duplicate |

An assertion that only checks "an event exists" is not enough to protect a "published exactly once" requirement. For example, `isNotEmpty()` still passes if the same event is published twice. Therefore, when designing a test, determine **which event type to count**, **which operation it belongs to**, and **what the expected count is**.

> In this lesson, **publication** means the act of business code publishing a Spring application event via `ApplicationEventPublisher.publishEvent(…)`. It does not assert that an external system has received the event exactly once.

## 2. Counting Tool: PublishedEvents with AssertJ

The `org.springframework.modulith.test` library provides `PublishedEvents` to observe Spring application events published in a test. In an `@ApplicationModuleTest` class, you can receive this object as a JUnit method parameter:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class PublicationCountTests {

    @Test
    void sample(PublishedEvents events) {
        // Trigger business logic, then inspect events.
    }
}
```

After invoking business code, `events.ofType(PaymentAccepted.class)` retrieves events of type `PaymentAccepted`. The result is a `PublishedEvents.TypedPublishedEvents<PaymentAccepted>`, which can be used as an `Iterable` in AssertJ assertions:

```java
// No events of this type:
assertThat(events.ofType(PaymentAccepted.class)).isEmpty();

// Exactly one event of this type:
assertThat(events.ofType(PaymentAccepted.class)).hasSize(1);

// Exactly two events of this type:
assertThat(events.ofType(PaymentAccepted.class)).hasSize(2);
```

This snippet assumes `import static org.assertj.core.api.Assertions.assertThat;` and that `PaymentAccepted` is already declared. These are checks on **the number of observed objects** in the returned collection; `PublishedEvents` does not require calling a separate `countPublications()` method.

### 2.1. Counting by Event Type

```java
var allAccepted = events.ofType(PaymentAccepted.class);
assertThat(allAccepted).hasSize(2);
```

This assertion means: within the test scope, there are exactly **two events of type `PaymentAccepted`**. It does not assert that both events correspond to the expected transactions.

### 2.2. Counting by Type **and** Correlation Key

```java
UUID paymentId = UUID.randomUUID();

var acceptedForPayment = events.ofType(PaymentAccepted.class)
        .matching(event -> paymentId.equals(event.paymentId()));

assertThat(acceptedForPayment).hasSize(1);
```

The `matching(…)` predicate filters further by `paymentId`. The count result now means: there is exactly **one `PaymentAccepted` for this payment ID**. The correlation key could be `orderId`, `invoiceId`, `paymentId`, or another stable identifier.

In a test method with multiple actions, counting by ID prevents confusing transaction A's event with transaction B's event. Even in a simple test calling a single operation, specifying the correlation key is still good practice when the payload matters.

### 2.3. Counting Scope Diagram

```mermaid
flowchart TD
    A["Spring application events captured in test"] --> B["ofType(PaymentAccepted.class)"]
    B --> C["All published PaymentAccepted events"]
    C --> D{"matching: paymentId == targetId?"}
    D -->|True| E["Events for the transaction under verification"]
    D -->|False| F["Other events: excluded from result"]
    E --> G["AssertJ: isEmpty / hasSize(1) / hasSize(N)"]
```

In this diagram, `ofType` restricts the **Java type**, while `matching` restricts the **business meaning**. The count assertion sits at the end of the chain to assert the specific contract.

## 3. Practical Example: PaymentAccepted Published Exactly Once

Suppose an e-commerce application uses Java 17+, Spring Boot, and Spring Modulith. The `payments` module is responsible for accepting payments and publishing events, while an invoicing module can receive the event via a listener. To focus on publication counts, the demo service does not yet persist to a database; in a real project, add separate repository and transaction tests.

### 3.1. Declaring the Domain Event

File `src/main/java/com/example/shop/payments/PaymentAccepted.java`:

```java
package com.example.shop.payments;

import java.math.BigDecimal;
import java.util.UUID;

public record PaymentAccepted(
        UUID paymentId,
        UUID invoiceId,
        BigDecimal amount) {
}
```

A `record` type is an immutable object that is easy to construct and inspect. Each event carries `paymentId` so tests can identify which transaction it belongs to.

### 3.2. Service Publishing the Event

File `src/main/java/com/example/shop/payments/PaymentService.java`:

```java
package com.example.shop.payments;

import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class PaymentService {

    private final ApplicationEventPublisher publisher;

    public PaymentService(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void accept(
            UUID paymentId,
            UUID invoiceId,
            BigDecimal amount) {

        if (amount.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Amount must be greater than zero");
        }

        // One successful call corresponds to one domain event.
        publisher.publishEvent(
                new PaymentAccepted(paymentId, invoiceId, amount));
    }
}
```

Rules of the demo:

- `amount > 0`: publish exactly one `PaymentAccepted` with the passed IDs and amount.
- `amount <= 0`: throw `IllegalArgumentException` and publish no `PaymentAccepted`.

This is the contract of **a single successful service call**. The sample code does not implement idempotency if a client repeats the same request across multiple calls; the retry case is analyzed later.

### 3.3. Three Tests for 0, 1, and N Publications

Place the following class at `src/test/java/com/example/shop/payments/PaymentPublicationTests.java`:

```java
package com.example.shop.payments;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class PaymentPublicationTests {

    @Autowired
    PaymentService paymentService;

    @Test
    void publishesExactlyOnceForAcceptedPayment(PublishedEvents events) {
        UUID paymentId = UUID.randomUUID();
        UUID invoiceId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("250000.00");

        // When
        paymentService.accept(paymentId, invoiceId, amount);

        // Then: exactly one event for the transaction under test.
        var forPayment = events.ofType(PaymentAccepted.class)
                .matching(event ->
                        paymentId.equals(event.paymentId()));

        assertThat(forPayment)
                .hasSize(1)
                .allSatisfy(event -> {
                    assertThat(event.invoiceId()).isEqualTo(invoiceId);
                    assertThat(event.amount())
                            .isEqualByComparingTo(amount);
                });
    }

    @Test
    void publishesNothingWhenPaymentIsInvalid(PublishedEvents events) {
        UUID paymentId = UUID.randomUUID();
        UUID invoiceId = UUID.randomUUID();

        assertThatThrownBy(() ->
                paymentService.accept(paymentId, invoiceId, BigDecimal.ZERO))
                .isInstanceOf(IllegalArgumentException.class);

        var forPayment = events.ofType(PaymentAccepted.class)
                .matching(event ->
                        paymentId.equals(event.paymentId()));

        assertThat(forPayment).isEmpty();
    }

    @Test
    void publishesTwiceForTwoDifferentPayments(PublishedEvents events) {
        UUID firstPaymentId = UUID.randomUUID();
        UUID secondPaymentId = UUID.randomUUID();
        UUID invoiceId = UUID.randomUUID();

        paymentService.accept(
                firstPaymentId, invoiceId, new BigDecimal("150000"));
        paymentService.accept(
                secondPaymentId, invoiceId, new BigDecimal("350000"));

        var allAccepted = events.ofType(PaymentAccepted.class);
        var first = allAccepted.matching(event ->
                firstPaymentId.equals(event.paymentId()));
        var second = allAccepted.matching(event ->
                secondPaymentId.equals(event.paymentId()));

        assertThat(allAccepted).hasSize(2);
        assertThat(first).hasSize(1);
        assertThat(second).hasSize(1);
    }
}
```

The tests illustrate three different semantics:

1. **Exactly 1:** a successful payment has exactly one event carrying the `paymentId` under test and the right payload.
2. **Exactly 0:** the error branch must not publish `PaymentAccepted` for the rejected payment.
3. **Exactly N:** with two independent accept operations, the total `PaymentAccepted` count is 2, and each transaction has exactly one event.

In the third test, checking only that the total equals 2 is not enough. A bug could publish two events for `firstPaymentId` and none for `secondPaymentId`; the total would still be 2. Two per-ID `hasSize(1)` assertions close this gap.

> When using `@ApplicationModuleTest`, test the count of events captured from actions triggered by the test itself. Avoid turning `PublishedEvents` into a static shared variable across tests or making tests depend on execution order.

## 4. Detecting Duplicate Publishing Bugs

Suppose a developer accidentally edits the success branch of `PaymentService.accept(…)` to:

```java
var event = new PaymentAccepted(paymentId, invoiceId, amount);
publisher.publishEvent(event);
publisher.publishEvent(event); // Bug: duplicate publish for the same business operation.
```

Then:

```java
var forPayment = events.ofType(PaymentAccepted.class)
        .matching(event -> paymentId.equals(event.paymentId()));

assertThat(forPayment).isNotEmpty();  // Still passes because an event was found.
assertThat(forPayment).hasSize(1);    // Fails because 2 events were found.
```

The test using `hasSize(1)` catches the bug that `isNotEmpty()` misses. This is why count assertions must be written explicitly when "exactly once" is required.

Beyond calling `publishEvent` twice, duplicate publishing can also stem from:

- Two logic branches both publishing the same event type for one operation.
- An operation being invoked repeatedly due to control flow or retries.
- Code attempting to publish an event at both the domain layer and the application service layer without a clear ownership convention.

To pinpoint the source of the bug, place the assertion in the smallest test covering the publishing service, then inspect the call paths and publishing conditions. Do not adjust the expected count arbitrarily just to make a test pass.

## 5. Choosing the Right Scope: Checking All Events or Just One Transaction?

A real application has many event types, multiple actions in a single test, and events of the same type with different IDs. Thus, the statement "there must be exactly one publication" always needs a clearly defined **counting target**.

| Assertion | Verified scope | What cannot be concluded |
| --- | --- | --- |
| `assertThat(events.ofType(PaymentAccepted.class)).hasSize(1)` | Exactly one `PaymentAccepted` in total in the observed set | Whether the payload matches the expected transaction |
| `assertThat(events.ofType(PaymentAccepted.class).matching(e -> id.equals(e.paymentId()))).hasSize(1)` | Exactly one `PaymentAccepted` with `paymentId == id` | Whether `PaymentAccepted` exists for other IDs |
| `assertThat(events.ofType(PaymentAccepted.class)).isEmpty()` | No `PaymentAccepted` observed | Events of other types may still exist |
| `assertThat(events.ofType(PaymentAccepted.class).matching(e -> id.equals(e.paymentId()))).isEmpty()` | No `PaymentAccepted` observed for the selected ID | Events of the same type for other IDs may still exist |

If the contract is "one payment acceptance may **only** publish one `PaymentAccepted`, regardless of ID", check **both** the total count and the content:

```java
var allAccepted = events.ofType(PaymentAccepted.class);
var forPayment = allAccepted.matching(event ->
        paymentId.equals(event.paymentId()));

assertThat(allAccepted).hasSize(1);
assertThat(forPayment).hasSize(1);
```

If a test intentionally processes multiple payments, combine the total count with per-`paymentId` counts to avoid missing or duplicate events. Never implicitly assume a test observes only one domain event when it executes multiple actions.

### 5.1. Avoiding False Positives with Property-Only Assertions

For example:

```java
assertThat(events.ofType(PaymentAccepted.class))
        .allSatisfy(event ->
                assertThat(event.amount()).isPositive());
```

`allSatisfy` can pass when the event set is empty, because no element violates the condition. If the contract requires an event to exist, add `hasSize(1)` or `isNotEmpty()`:

```java
assertThat(events.ofType(PaymentAccepted.class))
        .hasSize(1)
        .allSatisfy(event ->
                assertThat(event.amount()).isPositive());
```

The key point is **check the count first**, then check the content of each event. A payload assertion alone does not establish a cardinality guarantee.

### 5.2. Should You Rely on Event Order?

Normally, publication contract tests should tie expectations to `paymentId` and count rather than expecting an event at the first/second position in a collection. With asynchronous listeners or multiple publishers, observation order can vary and does not reflect the business contract. When ordering is a true requirement, design an explicit ordering contract and test the execution mechanism accordingly.

## 6. Publication Count, Listener Count, and Event Publication Registry

The term *publication* can be confusing because Spring Modulith has both **Spring event publishing** and **tracking publications that need to be processed by listeners**. They are related but not identical.

```mermaid
flowchart LR
    A["PaymentService"] -->|"publishEvent(event)"| B["Spring event mechanism"]
    B --> C["PublishedEvents in test"]
    B --> D["Listener A"]
    B --> E["Listener B"]
    D --> F["Side effect A / processing state"]
    E --> G["Side effect B / processing state"]
    B -.->|"With registry and matching listener"| H["Event Publication Registry"]
```

| Concept | What needs to be verified? | Appropriate testing approach |
| --- | --- | --- |
| **Events published in test** | Service invokes the event-publishing flow 0/1/N times per contract | `PublishedEvents`, `ofType`, `matching`, `hasSize` |
| **Listener executions** | Which listener ran, whether retries or async execution occurred | Listener tests and side-effect verification |
| **Persistently tracked publications** | How the system registered/completed publications requiring processing | Check the Event Publication Registry and transactions per actual configuration |
| **Domain records in DB** | How many records the transaction successfully wrote | Repository/database integration test |

Spring Modulith supports the Event Publication Registry to track event publications associated with processing by transactional event listeners. One **domain event** can be consumed by **multiple listeners** and correspond to multiple processing tasks. Therefore, you cannot take the number of registry records and assume it equals how many times `publishEvent(…)` was called; listener configuration, transactions, and publication lifecycle all affect how registry data is recorded.

Similarly, an event captured in `PublishedEvents` **does not prove** that a listener committed successfully. A `@TransactionalEventListener(phase = AFTER_COMMIT)` listener only runs in the appropriate transaction phase; a test that rolls back a transaction may not trigger post-commit handling as in production.

**Practical rule:** Use `PublishedEvents` to count **events published by source code**, use listener tests or `Scenario` to wait for **asynchronous events/side effects**, and use database/registry tests to confirm durable state.

## 7. How Does Single Publication Differ from Exactly-Once Processing?

A `hasSize(1)` assertion only proves that a matching event was observed **once within that test scope**. It does not prove the overall system will process it exactly once under network errors, timeouts, retries, multiple instances, or queue recovery.

For example, a client sends a payment request, fails to receive a response, and resends the same `paymentId`. With the `PaymentService` illustrated above, each valid call publishes an event; two calls publish two events. This is not a bug in `PublishedEvents`, but rather because the service does not yet implement a request-level **idempotency** contract.

If the real requirement is "a `paymentId` may only be accepted once despite retries", the system needs mechanisms such as:

- A unique constraint on `paymentId` or an idempotency key in the database.
- A transaction spanning status checking, payment recording, and event publishing/registration as appropriate.
- Safe duplicate handling at the consumer if delivery infrastructure may redeliver messages.

Publication count tests can be part of that test suite, but they do not replace retry, concurrency, transaction, and listener tests.

### 7.1. What Does an Idempotency Test Need?

Suppose a production service has added a "one `paymentId` accepted only once" mechanism. The test should:

1. Call `accept(…)` the first time with `paymentId` A.
2. Call it again with the same `paymentId` A; the expectation may be returning the same result or throwing a defined business exception.
3. Verify that the captured events contain **exactly one** `PaymentAccepted` for A.
4. Verify in the database that only one payment A exists and side effects are not duplicated.

This test **does not apply directly as-is** to the demo service in section 3, because the demo intentionally omits idempotency. Making this distinction clear prevents assuming that `hasSize(1)` by itself gives production duplicate protection.

## 8. Publication Count in CI and Module Boundary Verification

The scope of the Spring Modulith Verification & Testing chapter includes both architectural boundary verification and module behavior. The two layers of protection complement each other:

**Architectural verification.** Use `ApplicationModules.verify()` to detect module dependency violations, access to unexposed APIs, or dependency cycles. This step does not check how many events a service published.

**Behavior verification.** Use `@ApplicationModuleTest` and `PublishedEvents` to detect missing events, duplicate publishing, wrong types, or wrong payloads. This test does not itself analyze the dependency graph between modules.

In a CI pipeline, include both architectural tests and `@ApplicationModuleTest` tests in the automated test step (e.g., `mvn test` or `./gradlew test`, depending on project setup). When a change accidentally adds a second `publishEvent` call, the `hasSize(1)` assertion should fail the build. This acts as a quality gate preventing communication contract regressions before code reaches higher environments.

## 9. Common Pitfalls

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| `isNotEmpty()` passes despite duplicate publishing | Assertion only proves event existence | Use `hasSize(1)` on the set filtered to the right transaction |
| `hasSize(2)` passes even though one transaction lost its event | Total is 2, but both belong to one `paymentId` | Combine total count with per-ID assertions |
| Counts events outside the business scope | Filtered only by type, not by ID | Use `matching(e -> id.equals(e.paymentId()))` |
| Test fails expecting "0" across all events | Other event types were also published in the test | Select the exact type with `ofType` and a correlation key |
| Test passes when no events were published | Only used `allSatisfy` on an empty set | Add `hasSize(1)` or `isNotEmpty()` |
| `PublishedEvents` sees event but listener has not created data | Post-commit or asynchronous processing | Use `Scenario` / integration tests waiting for side effects |
| Registry record count differs from event count | Registry tracks target listener processing lifecycle | Clarify the unit being counted: event, target listener, or durable record |
| Test affected by unintended retries | Same request invoked multiple times | Implement idempotency in business logic and test separately |

## 10. Hands-on Exercise with Verification Criteria

Using `PaymentService` and `PaymentPublicationTests`:

1. **Publish exactly once:** run `publishesExactlyOnceForAcceptedPayment`. Modify the service to publish twice, verify the test fails, then revert the bug.
2. **Publish nothing on rejection branch:** test with `BigDecimal.ZERO` and a negative amount. Prove no corresponding `PaymentAccepted` is published.
3. **Publish exactly N times:** accept three payments with three different `paymentId` values. Verify the total is 3 and each ID has exactly one event.
4. **Catch a deceptive total:** intentionally publish two events for ID A and none for ID B. Observe that `hasSize(2)` across the whole type can still pass, while the per-ID assertions must fail.
5. **Assess limitations:** explain why a test having exactly one `PaymentAccepted` does not yet prove a post-commit listener successfully wrote an invoice.

**Completion criteria:** every test intentionally fails when given missing, duplicate, or wrong-ID bugs; after reverting the bug, tests pass. Learners can state precisely "1 publication of what, in what scope" before choosing a counting assertion.

## 11. Knowledge Check

**Question 1.** Can `assertThat(events.ofType(PaymentAccepted.class)).isNotEmpty()` catch `PaymentAccepted` being published twice?

**Answer:** No. It only asserts at least one event exists. When the contract requires exactly once, use `hasSize(1)`.

**Question 2.** A test processes two payments A and B, and `hasSize(2)` on all `PaymentAccepted` events passes. Is it guaranteed each payment published one event?

**Answer:** Not yet. Both events could belong to A. Add two per-`paymentId` count checks for A and B.

**Question 3.** Why shouldn't the row count in the Event Publication Registry be treated as the number of `publishEvent(…)` calls?

**Answer:** The registry tracks publication processing for target listeners, and one event can involve multiple listeners and different completion states.

**Question 4.** A test verifies exactly one `PaymentAccepted`, yet downstream processes twice due to a retry. Is the `PublishedEvents` test wrong?

**Answer:** Not necessarily. The test only proves the number of events captured in the action under test. Duplicate handling at the consumer and retries require an idempotency contract and dedicated tests.

## Conclusion

To verify publication counts in Spring Modulith, trigger business logic in `@ApplicationModuleTest`, retrieve events with `PublishedEvents.ofType(…)`, filter by correlation key with `matching(…)`, and assert counts with AssertJ. The three core checks are `isEmpty()` for **0**, `hasSize(1)` for **exactly 1**, and `hasSize(N)` for **exactly N**. Combine total counts with per-transaction counts to avoid cases where the total is right but event distribution is wrong. Keep publication tests, listener processing tests, durable data tests, and architectural boundary checks separate so CI quality gates have clear, accurate meaning.

## References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Event Publication Registry](https://docs.spring.io/spring-modulith/reference/events.html#event-publication-registry)
- [Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Javadoc — PublishedEvents.TypedPublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.TypedPublishedEvents.html)
