# What Happens When Calling an Unstubbed Method

## 1. An unstubbed mock can still return a value

In the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, we use test doubles and Mockito to isolate dependencies when writing Java unit tests. A fundamental question in the **Default Behavior** chapter is: once a mock has been created, if we **have not used `when(...).thenReturn(...)`, `doReturn(...)`, or another stubbing mechanism** for a method, what happens when that method is called?

With a standard Mockito mock, the method **does not execute the real logic**. Mockito records the invocation and applies a default response mechanism called the **default answer**. In the standard configuration, this is `RETURNS_DEFAULTS`: returning `0`, `false`, `null`, or an appropriate empty value for certain return types. For `void` methods, the call normally produces no side effects. In most cases, Mockito **does not throw an exception** simply because you forgot to stub.

Short example:

~~~java
import static org.mockito.Mockito.mock;

interface PaymentGateway {
    boolean charge(String orderId, long cents);
}

PaymentGateway gateway = mock(PaymentGateway.class);

boolean charged = gateway.charge("ORD-1", 10_000L);
// charged == false: this is the default value for boolean.
// No real payment request was sent.
~~~

Looking only at the value `false`, a reader can easily assume the payment gateway processed and declined the transaction. In reality, **no real payment gateway ran**: the response came from an unstubbed mock. This is the source of many green tests that lack real meaning.

This lesson helps you:

- Predict the outcome when calling an unstubbed method on a standard mock.
- Distinguish **Mockito default values** from real business results or stubbed responses.
- Understand why a `void` method can "do nothing" yet still be recorded for `verify`.
- Spot bugs caused by forgetting to stub, stubbing with the wrong arguments, or misusing `null` or empty collections.
- Know when to configure `when(...).thenReturn(...)`, when to use a fake/real object, and when stubbing is unnecessary.
- Recognize other options such as `RETURNS_SMART_NULLS`, `RETURNS_MOCKS`, `RETURNS_DEEP_STUBS`, or spies, along with their limitations.

> **Working assumption:** Mockito is used with its standard default answer (without a global custom configuration or a separate `defaultAnswer`), JUnit Jupiter, and Java 17+. Default values may differ when a project selects another answer or when behavior is stubbed. The explanations focus on the common contract of Mockito 5.x.

## 2. Mocks, stubs, and unstubbed invocations

Creating a mock:

~~~java
CustomerDirectory directory = mock(CustomerDirectory.class);
~~~

Creating a mock does **not** mean you have configured behavior for every method. When calling:

~~~java
Customer customer = directory.findCustomer("C-001");
~~~

Mockito determines the return value in the following general order:

1. Does the invocation match a configured stubbing? If yes, use the stubbed answer.
2. If not, use the mock's **default answer**; for a standard `mock(Class)`, this is `RETURNS_DEFAULTS`.
3. If it is an observable invocation, Mockito records its details so that `verify(...)` can be called later.

`when(...).thenReturn(...)` is **stubbing**, meaning configuring a response for a specific situation:

~~~java
Customer expected = new Customer("C-001", "Lan");

when(directory.findCustomer("C-001"))
    .thenReturn(expected);
~~~

Afterwards:

~~~java
Customer actual = directory.findCustomer("C-001");
// actual is expected, no longer the default null.
~~~

Not stubbing does not mean "Mockito ignores the call." And **calling a mock** does not mean "the real implementation ran." These two misconceptions must be kept clearly separate when writing unit tests.

### Decision diagram

~~~mermaid
flowchart TD
    A["Code under test calls a method on a mock"] --> B{"Is there a matching stubbing?"}
    B -->|Yes| C["Return stubbed response or execute Answer"]
    B -->|No| D["Use the mock's default answer"]
    D --> E["0 / false / null / empty object depending on type"]
    D --> F["void: no real side effects by default"]
    C --> G["Invocation can be verified per Mockito semantics"]
    E --> G
    F --> G
~~~

Here, **a matching stubbing** includes both the method name and the argument list according to the declared literals/matchers. Stubbing for one set of arguments does not automatically apply to all calls to the same method.

## 3. Common default values table

With `RETURNS_DEFAULTS` on a standard Mockito mock, typical results are:

| Declared return type | Result when unstubbed | Proper interpretation |
| --- | --- | --- |
| `boolean` | `false` | Default value; does not prove a business condition is false |
| `byte`, `short`, `int`, `long` | `0` in the corresponding type | Does not prove real quantity, price, or balance is 0 |
| `float`, `double` | `0.0` in the corresponding type | Only a default response |
| `char` | Character `'\u0000'` | Not a business-meaningful character |
| Certain wrappers such as `Boolean`, `Integer`, `Long` | Corresponding default value, such as `false` or `0` | Wrappers do not necessarily return `null` |
| `String` | Normally `null` | Must not be assumed to be an empty string |
| Business objects such as `Customer` | Normally `null` | May cause `NullPointerException` if code uses it immediately |
| Common `List`, `Set`, `Map` | Appropriate empty collection | Not real data; do not assume the collection is mutable |
| `Optional<T>` and supported variants | `Optional.empty()` | Does not prove the data source actually returned "not found" |
| `Stream<T>` and supported variants | Empty stream | The empty result comes only from the mock |
| `void` | No return value; normally does nothing | The invocation can still be verified with `verify` |

Special values for some other types (such as time types or methods inherited from `Object`) depend on Mockito's answer rules. This table highlights types commonly found in business code; it is not a guarantee that **every** collection type, wrapper, or object type is handled identically across all versions.

With `RETURNS_DEFAULTS`, methods such as `toString()`, `equals(...)`, and `hashCode()` have special handling so that a mock can behave like a Java object. Do not use them as evidence of business behavior and do not interpret them under the general `null` rule.

**Key takeaway:** `String` should not be assumed to be `""`; domain objects are not automatically created in the standard mode; and `Optional.empty()` or an empty collection can let code continue down the "no data" branch without raising an error.

References: [Mockito `RETURNS_DEFAULTS`](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/Mockito.html) and [`ReturnsEmptyValues` description](https://javadoc.io/static/org.mockito/mockito-core/5.14.2/org/mockito/internal/stubbing/defaultanswers/ReturnsEmptyValues.html).

## 4. Observing default values directly with JUnit

Below is a self-contained example using common data types. Place the interface and record in the same package `example.mocking`, and the test class under `src/test/java/example/mocking`.

~~~java
package example.mocking;

import java.util.List;
import java.util.Optional;
import java.util.stream.Stream;

record Customer(String id, String name) {}

interface ExamplePort {
    int itemCount();
    Integer boxedCount();
    boolean enabled();
    Boolean boxedEnabled();
    String label();
    Customer customer();
    List<String> tags();
    Optional<String> optionalCode();
    Stream<String> names();
    void send(String message);
}
~~~

Observation test:

~~~java
package example.mocking;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;

class DefaultAnswerTest {

    @Test
    void returnsDefaultsWithoutStubbing() {
        ExamplePort port = mock(ExamplePort.class);

        assertEquals(0, port.itemCount());
        assertEquals(0, port.boxedCount());
        assertFalse(port.enabled());
        assertEquals(Boolean.FALSE, port.boxedEnabled());

        assertNull(port.label());
        assertNull(port.customer());

        assertTrue(port.tags().isEmpty());
        assertTrue(port.optionalCode().isEmpty());
        assertEquals(0L, port.names().count());
    }

    @Test
    void unstubbedVoidDoesNothingButIsRecorded() {
        ExamplePort port = mock(ExamplePort.class);

        assertDoesNotThrow(() -> port.send("hello"));

        verify(port).send("hello");
    }
}
~~~

In the first test:

- No method is stubbed; each assertion reads the default value provided by Mockito.
- `port.tags()` is an empty collection, so the test can check `isEmpty()`. Do not rely on mutating that collection to change mock state.
- `port.optionalCode()` is an `Optional.empty()`, not an actual lookup.
- `port.names().count()` equals 0 because of an empty stream, not because the system queried a list of names.
- If `port.label()` is replaced with `port.label().trim()`, the code will normally hit a `NullPointerException` because the string is `null`.

In the second test, `send("hello")` does not send a real message, yet **it is recorded**, so `verify(port).send("hello")` succeeds. There is no contradiction: "no real side effects" and "an invocation occurred on the mock" are two separate things.

### Do not confuse with initialization values of a real object

If you instantiate a real Java object, an uninitialized `int` field may default to 0, but its methods still run the real implementation and may access data, perform I/O, or throw exceptions. On a standard Mockito mock, methods **do not execute the real implementation**, and return values come from the answer mechanism. Both situations may produce the same number 0, yet their testing meaning is completely different.

## 5. A business scenario easily masked by default responses

Suppose a checkout service calculates the amount after discount, logs a payment attempt, and calls the payment gateway:

~~~java
package example.checkout;

record CheckoutResult(boolean paid, long chargedCents) {}

interface DiscountPolicy {
    long discountCents(String customerId);
}

interface PaymentGateway {
    boolean charge(String orderId, long amountCents);
}

interface AuditSink {
    void recordChargeAttempt(String orderId, long amountCents);
}

final class CheckoutService {
    private final DiscountPolicy discounts;
    private final PaymentGateway gateway;
    private final AuditSink audit;

    CheckoutService(
        DiscountPolicy discounts,
        PaymentGateway gateway,
        AuditSink audit
    ) {
        this.discounts = discounts;
        this.gateway = gateway;
        this.audit = audit;
    }

    CheckoutResult checkout(
        String orderId, String customerId, long subtotalCents
    ) {
        long discount = discounts.discountCents(customerId);
        long amount = subtotalCents - discount;

        if (amount < 0) {
            throw new IllegalArgumentException("Invalid discount");
        }

        audit.recordChargeAttempt(orderId, amount);
        boolean paid = gateway.charge(orderId, amount);
        return new CheckoutResult(paid, amount);
    }
}
~~~

This is a minimal example for observing Mockito. A real service would also need to handle negative discounts, overflow, timeouts, indeterminate transactions, and idempotency according to its own contract.

### A test with zero stubbing: it can still run to completion

~~~java
package example.checkout;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;

class CheckoutDefaultBehaviorTest {

    @Test
    void demonstratesUnstubbedResponses() {
        DiscountPolicy discounts = mock(DiscountPolicy.class);
        PaymentGateway gateway = mock(PaymentGateway.class);
        AuditSink audit = mock(AuditSink.class);

        CheckoutService service =
            new CheckoutService(discounts, gateway, audit);

        CheckoutResult result = service.checkout(
            "ORD-10", "C-10", 10_000L
        );

        // discountCents() unstubbed -> 0
        // charge() unstubbed -> false
        assertEquals(
            new CheckoutResult(false, 10_000L),
            result
        );

        // void on the audit mock does not persist a real log,
        // but Mockito recorded the invocation.
        verify(audit).recordChargeAttempt("ORD-10", 10_000L);
        verify(gateway).charge("ORD-10", 10_000L);
    }
}
~~~

This test can pass **green** even without a real discount policy or real payment gateway. It only confirms that `CheckoutService` handles **the mock's default responses** in the observed manner.

We can learn how Mockito behaves from such a test; however, **it cannot be treated as a business-meaningful declined-payment test**. If the goal is to test the payment gateway's decline branch, explicitly stub `false` so readers know this scenario was intentionally set up.

### An intentional test: stubbing key responses

For example, the case where a customer receives a 1,000-cent discount and payment succeeds:

~~~java
@Test
void calculatesDiscountAndConfirmsPayment() {
    DiscountPolicy discounts = mock(DiscountPolicy.class);
    PaymentGateway gateway = mock(PaymentGateway.class);
    AuditSink audit = mock(AuditSink.class);

    when(discounts.discountCents("C-20"))
        .thenReturn(1_000L);
    when(gateway.charge("ORD-20", 9_000L))
        .thenReturn(true);

    CheckoutService service =
        new CheckoutService(discounts, gateway, audit);

    CheckoutResult result = service.checkout(
        "ORD-20", "C-20", 10_000L
    );

    assertEquals(
        new CheckoutResult(true, 9_000L),
        result
    );
    verify(gateway).charge("ORD-20", 9_000L);
    verify(audit).recordChargeAttempt("ORD-20", 9_000L);
}
~~~

The `when(...).thenReturn(...)` lines **create indirect inputs** for the test. The assertions and verifications that follow are what actually test the behavior:

- `CheckoutResult` reflects the correct total amount and payment outcome.
- `PaymentGateway` is called with the expected amount to charge.
- `AuditSink` receives the expected request to record the charge attempt.

**Why don't we need to stub `AuditSink.recordChargeAttempt(...)`?** Because it is a `void` method and the test only needs to verify that the call occurred, without simulating a real side effect. We can call `verify` directly.

### Decline tests should also be explicitly stubbed

~~~java
when(discounts.discountCents("C-21"))
    .thenReturn(1_000L);
when(gateway.charge("ORD-21", 9_000L))
    .thenReturn(false);
~~~

Even though an unstubbed mock also normally returns `false`, declaring `thenReturn(false)` is valuable when **being declined is a core premise** of the test. Readers immediately understand why the test enters the decline branch and can switch to the success branch without guessing.

## 6. Argument-specific stubbing: stubbed, yet calls still fall back to defaults

A method is stubbed only for **exact matching invocations**. Suppose:

~~~java
PaymentGateway gateway = mock(PaymentGateway.class);

when(gateway.charge("ORD-30", 9_000L))
    .thenReturn(true);
~~~

On a standard mock without strict stubbing checks enabled, the following call **does not match**:

~~~java
boolean accepted = gateway.charge("ORD-30", 10_000L);
// accepted == false per standard default answer,
// because the amount differs from the stubbed 9_000L.
~~~

Mockito did not "change its mind" about the payment; the test simply did not configure a response for a call with 10,000 cents. That is why, when a test unexpectedly enters the wrong branch, you should inspect the actual arguments rather than assuming the payment gateway declined.

With JUnit Jupiter integrating `MockitoExtension` and strict stubbing, some calls with mismatched arguments can raise an error about mismatched or unused stubbing, depending on configuration and context. **Strict stubbing does not change the contract's meaning:** calls must match the configuration or you must handle the default answer explicitly.

### Argument matchers: relax only what does not matter

When the order ID is dynamic but the amount must be exact, use matchers intentionally:

~~~java
import static org.mockito.ArgumentMatchers.*;

when(gateway.charge(anyString(), eq(9_000L)))
    .thenReturn(true);
~~~

Mockito requires **every argument in the same invocation** to be expressed with a matcher if any argument uses a matcher. The following example is invalid:

~~~java
// Invalid: mixing a matcher with a raw value.
when(gateway.charge(anyString(), 9_000L))
    .thenReturn(true);
~~~

Valid example:

~~~java
when(gateway.charge(anyString(), eq(9_000L)))
    .thenReturn(true);
~~~

Do not replace every argument with `any()` or `anyLong()` when the exact value is what you need to prove. A test verifying the charged amount can become meaningless if the stub always returns success for any amount, including an incorrectly calculated one.

### Two more notes on matchers

- Mockito's `anyString()` **does not match `null`**. If the code passes `null`, the stubbing may not apply.
- Matchers must also match the **argument types**. Check method signatures and overloads when a test produces puzzling results.

## 7. Unstubbed void methods: do nothing yet can still be verified

A common misconception is thinking you must stub every `void` method before a test can run:

~~~java
interface EventPublisher {
    void publish(String eventId);
}
~~~

With a standard mock:

~~~java
EventPublisher publisher = mock(EventPublisher.class);

// No need for when/doNothing for a void method to work on a mock.
publisher.publish("E-1");

// The call is recorded even though no real event is sent.
verify(publisher).publish("E-1");
~~~

`doNothing().when(publisher).publish("E-1")` is usually redundant on a default mock. Only use it when there is a clear reason: for example, configuring the behavior of a **spy** or setting up a complex sequence of responses.

If you want to simulate a failure when publishing, you can deliberately stub an exception:

~~~java
import static org.mockito.Mockito.*;

EventPublisher publisher = mock(EventPublisher.class);

doThrow(new IllegalStateException("Broker unavailable"))
    .when(publisher).publish("E-2");

// Calling publisher.publish("E-2") will now throw the exception.
~~~

This differs from default behavior: the test has configured **an intentional behavior** for the invocation.

A mock does not publish real events, write to a real database, or print real logs just because the code calls a `void` method. `verify` proves the call was **sent to the mock collaborator**; it does not prove external side effects completed.

## 8. Why do default values sometimes cause NullPointerException?

Suppose there is a repository:

~~~java
record Customer(String id, String name) {}

interface CustomerRepository {
    Customer getById(String id);
}
~~~

Code under test:

~~~java
String customerName(CustomerRepository repository, String id) {
    return repository.getById(id).name();
}
~~~

If `repository` is an unstubbed mock, `getById(...)` normally returns `null`. Calling `.name()` on `null` causes a `NullPointerException`.

That does not mean Mockito has a bug; the test used a mock that had not been given the necessary response. You should configure a meaningful value:

~~~java
CustomerRepository repository = mock(CustomerRepository.class);

when(repository.getById("C-1"))
    .thenReturn(new Customer("C-1", "Lan"));

assertEquals("Lan", customerName(repository, "C-1"));
~~~

If the contract allows a customer not to exist, consider designing the interface to return `Optional<Customer>` and explicitly testing the `Optional.empty()` branch. However, **a default empty `Optional` returned by a mock also does not by itself prove** the real data source lacked the customer. You must distinguish a condition intentionally set up by the test from a fallback mechanism.

### Why shouldn't you "fix" every NPE with deep stubs?

Mockito provides `RETURNS_DEEP_STUBS` to automatically create mocks across call chains such as `a.getB().getC()`. This can let a test run without stubbing each level, but it often hides overly deep data structures and couples the test to internal call chains.

For simple domain objects, it is better to use **real objects**:

~~~java
Customer customer = new Customer("C-1", "Lan");
when(repository.getById("C-1")).thenReturn(customer);
~~~

If the structure is complex, you can use a builder or factory to create test data instead of mocking every getter. Prefer real data when logic has no I/O, and only mock dependency boundaries that need isolation.

## 9. The default answer can be changed

`RETURNS_DEFAULTS` is the standard mode, but Mockito allows specifying a **different default answer** when creating a mock. In that case, the result of an unstubbed call may differ from the table in Section 3.

| Option | Main idea | Considerations |
| --- | --- | --- |
| `RETURNS_DEFAULTS` | Returns default values appropriate for the type | Simple, clear, and sufficient for most unit tests |
| `RETURNS_SMART_NULLS` | Attempts helpful answers; for mockable types, may return a SmartNull to diagnose unstubbed calls | Use when locating the source of an NPE; does not replace business stubbing |
| `RETURNS_MOCKS` | If no suitable empty value exists, attempts to create a mock for the return type | Easily lets code keep running and hides missing configuration |
| `RETURNS_DEEP_STUBS` | Allows stubbing/verifying across nested mock chains | Easily couples tests to deep call structures |
| `CALLS_REAL_METHODS` | Calls the real implementation for unstubbed methods | Can cause side effects and depend on real state; no longer a mock returning only defaults |

Example creating a mock using SmartNull:

~~~java
import static org.mockito.Mockito.*;

CustomerRepository repository =
    mock(CustomerRepository.class, RETURNS_SMART_NULLS);

// For mockable return types, Mockito may return a SmartNull;
// an error upon use will point back to the unstubbed call.
// Do not assume every type always returns a SmartNull.
~~~

Not every reference type returns a SmartNull: Mockito may return a standard empty value or `null`, depending on whether the type is mockable and which answer rules apply. Do not design business requirements around a test double's diagnostic exception.

Example of deep stubs, **only to recognize the mechanism**:

~~~java
interface OrderApi {
    CustomerApi customer();
}

interface CustomerApi {
    String name();
}

OrderApi api = mock(OrderApi.class, RETURNS_DEEP_STUBS);
when(api.customer().name()).thenReturn("Lan");
~~~

The chain above is convenient for working with hard-to-change APIs, but tests are usually more durable when using a real object for data and stubbing only a single boundary point.

### Spies are not like default mocks

~~~java
class PriceCalculator {
    long total(long unitPrice, int quantity) {
        return Math.multiplyExact(unitPrice, quantity);
    }
}

PriceCalculator calculator = spy(new PriceCalculator());

long amount = calculator.total(2_000L, 3);
// amount == 6_000L: a spy normally runs the real method
// when no stubbing is present.
~~~

With a spy, an unstubbed call **normally runs the real logic**. When you need to stub a spy while avoiding calling the real method during setup, use the `doReturn(...).when(spy).method(...)` form:

~~~java
doReturn(5_000L).when(calculator)
    .total(2_000L, 3);
~~~

Avoid overusing spies just to verify internal methods; using real objects for pure calculations and mocks/fakes for dependencies at business boundaries is usually easier to understand.

## 10. Strict stubbing does not mean every unstubbed call is forbidden

When a test uses:

~~~java
@ExtendWith(MockitoExtension.class)
class SomeTest {
    @Mock
    PaymentGateway gateway;
}
~~~

The Mockito Jupiter extension normally applies **strict stubbing** to catch unnecessary or inconsistent stub configurations, such as a stub that is never used or a call that shows signs of argument mismatch.

This is different from a policy where **every unstubbed method must throw an error**:

- Many unstubbed calls still use the default answer; strict stubbing **does not automatically turn all of them into exceptions**.
- A call with different arguments from an existing stubbing can trigger an early diagnostic, depending on the situation, because Mockito suspects the test setup is wrong.
- An unused stubbing can be reported at the end of the test as an unnecessary stubbing error.

Example:

~~~java
when(gateway.charge("ORD-1", 9_000L))
    .thenReturn(true);

// If production code actually calls gateway.charge("ORD-1", 10_000L),
// the stubbing above does not match. Under strict stubbing,
// the test may receive a stubbing configuration error instead of
// simply continuing with false from the default answer.
~~~

**Do not disable strict stubbing just because a test reports an error.** Check the business requirements, parameters, and stub setup. Only use `lenient()` or another strictness level when you have clearly identified a special case, such as a shared fixture with a stub unused on one valid branch.

You can write clearer tests by:

1. Stubbing **precisely** the responses that determine the branch under test.
2. Not adding extra stubs when nothing uses them.
3. Checking committed behaviors yourself via assertions and verifications.
4. Reading full Mockito errors to tell whether the issue is **wrong logic**, **mismatched arguments**, or **redundant setup**.

## 11. "Not stubbed" is different from "not verified"

An unstubbed call is still recorded by Mockito:

~~~java
EventPublisher publisher = mock(EventPublisher.class);

publisher.publish("E-100");

// Succeeds because the invocation occurred.
verify(publisher).publish("E-100");
~~~

But if it was never called:

~~~java
EventPublisher publisher = mock(EventPublisher.class);

verify(publisher).publish("E-100");
// Fails because there was no matching invocation.
~~~

Conversely, when **the mock has been called** via an unstubbed method:

~~~java
EventPublisher publisher = mock(EventPublisher.class);
publisher.publish("E-100");

verifyNoInteractions(publisher);
// Fails: there was an interaction on publisher.
~~~

This demonstrates that **returning default values / having no side effects** and **recording interaction history** are two independent mechanisms.

### When should you verify?

Only verify when the invocation is part of the requirement:

- "When the payment order succeeds, send exactly one confirmation notification."
- "When input is invalid, do not charge payment and do not publish an event."
- "The payment gateway receives the exact total amount after discount."

There is no need to verify every getter, every internal query, or the order of helpers when the goal is only the returned result. If what is being tested is a pure calculation, asserting on the final value is usually more resilient to refactoring.

## 12. Common bugs when forgetting to stub

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| Failure-branch test always passes, without intentionally declining payment | Unstubbed `boolean` on mock returns `false` | Explicitly stub `false` when testing decline branch; stub `true` for success branch |
| Total amount is not discounted even though test set up a VIP customer | `long discountCents(...)` unstubbed so it returns 0 | Check ID and amount in `when(...).thenReturn(...)` |
| `NullPointerException` when calling a DTO getter | Mock method returned `null` domain object | Use real data objects or stub the response |
| No customers in the list | Mock repository returned default empty collection | Stub a collection containing data for the branch under test |
| Test only passes when stubbings are omitted | Old setup has redundant or argument-mismatched stubs | Fix setup to match contract; leverage strict stubbing |
| Mockito reports expected invocation was not found | Code did not call mock, called a different instance, or passed wrong parameters | Check Arrange/Act, injected mocks, branches, and matchers |
| `verifyNoInteractions(...)` fails even though "the mock did nothing" | `void` invocation was still recorded despite no real I/O | Distinguish invocation history from side effects |
| Spy unexpectedly mutates real state | Spy may run real implementation when unstubbed | Use mock/fake at the proper boundary; consider `doReturn` for spies |
| Code expects empty string but mock returns `null` | Misunderstanding `String` default | Stub actual needed data or handle `null` per contract |

A dangerous bug is **a test that passes because of Mockito's defaults while failing the actual requirement**. For example, a test claiming "does not pay successfully when declined" without configuring the payment gateway to return declined; the `false` result only shows the mock was unstubbed. Explicitly state key conditions in the Arrange section, even when the chosen value equals the default.

## 13. Rules for choosing among default, stub, fake, and real objects

Separate two decisions:

1. **What happens when a mock is unstubbed?** This is behavior determined by the default answer.
2. **Which kind of collaborator should the test use?** This is a decision based on the test goal.

| Test goal | Recommended approach | Example |
| --- | --- | --- |
| Do not care about a `void` method's response; only need to verify it was called properly | Use default mock and `verify` | `verify(publisher).publish(eventId)` |
| Need to force a meaningful success/failure branch | Stub response explicitly | `when(gateway.charge(...)).thenReturn(true/false)` |
| Need domain data values for code to call getters | Return real data object from stub | `thenReturn(new Customer(...))` |
| Need to observe state changes across multiple operations | Use a stateful fake | In-memory repository |
| Need to test pure, lightweight, deterministic logic | Use a real object | Total calculator, value object |
| Need to observe commands sent to a dependency | Mock + verify meaningful interactions | Notification gateway, payment gateway |
| Need to run part of a legacy collaborator's real methods | Consider spy after reviewing the options above | Spy on a legacy class for a specific reason |

Do not treat `RETURNS_DEFAULTS` as a "valid business fake." A fake has behavior implemented according to the contract (for example, a repository storing records in a map); a default mock only supplies generic answers derived from return types.

## 14. Self-practice exercises

**Exercise A — predict results.** Create a mock with methods returning `boolean`, `long`, `String`, `Optional<String>`, and `List<String>`. Do not stub anything. Predict the values, then write JUnit assertions checking each type.

**Exercise B — distinguish void and verify.** With `EventPublisher.publish("E-1")`, call the method on an unstubbed mock and then use `verify`. Explain why the verify test can pass even though the message broker system received no event.

**Exercise C — masked branch.** Write a checkout test with an unstubbed payment gateway where the service returns `paid=false`. Fix the test to deliberately check the declined-payment branch with `thenReturn(false)`, then test the success branch with `thenReturn(true)`.

**Exercise D — mismatched arguments.** Stub `charge("ORD-1", 9_000L)` to return `true`, but call `charge("ORD-1", 8_000L)`. Observe what happens on a simple mock; explain when strict stubbing can warn about misconfigured setup.

**Exercise E — NPE from missing data.** A service calls `repository.getById("C-1").name()` while `repository` is an unstubbed mock. Identify the root cause and fix the test with a real `Customer`.

**Exercise F — choosing a double.** A test wants to verify that after two `save(...)` calls, the repository holds exactly two orders. Should it use a default mock, a stubbed response, an in-memory fake, or a real database? Explain the scope your choice proves.

**Exercise G — read the code.** Examine these two snippets:

~~~java
EventPublisher publisher = mock(EventPublisher.class);
publisher.publish("E-1");
verify(publisher).publish("E-1");
~~~

~~~java
EventPublisher publisher = mock(EventPublisher.class);
verifyNoInteractions(publisher);
~~~

Can both pass? What does each test prove? If you add a `publish("E-1")` call to the second snippet, what happens?

### Answer hints

| Exercise | Key point |
| --- | --- |
| A | `false`, `0`, `null`, `Optional.empty()`, and empty collection according to standard rules |
| B | A `void` mock performs no real I/O, but Mockito records the invocation for `verify` |
| C | Explicitly stub business conditions; do not treat default `false` as a real response |
| D | Calls with mismatched arguments do not use the declared stubbing; strict stubbing can help detect this |
| E | The mock returned a `null` DTO; use `thenReturn(new Customer(...))` to supply needed data |
| F | A stateful fake fits unit tests; a real database belongs in persistence integration tests |
| G | The first snippet verifies the exact call occurred; the second verifies no interactions occurred; adding `publish` causes the second to fail |

## 15. Checklist before finalizing a test

- [ ] I know whether each dependency is a mock, stub, fake, spy, or real object.
- [ ] I do not mistake default `false` or `0` for an intentionally configured business response.
- [ ] Values determining test branches are explicitly stubbed when needed.
- [ ] Stubbings match the exact method and arguments that the code under test will call.
- [ ] For `void` on a default mock, I understand the call has no real side effects yet can be verified.
- [ ] I do not mistake a default `String` for an empty string or a default domain object for a pre-constructed object.
- [ ] I use real domain data when getters need to be called or data needs to be manipulated.
- [ ] I do not create deep stubs if a real object or simple fake can be used instead.
- [ ] I read strict stubbing warnings and fix the root cause before considering disabling strictness.
- [ ] I only verify interactions belonging to the contract, avoiding tests overly coupled to implementation details.
- [ ] I know unit tests with mocks do not prove that network connections, brokers, or databases actually work.

### References

- [Mockito API: `RETURNS_DEFAULTS`, `RETURNS_SMART_NULLS`, `RETURNS_MOCKS`, `RETURNS_DEEP_STUBS`](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/Mockito.html)
- [Mockito API: empty-return mechanism of `ReturnsEmptyValues`](https://javadoc.io/static/org.mockito/mockito-core/5.14.2/org/mockito/internal/stubbing/defaultanswers/ReturnsEmptyValues.html)
- [Mockito documentation and stubbing/verification examples](https://site.mockito.org/)
- [JUnit User Guide: Assertions and Jupiter tests](https://docs.junit.org/current/user-guide/)

---

**Remember:** When unstubbed, **a standard Mockito mock does not invoke real logic** and instead uses a default answer based on the return type; for `void`, calls normally produce no side effects yet are still recorded. Values like `false`, `0`, `null`, or empty collections are convenient for setting up tests, but they can mask a broken branch if you forget to stub. Explicitly configure important responses, assert the outcomes or state you need to prove, and use `verify` only for interactions that truly belong to the business contract.