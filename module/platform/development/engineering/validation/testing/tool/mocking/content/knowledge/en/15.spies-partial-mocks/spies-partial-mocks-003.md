# Real Method Invocation When Using `when` on a Spy

In the **Spies and Partial Mocks** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we learn how to use test doubles and Mockito to isolate dependencies in Java unit tests. One detail that easily causes bugs is: **`when(spy.method()).thenReturn(value)` can invoke the real method while configuring the stub**, even before the Act step of the test.

That behavior differs from the intuition of Mockito beginners. Many people assume every `when(...)` statement merely "registers a response" without executing logic. On a **regular mock**, a method call inside `when(...)` does not run a real implementation. However, a **spy** calls the real method by default if that method has not been stubbed yet; because Java must evaluate the expression `spy.method()` before passing the result to `when(...)`, real logic may already execute during **Arrange**.

This lesson focuses on the cause, consequences, and solutions: when to use `doReturn(...).when(spy)`, when to keep a real object, when to switch to a mock, and how to test interactions without tying tests to implementation details.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **Mockito spy**, a regular mock, and a **test spy** by test double role.
2. Explain why `when(spy.method()).thenReturn(...)` can execute the real method during stubbing.
3. Use `doReturn(...).when(spy)...`, `doThrow`, `doAnswer`, or `doNothing` to avoid calling the real method during configuration when needed.
4. Recognize risks such as exceptions, I/O operations, state mutation, argument matchers returning placeholder values, and the fact that a spy does not automatically synchronize all changes with the original object.
5. Write JUnit 5/Mockito tests with a real SUT, using spies only for a clear purpose and without `verify`ing every internal call.

## 1. How a Spy Differs from a Mock in Default Behavior

In unit testing, the **SUT (System Under Test)** is the real object or behavior we want to test. **Collaborators** are objects that the SUT calls, such as a surcharge calculator, repository, or payment gateway. Mockito provides several ways to replace or observe collaborators.

| Object | Example creation | For unstubbed methods | Purpose |
| --- | --- | --- | --- |
| Real object | `new SurchargePolicy()` | Runs real logic | Testing pure, fast, deterministic logic. |
| Regular mock | `mock(SurchargePolicy.class)` | Returns Mockito default values by default, without running real logic | Completely isolating a collaborator; explicit stubbing and `verify`. |
| Mockito spy | `spy(new SurchargePolicy())` | **Calls real methods by default** | Keeping most real behavior while selectively stubbing/observing. |
| Test spy (role) | Can be a hand-written class or a mock verified with `verify` | Depends on implementation | Recording interactions to inspect after the SUT runs. |

**Distinguish two meanings of "spy":**

- **`Mockito.spy(realObject)`** is an API with specific semantics: a spy based on a real object, where unstubbed methods usually call the real implementation.
- **Test spy** in the test double taxonomy is the **role of recording interactions**. A `@Mock` checked with `verify` or `ArgumentCaptor` can also fulfill this role; `Mockito.spy` is not strictly required.

**Partial mocking** is the strategy of keeping part of the real behavior and replacing part of the behavior with stubs. A spy is a common way to do that. However, "can be spied" does not mean "should be spied": for pure logic, consider using a real object; for I/O ports, mocking an interface is usually easier to control.

## 2. Why Can `when(spy.method())` Execute Real Logic?

Consider the statement:

```java
when(policySpy.totalVnd(100_000L))
        .thenReturn(120_000L);
```

According to how Java evaluates expressions, things happen in this order:

1. Java must evaluate the argument `policySpy.totalVnd(100_000L)` to pass it to `Mockito.when(...)`.
2. If this is a **fresh spy** and `totalVnd` has not been stubbed yet, Mockito forwards the call to the **real method**.
3. The real method may compute, mutate state, make network calls, write files, or throw an exception.
4. **Only when the previous step completes normally** does Mockito proceed to `thenReturn(...)` to attach the stubbed response for subsequent matching calls.

```mermaid
flowchart TD
    A["Arrange: when(spy.method()).thenReturn(x)"] --> B["Java evaluates spy.method()"]
    B --> C{"Is the method already stubbed?"}
    C -->|No| D["Spy calls the REAL method"]
    C -->|Yes| E["Applies previous stubbing"]
    D --> F{"Does the method throw?"}
    F -->|Yes| X["Arrange fails; thenReturn does not complete"]
    F -->|No| G["Mockito completes thenReturn(x)"]
    E --> G
    H["Arrange: doReturn(x).when(spy).method()"] --> I["Mockito registers stub without calling real method during setup"]
```

The diagram focuses on the standard behavior of a spy: when a method is unstubbed, the default is real execution. When another stub already exists, the call inside `when(...)` can trigger the **existing stub** instead of real logic; it is still a call evaluated during Arrange.

### Classic Example with an Empty List

```java
import java.util.ArrayList;
import java.util.List;

import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

List<String> listSpy = spy(new ArrayList<>());

// WRONG if you expect to only register a stub:
// Real get(0) runs immediately; the list is empty so it throws.
when(listSpy.get(0)).thenReturn("ready");
```

`IndexOutOfBoundsException` occurs **while configuring the mock**, before the test even invokes the behavior under test. This is the signature symptom of using `when(spy.method())` on a spy.

### How to Avoid Calling the Real Method During Arrange

```java
import java.util.ArrayList;
import java.util.List;

import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;

List<String> listSpy = spy(new ArrayList<>());

// Does not execute real get(0) when setting up the stub.
doReturn("ready").when(listSpy).get(0);

// This is the stubbed response, even though the real list is still empty.
String value = listSpy.get(0);
```

Note: this technique illustrates the Mockito mechanism, **not a recommendation to use stubs to break `List` invariants in business tests**. The real list is empty, yet `get(0)` has been replaced with a fake answer. Use this technique when you genuinely need to simulate a collaborator, not to "make a test green" by hiding broken logic.

## 3. Java 17 Example: A Policy with Observable Side Effects

Let us create a simple fee calculator. Its contract is to add a 5,000 VND processing fee to a positive amount. To illustrate real method invocation, the class has a counter of how many times **real logic** has executed. In real application testing, this kind of counter is usually not a business API; here it is merely a tool to study the spy mechanism.

```java
class SurchargePolicy {
    private int actualCalculations;

    long totalVnd(long subtotalVnd) {
        actualCalculations++; // Side effect for demonstration.
        if (subtotalVnd <= 0) {
            throw new IllegalArgumentException(
                    "Subtotal must be positive");
        }
        return Math.addExact(subtotalVnd, 5_000L);
    }

    int actualCalculations() {
        return actualCalculations;
    }
}
```

A **real** `SurchargePolicy` returns `105_000L` for `100_000L` and increments `actualCalculations` by one. A spy based on this class allows direct observation of whether real logic runs during stub setup.

### Case A — `when` Executes Real Logic During Arrange

```java
SurchargePolicy policySpy = spy(new SurchargePolicy());

// This is the Arrange step, yet real totalVnd has already run once.
when(policySpy.totalVnd(100_000L))
        .thenReturn(120_000L);

assertEquals(1, policySpy.actualCalculations());

// Subsequent call receives the stubbed response; does not run real logic.
assertEquals(120_000L, policySpy.totalVnd(100_000L));
assertEquals(1, policySpy.actualCalculations());
```

**Reading the result:** `120_000L` is the stubbed value replacing the real result `105_000L`. The counter is `1` **right after Arrange**, even though the test has not executed the SUT's Act step yet. That may be harmless for a pure calculator, but dangerous if the real method sends emails, writes to a database, or charges money.

### Case B — `doReturn` Does Not Execute Real Logic During Configuration

```java
SurchargePolicy policySpy = spy(new SurchargePolicy());

doReturn(120_000L).when(policySpy).totalVnd(100_000L);

// Real totalVnd has not run at all.
assertEquals(0, policySpy.actualCalculations());

// Matching argument hits the stub: gets 120,000 VND.
assertEquals(120_000L, policySpy.totalVnd(100_000L));
assertEquals(0, policySpy.actualCalculations());

// Other unstubbed argument: spy calls the real method.
assertEquals(95_000L, policySpy.totalVnd(90_000L));
assertEquals(1, policySpy.actualCalculations());
```

Both approaches configure a response for `totalVnd(100_000L)`, but only `doReturn` avoids calling the real method **at configuration time**.

### Case C — `when` Can Throw an Exception Before the Stub Is Attached

```java
SurchargePolicy policySpy = spy(new SurchargePolicy());

// Real totalVnd(-1L) runs in Arrange and throws.
assertThrows(IllegalArgumentException.class, () ->
        when(policySpy.totalVnd(-1L)).thenReturn(20_000L));

assertEquals(1, policySpy.actualCalculations());
```

In this case, `thenReturn(20_000L)` **does not complete** because the real method threw an exception. If the test's intent is simply to replace the collaborator's response, you can use:

```java
doReturn(20_000L).when(policySpy).totalVnd(-1L);
```

This syntax does not call real `totalVnd(-1L)` during setup. However, forcing an invalid input to return a valid result can hide bugs; do this only when the simulation scenario genuinely demands it, not to bypass the SUT's own validation.

## 4. Complete JUnit 5 Test: Seeing Clearly When Real Methods Run

The previous examples were snippets. The class below groups them into standalone JUnit 5 test cases. Assume the project already includes **JUnit Jupiter**, `mockito-core`, and `mockito-junit-jupiter`. Place `SurchargePolicy` in the same package as the test class.

```java
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class SurchargePolicySpyTest {
    @Test
    void whenCallsRealMethodDuringArrange() {
        SurchargePolicy policy = spy(new SurchargePolicy());

        when(policy.totalVnd(100_000L)).thenReturn(120_000L);

        assertEquals(1, policy.actualCalculations());
        assertEquals(120_000L, policy.totalVnd(100_000L));
        assertEquals(1, policy.actualCalculations());
    }

    @Test
    void doReturnAvoidsRealMethodDuringArrange() {
        SurchargePolicy policy = spy(new SurchargePolicy());

        doReturn(120_000L).when(policy).totalVnd(100_000L);

        assertEquals(0, policy.actualCalculations());
        assertEquals(120_000L, policy.totalVnd(100_000L));
        assertEquals(95_000L, policy.totalVnd(90_000L));
        assertEquals(1, policy.actualCalculations());
    }

    @Test
    void whenCannotStubRealMethodThatThrowsWhileArranging() {
        SurchargePolicy policy = spy(new SurchargePolicy());

        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> when(policy.totalVnd(-1L))
                        .thenReturn(20_000L));

        assertEquals("Subtotal must be positive", error.getMessage());
        assertEquals(1, policy.actualCalculations());
    }

    @Test
    void doReturnCanStubGetOnAnEmptySpyList() {
        List<String> list = spy(new ArrayList<>());

        assertThrows(IndexOutOfBoundsException.class,
                () -> when(list.get(0)).thenReturn("ready"));

        doReturn("ready").when(list).get(0);
        assertEquals("ready", list.get(0));

        // Demonstrates stubbing only; the real list structure stays empty.
        assertTrue(list.isEmpty());
    }
}
```

These four tests are designed to illustrate the **stubbing mechanism**, not as templates for all business tests. `@ExtendWith(MockitoExtension.class)` is included for consistency with a Mockito learning project; in tests using only local `spy(...)` calls like above, the extension is not always required.

## 5. Combining a Spy with a Real SUT: Replace Only What Needs Replacing

A well-motivated case of partial mocking is testing a **real `CheckoutService`** while temporarily replacing the result of a `SurchargePolicy` collaborator to walk through a hard-to-produce scenario. The payment gateway remains mocked so no real side effects occur.

### Additional Production Code

```java
interface PaymentGateway {
    String charge(String orderId, long amountVnd);
}

record PaymentReceipt(
        String orderId, String transactionId, long totalVnd) {}

final class CheckoutService {
    private final SurchargePolicy policy;
    private final PaymentGateway payment;

    CheckoutService(SurchargePolicy policy, PaymentGateway payment) {
        this.policy = policy;
        this.payment = payment;
    }

    PaymentReceipt checkout(String orderId, long subtotalVnd) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Order ID is required");
        }
        long totalVnd = policy.totalVnd(subtotalVnd);
        String txId = payment.charge(orderId, totalVnd);
        return new PaymentReceipt(orderId, txId, totalVnd);
    }
}
```

### A Test Simulating an Exceptional Fee Without Calling the Real Policy During Arrange

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class CheckoutServiceTest {
    @Test
    void chargesAmountProvidedByPolicyWithoutRealGatewayCalls() {
        // Arrange: policy spy is overridden only for a specific input.
        SurchargePolicy policy = spy(new SurchargePolicy());
        PaymentGateway payment = mock(PaymentGateway.class);

        doReturn(120_000L).when(policy).totalVnd(100_000L);
        when(payment.charge("ORD-1", 120_000L))
                .thenReturn("TX-101");

        CheckoutService sut = new CheckoutService(policy, payment);

        // Act: real CheckoutService executes.
        PaymentReceipt actual = sut.checkout("ORD-1", 100_000L);

        // Assert: meaningful output and side effects.
        assertEquals(
                new PaymentReceipt("ORD-1", "TX-101", 120_000L),
                actual);
        verify(payment).charge("ORD-1", 120_000L);
        assertEquals(0, policy.actualCalculations());
    }
}
```

Here, the test protects the rule that **`CheckoutService` forwards the exact amount provided by the policy to the payment gateway**. It **does not verify the real fee-calculation algorithm** of `SurchargePolicy` for `100_000L` because that very method was stubbed. A separate test using a real `new SurchargePolicy()` is needed to verify the `subtotal + 5_000L` formula.

If the SUT does not require partial mocking, the simpler option is:

```java
SurchargePolicy realPolicy = new SurchargePolicy();
PaymentGateway payment = mock(PaymentGateway.class);
CheckoutService sut = new CheckoutService(realPolicy, payment);
```

Do not use a spy merely to "be able to verify the method was called." When the return value and the charged amount already demonstrate behavior, a test with the real policy is usually more meaningful and more resilient to refactoring.

## 6. `doThrow`, `doAnswer`, and `doNothing` with Spies

The `do...when(...)` API family is useful because **it does not call the real method at stub-setup time**. Each member serves a different purpose:

| API | Purpose | When attached to a spy |
| --- | --- | --- |
| `doReturn(value).when(spy).method(args)` | Returns a stubbed value. | Does not run the real method during setup. |
| `doThrow(error).when(spy).method(args)` | Throws a simulated exception when called later. | Does not run the real method during setup. |
| `doAnswer(answer).when(spy).method(args)` | Runs a dynamic response based on `InvocationOnMock`. | Does not run the real method when attaching the Answer. |
| `doNothing().when(spy).voidMethod(args)` | Skips a `void` method. | Useful when the real method has unwanted side effects. |
| `doCallRealMethod().when(mock).method(args)` | Invokes the real implementation for the selected call. | Use cautiously, especially on mocks whose state has not been initialized. |

### Example: `doThrow` to Prevent Charging After a Policy Failure

The following test body uses `SurchargePolicy`, `PaymentGateway`, and `CheckoutService` from Section 5:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verifyNoInteractions;

SurchargePolicy policy = spy(new SurchargePolicy());
PaymentGateway payment = mock(PaymentGateway.class);

doThrow(new IllegalStateException("Policy unavailable"))
        .when(policy).totalVnd(100_000L);

CheckoutService sut = new CheckoutService(policy, payment);

assertThrows(IllegalStateException.class,
        () -> sut.checkout("ORD-1", 100_000L));

// SUT must not charge when the policy reports an error.
verifyNoInteractions(payment);
```

This is a **snippet** placed inside a `@Test` method. `doThrow` does not run real `totalVnd` during setup; when the SUT calls `totalVnd(100_000L)`, Mockito throws the stubbed exception. `verifyNoInteractions(payment)` is what needs protecting: no payment request is created after the policy fails.

### Example: Suppressing a Real `void` Method

```java
class LocalAudit {
    private int writes;

    void record(String orderId) {
        writes++;
    }

    int writes() {
        return writes;
    }
}

// Inside a test:
LocalAudit auditSpy = spy(new LocalAudit());

// Since record returns void, when(record(...)) cannot be used.
doNothing().when(auditSpy).record("ORD-1");
auditSpy.record("ORD-1");

assertEquals(0, auditSpy.writes());
```

When you simply want to **prevent audit I/O**, it is better to inject an `AuditGateway` interface and mock it, rather than spying on a real audit object that might touch a database. `doNothing` is used here to demonstrate suppressing a real method on a spy.

## 7. Argument Matchers Can Make `when` on a Spy Even More Dangerous

Mockito matchers such as `anyLong()`, `anyString()`, and `eq(...)` produce **placeholder values** needed by Java syntax to register matching rules in Mockito. They do not supply valid business data for a real method to process during Arrange.

Example:

```java
import static org.mockito.ArgumentMatchers.anyLong;

// Risky with a spy:
// anyLong() returns placeholder value 0L when the expression is evaluated.
// Real SurchargePolicy.totalVnd(0L) throws IllegalArgumentException.
// when(policySpy.totalVnd(anyLong())).thenReturn(90_000L);
```

How to avoid triggering the real method during setup:

```java
doReturn(90_000L).when(policySpy).totalVnd(anyLong());
```

**This can still be an overly broad stub**: every `long` receives 90,000 VND, including inputs that ought to be rejected. When you only want to override one case, use specific arguments or `eq(...)`:

```java
doReturn(120_000L).when(policySpy).totalVnd(100_000L);
```

Remember the matcher rule: if an invocation has multiple arguments and you use a matcher in one position, **the remaining positions must also use matchers** (such as `eq("ORD-1")`). Never mix literals with `anyLong()` in the same Mockito invocation.

## 8. A Spy and the Original Object Do Not Necessarily Share All Changes

A standard Mockito spy **is not simply a proxy forwarding every call back to the exact object passed in**; it creates a copy of the object's state at the time the spy is created. Therefore, mutations on the spy should not be assumed to update the original object automatically.

```java
SurchargePolicy original = new SurchargePolicy();
SurchargePolicy policySpy = spy(original);

policySpy.totalVnd(100_000L);

assertEquals(1, policySpy.actualCalculations());
assertEquals(0, original.actualCalculations());
```

This example shows the counter field inside the spy and the original object do not stay synchronized automatically. However, **a spy should not be treated as a safe deep copy**: fields referencing mutable objects or external resources can still share state and side effects. Create a spy on a fresh, isolated object with no external connections when one is needed.

Additionally:

- `reset(spy)` clears stubbing/interactions managed by Mockito; it **does not undo** changes made by real methods to a database, file, or external service.
- `clearInvocations(spy)` does not restore business state mutated by real calls.
- If a real method opens connections, sends emails, or writes logs, calling it during Arrange can still create side effects before the test enters Act.

## 9. Choosing a Mock, Spy, or Real Object by Goal

| Testing question | Usually reasonable choice | Reason |
| --- | --- | --- |
| Does the pure fee calculator add 5,000 VND properly? | Real `new SurchargePolicy()` | Tests the real algorithm itself; no spy needed. |
| Does checkout send the right amount to the payment gateway? | Real SUT + mocked `PaymentGateway` + real policy or clear stub | Avoids I/O while protecting amount and outcome. |
| Need to simulate a policy error on a hard-to-reach branch? | Mocked policy interface or spy with selective `doThrow` | Controls the error path without side effects in Arrange. |
| Want to observe a `publish(event)` call? | Mocked publisher + `verify`/`ArgumentCaptor` | `Mockito.spy` is unnecessary. |
| Legacy class has real logic to keep, but one method is hard to isolate? | Temporary spy/partial mock, combined with `doReturn` | Use deliberately; consider refactoring the design long-term. |
| Need stateful read/write behavior across multiple steps? | In-memory fake | Simpler and clearer behavior than complex stubs/spies. |

A spy does not guarantee a "more realistic" test than a mock. When real methods run during Arrange and cause side effects, a spy can even **make tests less isolated**. A solid structure typically passes dependencies via constructor, mocks external ports, and uses real pure logic.

### Do Not Mock or Spy the SUT Itself Just to Bypass a Branch

If a test aims to prove `CheckoutService.checkout(...)` works, let `checkout` run for real. Writing:

```java
// Anti-pattern: does not test the checkout algorithm.
// doReturn(new PaymentReceipt(...))
//         .when(checkoutSpy).checkout("ORD-1", 100_000L);
```

simply replaces the behavior under verification. Using partial mocking on **the SUT itself** is often a sign of hard-to-separate responsibilities; it can be improved by extracting an explicit collaborator and injecting the dependency.

## 10. Do Not Turn `verify` on a Spy into a Mirror of Implementation

A spy both allows stubbing and records invocations. Yet `verify(spy).internalStep(...)` is not always meaningful. Suppose after refactoring, `SurchargePolicy` computes the result using a different formula, or splits/merges internal helpers; the final total fee remains right. The test should not turn red just because the number of internal helper calls changed.

**Prefer checking:**

- `assertEquals(expectedTotal, actual.totalVnd())` if the final output is the contract.
- `verify(payment).charge("ORD-1", expectedTotal)` if that is the critical side effect.
- `verifyNoInteractions(payment)` when the policy fails and charging is forbidden.
- `ArgumentCaptor` if an event created by the SUT has multiple business fields to verify.

**Avoid checking by default:**

- Every internal call on a spy, including getters or helpers.
- `verifyNoMoreInteractions(spy)` in every test without a contract forbidding extra calls.
- `times(1)` on a pure calculation just because current code happens to call it once.

`verify` is a tool for checking **interaction contracts**, not for turning every statement sequence of an implementation into an invariant requirement. When call count or order truly is a business rule (such as forbidding double-charging), `times(1)` or `InOrder` provides clear value.

## 11. Common Mistakes and How to Fix Them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `IndexOutOfBoundsException` on `when(listSpy.get(0))` | Real method ran during Arrange; list is empty. | Use `doReturn(...).when(listSpy).get(0)` if stubbing is truly needed; or create valid real data. |
| `NullPointerException` on `when(spy.method(any()))` | Matcher returned placeholder value (possibly `null`) and real method dereferenced it immediately. | Use `doReturn` or `doAnswer`; narrow matchers. |
| Test sends email/performs I/O before calling SUT | `when` triggered the spy's real method. | Switch to mocking an interface or `do...when(spy)`. |
| Counter/state changes before Act | Spy method executed during stubbing. | Use `doReturn` to isolate; do not assert out-of-contract side effects. |
| `doReturn` stub masks a calculation bug | Replaced the very method that should be tested. | Use a real object for that algorithm; stub only appropriate collaborators. |
| `doReturn("text")` on a method returning `long` | `doReturn` has weaker compile-time type checking than `thenReturn`. | Use the matching type; prefer `when(...).thenReturn(...)` on regular mocks when safe. |
| Spy changes but original stays unchanged | Spy state is detached from the original object in many cases. | Read/inspect the spy itself; do not expect delegation or deep copy. |
| Test breaks after refactoring a helper | Too many internal steps verified. | Protect outcomes, exceptions, and business side effects. |

### `doReturn` Is Not the Syntax to Use for Every Mock

On a **regular mock** that does not execute real implementations, `when(mock.method()).thenReturn(...)` is both clearer and gives stronger type checking via Java generics. `doReturn(Object)` is convenient for spies but makes return-type mismatches easier to commit; Mockito typically catches incompatible types only at runtime. Therefore:

- **Regular mock + fixed response:** normally use `when(...).thenReturn(...)`.
- **Spy + need to skip real execution during setup:** prefer `doReturn(...).when(spy)...`.
- **`void` methods:** use appropriate APIs like `doThrow`, `doAnswer`, or `doNothing` as needed; a `void` call cannot be placed inside Java's `when(...)`.
- **I/O dependencies:** best replaced by an appropriate mock or fake, rather than spying and hoping no real method runs.

## 12. Self-Check Exercises

**Exercise 1.** Why can `when(spyList.get(0)).thenReturn("A")` throw an error if the spy wraps an empty `ArrayList`?

**Answer:** Java evaluates `spyList.get(0)` before `thenReturn` finishes. On a fresh spy where `get(0)` is unstubbed, Mockito calls real `get(0)`, throwing `IndexOutOfBoundsException`. `doReturn("A").when(spyList).get(0)` avoids the real call during Arrange.

**Exercise 2.** With `SurchargePolicy.totalVnd(100_000L)`, what happens when using `when(policySpy.totalVnd(100_000L)).thenReturn(120_000L)` on a fresh spy?

**Answer:** Real `totalVnd` runs once during setup, incrementing the counter, and only afterward does Mockito install the stub returning `120_000L` for subsequent matching calls.

**Exercise 3.** Write a stub that does not execute real `totalVnd(100_000L)` during configuration.

**Hint:**

```java
doReturn(120_000L).when(policySpy).totalVnd(100_000L);
```

**Exercise 4.** Should you use `when(policySpy.totalVnd(anyLong())).thenReturn(90_000L)` if the real method rejects `0`?

**Answer:** No. `anyLong()` supplies the placeholder value `0L` into the evaluated expression, causing the real method to throw an exception. Use `doReturn(...).when(policySpy).totalVnd(...)` if stubbing is truly needed, and pick a sufficiently narrow condition.

**Exercise 5.** A unit test needs to verify `ReceiptPublisher.publish(...)` was called with the right receipt. Is `Mockito.spy` strictly necessary?

**Answer:** No. Mock the publisher with `@Mock` or `mock(...)`; use `verify` and, if needed, `ArgumentCaptor` to inspect the data. Acting as a "test spy" in the observation role does not require using `Mockito.spy`.

**Exercise 6.** When using `spy(original)`, can we assume every state change on the spy automatically updates `original`?

**Answer:** No. A standard spy copies state when created rather than delegating everything to `original`. At the same time, do not assume every nested mutable resource has been deep-copied.

**Exercise 7.** A test checks that the checkout total is right, but also has `verify(policySpy).helperMethod()` and `verifyNoMoreInteractions(policySpy)`. After refactoring, the helper is no longer called while the total and charged amount remain right. What should be done?

**Answer:** If the helper call is not part of the contract, remove that verification and avoid overly broad `verifyNoMoreInteractions`. Keep assertions on the total amount and proper charging, along with interactions that genuinely matter.

## Key Takeaways

**`when(spy.method()).thenReturn(...)` can execute the real method right in Arrange**, because Java must evaluate the call on the spy before Mockito completes stubbing. If the method can mutate state, throw exceptions, or trigger I/O, use **`doReturn(...).when(spy).method(...)`** to prevent real execution during setup. Still, the best solution is usually to **use real objects for pure logic and mocks/fakes at I/O boundaries**, using partial mocking only for a concrete reason. Always verify business outcomes and interactions worth protecting, without locking tests to every implementation detail.
