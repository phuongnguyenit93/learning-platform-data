# `eq`, `same`, and the Difference Between Value Equality and Object Identity

> **Argument Matchers — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> When using Mockito to isolate dependencies in Java unit tests, learners often write `verify(mock).save(expected)` or `when(mock.find(...)).thenReturn(...)`. Yet "the right argument" has two distinct meanings: **two objects with equivalent values** and **two variables pointing to the exact same object**. Mockito provides `eq(...)` and `same(...)` to express those two intents clearly. This lesson connects Java's `equals`/`==` rules with stubbing, argument matchers, verification, and `ArgumentCaptor` to avoid tests that couple too tightly to implementation details.

## 1. A Seemingly Simple Example That Easily Causes Confusion

Suppose a service builds a payment request:

```java
record PaymentRequest(String orderId, BigDecimal amount) { }

PaymentRequest expected =
        new PaymentRequest("ORD-17", new BigDecimal("250.00"));
PaymentRequest actual =
        new PaymentRequest("ORD-17", new BigDecimal("250.00"));
```

These two variables hold two different references because `new` was called twice, yet a Java record auto-generates `equals` to compare its components.

```java
assertEquals(expected, actual); // PASS: equivalent values.
assertNotSame(expected, actual); // PASS: two distinct objects.
```

When checking a call to a mock, you may want:

- **To check data:** the payment gateway receives a request with order ID `ORD-17` and amount `250.00`, regardless of whether the SUT creates a new object or forwards an existing one. This is the case for `eq(expected)`.
- **To check reference identity:** an adapter must forward **the exact object received**, without copying it. This is the case for `same(original)`.

Neither option is universally better. The question is: **does the business contract demand the right data or the exact same instance?** For value-like types such as requests, DTOs, and records, most tests care about data; for an API that must pass through a handle or mutable object unchanged, reference identity may be a real requirement.

## 2. Java Foundations: `==`, `equals`, and JUnit Assertions

On Java reference types, `a == b` checks **whether two variables share the same reference**. `a.equals(b)` is normally used to compare value semantics, **but the outcome depends on the class's `equals` implementation**.

```java
String first = new String("hello");
String second = new String("hello");

assertEquals(first, second);    // String values are equal.
assertNotSame(first, second);   // Two distinct String instances.
```

An object that does not override `equals` inherits `Object.equals`, which by default is equivalent to a same-reference check. By contrast, `String`, many library classes, and `record` types define value-based `equals` rules.

| Check | What does it compare? | Core question |
| --- | --- | --- |
| `a == b` (two references) | Object identity | Do both variables point to the same instance? |
| `a.equals(b)` | The class's equality rule | Does the class consider both objects equal? |
| `Objects.equals(a, b)` | Null-safe equality | Are two values equal, including both being `null`? |
| JUnit `assertEquals(a, b)` | Equality in an assertion | Does the actual value equal the expected value? |
| JUnit `assertSame(a, b)` | Identity in an assertion | Are the two references the same object? |
| Mockito `eq(a)` | Matcher by equality | Does the argument sent by the SUT equal `a`? |
| Mockito `same(a)` | Matcher by identity | Is the argument sent by the SUT the exact `a`? |

Note that JUnit's `assertEquals`/`assertSame` are **assertions executed on already-obtained values**. Mockito's `eq`/`same` are **argument matchers registering conditions for a mock invocation**, not two standalone assertions.

### When `equals` Is Not Defined by Value

```java
final class LegacyRequest {
    final String orderId;

    LegacyRequest(String orderId) {
        this.orderId = orderId;
    }
}

LegacyRequest a = new LegacyRequest("ORD-17");
LegacyRequest b = new LegacyRequest("ORD-17");

assertNotSame(a, b);
assertNotEquals(a, b); // No equals override: different references.
```

In this case, `eq(a)` also **does not automatically compare the `orderId` field**. For ordinary objects, Mockito relies on equality rules, so two instances with identical data but without an appropriate `equals` will not match. If you need to verify contents, use `argThat` or `ArgumentCaptor`, or design a value object with proper `equals`.

## 3. How Do Mockito `eq(...)` and `same(...)` Work?

`eq(expected)` requires **the actual argument to equal `expected` according to the value comparison** used by Mockito. For normal objects, the outcome mainly relies on `equals`. `same(reference)` requires **the actual argument to be the exact same object reference**.

```java
PaymentRequest expected =
        new PaymentRequest("ORD-17", new BigDecimal("250.00"));

verify(gateway).charge(eq(expected));
```

If the SUT called:

```java
gateway.charge(new PaymentRequest("ORD-17", new BigDecimal("250.00")));
```

then `eq(expected)` matches: the record has equal components. However, `same(expected)` will **not** match because the SUT created a different instance.

| Actual argument sent by SUT | `eq(expected)` | `same(expected)` |
| --- | :---: | :---: |
| The `expected` object itself | ✓ | ✓ |
| A `new PaymentRequest(...)` with fields equal to `expected` | ✓ | — |
| Another object with a different amount or order ID | — | — |
| A new object whose `equals` compares only by ID | Depends on `equals` | — |
| `null` when `expected` is non-`null` | — | — |

**Important:** Matchers do not create a value to compare against by themselves. `eq(...)` and `same(...)` record the matcher inside Mockito, while the return value of the matcher call during expression evaluation is merely a *dummy value*. Use them only inside Mockito invocations such as `when(...)`, `verify(...)`, and `doReturn(...).when(...)`.

### `eq` Is Not Automatically "Smarter" Than `equals`

If a class implements `equals` by checking only the order ID while ignoring the amount, `eq(request)` will accept two requests with the same order ID even if their amounts differ. Therefore, before using `eq` to verify critical data, know the **equality contract** of the argument type. For a DTO with many fields whose `equals` is unsuitable, using a captor to assert specific fields can be safer.

## 4. Complete JUnit 5 + Mockito Example

The example uses Java 17+ (for `record`), JUnit Jupiter, and Mockito. `PaymentGateway` is the mocked dependency, and `PaymentService` is the real SUT. Two methods on the SUT illustrate two different contracts: creating a new request from input data vs. forwarding the exact provided request.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.same;
import static org.mockito.Mockito.verify;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PaymentServiceTest {

    record PaymentRequest(String orderId, BigDecimal amount) { }

    interface PaymentGateway {
        void charge(PaymentRequest request);
    }

    static final class PaymentService {
        private final PaymentGateway gateway;

        PaymentService(PaymentGateway gateway) {
            this.gateway = gateway;
        }

        void submit(String orderId, BigDecimal amount) {
            // SUT deliberately creates a new request.
            gateway.charge(new PaymentRequest(orderId, amount));
        }

        void forward(PaymentRequest request) {
            // Contract: forward the exact received reference.
            gateway.charge(request);
        }
    }

    @Mock PaymentGateway gateway;
    private PaymentService sut;

    @BeforeEach
    void setUp() {
        sut = new PaymentService(gateway);
    }

    @Test
    void submit_creates_new_request_but_data_must_be_correct() {
        PaymentRequest expected = new PaymentRequest(
                "ORD-17", new BigDecimal("250.00"));

        sut.submit("ORD-17", new BigDecimal("250.00"));

        // Contract cares about data, not same instance.
        verify(gateway).charge(eq(expected));
    }

    @Test
    void forward_must_pass_exact_provided_object() {
        PaymentRequest original = new PaymentRequest(
                "ORD-18", new BigDecimal("100.00"));

        sut.forward(original);

        // This contract intentionally forbids replacing the object.
        verify(gateway).charge(same(original));
    }

    @Test
    void use_captor_to_inspect_request_fields() {
        sut.submit("ORD-19", new BigDecimal("75.00"));

        ArgumentCaptor<PaymentRequest> captor =
                ArgumentCaptor.forClass(PaymentRequest.class);
        verify(gateway).charge(captor.capture());

        PaymentRequest sent = captor.getValue();
        assertEquals("ORD-19", sent.orderId());
        assertEquals(new BigDecimal("75.00"), sent.amount());
    }

    @Test
    void captor_can_also_check_reference_when_needed() {
        PaymentRequest original = new PaymentRequest(
                "ORD-20", new BigDecimal("25.00"));

        sut.forward(original);

        ArgumentCaptor<PaymentRequest> captor =
                ArgumentCaptor.forClass(PaymentRequest.class);
        verify(gateway).charge(captor.capture());

        assertSame(original, captor.getValue());
    }
}
```

**Meaning of each test:**

1. `submit_creates_new_request_but_data_must_be_correct`: the SUT creates a new object; `eq` checks that the request sent to the gateway has the **expected contents**.
2. `forward_must_pass_exact_provided_object`: requires forwarding the same instance; `same` expresses this contract precisely.
3. `use_captor_to_inspect_request_fields`: uses `ArgumentCaptor` when you want to inspect specific important business fields individually.
4. `captor_can_also_check_reference_when_needed`: the captor reads the actual object sent, then JUnit `assertSame` checks reference identity. This is an alternative to `same(...)` in verification when multiple assertions are needed.

None of the tests mock `PaymentService`; mocking the SUT itself would only test Mockito returning setup values without running real logic. Each test gets independent mocks via `MockitoExtension` under JUnit 5's default lifecycle.

### Why Should `same` Not Be Used in the First Test?

`submit(...)` intentionally creates a new object. If a test wrote:

```java
PaymentRequest expected =
        new PaymentRequest("ORD-17", new BigDecimal("250.00"));

sut.submit("ORD-17", new BigDecimal("250.00"));

// Wrong intent for a contract that only requires equal data:
// verify(gateway).charge(same(expected));
```

Verification will fail to match even though the amount and order ID are completely right. The test imposed an extra requirement of **using the exact same instance** that the business contract does not require. When refactoring from reusing requests to creating new immutable requests, a `same` test without a business reason becomes brittle.

## 5. `eq` and `same` in Stubbing: Returning Data for the Right Condition

Matchers are not only for `verify`. They also stub a dependency based on the arguments the SUT sends.

Suppose we have an interface:

```java
interface QuoteProvider {
    BigDecimal quote(PaymentRequest request);
}
```

Stubbing by **value**:

```java
QuoteProvider provider = mock(QuoteProvider.class);
PaymentRequest template =
        new PaymentRequest("ORD-21", new BigDecimal("20.00"));

when(provider.quote(eq(template)))
        .thenReturn(new BigDecimal("19.00"));

// A NEW request with equal values still matches:
BigDecimal price = provider.quote(
        new PaymentRequest("ORD-21", new BigDecimal("20.00")));
assertEquals(new BigDecimal("19.00"), price);
```

Stubbing by **identity**:

```java
QuoteProvider provider = mock(QuoteProvider.class);
PaymentRequest original =
        new PaymentRequest("ORD-22", new BigDecimal("20.00"));

when(provider.quote(same(original)))
        .thenReturn(new BigDecimal("18.00"));

// The stubbed response applies only to original itself:
assertEquals(new BigDecimal("18.00"), provider.quote(original));
```

In the second snippet, calling `provider.quote(new PaymentRequest("ORD-22", ...))` will not match `same(original)`. With return type `BigDecimal`, if no stub matches, a regular mock uses its default answer, typically `null`.

These two snippets only illustrate **the matcher mechanism**; in meaningful unit tests, instantiate a real SUT that calls `provider.quote(...)` and assert the SUT's output. There is no need to write tests solely to assert that Mockito returns the value you just stubbed.

### Do Not Combine Both Without Reason

If on the **same mock and same method** you declare both `eq(original)` and `same(original)`, a call with `original` itself can match both. Mockito prioritizes the matching stubbing declared last. That makes setup unpredictable, especially under strict stubbing where one stub gets shadowed and goes unused. It is better to decide upfront whether **equality or identity** is the testing boundary, and declare only the necessary condition.

## 6. With Multiple Parameters: Do Not Mix Matchers and Literals

Mockito requires that when **one argument of the same invocation** uses an argument matcher, the remaining arguments must also use matchers. This rule applies to `when`, `verify`, and the `doReturn`/`doThrow` family.

Consider the interface:

```java
interface EventPublisher {
    void publish(String topic, PaymentRequest request);
}
```

Invalid syntax:

```java
// WRONG: first argument is a literal, second is a matcher.
// verify(publisher).publish("payments", same(request));
```

Valid syntax:

```java
verify(publisher).publish(eq("payments"), same(request));
```

Or if both are concrete values and the class has a suitable `equals`:

```java
verify(publisher).publish("payments", expectedRequest);
```

Mockito normally uses equality to compare plain arguments passed directly to `verify`/`when`. Thus, `eq(expected)` is not mandatory when **all** arguments are literals or objects, but is very useful to satisfy the rule when another parameter uses a matcher.

Common matchers used alongside them:

| Matcher | Purpose | Example |
| --- | --- | --- |
| `eq(value)` | Compare by value/equality. | `eq("payments")` |
| `same(reference)` | Compare same reference. | `same(request)` |
| `any(PaymentRequest.class)` | Accept an object of the specified type (non-`null` in modern Mockito). | `any(PaymentRequest.class)` |
| `isNull()` | Match only `null`. | `isNull()` |
| `nullable(PaymentRequest.class)` | Accept an object of the right type or `null`. | `nullable(PaymentRequest.class)` |
| `argThat(predicate)` | Condition by fields or business rules. | `argThat(r -> r != null && ...)` |

`eq` and `same` are matchers in `org.mockito.ArgumentMatchers`. The corresponding static imports are `import static org.mockito.ArgumentMatchers.eq;` and `import static org.mockito.ArgumentMatchers.same;`.

## 7. Subtle Edge Cases: `null`, Data Types, and the Equality Contract

### `null`

If you want to verify a dependency receives a `null` argument, use `isNull()` to express the intent clearly:

```java
verify(repository).find(isNull());
```

`eq(null)` also expresses equality with `null`, but `isNull()` is easier to read; `same(null)` also expresses the same `null` reference, though it is rarely a good business-oriented choice. Do not assume `any(SomeType.class)` matches `null` in modern Mockito; use `nullable(...)` when you genuinely want to accept both cases.

### `String` and the String Pool

```java
String a = new String("ORD-17");
String b = new String("ORD-17");

assertEquals(a, b);
assertNotSame(a, b);
```

Do not use `same("ORD-17")` to check "correct order ID": Java has a string pool, so literals may share references incidentally, whereas dynamically constructed strings can be distinct instances. `eq("ORD-17")` reflects the intent much better.

### `BigDecimal` and Scale

```java
BigDecimal x = new BigDecimal("10.0");
BigDecimal y = new BigDecimal("10.00");

assertNotEquals(x, y);
assertEquals(0, x.compareTo(y));
```

`BigDecimal.equals` considers both value and **scale**, so records containing these two numbers may also not be equal by `equals`. For payment requests, clarify whether scale is part of the contract. If the business rule only needs numerical equality, you can use `ArgumentCaptor` with `compareTo(...)` or a custom matcher:

```java
verify(gateway).charge(argThat(request ->
        request != null
        && "ORD-17".equals(request.orderId())
        && request.amount().compareTo(new BigDecimal("250.00")) == 0
));
```

The predicate checks each field the business genuinely cares about rather than relying on default `equals`. However, do not write a predicate so long that it duplicates the SUT's business logic.

### Mutable Objects and `equals`

For a mutable DTO, `equals` might depend on fields allowed to change. If the SUT mutates the same object after sending it, inspecting the same reference later may observe the modified state instead of the data at send time. When you need a *snapshot* of the data at invocation time, consider:

- Using an immutable value object to hold the request.
- Using a fake that stores an immutable copy upon receipt.
- Testing through an interface taking immutable data instead of passing a shared mutable object.

`ArgumentCaptor` keeps a reference to the recorded argument; **it does not deep-copy the object**. Therefore a captor is not an automatic snapshot solution if the object is mutated afterward.

### `equals` on Arrays and Collections

`List.equals` compares contents in order. Java arrays use `Object.equals` if `array.equals(other)` is called directly, whereas Mockito has array content-comparison logic when using certain matchers such as `eq`; `same(array)` still checks only for the same array instance. For arrays, you can use `aryEq(...)` to clearly state element-wise comparison. Do not assume all data types use the same equality mechanism; verify the contract of both the type and the matcher you choose.

## 8. `ArgumentCaptor`, `argThat`, or `eq`/`same`?

These four approaches serve different levels of granularity:

| Approach | Use when | Avoid when |
| --- | --- | --- |
| `eq(expected)` | You have a value object with reliable `equals` and want to check full contract contents. | Only a few fields matter, or `equals` ignores an important field. |
| `same(reference)` | The contract mandates passing the exact object, e.g., an identity token, handle, or specific mutable instance. | You only want the data to have the right values. |
| `argThat(predicate)` | You have a short condition on one or a few fields, or numeric comparison differing from `equals`. | The predicate becomes too long, hard to read, or prone to `null` errors. |
| `ArgumentCaptor` | You want to extract the actual request to assert multiple fields with JUnit or get clear failure messages. | You only need a simple value check where `eq` is already clear. |

`ArgumentCaptor` is useful for verification after the SUT runs:

```java
ArgumentCaptor<PaymentRequest> captor =
        ArgumentCaptor.forClass(PaymentRequest.class);

verify(gateway).charge(captor.capture());

PaymentRequest actual = captor.getValue();
assertEquals("ORD-17", actual.orderId());
assertEquals(new BigDecimal("250.00"), actual.amount());
```

If the same object reference is part of the contract, you can use `assertSame(original, captor.getValue())`. If the `same` condition is the only check needed, `verify(gateway).charge(same(original))` is more concise.

**Avoid capturing inside stubbing unnecessarily.** If the SUT does not call the stub, captured values can be hard to diagnose; it is usually clearer to stub responses with `when(...)`, call the SUT, and then capture and assert during verification.

## 9. Order of Writing Tests: Important Data and Side Effects Before Implementation Details

A good unit test needs to answer **"Is the behavior right?"**, not merely **"Did Mockito record a call?"**.

For an invoicing service, you should:

1. Use stubs to supply data for dependencies such as a price catalog; if matching requests by data, use `eq(...)` or `argThat(...)`.
2. Call **the real SUT**.
3. Assert amounts, outputs, or state using JUnit.
4. If the SUT must execute a payment or send a notification, verify the **business effect** and meaningful arguments.
5. Check reference identity with `same(...)` only when **not copying the object** is a real requirement, not out of habit.

For example, if the SUT changes from manually constructing a request to using a factory returning a new record with the same data, an `eq` test on the payment gateway still passes. A `same` test forcing a specific instance fails despite no wrong business behavior—a sign that the test is coupled too tightly to implementation details.

Conversely, if business rules involve identity—such as forwarding an externally managed session/transaction object—substituting a copy with identical fields could still be wrong: in that case `same` carries real value.

## 10. Common Mistakes and How to Spot Them

**Mistake 1 — Using `same` thinking it "compares more strictly."**

```java
PaymentRequest expected = new PaymentRequest(
        "ORD-17", new BigDecimal("250.00"));

// Wrong if the SUT is allowed to create a new PaymentRequest:
// verify(gateway).charge(same(expected));

// If the contract is accurate payment data:
verify(gateway).charge(eq(expected));
```

**Mistake 2 — Using `eq` when the class lacks value-based `equals`.**

Two different `new LegacyRequest("ORD-17")` instances do not match just because their fields match. Use a captor/`argThat`, or define proper equality when the type is genuinely a value object.

**Mistake 3 — Mixing literals and matchers.**

```java
// Wrong:
// verify(publisher).publish("payments", same(original));

// Right:
verify(publisher).publish(eq("payments"), same(original));
```

**Mistake 4 — Calling a matcher as a normal comparison function.**

```java
// Wrong semantics, not a value check:
// boolean matches = eq(expected).equals(actual);

// Right with JUnit:
assertEquals(expected, actual);
```

Matchers must reside inside a mock method during stubbing/verification. Using a matcher in the wrong context can also leave unconsumed matcher state and trigger Mockito errors on a subsequent call.

**Mistake 5 — Verifying an object without checking critical fields.**

If `PaymentRequest.equals` is based only on `orderId` and ignores `amount`, `eq(expected)` can pass when the amount is wrong. Use a captor to assert `amount`, or fix the value object's equality contract.

**Mistake 6 — Using `same` or `verifyNoMoreInteractions` for every internal call.**

Tests become tied to object construction methods or helper sequences. Verify only interactions across boundaries required by business rules; prefer assertions on outputs.

## 11. Quick Decision Table

| Testing Requirement | Choice |
| --- | --- |
| Dependency receives a new record with expected fields | `eq(expectedRecord)` |
| Dependency must receive the exact object passed by the caller, not a copy | `same(original)` |
| Want to prove returned data or state is right | `assertEquals` / appropriate JUnit assertion |
| Want to prove two variables are the exact same object | `assertSame` in JUnit |
| Care only about order ID, ignoring remaining fields | `argThat(req -> ...)` or captor |
| Need to assert multiple fields of the actual request | `ArgumentCaptor` + assertions |
| One parameter of a multi-parameter method uses a matcher | Use matchers on all parameters, e.g., `eq(...)` and `same(...)` |
| Compare money numerically, ignoring scale | `argThat` with `compareTo` or capture then assert |
| SUT must not call dependency | `verifyNoInteractions(...)` or `verify(..., never())` if required by contract |
| SUT calls dependency once with accurate data | `verify(mock).method(eq(expected))` (defaults to once) |

## 12. Knowledge Self-Check

**1. Two `new PaymentRequest("A", 10.00)` objects have the same data. Do `eq` and `same` behave identically?**  
No. If the request implements value-based `equals` (such as a `record`), `eq` matches; `same` matches only when it is the exact same instance.

**2. Does `eq` automatically compare all fields of a class that does not override `equals`?**  
No. For ordinary classes inheriting `Object.equals`, default equality only recognizes the same reference. Use a value object or field-based matcher/captor.

**3. Why is `same("ABC")` unsuitable for checking an SKU code?**  
Because the string pool and string creation mechanics can affect identity; the requirement is data equality, so use `eq("ABC")` or a direct String argument.

**4. Is `verify(publisher).publish("orders", same(request))` valid?**  
No. In a Mockito invocation, if one parameter uses a matcher, the remaining parameters must also use matchers. Write `publish(eq("orders"), same(request))`.

**5. When is `assertSame(original, captor.getValue())` better than `verify(mock).send(same(original))`?**  
When besides identity you want to assert additional properties of the argument or need specific assertion messages. If you only check identity, `same` suffices.

**6. `BigDecimal("10.0")` and `BigDecimal("10.00")` are numerically equal. Do they match the `eq` matcher by equality?**  
No under `BigDecimal.equals`, because their scales differ. When the business only cares about numerical value, use `compareTo(...) == 0` via `argThat`/captor.

**7. When refactoring the SUT to create a new DTO with unchanged data, which verify test is less brittle?**  
`eq(expectedDto)`, provided the DTO has contract-aligned equality. `same(expectedDto)` is reasonable only when preserving identity is mandatory.

**Key takeaway:** `eq` asks **"does the argument equal this value by its equality contract?"**, whereas `same` asks **"is this the exact same object?"**. Use `eq` for data and value objects, `same` for contracts requiring identity, and `argThat`/`ArgumentCaptor` when specific field inspection is needed. Choose matchers according to business requirements rather than implementation details, so stubbing and verification remain both clear and resilient to refactoring.
