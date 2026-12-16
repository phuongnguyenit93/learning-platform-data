# Checking Only Required Business Fields Instead of the Whole Object

When Java unit tests use Mockito to replace a dependency with a mock, a common requirement is **confirming which object is sent out of the class under test**. For instance, a service sends a payment command containing an order ID, amount, currency, creation timestamp, trace ID, and routing metadata. A test does not necessarily have to compare **every single field** of that object: what matters is verifying the information belonging to the **business contract being protected**.

Mockito's `ArgumentCaptor<T>` retrieves the argument passed into a mock, then uses JUnit assertions to check **individual meaningful properties**. Rather than failing because an incidental field like a trace ID changed, the test only fails if the order ID, amount, or currency is wrong—when those are the fields that truly matter in the scenario.

This lesson belongs to the **Argument Captors** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. We will practice with JUnit 5 and Mockito, distinguish matchers from captors, verify interactions just enough, understand the limitation of captors holding references to mutable objects, and avoid writing brittle tests under refactoring. This is one way to apply test doubles to isolate external ports alongside mocks, stubs, fakes, and spies.

## 1. Stating the exact contract to check

Consider a command sent to a payment gateway:

```java
import java.time.Instant;

record PaymentRequested(
    String orderId,
    long amountInCents,
    String currency,
    Instant requestedAt,
    String correlationId,
    String routingHint
) {}
```

Not every field plays the same role:

| Field | Potential role | Should it be asserted in every test? |
| --- | --- | --- |
| `orderId` | Links payment request to the right order | **Yes**, if the test verifies which order the request is for |
| `amountInCents` | Amount to charge, directly affects business | **Yes**, when the test checks amount calculation |
| `currency` | Applicable currency unit | **Yes**, when rules specify currency |
| `requestedAt` | Request recording timestamp for auditing | Only when timestamp is the requirement under test |
| `correlationId` | Traces requests across systems | Check presence/format if contractual; do not require a fixed ID by default |
| `routingHint` | Routing detail that can vary with implementation | Usually **no**, unless the receiving system contract mandates a concrete value |

**Guiding question:** "If this field changes while the service still fully meets the business requirement, should this test fail?" If the answer is **no**, that field probably does not belong in this scenario's assertions.

Still, **not checking the entire object** does not mean **ignoring critical fields**. A test that only checks `event != null` while the amount is recorded incorrectly is usually too weak. Choose a **condition set strong enough to catch business bugs**, not simply the fewest assertion lines.

## 2. How does `ArgumentCaptor` work?

On a mock, Mockito records calls and arguments. `ArgumentCaptor` is used primarily in the **verification step** to collect arguments from matching calls:

```java
import org.mockito.ArgumentCaptor;

import static org.mockito.Mockito.verify;

ArgumentCaptor<PaymentRequested> captor =
    ArgumentCaptor.forClass(PaymentRequested.class);

verify(paymentPort).publish(captor.capture());

PaymentRequested actual = captor.getValue();
```

The snippet above is a syntax pattern: `paymentPort` is assumed to be a created mock and `publish(PaymentRequested)` was already called by the class under test. The proper workflow is:

1. Create the mock and pass it to the **system under test** (SUT).
2. Call the SUT's real method to execute the behavior under test.
3. Use `verify(mock).method(captor.capture())` to confirm the call and capture the argument.
4. Use `captor.getValue()` followed by `assertEquals`, `assertTrue`, `assertNotNull`, etc. to check key fields.

`captor.capture()` is a **special argument matcher** used in verification; it does not call the dependency itself and does not construct a `PaymentRequested`. If the expected call does not exist, `verify(...)` fails, so `getValue()` cannot serve as evidence without verification.

```mermaid
flowchart TD
    A["SUT creates object and calls mock"] --> B["Mockito records invocation + argument"]
    B --> C["verify(mock).method(captor.capture())"]
    C --> D{"Matching call exists?"}
    D -- "No" --> E["Verification fails"]
    D -- "Yes" --> F["getValue() / getAllValues()"]
    F --> G["Assert fields belonging to business contract"]
```

**Distinguish:** stubbing like `when(...).thenReturn(...)` supplies data from a dependency *into the SUT*. A captor is used when checking data that the SUT *sends out to a dependency*. Both features can be used on the same mock, yet they must not be confused.

## 3. Complete example: capturing a payment event and checking exactly three fields

Suppose the application builds `PaymentRequested` and calls an event-publishing port. Each request also carries a timestamp, correlation ID, and routing hint. Those may change due to logging changes, gateway changes, or refactoring, while the rule to protect is that **order ID, amount, and currency must be right**.

### 3.1. Business code

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.function.Supplier;

record PaymentRequested(
    String orderId,
    long amountInCents,
    String currency,
    Instant requestedAt,
    String correlationId,
    String routingHint
) {}

interface PaymentEventPort {
    void publish(PaymentRequested event);
}

final class PaymentApplicationService {
    private final PaymentEventPort events;
    private final Clock clock;
    private final Supplier<String> correlationIds;

    PaymentApplicationService(
        PaymentEventPort events,
        Clock clock,
        Supplier<String> correlationIds
    ) {
        this.events = Objects.requireNonNull(events);
        this.clock = Objects.requireNonNull(clock);
        this.correlationIds = Objects.requireNonNull(correlationIds);
    }

    void requestPayment(String orderId, long amountInCents) {
        if (orderId == null || orderId.isBlank() || amountInCents <= 0) {
            throw new IllegalArgumentException("Invalid payment request");
        }

        PaymentRequested event = new PaymentRequested(
            orderId,
            amountInCents,
            "VND",
            clock.instant(),
            correlationIds.get(),
            "route-v2"
        );
        events.publish(event);
    }
}
```

`PaymentEventPort` is the boundary to isolate. In unit tests, the mock sends nothing to a real message broker: calling `void publish(...)` on the mock does nothing, yet Mockito still records the invocation.

`Clock` and `Supplier<String>` are injected into the service so non-business factors can be controlled in tests that genuinely need them. For a scenario checking only order ID, amount, and currency, we do not have to bring timestamp or correlation ID into assertions.

### 3.2. Test checking only required business properties

```java
import java.time.Clock;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class PaymentApplicationServiceTest {
    @Test
    void publishesCorrectOrderAmountAndCurrency() {
        PaymentEventPort events = mock(PaymentEventPort.class);
        PaymentApplicationService service = new PaymentApplicationService(
            events,
            Clock.systemUTC(),
            () -> UUID.randomUUID().toString()
        );

        service.requestPayment("O-42", 200_000L);

        ArgumentCaptor<PaymentRequested> captor =
            ArgumentCaptor.forClass(PaymentRequested.class);
        verify(events).publish(captor.capture());

        PaymentRequested sent = captor.getValue();
        assertEquals("O-42", sent.orderId());
        assertEquals(200_000L, sent.amountInCents());
        assertEquals("VND", sent.currency());
    }
}
```

This is a focused test:

- `verify(events).publish(...)` proves the service called the event-publishing boundary once (with `verify` defaulting to `times(1)` for matching calls).
- The captor feeds the actual `PaymentRequested` into explicit assertions.
- The test catches wrong order ID, wrong amount, and wrong currency.
- The test stays unaffected if `routingHint` changes from `"route-v2"` to `"route-v3"` or if random correlation IDs change, **provided** those two fields are outside this scenario's contract.

Readers of the test can tell **the exact three conditions being protected** without having to infer meaning from a whole-DTO comparison.

## 4. Why can `assertEquals(expectedObject, actualObject)` be too strict?

With a Java `record`, `equals` compares all record components. If the test builds an expected `PaymentRequested` containing **every field**, it ends up checking timestamp, correlation ID, and routing hint too:

```java
PaymentRequested expected = new PaymentRequested(
    "O-42",
    200_000L,
    "VND",
    java.time.Instant.parse("2026-01-01T00:00:00Z"),
    "fixed-correlation-id",
    "route-v2"
);

// Not suitable for the test in section 3:
// assertEquals(expected, captor.getValue());
```

A whole-object assertion here easily fails because the service uses `Clock.systemUTC()` and generates a random correlation ID, even though all truly essential payment details are right.

Another option is fixing time and IDs solely so `assertEquals(expected, actual)` succeeds. That is **not technically wrong**, yet it can complicate tests without helping prove the scenario at hand. Avoid adding unnecessary fixtures just to pin down fields outside the requirement's scope.

### When is checking the whole object reasonable?

If the passed object **itself is the business output**, has no varying metadata, and `equals` accurately reflects the contract, comparing the whole object can be the cleanest choice:

```java
record TransferInstruction(String fromAccount, String toAccount, long amount) {}

TransferInstruction expected =
    new TransferInstruction("A-1", "A-2", 50_000L);
```

When the contract requires all three fields to match, `assertEquals(expected, actual)` or `verify(port).send(expected)` can be clearer than a captor. **Do not use `ArgumentCaptor` just to replace a simple value comparison.**

Conversely, for large DTOs containing metadata or technical details, checking the required subset of fields is usually more resilient to refactoring.

## 5. If timestamp or correlation ID is contractual, it still must be checked

The principle is not "ignore all varying fields," but rather **check purposefully**. For example, if the service is required to record the exact timestamp supplied by `Clock`, supply a deterministic time in the test:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class PaymentTimestampTest {
    @Test
    void usesConfiguredClockForRequestTimestamp() {
        PaymentEventPort events = mock(PaymentEventPort.class);
        Instant fixedTime = Instant.parse("2026-06-01T10:00:00Z");
        Clock clock = Clock.fixed(fixedTime, ZoneOffset.UTC);
        PaymentApplicationService service =
            new PaymentApplicationService(events, clock, () -> "trace-test");

        service.requestPayment("O-99", 1_000L);

        ArgumentCaptor<PaymentRequested> captor =
            ArgumentCaptor.forClass(PaymentRequested.class);
        verify(events).publish(captor.capture());

        assertEquals(fixedTime, captor.getValue().requestedAt());
    }
}
```

This example checks one exact requirement: **the event's timestamp must come from the injected clock**. Do not use `Thread.sleep(...)` or check that time is "close to now" when `Clock` can be fixed.

Similarly, if the correlation ID must be non-blank, you can assert that:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;

String correlationId = captor.getValue().correlationId();
assertNotNull(correlationId);
assertFalse(correlationId.isBlank());
```

The snippet above is an **extension to a test that already has a captor**; there is no reason to require a specific fixed string if the contract only requires the ID to be present and non-blank.

## 6. Combining `@Captor` and `@Mock` with JUnit Jupiter

You do not have to create captors with `ArgumentCaptor.forClass(...)`. When using `mockito-junit-jupiter`, Mockito can initialize the `@Captor` annotation in a test class annotated with `@ExtendWith(MockitoExtension.class)`:

```java
import java.time.Clock;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

@ExtendWith(MockitoExtension.class)
class AnnotatedPaymentTest {
    @Mock
    PaymentEventPort events;

    @Captor
    ArgumentCaptor<PaymentRequested> eventCaptor;

    @Test
    void capturesWithAnnotation() {
        PaymentApplicationService service = new PaymentApplicationService(
            events, Clock.systemUTC(), () -> "trace-1"
        );

        service.requestPayment("O-42", 200_000L);

        verify(events).publish(eventCaptor.capture());
        assertEquals("O-42", eventCaptor.getValue().orderId());
        assertEquals(200_000L, eventCaptor.getValue().amountInCents());
    }
}
```

**Important:**

- `@Captor` **does not observe every call automatically**; you still need `verify(...capture())` to capture the argument.
- `@Mock` provides mocks; `@Captor` provides captors. They play different roles.
- Do not also call `MockitoAnnotations.openMocks(this)` if the test already uses `MockitoExtension` to initialize annotations: double initialization makes mock/captor lifecycles confusing.
- If **not** using the extension, you can create them with `mock(...)` and `ArgumentCaptor.forClass(...)` as in the first test; this needs no lifecycle annotations.
- `@Captor` is particularly useful with generic types, such as `ArgumentCaptor<List<String>>`, because the type can be declared directly on the field without manual casts.

To use the `@ExtendWith` example, the test environment needs JUnit Jupiter and a compatible `mockito-junit-jupiter` integration dependency. Without the extension, the examples using `Mockito.mock(...)` directly are still complete.

## 7. Capturing multiple calls: `getAllValues()` and scope of checks

If a service sends multiple events to the same port, a captor can retrieve **all verified arguments** via `getAllValues()`.

```java
import java.time.Clock;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

class MultiplePaymentEventsTest {
    @Test
    void capturesBusinessFieldsFromTwoRequests() {
        PaymentEventPort events = mock(PaymentEventPort.class);
        PaymentApplicationService service =
            new PaymentApplicationService(events, Clock.systemUTC(),
                () -> "test-trace");

        service.requestPayment("O-1", 1_000L);
        service.requestPayment("O-2", 2_000L);

        ArgumentCaptor<PaymentRequested> captor =
            ArgumentCaptor.forClass(PaymentRequested.class);
        verify(events, times(2)).publish(captor.capture());

        List<PaymentRequested> sent = captor.getAllValues();
        assertEquals(2, sent.size());
        assertEquals("O-1", sent.get(0).orderId());
        assertEquals(1_000L, sent.get(0).amountInCents());
        assertEquals("O-2", sent.get(1).orderId());
        assertEquals(2_000L, sent.get(1).amountInCents());
    }
}
```

Important notes:

- `captor.getValue()` returns the **last captured value**; to check multiple calls, use `getAllValues()`.
- `verify(events, times(2)).publish(captor.capture())` verifies **two matching calls**. If fewer or more calls occurred, `verify` fails.
- With sequential calls like in the example, the order in `getAllValues()` reflects the order in which arguments were recorded. **Only assert order** if it is a business requirement. Otherwise, comparing sets of order IDs or looking up by ID can be less constraining.
- `ArgumentCaptor` **does not prove the receiving system processed the event**; it only collects arguments from calls to the mock.

For example, if the publishing order of the two requests **does not** matter, you can check using a map:

```java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Long> amountsByOrder = sent.stream().collect(
    Collectors.toMap(PaymentRequested::orderId,
        PaymentRequested::amountInCents)
);

assertEquals(Map.of("O-1", 1_000L, "O-2", 2_000L), amountsByOrder);
```

This snippet extends a test that already has `sent`. It checks the right order IDs and amounts without forcing events to appear at indices 0/1, **when ordering is not contractual**. `Collectors.toMap(...)` assumes `orderId`s are unique; if the contract allows multiple requests with the same ID, choose a different check structure.

## 8. Captor with multiple parameters and matcher rules

Some ports take both a topic name and an event:

```java
interface TopicEventPort {
    void publish(String topic, PaymentRequested event);
}
```

If you only want to capture `PaymentRequested` while still verifying the right topic:

```java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

ArgumentCaptor<PaymentRequested> captor =
    ArgumentCaptor.forClass(PaymentRequested.class);

verify(topicPort).publish(eq("payments.requested"), captor.capture());
assertEquals("O-42", captor.getValue().orderId());
```

This is a snippet in a test that already created `topicPort` and ran the SUT. `eq(...)` is a matcher for the first argument, and `captor.capture()` is a matcher for the second argument. Once one matcher is used, Mockito requires **all arguments in the same call** to be supplied via matchers—so never write `publish("payments.requested", captor.capture())`.

If important data sits in **both arguments**, you can use **two captors of different types**, yet do not create an extra captor if `eq(...)` already clarifies a fixed value.

## 9. `ArgumentCaptor` vs. `argThat`, `eq`, and direct `verify`

| Testing need | Usually clearest approach |
| --- | --- |
| Sending a specific value whose `equals` reflects the contract | `verify(port).send(expected)` |
| A specific field must have a fixed value | `verify(port).send(argThat(e -> e != null && ...))` |
| Checking multiple fields and wanting failure messages to pinpoint the wrong one | `ArgumentCaptor` + `assertEquals` per field |
| Checking arguments across multiple calls | `getAllValues()` after `verify(..., times(n))` |
| Simply ensuring a method was called regardless of contents | `verify(port).send(any(Type.class))` if argument is non-null |
| Dependency needs to return a result based on an argument | `when(...argThat(...)).thenReturn(...)`, avoid captors in stubbing |

Example using `argThat` directly inside verification:

```java
import static org.mockito.ArgumentMatchers.argThat;

verify(events).publish(argThat((PaymentRequested event) ->
    event != null
        && "O-42".equals(event.orderId())
        && event.amountInCents() == 200_000L
        && "VND".equals(event.currency())
));
```

This is an **alternative** to a captor-based test, not a required extra verify line. `argThat` fits short, clear predicates. With multiple fields, a captor plus separate assertions usually gives **easier-to-diagnose error messages**: showing whether `amountInCents` or `currency` failed.

If a record/DTO is small and every field belongs to the contract, `eq(expected)` can be more concise than both. No API is "superior" and mandatory in every test.

### Avoid using captors to configure stubbing

Avoid setting up return values like this when your goal is merely matching inputs:

```java
// Not preferred:
// when(paymentGateway.authorize(captor.capture())).thenReturn("AUTH-OK");
```

If the method is not called as expected, a captor inside stubbing leads to confusing tests: the test seems to expect a captured argument to assert, yet no matching call occurred. In stubbing, use `any(...)`, `eq(...)`, or `argThat(...)` to describe return conditions. Use captors **after running the SUT** to inspect actual arguments during verification.

## 10. Captors hold **references**, not automatic snapshots of object state

A major trap with *mutable* objects: a captor collects the **argument reference** of the call. It does not guarantee creating an immutable copy of the data at the moment the mock was called.

Consider an illustrative example:

```java
final class MutableMessage {
    private String status;

    MutableMessage(String status) {
        this.status = status;
    }

    String status() {
        return status;
    }

    void setStatus(String newStatus) {
        status = newStatus;
    }
}

interface MutableMessagePort {
    void send(MutableMessage message);
}
```

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class MutableArgumentTest {
    @Test
    void captorSeesLaterChangesToTheSameObject() {
        MutableMessagePort port = mock(MutableMessagePort.class);
        MutableMessage message = new MutableMessage("READY");

        port.send(message);
        message.setStatus("DONE");

        ArgumentCaptor<MutableMessage> captor =
            ArgumentCaptor.forClass(MutableMessage.class);
        verify(port).send(captor.capture());

        assertEquals("DONE", captor.getValue().status());
    }
}
```

Even though at the moment `send(...)` was called the status was `"READY"`, by the time the test reads the captor, **that same object had changed** to `"DONE"`. Thus, do not use a captor to infer exact historical state of a mutable object if code can mutate it after the call.

Solutions:

1. **Prefer immutable DTOs** like `record`s when fitting message-passing contracts.
2. When you need to check a **call-time snapshot**, use `doAnswer` to copy required fields right when the mock receives the call:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;

class MutableSnapshotTest {
    @Test
    void snapshotsTheStatusWhenSendIsCalled() {
        MutableMessagePort port = mock(MutableMessagePort.class);
        MutableMessage message = new MutableMessage("READY");
        List<String> statusesAtSendTime = new ArrayList<>();

        doAnswer(invocation -> {
            MutableMessage received = invocation.getArgument(0);
            statusesAtSendTime.add(received.status());
            return null;
        }).when(port).send(any(MutableMessage.class));

        port.send(message);
        message.setStatus("DONE");

        assertEquals(List.of("READY"), statusesAtSendTime);
    }
}
```

The second snippet is a **standalone test**, reusing `MutableMessage` and `MutableMessagePort` declared above. `doAnswer` simulates side effects/snapshots at **call time**, while a captor reads references after verification runs. Do not confuse these two purposes.

## 11. Do not turn captors into checks of every internal detail

Fragile tests often share several traits:

- Comparing every field of a DTO, including `traceId`, `requestedAt`, or routing keys outside the requirement under test.
- Calling `verifyNoMoreInteractions(...)` at the end of every test even when additional calls do not affect business behavior.
- Verifying exact ordering or call counts just because current code happens to be written that way, rather than because the contract requires it.
- Using captors for every dependency, even where simple `assertEquals` on the SUT's return value suffices.
- Generating random data and pinning/asserting random values with unnecessary extra setup.

Conversely, **omitting genuinely needed business fields** is also wrong. If the payment service accidentally sends amount 100 instead of 100_000, a test checking only `orderId` will still pass. Do not sacrifice bug-catching ability just to make tests look "clean."

### A way to evaluate test effectiveness

For every assertion, ask:

1. If this assertion were deleted, which **specific business bug** could slip through?
2. If this value changes during refactoring while external behavior stays right, should the test fail?
3. Does another assertion already cover the same condition clearly enough?

For example, in `requestPayment("O-42", 200_000L)`, checking `orderId`, `amountInCents`, and `currency` is meaningful. Checking `routingHint == "route-v2"` may be unnecessary if the routing path is outside the requirement. Yet if the payment system must send to a specific topic or route per an integration contract, that very field becomes something to verify in another test.

## 12. Practical workflow for capturing arguments

```mermaid
flowchart TD
    A["Identify business contract"] --> B["Select required fields"]
    B --> C{"Need to check the entire value?"}
    C -- "Yes, equals is suitable" --> D["verify with expected / eq"]
    C -- "No" --> E{"Only one short condition?"}
    E -- "Yes" --> F["argThat"]
    E -- "No, need multiple assertions" --> G["ArgumentCaptor"]
    G --> H["Call SUT, verify, and capture"]
    H --> I["Assert each required field"]
    I --> J["Consider mutability / multiple calls / ordering"]
```

Step-by-step workflow:

1. **Read the contract:** which data must be accurately sent across the SUT's boundary?
2. **Choose test doubles:** use mocks for external ports without starting a real database or message broker; stub only calls returning data needed by the scenario.
3. **Invoke real SUT behavior:** avoid calling mocks directly and asserting captors as if testing the service.
4. **Verify a key interaction:** e.g., `verify(events).publish(captor.capture())`.
5. **Assert required fields:** use separate assertions so errors are easy to diagnose.
6. **Handle varying fields:** only fix `Clock`, IDs, or metadata when the scenario's contract requires it.
7. **Check counts and ordering when meaningful:** `times(n)` and `getAllValues()` for multiple calls; do not enforce ordering unnecessarily.
8. **Keep data immutable if possible:** captors do not automatically snapshot mutable objects.

## 13. Self-check questions

**Question 1.** Why can comparing the entire `PaymentRequested` via `assertEquals(expected, actual)` cause a test to fail even when the order ID, amount, and currency are all right?

**Answer:** because the record's `equals` also compares fields such as timestamp, correlation ID, and routing hint. Those fields can vary or be implementation details outside the test scenario.

**Question 2.** When should you use `ArgumentCaptor` instead of `argThat`?

**Answer:** when you want to inspect the actual object and assert multiple fields with separate JUnit assertions, clearly identifying which field failed. `argThat` fits short, clear matching conditions better.

**Question 3.** How do `captor.getValue()` and `captor.getAllValues()` differ?

**Answer:** `getValue()` returns the last captured argument; `getAllValues()` returns a list of captured arguments, useful when verifying multiple calls.

**Question 4.** After `send(message)` is called, the service changes `message.status`. Does the captor automatically preserve the old status at send time?

**Answer:** no. A captor normally holds a reference to the same mutable object. Use immutable data or `doAnswer` to capture required fields at call time if historical state must be verified.

**Question 5.** Is `@Captor ArgumentCaptor<PaymentRequested>` alone enough to automatically store every event?

**Answer:** no. You must initialize annotations with an appropriate mechanism (e.g., `MockitoExtension`) and use `verify(mock).publish(captor.capture())` after the SUT runs.

**Question 6.** Why can asserting only `captured.orderId() == "O-42"` be too weak in a payment-request test?

**Answer:** because the service could send the wrong amount or currency without the test noticing. You must check **a sufficient set of fields belonging to the business contract**, rather than simply checking as few as possible.

**Takeaway:** `ArgumentCaptor` helps verify **the actual arguments the SUT sends across mock boundaries**. Verify the right call, capture the argument, and assert **enough business fields to catch bugs**, instead of comparing the entire object including varying metadata by default. When objects are immutable, tests control time appropriately, and implementation details are not over-verified, Mockito unit tests remain readable, trustworthy, and resilient to refactoring.
