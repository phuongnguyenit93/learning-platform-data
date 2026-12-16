# Initializing `ArgumentCaptor` and `@Captor`

## Learning objectives

In Java unit tests with Mockito, there are cases where we not only want to know **that a method was called**, but also want to observe **which object was passed into that call**. In particular, if the argument is created internally inside the class under test (SUT), the test does not already hold a reference to inspect individual fields. `ArgumentCaptor<T>` retrieves the argument that the mock received during **verification**.

In the **Argument Captors** chapter of the test doubles and Mockito practice module, you will learn how to:

- Initialize a captor using `ArgumentCaptor.forClass(...)` or the `@Captor` annotation.
- Understand why `@Captor` requires Mockito initialization, such as via JUnit 5's `MockitoExtension`.
- Use `capture()` with `verify(...)`, then read `getValue()` or `getAllValues()`.
- Declare captors for generic types like `List<PaymentEvent>` and understand **type erasure** limitations.
- Properly combine captors with `eq(...)`, `times(...)`, and BDD `then(mock).should()` syntax.
- Choose a captor when observing arguments is genuinely needed, rather than coupling tests to every implementation detail.

## 1. What problem does a captor solve?

Suppose after recording a payment, a service must send an event to an event-publishing gateway. In production code, the service constructs a `PaymentEvent` and passes it to `EventPublisher`:

```java
record PaymentEvent(String orderId, long amount, String status) {}

interface EventPublisher {
    void publish(String topic, PaymentEvent event);
}

final class PaymentEventService {
    private final EventPublisher publisher;

    PaymentEventService(EventPublisher publisher) {
        this.publisher = publisher;
    }

    void recordPaid(String orderId, long amount) {
        if (orderId == null || orderId.isBlank() || amount <= 0) {
            throw new IllegalArgumentException("Invalid payment");
        }

        PaymentEvent event = new PaymentEvent(orderId, amount, "PAID");
        publisher.publish("payments", event);
    }
}
```

We want to verify:

1. The service calls the right topic `"payments"`.
2. The event contains the right `orderId`, `amount`, and status `"PAID"`.
3. The test **does not** send an event to a real message broker.

Therefore `PaymentEventService` must be a **real object**, while `EventPublisher` is a **mock**. A captor is used to inspect the data the service passed to the mock.

```mermaid
flowchart LR
    T["JUnit test"] --> S["PaymentEventService (real SUT)"]
    S -->|"publish(topic, event)"| M["EventPublisher (Mockito mock)"]
    T -->|"verify(..., captor.capture())"| M
    M --> C["ArgumentCaptor holds event argument"]
    C --> A["Test asserts properties"]
```

**Distinguish roles:** `@Mock` creates a test double for a dependency; `ArgumentCaptor` **neither replaces a dependency nor creates business data**. It only records the actual argument when Mockito verifies a call.

## 2. First approach: `ArgumentCaptor.forClass(...)`

This is an explicit initialization style, well-suited to a small test or when only one captor is used:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

class PaymentEventCaptorWithFactoryTest {
    @Test
    void capturesEventCreatedInsideService() {
        // Arrange: mock the dependency, use the real SUT.
        EventPublisher publisher = mock(EventPublisher.class);
        PaymentEventService service = new PaymentEventService(publisher);
        ArgumentCaptor<PaymentEvent> eventCaptor =
            ArgumentCaptor.forClass(PaymentEvent.class);

        // Act.
        service.recordPaid("ORD-42", 150_000L);

        // Assert: capture() is a matcher inside the verify call.
        verify(publisher).publish(
            eq("payments"),
            eventCaptor.capture()
        );

        PaymentEvent captured = eventCaptor.getValue();
        assertEquals("ORD-42", captured.orderId());
        assertEquals(150_000L, captured.amount());
        assertEquals("PAID", captured.status());
    }
}
```

Read the test in order:

- `ArgumentCaptor.forClass(PaymentEvent.class)` creates a captor for an argument of type `PaymentEvent`; no annotation or special extension is needed to **initialize the captor** this way.
- `service.recordPaid(...)` is the action that executes the business logic under test.
- `verify(publisher).publish(...)` looks for the call that occurred. When a matching call is found, `eventCaptor.capture()` captures the second argument.
- `eventCaptor.getValue()` reads back the captured object so the test can check its properties.

**Why is `eq("payments")` required?** `capture()` is a Mockito argument matcher. When one argument in the same `verify` call uses a matcher, the remaining arguments must also use matchers, such as `eq(...)`. Writing `verify(publisher).publish("payments", eventCaptor.capture())` can throw `InvalidUseOfMatchersException`.

> `getValue()` does not re-run `publish`, does not read events from a broker, and does not itself prove that publishing succeeded externally. It only returns the argument that the **mock recorded**.

## 3. Second approach: `@Captor` with `MockitoExtension`

Instead of creating a captor inside each test method, you can declare a field:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PaymentEventCaptorWithAnnotationTest {
    @Mock EventPublisher publisher;
    @Captor ArgumentCaptor<PaymentEvent> eventCaptor;

    @Test
    void capturesEventUsingAnnotatedField() {
        PaymentEventService service = new PaymentEventService(publisher);

        service.recordPaid("ORD-42", 150_000L);

        verify(publisher).publish(eq("payments"), eventCaptor.capture());
        assertEquals(
            new PaymentEvent("ORD-42", 150_000L, "PAID"),
            eventCaptor.getValue()
        );
    }
}
```

`@Captor` belongs to package `org.mockito.Captor`, while `ArgumentCaptor` is the generic type `org.mockito.ArgumentCaptor`. The annotation marks the field **for Mockito to instantiate and assign a captor to**, rather than initializing automatically when Java instantiates the test class.

In the example above, JUnit 5's `@ExtendWith(MockitoExtension.class)` triggers Mockito to initialize both `@Mock` and `@Captor`. The project needs compatible **JUnit Jupiter**, **Mockito Core**, and **`mockito-junit-jupiter`** libraries. If using another test framework, choose the corresponding annotation-initialization mechanism.

**Common pitfall:**

```java
// Declaring the field only, without MockitoExtension
// or an equivalent annotation-initialization mechanism:
@Captor ArgumentCaptor<PaymentEvent> eventCaptor;

// eventCaptor may still be null, and calling capture() throws NPE.
```

With JUnit 5, prefer `MockitoExtension`; do not additionally call `MockitoAnnotations.openMocks(this)` in the same test just to re-initialize fields already handled by the extension. If you intentionally use `openMocks` where no extension is available, manage the returned `AutoCloseable` according to the test lifecycle.

## 4. Quick comparison of the two initialization approaches

| Criterion | `ArgumentCaptor.forClass(...)` | `@Captor` |
|---|---|---|
| Where created | Usually right inside a test | Field of the test class |
| Needs annotation processing enabled? | **No** for the captor | **Yes** |
| Simple types like `PaymentEvent` | Explicit, direct | Clean if shared across multiple tests |
| Generic types like `List<PaymentEvent>` | Limited by `List.class` and type erasure | **More convenient** due to generic field declaration |
| When to choose | Small tests, few captors; want inline setup visible | Tests using `@Mock`/`MockitoExtension`, or generic captors |
| `capture/getValue` behavior | Identical | Identical |

**Neither approach yields "better verification" simply by how it is initialized.** Test quality depends on whether the captor catches the right call and whether the assertions verify the right business contract.

## 5. Initializing a captor for generic types

Suppose a service converts a list of transactions into a list of events and publishes them as a batch:

```java
import java.util.List;

interface BatchEventPublisher {
    void publishAll(String topic, List<PaymentEvent> events);
}

final class BatchPaymentService {
    private final BatchEventPublisher publisher;

    BatchPaymentService(BatchEventPublisher publisher) {
        this.publisher = publisher;
    }

    void recordPaidBatch(List<String> orderIds) {
        List<PaymentEvent> events = orderIds.stream()
            .map(id -> new PaymentEvent(id, 100L, "PAID"))
            .toList();
        publisher.publishAll("payments", events);
    }
}
```

With `List<PaymentEvent>`, Java **does not have** `List<PaymentEvent>.class` syntax. Using the annotation is more convenient because the generic type is written directly on the field:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class BatchPaymentServiceCaptorTest {
    @Mock BatchEventPublisher publisher;
    @Captor ArgumentCaptor<List<PaymentEvent>> eventsCaptor;

    @Test
    void capturesListProducedByService() {
        BatchPaymentService service = new BatchPaymentService(publisher);

        service.recordPaidBatch(List.of("ORD-1", "ORD-2"));

        verify(publisher).publishAll(
            eq("payments"),
            eventsCaptor.capture()
        );
        assertEquals(
            List.of(
                new PaymentEvent("ORD-1", 100L, "PAID"),
                new PaymentEvent("ORD-2", 100L, "PAID")
            ),
            eventsCaptor.getValue()
        );
    }
}
```

`@Captor ArgumentCaptor<List<PaymentEvent>>` avoids forcing the author to cast from `ArgumentCaptor<List>` to a specific generic captor. However, distinguish clearly:

- **The field's generic type information** lets the compiler and reader know the test intends to capture `List<PaymentEvent>`.
- Due to **type erasure**, the captor does not automatically iterate over every element to ensure all are `PaymentEvent` at runtime; it is the assertion on the list's contents that verifies the business rule.
- Knowing only `List.class`, `ArgumentCaptor.forClass(List.class)` creates a captor for the raw `List` type. Do not use unsafe casts merely to silence compiler warnings; `@Captor` is cleaner in tests with generics.

## 6. `capture()`, `getValue()`, and `getAllValues()`

Remember the three operations with distinct responsibilities:

| Method | When used | Meaning |
|---|---|---|
| `capture()` | **Inside `verify`** or `then(mock).should()` | Registers a matcher to capture the argument of the verified call |
| `getValue()` | **After verification succeeds** | Returns the most recently captured argument |
| `getAllValues()` | **After verification succeeds** | Returns all captured arguments; useful when multiple matching calls occurred |

Example where a service is called twice in the same test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

class MultiplePaymentEventsTest {
    @Test
    void capturesEveryMatchingInvocationInOrder() {
        EventPublisher publisher = mock(EventPublisher.class);
        PaymentEventService service = new PaymentEventService(publisher);
        ArgumentCaptor<PaymentEvent> captor =
            ArgumentCaptor.forClass(PaymentEvent.class);

        service.recordPaid("ORD-1", 100L);
        service.recordPaid("ORD-2", 200L);

        verify(publisher, times(2)).publish(eq("payments"), captor.capture());

        assertEquals(
            List.of(
                new PaymentEvent("ORD-1", 100L, "PAID"),
                new PaymentEvent("ORD-2", 200L, "PAID")
            ),
            captor.getAllValues()
        );
        assertEquals(
            new PaymentEvent("ORD-2", 200L, "PAID"),
            captor.getValue() // The last value.
        );
    }
}
```

`verify(..., times(2))` checks for **exact two calls matching the verification expression**, while the captor receives both arguments in their corresponding order. A captured argument may be a mutable object; the captor holds a **reference**, not an automatically frozen copy of that object. If the SUT mutates the object after passing it to the mock, the test may see the mutated state. Prefer immutable value objects/records for events and DTOs where design permits.

**What if there is no matching call?** `verify(...)` will fail; do not call `getValue()` as a substitute for verifying that a call happened. When the captor has not stored any value, `getValue()` has no valid argument to return and Mockito will throw an error.

## 7. `@Captor` combined with BDD `then(mock).should()`

Learners familiar with the **Given – When – Then** style can keep the captor unchanged and only adjust the verification phrasing:

```java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.then;

// Given: @Mock publisher and @Captor eventCaptor are already initialized.
PaymentEventService service = new PaymentEventService(publisher);

// When:
service.recordPaid("ORD-42", 150_000L);

// Then:
then(publisher).should().publish(
    eq("payments"),
    eventCaptor.capture()
);
assertEquals("PAID", eventCaptor.getValue().status());
```

`then(publisher).should().publish(...)` serves the same purpose as `verify(publisher).publish(...)`. The captor works identically with both styles. This snippet illustrates the test body and requires the imports and fixtures from the previous example.

## 8. When is `ArgumentCaptor` **not** needed?

A captor is not a prerequisite for writing good unit tests. Since `PaymentEvent` is a `record`, its components already have value-based equality. The following is concise and fully protects the contract:

```java
verify(publisher).publish(
    "payments",
    new PaymentEvent("ORD-42", 150_000L, "PAID")
);
```

No matchers are used here, so `eq(...)` is unnecessary. The record's `equals` compares the components. A captor is more useful when:

- The SUT creates a large object, and only a few fields belong to the contract under test.
- The test must check multiple properties with separate assertions for clearer failure messages.
- The SUT emits multiple events and needs the list of values and their order verified.
- The argument is dynamically constructed inside the SUT and cannot be cleanly expressed as a single fixed expected value.

When a requirement can be concisely expressed with `verify(mock).send(expected)` or `verify(mock).send(argThat(...))`, do not add a captor just to increase line count.

### Comparing `ArgumentCaptor` and `argThat`

```java
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

verify(publisher).publish(
    eq("payments"),
    argThat(event ->
        event != null && event.amount() > 0
            && "PAID".equals(event.status()))
);
```

`argThat(...)` fits short conditions placed directly inside verification. A captor is better when you want to extract the argument and assert multiple properties separately. **Both verify mock calls**, and neither replaces assertions on the return value when that is the primary requirement.

## 9. Captor is not a default stubbing tool

At the API level, `capture()` is a matcher and can appear in certain stubbing expressions. However, for ordinary unit tests, **use captors in the Assert/Verify phase**, after the SUT has run:

```java
// Recommended: arrange data according to the contract.
when(repository.findById("ORD-42")).thenReturn(expectedOrder);

// Act: call the real SUT.
service.process("ORD-42");

// Assert: capture data that the SUT creates and sends.
verify(audit).record(auditCaptor.capture());
assertEquals("ORD-42", auditCaptor.getValue().orderId());
```

The snippet above is an **illustrative pattern**, not a standalone Java class: `repository`, `expectedOrder`, `service`, and `audit` represent application fixtures. When you want conditional stubbing based on inputs, use `eq(...)`, `argThat(...)`, or an appropriate fake. Putting a captor in the stubbing step tends to couple the test to how Mockito matches calls, whereas a captor's main goal is **checking outputs via interactions**.

Some common mistakes:

| Mistake | Why is it a problem? | How to fix |
|---|---|---|
| Calling `getValue()` before `verify` | No value has been captured yet | Run SUT, verify, then read the captor |
| Declaring `@Captor` without activating Mockito | Field may remain `null` | Use `MockitoExtension` or an equivalent mechanism |
| Mixing `"payments"` with `captor.capture()` | Single call mixes a matcher and a literal | Use `eq("payments")` for the other argument |
| Using only `getValue()` for multiple calls | Only sees the last value | Use `getAllValues()` with `times(n)` |
| Treating `List<T>` captor as validating every element | Generics undergo type erasure at runtime | Explicitly assert contents and key elements |
| Capturing on every internal helper | Test becomes brittle when refactoring even when output is unchanged | Only capture boundaries with data contracts |
| Using a captor to "prove the message broker saved the event" | Captor only sees calls to the mock | Write separate integration tests for the adapter/broker |

## 10. Verifying interactions just enough

Mockito lessons also emphasize avoiding tests that are **fragile during refactoring**. With `PaymentEventService`, constructing the right event and sending it to `EventPublisher` is the business side effect to protect, so capturing the event makes sense. However, if a service purely computes a total and returns a `long`, adding mocks and captors for internal calculations rarely improves the test.

Ask three questions before creating a captor:

1. **Is this argument data on an observable boundary?** For example, an event sent to a gateway, a DTO saved to a repository, or an email command.
2. **Can it be verified more concisely with an expected value?** If the object has proper `equals` semantics, `verify(..., expected)` is often simpler.
3. **If we refactor internals while preserving results and semantics, will the test still PASS?** If not, the captor may be locking down details outside the contract.

When no event should be published for invalid data, no captor is needed:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

class PaymentEventValidationTest {
    @Test
    void doesNotPublishInvalidPayment() {
        EventPublisher publisher = mock(EventPublisher.class);
        PaymentEventService service = new PaymentEventService(publisher);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.recordPaid("ORD-42", 0L)
        );
        verifyNoInteractions(publisher);
    }
}
```

`verifyNoInteractions(publisher)` states a clear policy: invalid input must be rejected **before publishing an event**. A captor adds nothing when there is no call to inspect.

## 11. Self-check exercises

**Question 1.** You only need to capture one `PaymentEvent` object in a test that uses `mock(...)` directly without `MockitoExtension`. How should you initialize it?

**Answer:** `ArgumentCaptor<PaymentEvent> captor = ArgumentCaptor.forClass(PaymentEvent.class);`. This does not require Mockito to initialize captor annotations.

**Question 2.** You write `@Captor ArgumentCaptor<PaymentEvent> captor;` in a JUnit 5 test, yet `captor` is `null`. What is the common cause?

**Answer:** `@ExtendWith(MockitoExtension.class)` or an equivalent annotation-processing mechanism was not enabled. The annotation does not allocate the field on its own.

**Question 3.** What is wrong with `verify(publisher).publish("payments", captor.capture())`?

**Answer:** `capture()` is a matcher, whereas `"payments"` is a plain literal. Use `verify(publisher).publish(eq("payments"), captor.capture())`.

**Question 4.** Two calls create two different `PaymentEvent` objects. Which event does `getValue()` return, and how do you read both?

**Answer:** `getValue()` returns the last captured event. `getAllValues()` returns a list of captured events; it is typically paired with `verify(mock, times(2))...`.

**Question 5.** Does `@Captor ArgumentCaptor<List<PaymentEvent>>` automatically verify that every actual element in the list has the right `status` field?

**Answer:** No. `@Captor` helps initialize the captor with a generic declaration; the test still must assert the elements and properties to protect.

**Question 6.** If you only want to check `publisher.publish("payments", expectedEvent)`, and `expectedEvent` already has an appropriate `equals`, is a captor required?

**Answer:** No. `verify(publisher).publish("payments", expectedEvent)` is simpler and expressive enough; a captor is only useful when capturing and inspecting the argument adds clear value.

### Key takeaways

- `ArgumentCaptor.forClass(Type.class)` initializes a captor **explicitly**; `@Captor ArgumentCaptor<Type>` declares a field for **Mockito to initialize**.
- With JUnit 5, `@ExtendWith(MockitoExtension.class)` is usually the cleanest way to initialize `@Mock` and `@Captor`.
- Use `capture()` inside `verify` or `then(mock).should()`; only afterward read `getValue()` or `getAllValues()`.
- When a call includes the `capture()` matcher, use `eq(...)` or an appropriate matcher for the remaining arguments.
- `@Captor` is particularly convenient for generic types; it **does not automatically ensure list contents are correct** at runtime.
- Only capture arguments that are **part of the business contract**, avoiding turning tests into mirrors of implementation details.
