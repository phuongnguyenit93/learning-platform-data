# Distinguishing `ArgumentCaptor`, `ArgumentMatcher`, and `Answer`

> **Argument Captors — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> When writing Java unit tests with Mockito, three tools all "touch mock invocation arguments" yet answer **three different questions**: `ArgumentMatcher` decides **which calls match a condition**; `ArgumentCaptor` collects **arguments that were passed** for later inspection; `Answer` decides **what a mock will do or return when called**. Understanding this boundary helps isolate dependencies with test doubles, write clear stubbing, verify data with assertions, and verify only truly important interactions—avoiding tests that break on refactoring.

## 1. Three tools, three goals

Suppose `CheckoutService` uses a `PriceCatalog`, computes a total, and sends a `PaymentRequest` to `PaymentPort`. In tests, `CheckoutService` is the real **SUT (System Under Test)**; `PriceCatalog` and `PaymentPort` are replaced by Mockito mocks.

A test might need to:

1. **Prepare input prices:** any SKU starting with `PROMO-` returns unit price `80.00`. That is the role of a matcher inside stubbing.
2. **Inspect the exact request sent:** which order ID, amount, and currency did the SUT create in the request? That is the role of a captor in verification.
3. **Simulate dynamic dependency responses:** returned price varies by SKU; or the payment gateway throws an error when the amount exceeds a limit. That is the role of `Answer`.

| Tool | Question it answers | Where commonly used | Output produced |
| --- | --- | --- | --- |
| `ArgumentMatcher<T>`, e.g., `argThat(...)`, `eq(...)`, `anyString()` | "Does the call's argument **match this condition**?" | Stubbing and verification | Condition selecting invocations; **not a JUnit assertion**. |
| `ArgumentCaptor<T>` | "Which argument did the **SUT actually send** through the mock?" | Verification after calling the SUT | `getValue()` / `getAllValues()` for reading and asserting. |
| `Answer<T>`, e.g., `thenAnswer(...)`, `doAnswer(...)` | "What **value, exception, or simulated behavior** should the mock perform when invoked?" | Stubbing | Dynamic response or simulated effect in the test. |

All three are Mockito APIs; **none replaces calling the real SUT and asserting business outcomes**.

```mermaid
flowchart LR
    T[JUnit Test] -->|Arrange: stub with matcher / Answer| C[PriceCatalog mock]
    T -->|Act| S[Real CheckoutService]
    S -->|unitPrice sku| C
    S -->|submit PaymentRequest| P[PaymentPort mock]
    T -->|Assert result| R[Returned PaymentRequest]
    S --> R
    T -->|Verify + captor or matcher| P
```

## 2. Separating phases: Arrange, Act, Assert, Verify

A readable unit test usually flows as follows:

```java
// Arrange: control dependency responses.
when(prices.unitPrice("BOOK"))
        .thenReturn(new BigDecimal("125.00"));

// Act: run REAL production code.
PaymentRequest result = sut.checkout("ORD-17", "BOOK", 2);

// Assert: business result is correct.
assertEquals(new BigDecimal("250.00"), result.amount());

// Verify: outcome sent to a business-meaningful port.
verify(payment).submit(requestCaptor.capture());

PaymentRequest sent = requestCaptor.getValue();
assertEquals("ORD-17", sent.orderId());
assertEquals(new BigDecimal("250.00"), sent.amount());
```

Here `requestCaptor` is an initialized `ArgumentCaptor<PaymentRequest>`. Do not use complex matchers or `Answer` when input data can be stubbed with a plain `thenReturn(...)`.

**Selection rule:** if you only want to know whether an argument satisfies a short condition, use a matcher; if you need to check multiple properties of the **actual argument**, use a captor; if the mock must compute a response per invocation, use `Answer`.

## 3. `ArgumentMatcher`: matching without retaining the argument

`org.mockito.ArgumentMatcher<T>` describes a matching condition. Mockito provides built-in matchers in `org.mockito.ArgumentMatchers`:

- `eq(value)`: compares using equality appropriate for the argument type.
- `same(reference)`: argument must be **the exact same object**.
- `anyString()`, `anyInt()`, `any(SomeType.class)`: matches corresponding values; typed matchers like `anyString()` do not match `null` in modern Mockito.
- `isNull()`, `nullable(SomeType.class)`: explicitly express `null` expectations.
- `argThat(predicate)`: custom test-defined matcher.

Example matcher in **stubbing**:

```java
when(prices.unitPrice(argThat(sku ->
        sku != null && sku.startsWith("PROMO-"))))
    .thenReturn(new BigDecimal("80.00"));
```

Mockito only returns unit price `80.00` when `prices.unitPrice(sku)` **matches the predicate**. When the SUT calls `prices.unitPrice("PROMO-PEN")`, this stub is chosen; `prices.unitPrice("BOOK")` does not match.

Example matcher in **verification**:

```java
verify(payment).submit(argThat(request ->
        request != null
        && "ORD-18".equals(request.orderId())
        && request.amount().compareTo(new BigDecimal("240.00")) == 0
));
```

In this case, the matcher immediately checks the condition on the argument sent by the SUT to the mock. `argThat` does not save the request for the test to read via `getValue()`. If the predicate gets too long, using `ArgumentCaptor` and splitting into separate assertions is clearer.

### Writing a matcher as a class

When a rule is reused often and has a clear domain name, you can write:

```java
final class AmountAtMost implements ArgumentMatcher<PaymentRequest> {
    private final BigDecimal limit;

    AmountAtMost(BigDecimal limit) {
        this.limit = limit;
    }

    @Override
    public boolean matches(PaymentRequest request) {
        return request != null
                && request.amount().compareTo(limit) <= 0;
    }

    @Override
    public String toString() {
        return "payment amount at most " + limit;
    }
}

// In verify or stubbing, after the SUT has run:
verify(payment).submit(argThat(
        new AmountAtMost(new BigDecimal("500.00"))));
```

`PaymentRequest` is an application type; import `org.mockito.ArgumentMatcher` and `ArgumentMatchers.argThat`. `toString()` makes mismatch failure messages easier to understand. A matcher should express a **data condition**, not query a database, mutate state, or alter the argument inside `matches(...)`.

### Rule: do not mix literals and matchers

In a multi-argument call, if **one** argument uses a matcher, all remaining arguments must also use matchers:

```java
// Assume gateway.charge(String orderId, BigDecimal amount).

// WRONG: mixing a literal and a matcher in the same invocation.
// verify(gateway).charge("ORD-17", any(BigDecimal.class));

// RIGHT:
verify(gateway).charge(
        eq("ORD-17"), any(BigDecimal.class));

// If both have concrete expected values, you can also write:
verify(gateway).charge(
        "ORD-17", new BigDecimal("250.00"));
```

`eq(...)` and `argThat(...)` are **registered matchers** for Mockito; do not call them outside stubbing/verification and treat the return value as a normal boolean check. To assert data yourself, use JUnit `assertEquals`, `assertTrue`, or suitable assertions.

## 4. `ArgumentCaptor`: capturing the exact argument the SUT sent

`ArgumentCaptor<T>` acts as a "collector" for an argument at the moment Mockito **verifies a call**. Basic usage:

```java
ArgumentCaptor<PaymentRequest> captor =
        ArgumentCaptor.forClass(PaymentRequest.class);

verify(payment).submit(captor.capture());

PaymentRequest actual = captor.getValue();
assertEquals("ORD-17", actual.orderId());
assertEquals(new BigDecimal("250.00"), actual.amount());
```

Workflow:

1. **Act:** run the SUT so it creates and sends the request.
2. **Verify:** `verify(payment).submit(captor.capture())` both confirms the invocation exists and captures the matching argument.
3. **Assert:** `getValue()` returns the captured request to compare necessary fields.

**A captor is not an automatic assertion.** `capture()` does not confirm the amount is right: the test must write assertions. If the mock never received a matching call, `verify` fails before `getValue()` can be useful.

### `@Captor` and test lifecycle

When already using `MockitoExtension`, you can declare:

```java
@ExtendWith(MockitoExtension.class)
class ExampleTest {
    @Mock PaymentPort payment;
    @Captor ArgumentCaptor<PaymentRequest> requests;
}
```

`MockitoExtension` initializes `@Mock` and `@Captor` fields for the test. You do not need to re-create the captor in every test when using the annotation with JUnit 5's default lifecycle; each test stays isolated. Never make captors or mocks `static` and share them across tests: captors retain captured value history, and mocks retain stubbing and invocation history.

### One call or multiple calls?

| Scenario | How to read the captor |
| --- | --- |
| One verified invocation | `getValue()` gets that call's argument. |
| Multiple verified invocations | `getAllValues()` returns captured arguments in order. |
| Want only the last captured argument across multiple calls | `getValue()` returns the **last captured value**. |
| Want to check multiple fields of a request | Retrieve the object and use multiple JUnit assertions. |

Example:

```java
sut.checkout("ORD-21", "BOOK", 1);
sut.checkout("ORD-22", "PEN", 2);

verify(payment, times(2)).submit(requests.capture());

List<PaymentRequest> sent = requests.getAllValues();
assertEquals(2, sent.size());
assertEquals("ORD-21", sent.get(0).orderId());
assertEquals("ORD-22", sent.get(1).orderId());
```

This snippet assumes `sut`, `payment`, and `requests` were created and prices for both SKUs were stubbed; import `java.util.List` and `Mockito.times`. Do not assert call ordering across **different mocks** from this list; if the order between two side-effecting ports is contractual, use `InOrder`.

### When is a captor unnecessary?

If you only need one concrete value and the type has suitable equality, the following is concise and expressive enough:

```java
verify(payment).submit(
        new PaymentRequest("ORD-17",
                new BigDecimal("250.00"), "VND"));
```

With a `record`, `equals` compares its components. Not every DTO has value-based `equals`; if using a class that does not override `equals` and you want to check fields, a captor or `argThat` will be clearer.

## 5. `Answer`: deciding how the mock responds when called

`org.mockito.stubbing.Answer<T>` is a callback that receives `InvocationOnMock` and returns a stubbed response. For value-returning APIs, use:

```java
when(prices.unitPrice(anyString()))
        .thenAnswer(invocation -> {
            String sku = invocation.getArgument(0, String.class);

            if (sku.startsWith("PROMO-")) {
                return new BigDecimal("80.00");
            }
            return new BigDecimal("100.00");
        });
```

When the SUT calls `prices.unitPrice("PROMO-PEN")`, Mockito invokes `Answer` and returns `80.00`. For `prices.unitPrice("BOOK")`, it returns `100.00`.

Difference from a captor: `Answer` **executes while the mock is being called**, whereas a captor is normally only used to **observe after the SUT runs**. Difference from a matcher: a matcher decides *whether a call matches*; `Answer` decides *how to reply once the stub has been selected*.

```mermaid
flowchart TD
    A[SUT calls mock] --> B{Matcher matches stub?}
    B -->|No| C[Default response / another stub]
    B -->|Yes| D[Run stub's Answer]
    D --> E[Read argument and compute result or throw]
    E --> F[SUT receives response]
    F --> G[Test asserts SUT outcome]
```

### How `thenReturn` differs from `thenAnswer`

| API | When to choose | Example |
| --- | --- | --- |
| `thenReturn(value)` | Fixed response, independent of arguments. | `thenReturn(new BigDecimal("125.00"))` |
| `thenReturn(a, b)` | Consecutive calls return values in sequence. | Polling: `PENDING` then `DONE`. |
| `thenAnswer(inv -> ...)` | Response computed dynamically from arguments or context. | Unit price varies by SKU group. |
| `thenThrow(exception)` | An invocation must throw an intentional error. | Simulate query failure. |
| `doAnswer(inv -> ...).when(mock).voidMethod(...)` | Simulate behavior of a `void` method. | Record in fake callback or reject request. |

Do not rush to use `Answer` when `thenReturn` is simple enough; large callbacks hurt setup readability and risk duplicating production logic inside tests.

### `doAnswer` for `void` methods

A `void` method cannot use `when(mock.voidMethod()).thenReturn(...)` because Java does not allow passing a `void` expression to `when`. When conditional behavior is needed, use `doAnswer`:

```java
doAnswer(invocation -> {
    PaymentRequest request =
            invocation.getArgument(0, PaymentRequest.class);

    if (request.amount().compareTo(new BigDecimal("400.00")) > 0) {
        throw new IllegalStateException("limit exceeded");
    }

    return null; // Successful response of void method.
}).when(payment).submit(any(PaymentRequest.class));
```

`doAnswer` can record data into a local list for later checking, though if you **only want to see the sent argument**, a captor in verification is usually simpler and clearer. When simulating a dependency rejecting a transaction, `doAnswer` can express the error condition—without needing a real payment gateway.

**Note on spies:** `when(spy.realMethod()).thenAnswer(...)` can cause the real method to be evaluated during setup. When intercepting real methods that have side effects, the `doAnswer(...).when(spy).method(...)` syntax family is generally preferable.

## 6. Complete example: JUnit 5, Mockito, and all three tools

The example uses Java 17+ (for `record`), JUnit Jupiter, and `mockito-junit-jupiter`. All application types are declared inside the test class for standalone illustration; tests run with `MockitoExtension`.

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {

    interface PriceCatalog {
        BigDecimal unitPrice(String sku);
    }

    interface PaymentPort {
        void submit(PaymentRequest request);
    }

    record PaymentRequest(
            String orderId, BigDecimal amount, String currency) { }

    static final class CheckoutService {
        private final PriceCatalog prices;
        private final PaymentPort payment;

        CheckoutService(PriceCatalog prices, PaymentPort payment) {
            this.prices = prices;
            this.payment = payment;
        }

        PaymentRequest checkout(String orderId, String sku, int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                        "quantity must be positive");
            }

            BigDecimal total = prices.unitPrice(sku)
                    .multiply(BigDecimal.valueOf(quantity));

            PaymentRequest request =
                    new PaymentRequest(orderId, total, "VND");
            payment.submit(request);
            return request;
        }
    }

    @Mock PriceCatalog prices;
    @Mock PaymentPort payment;
    @Captor ArgumentCaptor<PaymentRequest> requests;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        sut = new CheckoutService(prices, payment);
    }

    @Test
    void captorChecksSentRequest() {
        when(prices.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        PaymentRequest receipt =
                sut.checkout("ORD-17", "BOOK", 2);

        // First: assert the SUT's business result.
        assertAll(
                () -> assertEquals("ORD-17", receipt.orderId()),
                () -> assertEquals(new BigDecimal("250.00"),
                        receipt.amount()),
                () -> assertEquals("VND", receipt.currency())
        );

        // Next: verify side effect and capture the actual request.
        verify(payment).submit(requests.capture());

        PaymentRequest sent = requests.getValue();
        assertAll(
                () -> assertEquals("ORD-17", sent.orderId()),
                () -> assertEquals(new BigDecimal("250.00"),
                        sent.amount()),
                () -> assertEquals("VND", sent.currency())
        );
    }

    @Test
    void matcherSelectsPromoPriceAndVerifiesCondition() {
        when(prices.unitPrice(argThat(sku ->
                sku != null && sku.startsWith("PROMO-"))))
            .thenReturn(new BigDecimal("80.00"));

        PaymentRequest receipt =
                sut.checkout("ORD-18", "PROMO-PEN", 3);

        assertEquals(new BigDecimal("240.00"), receipt.amount());

        verify(payment).submit(argThat(request ->
                request != null
                && "ORD-18".equals(request.orderId())
                && request.amount()
                        .compareTo(new BigDecimal("240.00")) == 0
        ));
    }

    @Test
    void answerComputesResponseFromSku() {
        when(prices.unitPrice(anyString()))
                .thenAnswer(invocation -> {
                    String sku =
                            invocation.getArgument(0, String.class);
                    return sku.startsWith("PROMO-")
                            ? new BigDecimal("80.00")
                            : new BigDecimal("100.00");
                });

        PaymentRequest promo =
                sut.checkout("ORD-19", "PROMO-BOOK", 2);
        PaymentRequest normal =
                sut.checkout("ORD-20", "BOOK", 1);

        assertEquals(new BigDecimal("160.00"), promo.amount());
        assertEquals(new BigDecimal("100.00"), normal.amount());

        verify(payment, times(2)).submit(requests.capture());
        List<PaymentRequest> sent = requests.getAllValues();
        assertEquals(2, sent.size());
        assertEquals("ORD-19", sent.get(0).orderId());
        assertEquals("ORD-20", sent.get(1).orderId());
    }

    @Test
    void doAnswerSimulatesVoidPortRejection() {
        when(prices.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("500.00"));

        doAnswer(invocation -> {
            PaymentRequest request = invocation.getArgument(
                    0, PaymentRequest.class);

            if (request.amount()
                    .compareTo(new BigDecimal("400.00")) > 0) {
                throw new IllegalStateException("limit exceeded");
            }
            return null;
        }).when(payment).submit(any(PaymentRequest.class));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout("ORD-21", "BOOK", 1)
        );

        assertEquals("limit exceeded", error.getMessage());

        verify(payment).submit(argThat(request ->
                request != null
                && "ORD-21".equals(request.orderId())
                && request.amount()
                        .compareTo(new BigDecimal("500.00")) == 0
        ));
    }
}
```

### Reading the example by technique

**Test 1 — Captor:** stubs a fixed price and checks the return value; then verifies `payment.submit(...)` and asserts the **actual** request sent through the port. A captor fits because three fields matter.

**Test 2 — Matcher:** `argThat` is used twice for two different purposes: selecting the catalog's response by SKU during Arrange, and checking a request property during Verify. It does not retain the object for later reading.

**Test 3 — Answer:** the callback reads the invocation's `sku` to compute unit price; `getAllValues()` captures both requests sent through the mock. The combination is deliberate: **Answer creates flexible input data**, **Captor observes output effects**, and **JUnit assertions check the SUT's result**.

**Test 4 — `doAnswer`:** the callback simulates a `void` port rejecting an over-limit transaction. The current SUT propagates the exception to the caller; the test confirms the error branch. In production code, if rollback or status changes were required on port failure, add separate tests for that logic.

In all four tests, mocks are supplied fresh per test lifecycle; no test mocks `CheckoutService` itself. Because `PaymentPort.submit(...)` is a `void` method, an unstubbed regular mock already **performs no real side effect**, so tests do not need `doNothing()`.

## 7. Can `ArgumentCaptor` and `ArgumentMatcher` appear together?

Yes, if you know why. Consider a port with multiple arguments:

```java
interface EventPublisher {
    void publish(String topic, PaymentRequest request);
}
```

To verify a specific topic while capturing the request:

```java
ArgumentCaptor<PaymentRequest> requestCaptor =
        ArgumentCaptor.forClass(PaymentRequest.class);

verify(publisher).publish(
        eq("payments"),
        requestCaptor.capture()
);

PaymentRequest actual = requestCaptor.getValue();
assertEquals("ORD-17", actual.orderId());
```

`eq("payments")` serves as the matcher for the first parameter, and `capture()` both acts as an argument matcher and saves the value for the second parameter; thus **every parameter in the invocation is described by a matcher** per Mockito's rule.

If you only want to verify both arguments hold exact values and the request type has reliable `equals`:

```java
verify(publisher).publish(
        "payments",
        new PaymentRequest(
                "ORD-17", new BigDecimal("250.00"), "VND")
);
```

No captor is needed. If you want a check independent of `BigDecimal` scale, `argThat(...)` or a captor with `compareTo` expresses the intent better.

## 8. Common pitfalls when using captors

### 8.1. Capturing too early or with no invocation

```java
// Wrong intent: SUT has not been called yet.
// verify(payment).submit(requests.capture());
// PaymentRequest request = requests.getValue();
```

An `ArgumentCaptor` does not track all calls unless the test executes verification with `capture()`. Always **Act first**, then verify, and finally read `getValue()`.

### 8.2. Using a captor solely inside stubbing

```java
// Not preferred:
// when(prices.unitPrice(skuCaptor.capture()))
//         .thenReturn(new BigDecimal("100.00"));
```

At the API level, a captor can participate in stubbing, yet this test style is often confusing: if the SUT skips the expected call, reading the captured value gives a less clear diagnosis than a failed verification. Use `eq`/`anyString`/`argThat` to **select stubs**, and use captors when **verifying**.

### 8.3. Forgetting call count when capturing multiple invocations

```java
sut.checkout("ORD-31", "BOOK", 1);
sut.checkout("ORD-32", "BOOK", 2);

// If both calls invoke the same method:
// verify(payment).submit(requests.capture()); // Wrong default count!

verify(payment, times(2)).submit(requests.capture());
List<PaymentRequest> all = requests.getAllValues();
```

Note that this example assumes `prices.unitPrice("BOOK")` was stubbed so the SUT can compute totals. `verify(mock)` defaults to expecting one matching call; when two are expected, use `times(2)`. Only verify the count when it is a meaningful condition: charging twice for one transaction can be a serious bug.

### 8.4. Captors do not create immutable snapshots

`ArgumentCaptor` saves **an object reference** that was passed, without automatically deep-cloning mutable DTOs. If the SUT sends an object and then modifies that same object's contents, `getValue()` may show the final state, **not the state at call time**.

Hypothetical example:

```java
class MutableRequest {
    String status;
}

MutableRequest req = new MutableRequest();
req.status = "READY";
payment.send(req);
req.status = "SENT";

// Captor collects the same req reference.
// When inspected later, status may already be SENT.
```

This illustrates references and mutation, not complete code for `PaymentPort` from section 6. When you need to confirm a *snapshot* at send time, use immutable requests (`record` or immutable DTO) or a fake/`Answer` copying the exact fields to check **right as the invocation occurs**. Never assume a captor provides a snapshot automatically.

### 8.5. Using captors on spies or shared mocks across tests

Spies can run real methods; a captor does not block a spy's real side effects. Shared mocks/captors across tests also leak stubbing, invocations, and captured values. Initialize fixtures per test; use `doReturn` or `doAnswer` to intercept real behavior when stubbing a spy.

## 9. Matcher pitfalls: `null`, identity, and overly broad predicates

**`null`:** `anyString()` and `any(PaymentRequest.class)` in modern Mockito do not match `null`; use `isNull()` or `nullable(...)` if a scenario needs them. With `argThat(req -> req.amount()...)`, add a `req != null` guard if the actual call might pass `null`.

**Equality vs. identity:** `eq(expected)` uses appropriate equality comparison; `same(expected)` checks reference identity. If the SUT is free to construct a new request with right contents, `same` can make tests fail needlessly. If a DTO class does not override data-based `equals`, use a captor or `argThat` rather than assuming `eq` compares every field.

**Overly broad predicates:** `verify(payment).submit(any(PaymentRequest.class))` only proves a non-`null` request was sent, without guaranteeing the right amount or order ID. Use a condition fitting the contract, not the broadest matcher out of convenience.

**Overly tight predicates:** checking ten fields unrelated to the requirement also makes tests brittle. Only assert key properties, or use value objects with stable equality.

**Mixing matchers and literals:** in a multi-argument call, once one argument uses a matcher, the remaining arguments must use matchers too. For example, `publish(eq("payments"), captor.capture())` is valid; `publish("payments", captor.capture())` is invalid.

## 10. `Answer` is powerful yet easily makes tests hard to maintain

`Answer` is useful for simulating complex protocols, but do not turn it into a duplicate of the SUT's algorithm:

```java
// Undesirable assumption: Answer duplicates complex discount calculation
// from product code, allowing test and SUT to share the same bug.
when(prices.unitPrice(anyString()))
        .thenAnswer(invocation -> {
            // Dozens of category, tax, promo branches...
            // Consider moving to a fake or separate tests.
            return new BigDecimal("100.00");
        });
```

Instead:

- For a fixed price, use `thenReturn(...)`.
- For a few SKUs, stub each price individually with `when(...).thenReturn(...)`.
- For a multi-SKU price catalog, consider an in-memory **fake** (e.g., `Map<String, BigDecimal>`) to represent data without duplicating complex pricing logic.
- Only use `Answer` to simulate dependency responses varying with arguments, callbacks, or failure modes that the test genuinely needs.

### `Answer` vs. `ArgumentMatcher` responsibilities

This example uses both:

```java
when(prices.unitPrice(argThat(sku ->
        sku != null && sku.startsWith("PROMO-"))))
    .thenAnswer(invocation -> {
        String sku = invocation.getArgument(0, String.class);
        return sku.endsWith("-BOOK")
                ? new BigDecimal("70.00")
                : new BigDecimal("80.00");
    });
```

- The matcher selects invocations **in the `PROMO-` group**.
- `Answer` determines the unit price **within the matched group**.
- The test calls the SUT and **asserts the result** for the SKU under test.

This snippet only illustrates how they combine, not a recommendation to always add two layers of logic. When conditions are simple enough, concrete stubs or a clear fake are usually easier to read.

## 11. When should you use a fake instead of matchers/captors/Answer?

Mockito's `mock(...)` can act as a stub when supplying responses and as a mock when tracking interactions. `spy(...)` lets you run real behavior of an object while observing/stubbing selected calls, though side effects and state require care.

A **fake** with a simple working implementation, such as an in-memory repository, fits well when the final outcome is **state** the test can observe:

```java
final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void save(Order order) {
        orders.put(order.id(), order);
    }

    @Override
    public Order findById(String id) {
        return orders.get(id);
    }
}
```

This snippet assumes the application's `OrderRepository` interface and `Order` type, with `java.util.Map` and `java.util.HashMap` imported. Each test should create a fresh fake. When the SUT saves an order, asserting on `fake.findById(...)` can reflect business behavior more closely than verifying every `save` and `findById` call.

A captor is more useful when you need to observe **an object sent across a side-effect port** that lacks easily readable fake state, such as sending email or submitting payment requests. Matchers help select stubs/arguments. `Answer` helps simulate **dynamic responses**. No single test double or tool fits every case.

## 12. Tool selection checklist

| Specific requirement | Tool to choose | Why? |
| --- | --- | --- |
| Fixed price for SKU `BOOK` | `when(...).thenReturn(...)` | No complex condition or callback needed. |
| Match every SKU starting with `PROMO-` | `argThat(...)` | Expresses call-selection condition cleanly. |
| Verify request matches full expected value and has good `equals` | `verify(mock).send(eq(expected))` or direct value | Concise, no capturing needed. |
| SUT creates request; three fields need inspection | `ArgumentCaptor` + multiple assertions | Clear failure messages and actual values. |
| Want to check one field with a short predicate | `argThat(...)` inside `verify` | No captor variable needed. |
| Dependency response varies with argument | `thenAnswer(...)` | Response logic runs at invocation time. |
| Simulate a `void` method throwing based on request | `doAnswer(...)` or `doThrow(...)` for fixed errors | `thenReturn` cannot be used on `void`. |
| Multiple sends; inspect each request | `verify(..., times(n))` + `getAllValues()` | Collects all verified arguments. |
| Ensure side effects happen in the right order | `InOrder` (optionally combined with captor) | Ordering is `InOrder`'s responsibility, not the captor's. |
| Repository with simple mutable state | In-memory fake, assert state | Less coupled to internal SUT call patterns. |
| Forbid all interactions with a port on error path | `verifyNoInteractions(...)` | Neither captor nor matcher needed since no call may occur. |

## 13. Self-check practice

**1. A test wants to know the actual email address the SUT passed to `send(EmailRequest)` and check both `recipient` and `subject`. What should you use?**  
`ArgumentCaptor<EmailRequest>` inside `verify(...)`, followed by JUnit assertions on both fields. If the request type has appropriate equality and you already have an expected object, `eq(expected)` may also suffice.

**2. In stubbing, you want every SKU starting with `VIP-` to return the same price. Use a captor, matcher, or Answer?**  
Use matcher `argThat(sku -> sku != null && sku.startsWith("VIP-"))` with `thenReturn(fixedPrice)`. No `Answer` is needed if the price is a constant.

**3. You want unit price to vary by SKU prefix when the mock is invoked. Which tool fits?**  
`thenAnswer(...)`, reading `InvocationOnMock.getArgument(...)` and returning prices per a simple rule. Consider a fake if data or logic grows more complex.

**4. Does `ArgumentCaptor.capture()` automatically prove the amount is right?**  
No. It captures the value during verification; the test must assert the amount after `getValue()`, or use a matcher checking the amount condition.

**5. `verify(payment, times(3)).submit(captor.capture())` passed. How do you read all three requests?**  
`captor.getAllValues()`. `getValue()` only gets the last captured value.

**6. Does `ArgumentCaptor` take a copy of a mutable DTO at call time?**  
No. It stores an object reference; if the object is mutated later, reading the captor may see the new state. Use immutable DTOs or take an explicit snapshot when needed.

**7. In `verify(publisher).publish("payments", captor.capture())`, what is the error?**  
Mixing a literal with a matcher (`capture()`). Fix it to `publish(eq("payments"), captor.capture())`.

**8. You want to verify the payment port is called once with the right amount. Should you only use `any(PaymentRequest.class)`?**  
Not sufficient if the amount is required. Use `eq`, `argThat`, or a captor to verify `amount`; `verify`'s default count is one matching call.

**9. Why shouldn't you use `Answer` to re-implement all of `CheckoutService`'s calculation logic?**  
Because the test double might duplicate the same bug as the SUT, producing false passes. Stub dependency responses, then assert the calculations performed by the real SUT.

## 14. Key takeaways and workflow

When preparing a new Mockito unit test, determine **what you want to prove** before picking an API:

1. Create the real SUT; inject mocks/stubs/fakes for dependencies needing isolation.
2. If fixed data is needed, stub with `thenReturn`; if calls are selected conditionally, add an `ArgumentMatcher`.
3. Only use `Answer` when the simulated response/behavior must depend on invocation arguments or needs conditional callbacks/exceptions.
4. Invoke the SUT; **assert results, state, or exceptions** first.
5. If boundary interactions need checking, use `verify`; pick a matcher for short conditions, or a captor when you need to read and assert concrete arguments.
6. Avoid locking down every helper, object identity, or call order not in the contract; when order genuinely matters, use `InOrder` on the key milestones.
7. Keep tests independent and small; avoid mocking the SUT, sharing captors, or writing `Answer`s more complex than the code under test.

**Conclusion:** `ArgumentMatcher` **selects calls by condition**; `ArgumentCaptor` **captures arguments for later inspection**; `Answer` **decides how the mock responds or behaves**. The three tools complement one another without being interchangeable. Using the right tool in the right phase makes Mockito Java unit tests clear in intent, catches business discrepancies, and stays resilient to valid refactoring.
