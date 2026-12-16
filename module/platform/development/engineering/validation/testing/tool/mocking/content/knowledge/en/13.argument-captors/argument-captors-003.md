# capture and getValue in Interaction Verification

In the **Argument Captors** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, we practice using test doubles and Mockito to isolate dependencies in Java unit tests. When the system under test (SUT) **creates an object itself and passes it to a collaborator**, the test usually does not already hold a reference to that object. `ArgumentCaptor` records **the actual argument passed** during call verification; `capture()` marks the position to collect, and `getValue()` retrieves the collected object to write assertions.

For example: `CheckoutService` creates an `OrderConfirmed` event after the payment gateway reports success. The test needs to know whether the outgoing event has the right order ID, transaction ID, amount, and timestamp. A correct return value alone is not enough to prove the event sent to another system has the right content. This is where `ArgumentCaptor` helps.

After this lesson, you will be able to:

1. Place `captor.capture()` properly inside a `verify(...)` call and use `captor.getValue()` to inspect argument contents.
2. Understand the relationship between `capture()`, verified call count, `getValue()`, and `getAllValues()`.
3. Create a captor with `ArgumentCaptor.forClass(...)` or `@Captor` with `MockitoExtension`.
4. Choose between concrete values, `argThat`, and `ArgumentCaptor` based on the business contract.
5. Avoid common mistakes: reading `getValue()` too early, using captors unnecessarily in stubbing, checking too many details, and misunderstanding mutable references.

## 1. When do you need to capture arguments?

The **SUT** is the real logic under test. A **collaborator** is an object the SUT calls, such as a repository, gateway, or event publisher. In unit tests, a collaborator can be a mock, stub, or fake. With Mockito, a mock records calls so `verify(...)` can confirm interactions.

| Behavior to verify | Usually suitable style | Reason |
| --- | --- | --- |
| SUT sends a known string | `verify(mailer).sendWelcome("a@example.test")` | Direct comparison, simple. |
| SUT sends a `record` whose fields are all known | `verify(publisher).publish(new Event(...))` | `record` has value-based `equals`; no captor needed. |
| SUT builds a new event, test wants to inspect a few fields separately | `ArgumentCaptor<Event>` + `getValue()` | Easy to check observable data. |
| A short condition on one argument | `verify(publisher).publish(argThat(e -> ...))` | Concise predicate when you don't need to read the argument back. |
| SUT sends multiple events | `verify(..., times(n))` + `getAllValues()` | Checks the full sequence of arguments. |

A captor **is not a new kind of test double**. It is a tool for observing interactions recorded by a mock, similar to a *test spy* role. The mock is still used to isolate the publisher; the captor merely helps the test read the actual value passed to the publisher.

### Basic flow

```mermaid
flowchart LR
    A["Arrange<br/>Create real SUT and mocks"] --> B["Act<br/>SUT creates event"]
    B --> C["Mock publisher<br/>Records the call"]
    C --> D["verify(...capture())<br/>Matches call and captures argument"]
    D --> E["getValue()<br/>Retrieve captured argument"]
    E --> F["assertEquals(...)<br/>Verify contents"]
```

**Common point of confusion:** `capture()` belongs to the **Assert phase**, when the test verifies an interaction that already occurred. It does not execute SUT behavior itself. Meanwhile, `getValue()` reads the result **after** `verify(...capture())` succeeds.

## 2. Running example: capturing a successful payment event

Suppose checkout must check stock, charge payment, and publish a confirmation event. We want to verify that **the event is constructed from real transaction data**, not merely that `publish` was invoked.

Production code uses Java 17. For readability, interfaces and records are shown together; in a real project they can be placed in separate files in the same package:

```java
import java.time.Clock;
import java.time.Instant;

interface StockGateway {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    String charge(String orderId, long totalVnd);
}

interface OrderEventPublisher {
    void publish(OrderConfirmed event);
}

record OrderConfirmed(
        String orderId,
        String transactionId,
        long totalVnd,
        Instant occurredAt) {}

record CheckoutResult(String transactionId, long totalVnd) {}

final class CheckoutService {
    private final StockGateway stock;
    private final PaymentGateway payment;
    private final OrderEventPublisher publisher;
    private final Clock clock;

    CheckoutService(
            StockGateway stock,
            PaymentGateway payment,
            OrderEventPublisher publisher,
            Clock clock) {
        this.stock = stock;
        this.payment = payment;
        this.publisher = publisher;
        this.clock = clock;
    }

    CheckoutResult checkout(
            String orderId,
            String sku,
            int quantity,
            long unitPriceVnd) {
        if (orderId == null || orderId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0 || unitPriceVnd <= 0) {
            throw new IllegalArgumentException("Invalid checkout");
        }

        if (!stock.hasStock(sku, quantity)) {
            throw new IllegalStateException("Out of stock");
        }

        long total = Math.multiplyExact((long) quantity, unitPriceVnd);
        String transactionId = payment.charge(orderId, total);
        publisher.publish(new OrderConfirmed(
                orderId, transactionId, total, Instant.now(clock)));
        return new CheckoutResult(transactionId, total);
    }
}
```

In this example:

- **SUT:** The real `CheckoutService`, including input validation and payment orchestration.
- **Collaborators replaced by test doubles:** `StockGateway`, `PaymentGateway`, `OrderEventPublisher`.
- **Controllable real dependency:** `Clock.fixed(...)` makes time deterministic. No need to mock the clock.
- **Value to capture:** `OrderConfirmed`, **newly created** by the SUT, containing transaction details and timestamp.

In practice, payment fees, transactional consistency, and reliable event publishing may require database transactions, an outbox, and deduplication; this example focuses on capturing and checking arguments at the publisher boundary.

## 3. `capture()` and `getValue()` through a complete test

Assume the project has JUnit Jupiter, `mockito-core`, and `mockito-junit-jupiter`. Create `CheckoutServiceTest.java` in the same package as the types above:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    private static final Instant FIXED_TIME =
            Instant.parse("2026-08-01T12:00:00Z");

    @Mock StockGateway stock;
    @Mock PaymentGateway payment;
    @Mock OrderEventPublisher publisher;

    // MockitoExtension initializes the captor for each test.
    @Captor ArgumentCaptor<OrderConfirmed> eventCaptor;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        Clock clock = Clock.fixed(FIXED_TIME, ZoneOffset.UTC);
        sut = new CheckoutService(stock, payment, publisher, clock);
    }

    @Test
    void capturesPublishedEventAfterSuccessfulPayment() {
        // Arrange: stub the I/O ports.
        when(stock.hasStock("SKU-1", 2)).thenReturn(true);
        when(payment.charge("ORD-1", 140_000L)).thenReturn("TX-101");

        // Act: call the real SUT.
        CheckoutResult result =
                sut.checkout("ORD-1", "SKU-1", 2, 70_000L);

        // Assert: return value and charge request.
        assertEquals(new CheckoutResult("TX-101", 140_000L), result);
        verify(payment).charge("ORD-1", 140_000L);

        // Verify confirms publish was called and capture grabs the actual argument.
        verify(publisher).publish(eventCaptor.capture());

        // Only read after verify/capture succeeds.
        OrderConfirmed published = eventCaptor.getValue();
        assertEquals("ORD-1", published.orderId());
        assertEquals("TX-101", published.transactionId());
        assertEquals(140_000L, published.totalVnd());
        assertEquals(FIXED_TIME, published.occurredAt());
    }

    @Test
    void doesNotPublishEventWhenPaymentFails() {
        when(stock.hasStock("SKU-1", 2)).thenReturn(true);
        when(payment.charge("ORD-1", 140_000L))
                .thenThrow(new IllegalStateException("Payment unavailable"));

        assertThrows(
                IllegalStateException.class,
                () -> sut.checkout("ORD-1", "SKU-1", 2, 70_000L));

        // No success event to capture.
        verifyNoInteractions(publisher);
    }

    @Test
    void capturesEventsFromTwoCheckouts() {
        // Arrange
        when(stock.hasStock("SKU-1", 1)).thenReturn(true);
        when(stock.hasStock("SKU-2", 2)).thenReturn(true);
        when(payment.charge("ORD-1", 70_000L)).thenReturn("TX-101");
        when(payment.charge("ORD-2", 140_000L)).thenReturn("TX-102");

        // Act
        sut.checkout("ORD-1", "SKU-1", 1, 70_000L);
        sut.checkout("ORD-2", "SKU-2", 2, 70_000L);

        // Assert: publisher received exactly two matching calls.
        verify(publisher, times(2)).publish(eventCaptor.capture());

        // getAllValues returns the list of captured arguments in call order.
        List<OrderConfirmed> events = eventCaptor.getAllValues();
        assertEquals(List.of(
                new OrderConfirmed("ORD-1", "TX-101", 70_000L, FIXED_TIME),
                new OrderConfirmed("ORD-2", "TX-102", 140_000L, FIXED_TIME)
        ), events);

        // getValue returns the most recently captured argument.
        assertEquals(events.get(1), eventCaptor.getValue());
    }
}
```

### Reading the happy path step by step

1. **`@Mock`:** creates substitute collaborators; they record calls without hitting real network ports.
2. **`@Captor`:** creates `ArgumentCaptor<OrderConfirmed>` of the type to observe. `MockitoExtension` handles annotation initialization.
3. **`when(...).thenReturn(...)`:** configures responses so the SUT reaches the successful-payment branch.
4. **`sut.checkout(...)`:** runs the real logic, including creating `new OrderConfirmed(...)` and calling `publisher.publish(...)`.
5. **`verify(publisher).publish(eventCaptor.capture())`:** tells Mockito to find **exactly one** matching `publish` call while saving that call's argument.
6. **`eventCaptor.getValue()`:** retrieves the `OrderConfirmed` object passed in; assertions check its business data.

If `publisher` **is not called**, `verify` fails; the test must not try to call `getValue()` in place of verifying the interaction. If `publisher` is called twice in a test that uses bare `verify(publisher)`, default verification requires one call and fails; when two calls are the contract, use `times(2)` as in the third test.

## 4. Mechanism of `capture()` and `getValue()`

Core behavior of the methods:

| Method | Where used? | Result / meaning |
| --- | --- | --- |
| `captor.capture()` | Argument inside `verify(mock).method(captor.capture())`. | Registers an argument matcher so Mockito captures the value passed at that position during verification. |
| `captor.getValue()` | After `verify(...capture())` succeeds. | Retrieves the **most recently captured value** (when captured multiple times, the last one). |
| `captor.getAllValues()` | After capturing one or more calls. | Retrieves a list of captured values, useful when the method is called multiple times. |

For a reference-type argument like `OrderConfirmed`, `capture()` returns a placeholder value for Java syntax; it **does not immediately return the event for the test to use**. The real data is read from the captor only after Mockito processes the verify call.

### Multiple calls and `getAllValues()`

Because `getValue()` only gets the **last argument**, do not use it to conclude that **all** events are correct when the SUT may make multiple calls:

```java
// After the SUT has called publisher.publish(...) twice:
verify(publisher, times(2)).publish(eventCaptor.capture());

List<OrderConfirmed> all = eventCaptor.getAllValues();
assertEquals(2, all.size());
assertEquals("ORD-1", all.get(0).orderId());
assertEquals("ORD-2", all.get(1).orderId());

// Last event only, not representative of all:
assertEquals(all.get(1), eventCaptor.getValue());
```

This is **an excerpt from a test with two checkouts**, not a standalone test. If the goal is to verify that two distinct events were emitted without requiring order, you can compare a collection of values (when data does not duplicate) or choose an order-independent assertion. For workflows where order matters, comparing lists in order like in the full example is appropriate.

### A captor is not a content assertion

With only the line:

```java
verify(publisher).publish(eventCaptor.capture());
```

all we know is that `publish` was called once with a type-compatible argument. It **does not prove** `orderId`, `transactionId`, or `totalVnd` is right. You must add `assertEquals`, `assertTrue`, or another check on `getValue()`.

## 5. Two ways to create an ArgumentCaptor

### Way 1 — Create directly with `forClass`

In tests without annotations, you can create the captor right before verification:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<OrderConfirmed> captor =
        ArgumentCaptor.forClass(OrderConfirmed.class);
verify(publisher).publish(captor.capture());
OrderConfirmed event = captor.getValue();
assertEquals("ORD-1", event.orderId());
```

This code goes **inside the test method**, after the SUT has run and the publisher has received an event. This style needs minimal setup and is easy to follow when only one captor is needed in one test case.

### Way 2 — Declare `@Captor`

```java
@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock OrderEventPublisher publisher;
    @Captor ArgumentCaptor<OrderConfirmed> eventCaptor;
    // ...
}
```

`@Captor` is convenient if multiple tests in the same class use the captor, or if the generic type is long. The annotation must be initialized, for example by `MockitoExtension`. Without the extension or equivalent Mockito initialization, the captor field may stay `null`. Do not combine `@Captor` with redundant manual creation.

**With generics:** `ArgumentCaptor<List<String>>` can be declared via `@Captor` to avoid awkward casts when using `forClass(List.class)`. However, at runtime Java has type erasure: the captor does not itself prove that every element in the list has the right type or content; the test still needs to assert concrete data.

## 6. When to use a captor vs. `eq` or `argThat`?

A good test verifies a **meaningful contract**. Not every call needs an `ArgumentCaptor`.

| Scenario | Recommended style | Why |
| --- | --- | --- |
| Sending a known email string | `verify(mailer).send("a@example.test")` | Simple value; a captor is verbose. |
| Sending an `OrderConfirmed` with all fields known upfront | `verify(publisher).publish(new OrderConfirmed(...))` | `record` compares by value. |
| SUT builds an event with multiple fields needing separate checks | `capture()` + `getValue()` | Detailed assertions, easy to read and produces specific error messages. |
| Only a short predicate is needed | `argThat(e -> e != null && e.totalVnd() > 0)` | No need to declare a captor variable. |
| Multiple events or multiple related arguments | `capture()` + `getAllValues()` / multiple captors | Captures enough data to verify order and relationships. |

If all fields are deterministic as in this lesson, you can write:

```java
verify(publisher).publish(new OrderConfirmed(
        "ORD-1", "TX-101", 140_000L, FIXED_TIME));
```

The syntax is concise and protects the exact contents. Using a captor is more meaningful when the test needs to clearly express "the transaction ID came from the payment gateway response" or "the timestamp came from the injected clock" with separate assertions.

**Overly broad matchers weaken tests:** `verify(publisher).publish(any(OrderConfirmed.class))` only confirms an event of the right type was passed; it will not catch the wrong order, wrong amount, or wrong transaction ID. If those fields belong to the contract, check them specifically using values, `argThat`, or a captor.

## 7. Captor with multiple arguments and matcher rules

Suppose an interface has `audit.record(String orderId, OrderConfirmed event)`. If you capture the second argument, because a matcher is used in the Mockito call, **the first argument must also use a matcher**:

```java
import static org.mockito.ArgumentMatchers.eq;

ArgumentCaptor<OrderConfirmed> captor =
        ArgumentCaptor.forClass(OrderConfirmed.class);

// RIGHT: both arguments use matchers.
verify(audit).record(eq("ORD-1"), captor.capture());
assertEquals("TX-101", captor.getValue().transactionId());

// WRONG: mixing a literal with a matcher in the same call.
// verify(audit).record("ORD-1", captor.capture());
```

This example assumes `audit` is a mock previously called by the SUT with signature `record(String, OrderConfirmed)`; it illustrates Mockito's rule, not a continuation of the `CheckoutService` defined above.

When you need to check the **relationship between two parameters**, create two captors matching their respective types:

```java
// Assume gateway.report(int quantity, long amountVnd)
// was called once by the SUT.
ArgumentCaptor<Integer> countCaptor =
        ArgumentCaptor.forClass(Integer.class);
ArgumentCaptor<Long> amountCaptor =
        ArgumentCaptor.forClass(Long.class);

verify(gateway).report(countCaptor.capture(), amountCaptor.capture());
int quantity = countCaptor.getValue();
long amountVnd = amountCaptor.getValue();
assertEquals(quantity * 70_000L, amountVnd);
```

This snippet illustrates comparing actual data **across two parameter positions**. When the exact values are known, `verify(gateway).report(2, 140_000L)` is clearer and shorter.

## 8. Common mistakes when using `capture` and `getValue`

### 8.1. Calling `getValue()` before capturing

```java
ArgumentCaptor<OrderConfirmed> captor =
        ArgumentCaptor.forClass(OrderConfirmed.class);

// WRONG: no successful verify(... captor.capture()) call yet.
// OrderConfirmed event = captor.getValue();

verify(publisher).publish(captor.capture());
OrderConfirmed event = captor.getValue(); // RIGHT
```

When no value has been captured yet, `getValue()` has no valid data to return and will throw an exception provided by Mockito. Always verify the call first before reading the data.

### 8.2. Capturing during stubbing when the goal is checking output data

Mockito may allow a captor in certain stubbing situations, but the recommended usage is **capturing in verification**:

```java
// Arrange: stub the required response.
when(payment.charge("ORD-1", 140_000L)).thenReturn("TX-101");

// Act:
sut.checkout("ORD-1", "SKU-1", 2, 70_000L);

// Assert: capture in verify, then inspect contents.
verify(publisher).publish(eventCaptor.capture());
assertEquals("TX-101", eventCaptor.getValue().transactionId());
```

This snippet assumes `stock.hasStock("SKU-1", 2)` was stubbed to return `true` so the SUT reaches payment. Putting the captor in Assert ensures failures are reported in the right place: if `publisher` is not called, `verify` fails clearly rather than leaving the test with confusing missing data.

### 8.3. Not distinguishing one call from multiple calls

`verify(publisher).publish(captor.capture())` defaults to expecting one matching call. When two events are valid behavior, use `times(2)` and `getAllValues()`. `getValue()` only returns the last value, so checking only it can miss bugs in earlier events.

Conversely, do not use `times(2)` merely because the current implementation splits work into two steps. The expected event count must be determined by the business contract.

### 8.4. Mistaking a captured mutable object for a call-time snapshot

A captor stores a **reference to the argument** passed, without automatically making an immutable copy (*snapshot*) at call time. If the SUT passes an `ArrayList` and then modifies it after the call, the value observed through the captor may reflect the **state after modification**, not the initial state at call time.

Therefore, prefer immutable data types (`record` with immutable components, immutable DTOs) at event boundaries. If the contract must prove an exact snapshot at emission time, design a publisher/fake that copies data immediately upon invocation, or use immutable event objects.

### 8.5. Capturing too many non-contract details

An event may carry a trace ID, technical timestamp, metadata, or internal field ordering. Tests should not assert every field just because a captor exposes them. Verify meaningful properties: right order, right transaction, right amount; only check timestamps when a business rule requires it.

### 8.6. Using a captor to prove external side effects completed

`verify(publisher).publish(captor.capture())` proves the SUT **asked** the publisher to handle the right argument. It does not prove the broker delivered the event, a consumer processed it, or a database committed. Those guarantees require integration tests or contract tests at real system boundaries.

## 9. Practice: expanding assertions without making tests brittle

When writing an interaction test, ask sequentially:

1. **What is the contract?** For example: "After successful payment, publish one event with the right transaction ID and amount."
2. **Who is the real SUT, and which collaborator needs mocking?** `CheckoutService` is the SUT; `OrderEventPublisher` is the mock.
3. **Are the values known upfront and directly comparable?** If yes, `verify` with a concrete object may be enough.
4. **Do we need to inspect contents created by the SUT?** Use `ArgumentCaptor` and `capture` inside `verify`.
5. **Is the call count right?** Verified count must follow the contract, not mechanically count internal steps.
6. **Have the important data fields been asserted?** Call `getValue` or `getAllValues` and check the relevant fields.
7. **If we refactor how the event is built while keeping the outcome right, will the test still pass?** Avoid coupling to specific helpers, constructors, or irrelevant metadata.

## 10. Self-check exercises

**Exercise 1.** The SUT calls `publisher.publish(new OrderConfirmed(...))` once. Write the verify snippet to retrieve the actual event and check `orderId()`.

**Hint:**

```java
ArgumentCaptor<OrderConfirmed> captor =
        ArgumentCaptor.forClass(OrderConfirmed.class);
verify(publisher).publish(captor.capture());
assertEquals("ORD-1", captor.getValue().orderId());
```

**Exercise 2.** A test calls `captor.getValue()` immediately after creating the captor, before running the SUT. Where is the issue?

**Answer:** No argument has been captured yet. You must run the SUT, verify the call with `verify(... captor.capture())`, and then call `getValue()`.

**Exercise 3.** Publisher was called three times. What does `getValue()` return, and how do you inspect all three values?

**Answer:** Once three calls are verified and captured (e.g., `verify(publisher, times(3)).publish(captor.capture())`), `getValue()` returns the last argument. Use `getAllValues()` to inspect the list of all three.

**Exercise 4.** An `OrderConfirmed` record has all fields predetermined and value-based `equals`. Must you use a captor?

**Answer:** No. `verify(publisher).publish(new OrderConfirmed(...))` can be clearer. A captor is helpful when you need to inspect individual fields or compare relationships among data generated by the SUT.

**Exercise 5.** Why is `verify(audit).record("ORD-1", captor.capture())` invalid under Mockito's matcher rules?

**Answer:** The call mixes a literal with a matcher. Use `verify(audit).record(eq("ORD-1"), captor.capture())`.

**Exercise 6.** The SUT passes a mutable `List` to the publisher and then adds an element after sending. Does the captor guarantee seeing the list as it was at call time?

**Answer:** No. The captor holds a reference to the same object; if it is mutated, data observed later may change. Use immutable data or a fake that stores a copy upon invocation if you must prove a snapshot.

## Key takeaways

**`capture()` collects the actual argument of a `verify`-ed call; `getValue()` reads the most recently captured argument; `getAllValues()` lets you inspect multiple arguments.** Place captors in the Assert phase, verify the right interaction count, and check fields belonging to the business contract. When values are simple or directly comparable, skip the captor. Intentional use of `ArgumentCaptor` helps Mockito unit tests catch bad outgoing data while staying resilient to refactoring.
