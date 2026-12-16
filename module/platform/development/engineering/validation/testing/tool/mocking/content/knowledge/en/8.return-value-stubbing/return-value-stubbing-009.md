# BDD Style: `given–willReturn`

> **Chapter:** Return Value Stubbing. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson focuses on **`BDDMockito.given(...).willReturn(...)`** syntax when using Mockito to isolate dependencies in Java unit tests. Learners will place stubbing in the **Given – When – Then** context, assert outcomes with JUnit Jupiter, use matchers and verify interactions when appropriate, while avoiding tests that break easily after refactoring.

## 1. What Is BDD in Mockito Unit Tests?

**Behavior-Driven Development (BDD)** encourages describing behavior in terms readers understand: *context*, *action*, and *expected outcome*. In unit tests, the common layout is:

- **Given:** Preconditions and dependency responses are established. If a payment gateway needs mocking, stubbing goes here.
- **When:** Invoke the real behavior of the **system under test (SUT)**, such as `checkoutService.checkout(order)`.
- **Then:** Assert the result, exceptions, and interactions that genuinely belong to the requirement.

This maps directly to **Arrange – Act – Assert**. `BDDMockito` adds syntax closer to BDD phrasing; it does not automatically generate business scenarios, nor does it require Gherkin, Cucumber, or booting a Spring context.

Example of how to read a test:

```text
Given  gateway.charge(...) will return code "TX-85"
When   service.checkout(order) is called
Then   service returns a Receipt with code "TX-85"
And    receiptStore receives a request to save that Receipt
```

In Mockito, the stubbing line in the Given step can be written as:

```java
given(gateway.charge("ORD-7", 200_000)).willReturn("TX-85");
```

**Correct reading:** *When mock `gateway` receives a `charge` call matching these two arguments, return `"TX-85"`.* That line **is not yet an assertion** and does not prove the SUT works. Proof comes from the checks performed after calling the SUT in the Then step.

## 2. `given(...).willReturn(...)` Is Equivalent to `when(...).thenReturn(...)`

Mockito supports two ways to express the same return-value declaration:

```java
import static org.mockito.Mockito.when;
import static org.mockito.BDDMockito.given;

// Standard syntax:
when(gateway.charge("ORD-7", 200_000)).thenReturn("TX-85");

// BDD syntax:
given(gateway.charge("ORD-7", 200_000)).willReturn("TX-85");
```

The two lines are **mutually exclusive alternatives**; do not declare both identical stubs in the same test. Both configure behavior for a specific mock call. BDD syntax does not make a mock "more real" or alter the SUT's algorithm; the main difference is readability across the **Given – When – Then** flow.

| Criterion | `when(...).thenReturn(...)` | `given(...).willReturn(...)` |
| --- | --- | --- |
| How it reads | When the call occurs, return value | Given the call, it will return value |
| API | `org.mockito.Mockito` | `org.mockito.BDDMockito` |
| Effect on mock | Declares a return-value stub | Declares the exact same kind of return-value stub |
| When to use | Arrange – Act – Assert tests or project convention | Tests structured around Given – When – Then |
| Does it run real SUT code? | No: only declares dependency behavior | No: only declares dependency behavior |
| Does it avoid running real methods on a spy during setup? | No, this form still evaluates the call on the spy | No; use `willReturn(value).given(spy).method()` when avoiding real execution |

**Exact import:**

```java
import static org.mockito.BDDMockito.given;
```

`given` is a static method, not an annotation. In Java, a local variable named `given` or importing the wrong library can stop the example from compiling; verify `org.mockito.BDDMockito`.

Whichever style you choose, **JUnit Jupiter** still executes the tests and assertions such as `assertEquals` and `assertThrows`. `BDDMockito` aids test organization; it does not replace JUnit.

## 3. Complete Example: Isolating a Payment Gateway

To see the difference between *stubbing* and *behavior under test*, consider a simple checkout service: the service calls a payment gateway to obtain a transaction ID, creates a receipt, and asks a store to save that receipt.

### 3.1. Java 17 Production Code

Place the following in `src/main/java/training/bddstubbing/CheckoutService.java`. The package-private `record`s and interfaces are kept in the same file for easy execution; in a real project each type can be placed in its own file.

```java
package training.bddstubbing;

import java.util.Objects;

record Order(String id, int amountInCents) {
    Order {
        if (id == null || id.isBlank() || amountInCents <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}

record Receipt(String orderId, String transactionId) {}

interface PaymentGateway {
    String charge(String orderId, int amountInCents);
}

interface ReceiptStore {
    void save(Receipt receipt);
}

public final class CheckoutService {
    private final PaymentGateway gateway;
    private final ReceiptStore store;

    public CheckoutService(PaymentGateway gateway, ReceiptStore store) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
        this.store = Objects.requireNonNull(store, "store");
    }

    public Receipt checkout(Order order) {
        Objects.requireNonNull(order, "order");

        String transactionId =
                gateway.charge(order.id(), order.amountInCents());
        Receipt receipt = new Receipt(order.id(), transactionId);
        store.save(receipt);
        return receipt;
    }
}
```

Responsibilities are cleanly separated:

- **Real SUT:** `CheckoutService`, which contains the algorithm for creating and saving a receipt.
- **Replaceable dependencies:** `PaymentGateway` and `ReceiptStore`. They can be mocks, handwritten stubs, or real adapters depending on context.
- **Pure data:** `Order` and `Receipt`. Tests instantiate them directly; there is no need to mock records.

Constructor injection keeps business logic independent of HTTP and databases. When unit-testing `CheckoutService`, both collaborators can be simulated without a network or database.

### 3.2. JUnit Jupiter + Mockito Unit Test Using Given – When – Then

Create `src/test/java/training/bddstubbing/CheckoutServiceTest.java`:

```java
package training.bddstubbing;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    PaymentGateway gateway;

    @Mock
    ReceiptStore store;

    @Test
    void checkoutThanhCongTraVaLuuBienNhan() {
        // Given: the payment gateway returns a known transaction ID.
        Order order = new Order("ORD-7", 200_000);
        given(gateway.charge("ORD-7", 200_000)).willReturn("TX-85");
        CheckoutService sut = new CheckoutService(gateway, store);

        // When: the real SUT processes the order.
        Receipt actual = sut.checkout(order);

        // Then: output and side effects match requirements.
        Receipt expected = new Receipt("ORD-7", "TX-85");
        assertEquals(expected, actual);
        then(store).should().save(expected);
    }

    @Test
    void gatewayBaoLoiThiKhongLuuBienNhan() {
        // Given
        Order order = new Order("ORD-8", 90_000);
        given(gateway.charge("ORD-8", 90_000))
                .willThrow(new IllegalStateException("Gateway unavailable"));
        CheckoutService sut = new CheckoutService(gateway, store);

        // When + Then: the service does not swallow the error.
        assertThrows(IllegalStateException.class,
                () -> sut.checkout(order));

        // No save side effect occurs when payment fails.
        then(store).shouldHaveNoInteractions();
    }
}
```

Requirements to run the example: JDK 17+, JUnit Jupiter, Mockito, and `mockito-junit-jupiter` with compatible versions; the project has a test runner running JUnit Platform. `MockitoExtension` creates mocks for each test and helps catch unused/mismatched stubs per strictness configuration.

In the success test:

1. `given(gateway.charge("ORD-7", 200_000)).willReturn("TX-85")` declares the response of the **gateway mock**.
2. `sut.checkout(order)` executes the **real Java code** of `CheckoutService`. Mockito does not interfere with the `Receipt` creation logic.
3. `assertEquals(expected, actual)` checks the SUT's return value.
4. `then(store).should().save(expected)` is the BDD phrasing of `verify(store).save(expected)`. It makes sense because "successful payment must persist the receipt" is a requirement.

The failure test uses `given(...).willThrow(...)`, a BDD-style variant for **value-returning** methods. Asserting the exception and confirming no receipt was saved validates the failure-handling rule.

There is **no need** to add `then(gateway).should().charge(...)` to every test just to prove the mock was called. Once the test already verifies outputs and contractual side effects, pinning down every internal call makes tests fragile to refactoring.

## 4. Keeping Given, When, and Then Distinct Within a Test

A readable test keeps each section's role clear:

```java
// Given: input data and mock responses.
Order order = new Order("ORD-7", 200_000);
given(gateway.charge(order.id(), order.amountInCents()))
        .willReturn("TX-85");
CheckoutService sut = new CheckoutService(gateway, store);

// When: action under test.
Receipt actual = sut.checkout(order);

// Then: observed outcome.
assertEquals(new Receipt("ORD-7", "TX-85"), actual);
```

You do not strictly have to add `Given`/`When`/`Then` comments if variable names and steps are already clear. Yet when starting out, separating them helps prevent three common mistakes:

- **Stubbing instead of asserting:** Writing only `given(...).willReturn(...)` and letting the test pass without calling the SUT checks nothing.
- **Stubbing the SUT itself:** Since `CheckoutService` is the real object, do not write `given(sut.checkout(order)).willReturn(...)`; the real call will run immediately during stub setup and can cause side effects.
- **Asserting the mock by mistake:** For example, `assertEquals("TX-85", gateway.charge(...))` only confirms Mockito returned the value you configured, not that `CheckoutService` handled it properly.

In a good unit test, the SUT is normally a **real object**, while only the collaborators needing control are mocks or fakes.

## 5. Choosing Return Values and Arguments

### 5.1. Concrete Values Make Tests Stronger Than Overly Broad Matchers

If the requirement is that the payment gateway must receive the exact order ID and amount, use concrete arguments:

```java
given(gateway.charge("ORD-7", 200_000)).willReturn("TX-85");
```

Mockito applies this stub only to calls matching both arguments. If production code passes the wrong ID or amount, the call will not match the stub, changing the test outcome and exposing the bug.

When flexibility is desired, use **argument matchers**:

```java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;

given(gateway.charge(eq("ORD-7"), anyInt()))
        .willReturn("TX-85");
```

**Rule:** Within *the same Mockito call*, if a matcher is used for one argument, all remaining arguments must also use matchers. The invalid statement below readily throws `InvalidUseOfMatchersException`:

```java
// Wrong: one argument is a raw literal, the other is a matcher.
given(gateway.charge("ORD-7", anyInt())).willReturn("TX-85");
```

Fix it to `eq("ORD-7")` with `anyInt()`, or use two concrete arguments when both values matter.

### 5.2. Do Not Use Broad Matchers to Hide Business Bugs

If the service must pass exactly `200_000` cents, `anyInt()` can let the test pass even if the service passes `20_000` or `0`. The choice depends on the contract:

| What Needs Checking | Suggested Stubbing | What It Protects |
| --- | --- | --- |
| Exact ID and amount must be sent | `given(gateway.charge("ORD-7", 200_000)).willReturn("TX-85")` | Catches calls with wrong arguments while staying simple. |
| ID matters; valid amount is checked separately | `given(gateway.charge(eq("ORD-7"), anyInt())).willReturn("TX-85")` | Easy to create multiple scenarios, though separate assertion/verification is needed if amount is required. |
| Verify contents of object created by SUT to save | `then(store).should().save(expected)` | Verifies side effect after running the SUT. |
| Object too complex for direct equality comparison | `ArgumentCaptor` or `argThat(...)` when needed | Inspects specific business fields of the argument. |

**Note:** Matchers only record matching criteria in a Mockito call context. They are not real input values to use freely in Java logic outside `given`/`verify`.

### 5.3. When Multiple Consecutive Results Are Needed

In some situations you need to simulate a dependency whose result changes across calls:

```java
given(gateway.charge("ORD-7", 200_000))
        .willReturn("TX-FIRST", "TX-SECOND");
```

Across consecutive matching calls, Mockito returns `"TX-FIRST"` then `"TX-SECOND"`; subsequent calls under sequential stubbing continue returning the last value unless additional behavior is configured.

However, **do not simulate multiple calls merely to verify internal loop details**. Use this only when the scenario truly demands different responses over time, such as polling a status transitioning from "PENDING" to "READY". If two calls represent two independent scenarios, two separate tests are usually clearer.

## 6. Distinguishing Return Values, Exceptions, and `void` Methods

### 6.1. `given(...).willReturn(...)` Is Only for Value-Returning Calls

```java
given(gateway.charge("ORD-7", 200_000)).willReturn("TX-85");
```

The value passed to `willReturn(...)` must match the method's actual return type. When the method returns `String`, trying to supply an object of another type produces a compile error or Mockito error depending on how it is written. Do not use arbitrary dummy values just to make a test pass; stubbed responses should be meaningful to the scenario.

### 6.2. Simulating an Exception from a Value-Returning Method

```java
given(gateway.charge("ORD-7", 200_000))
        .willThrow(new IllegalStateException("Gateway unavailable"));
```

This creates an error situation on a collaborator without calling the real payment gateway. The SUT still runs real code, and the test uses `assertThrows` to check error-handling behavior or confirm a side effect did **not** happen.

### 6.3. `void` Methods Need a Different Stubbing Form

`ReceiptStore.save(Receipt)` returns `void`. Because Java does not allow passing a `void` call as an expression to `given(voidCall)`, you cannot write:

```java
// Does not compile: save(...) returns void.
given(store.save(new Receipt("ORD-7", "TX-85")))
        .willReturn(null);
```

On mocks, `void` methods normally do nothing by default. To simulate a failure while saving:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.BDDMockito.willThrow;

willThrow(new IllegalStateException("Storage unavailable"))
        .given(store)
        .save(any(Receipt.class));
```

This is **BDD do-style syntax**, analogous to standard Mockito's `doThrow(...).when(store).save(...)`. `willDoNothing().given(store).save(...)` also exists, though it is usually unnecessary when a mocked `void` method already has no side effects by default.

### 6.4. Use `willReturn(...).given(spy)` to Avoid Running Real Methods During Stubbing

If a collaborator is a **spy** (which can run real behavior), the syntax:

```java
given(spyFormatter.format(1_000)).willReturn("1.000 VND");
```

can **call the real method right during stub setup**. That is dangerous if the real method accesses resources, mutates state, or throws an exception.

A safer way when a spy is needed:

```java
import static org.mockito.BDDMockito.willReturn;
import static org.mockito.Mockito.spy;

class CurrencyFormatter {
    String format(int amountInCents) {
        throw new IllegalStateException("Real formatter invoked");
    }
}

CurrencyFormatter spyFormatter = spy(new CurrencyFormatter());

// Does not call real format() while declaring the stub:
willReturn("1.000 VND").given(spyFormatter).format(1_000);
assertEquals("1.000 VND", spyFormatter.format(1_000));
```

**Important distinction:**

- `given(spy.method()).willReturn(value)`: Java evaluates `spy.method()` while preparing the stub, which can run the real method.
- `willReturn(value).given(spy).method()`: the do-style form enables stubbing without executing the real method at setup time.

In new code, when replacing a collaborator that performs I/O, prefer **mocking an interface** or writing a manual stub/fake rather than spying on a real object. Spies are appropriate only when keeping most of the real behavior truly helps the scenario.

## 7. Then: Assertions and Verification Must Reflect Requirements

BDD style does not require calling `verify` on every call. Depending on the behavior, the Then step can include:

| Behavior to Protect | Appropriate Check |
| --- | --- |
| Calculation returns the right total | `assertEquals(expected, actual)`, possibly without Mockito. |
| When gateway succeeds, right receipt must be saved | `assertEquals` result and `then(store).should().save(expected)`. |
| When payment fails, must not save | `assertThrows(...)` and `then(store).shouldHaveNoInteractions()`. |
| Transfer command must be sent exactly once | `then(gateway).should(times(1)).transfer(...)` if "once" is a genuine requirement. |
| SUT builds a message and sends it to publisher; fields need checking | `then(publisher).should().publish(captor.capture())` or direct matching. |

`BDDMockito` supports structured interaction verification:

```java
import static org.mockito.BDDMockito.then;

then(store).should().save(new Receipt("ORD-7", "TX-85"));
```

Standard equivalent:

```java
import static org.mockito.Mockito.verify;

verify(store).save(new Receipt("ORD-7", "TX-85"));
```

**What to avoid:** `then(mock).shouldHaveNoMoreInteractions()` in every test, counting every call, or verifying call ordering that is not part of the contract. A valid refactor may alter internal steps while keeping outputs and essential side effects intact.

If the argument is a value object with proper `equals` (like the `Receipt` record), direct verification is usually enough; `ArgumentCaptor` helps when inspecting an object created by the SUT and checking specific fields that are inconvenient to express via `equals`. Do not use a captor just because the feature exists.

## 8. Common Errors When Using `given–willReturn`

| Symptom | Cause to Check | How to Fix |
| --- | --- | --- |
| SUT receives `null` despite `given(...).willReturn(...)` | Wrong stub arguments, wrong mock instance, or SUT uses a different collaborator | Check actual calls and arguments; ensure the right mock is injected. |
| `PotentialStubbingProblem` with strict stubbing | Under strict Mockito configuration, actual call does not match stub | Check whether this is a SUT bug or wrong test stub; do not disable strictness to mask bugs. |
| `UnnecessaryStubbingException` | A stub is unused in the test | Delete extra stubbing or move it to the test that uses it. |
| `InvalidUseOfMatchersException` | Mixed raw values and matchers in the same call | Replace literals with `eq(...)` or use all literals. |
| `MissingMethodInvocationException` | `given(...)` does not contain a valid mock call, e.g. trying to stub the real SUT | Stub the collaborator mock; invoke the real SUT in When. |
| Error or side effect when configuring a spy | `given(spy.method())` called the real method while stubbing | Use `willReturn(value).given(spy).method()` when needed; consider replacing spy with mock. |
| `Wanted but not invoked` in Then | Verified wrong mock, wrong arguments, or SUT did not call as expected | Check against contract; keep only meaningful interactions. |
| Test passes only because mock returns configured value | Test never called or asserted the real SUT | Clearly separate Given/When/Then and assert actual output. |
| Test breaks after refactor even though output is right | Over-verifying internal call details | Keep assertions and verifications aligned with business behavior. |
| Cannot initialize `final` mock or inline mock maker | JDK/Mockito/Byte Buddy/agent or runtime configuration issue | Check mock maker environment; do not try fixing by changing Given/When syntax. |

### Illustration: Test Stubbing the Wrong ID

```java
given(gateway.charge("ORD-99", 200_000)).willReturn("TX-85");

CheckoutService sut = new CheckoutService(gateway, store);
Receipt actual = sut.checkout(new Order("ORD-7", 200_000));
```

The actual call to `gateway` passes ID `ORD-7`, which does not match the `ORD-99` stub. With `MockitoExtension`'s **strict stubbing**, an argument mismatch can trigger `PotentialStubbingProblem`. If strictness does not block the mismatch, a mock of a `String`-returning method may return `null` by default; the service will construct `Receipt("ORD-7", null)` and may proceed to save it. This is why you must **assert actual outputs** and inspect stub data rather than only checking "the service did not throw". In real business code, define clear gateway contracts and handle missing/invalid responses as required.

If you change the stub to `anyString()` just to make the test green, you may miss a bug where the service passes the wrong ID. Fix the Given data or SUT logic based on the contract first.

## 9. Choosing `BDDMockito` or Standard Mockito?

Both are Mockito APIs. The choice mainly concerns **test expression conventions**:

- If the team uses **Given – When – Then** consistently, `given(...).willReturn(...)` and `then(mock).should()` align the code closely with scenario reading.
- If the team already uses **Arrange – Act – Assert** cleanly with `when(...).thenReturn(...)` and `verify(...)`, there is no need to switch just because BDD is a familiar term.
- You can use `given` for stubbing and JUnit's `assertEquals` in the Then step; `BDDMockito` **does not require** using only BDD-prefixed APIs.
- There is no need to convert a test using a handwritten stub or fake to a mock just to use `given` syntax.

A good test has a clear purpose, meaningful inputs, observable outcomes, and independence from real network/databases if it is a unit test. **Quality does not come from stubbing syntax**, but from the contract being protected.

## 10. Practice Exercises

### Exercise A — Converting Syntax to BDD Style

Given the following test:

```java
Order order = new Order("ORD-7", 200_000);
when(gateway.charge("ORD-7", 200_000)).thenReturn("TX-85");
Receipt result = new CheckoutService(gateway, store).checkout(order);
assertEquals(new Receipt("ORD-7", "TX-85"), result);
verify(store).save(result);
```

Rewrite it in three `Given`/`When`/`Then` sections; use `given(...).willReturn(...)` in Given and `then(store).should().save(...)` in Then. Explain why the test result must remain unchanged.

### Exercise B — Fixing an Invalid Matcher

The following snippet is invalid:

```java
given(gateway.charge("ORD-7", anyInt())).willReturn("TX-85");
```

Write two corrected versions: (1) using all literals, (2) using `eq("ORD-7")` with `anyInt()`. Pick the version that protects the requirement "send both the exact ID and amount", and state why.

### Exercise C — Testing Error Handling

Add a test for `gateway.charge(...)` throwing `IllegalStateException`. Use `given(...).willThrow(...)`, `assertThrows`, and `then(store).shouldHaveNoInteractions()`. Explain why this interaction is worth checking, whereas counting calls to `Order` getters is unnecessary.

### Exercise D — Difference on a Spy

Create a spy from `CurrencyFormatter` in Section 6.4. Try setting up `given(spyFormatter.format(1_000)).willReturn("1.000 VND")` and observe what happens. Then replace it with `willReturn("1.000 VND").given(spyFormatter).format(1_000)`. Explain why the second form does not call the real method during stub setup.

### Exercise E — Case Where Mocking Is Unnecessary

Write a pure calculation `PriceCalculator.total(int priceInCents, int quantity)` and test it with `assertEquals(expected, actual)`. Explain why creating a mock of `PriceCalculator` itself and writing `given(mock.total(...)).willReturn(expected)` does not protect the pricing algorithm.

## 11. Checklist When Using `given–willReturn`

- [ ] I have identified the **real SUT** and the dependencies to stub; mocks do not replace the logic under test.
- [ ] The **Given** step contains input data and stubs with proper arguments.
- [ ] The **When** step actually invokes the SUT method.
- [ ] The **Then** step asserts output/exceptions or contractual side effects.
- [ ] I use `given(...).willReturn(...)` for value-returning methods, and `willThrow(...).given(mock).voidMethod(...)` when stubbing exceptions on `void`.
- [ ] When using matchers, I do not mix matchers with raw arguments in the same Mockito call.
- [ ] When using a spy, I understand `given(spy.method())` may run real code and know when to use `willReturn(...).given(spy)`.
- [ ] I do not declare unused stubs or verify internal calls that are not part of the requirements.
- [ ] The test can still catch wrong business behavior when the implementation is validly refactored.

**Conclusion:** `given(...).willReturn(...)` is Mockito's BDD-style syntax for **value-returning stubbing**, semantically equivalent to `when(...).thenReturn(...)`. It helps readers see the preconditions before the SUT runs, though it does not verify outcomes itself. Maintain a clear boundary between mocks and the real SUT, use JUnit to assert behavior, and reserve `then(...).should()`/`ArgumentCaptor` for interactions that need protection. That way, tests both express requirements clearly and remain resilient to refactoring.
