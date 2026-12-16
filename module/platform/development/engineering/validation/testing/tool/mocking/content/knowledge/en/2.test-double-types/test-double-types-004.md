# Spy: observing calls and distinguishing the two uses of the term "spy"

## Learning objectives

In Java unit tests, we often replace real dependencies with **test doubles** to test a unit without sending emails, calling APIs, or writing external data. Within the *Test double types* group, the word **spy** easily causes confusion because it is used in **two different senses**:

1. **Test Spy (a test double type):** a substitute object whose job is to **record how the system interacts with it**, so the test can inspect those records after the action completes.
2. **`Mockito.spy(...)` (a Mockito API):** an object wrapped by Mockito to **call real methods by default**, while still allowing you to stub selected methods and use `verify(...)` to check calls. This is often referred to as a *partial mock*.

After this lesson, you will be able to choose the right kind of spy, write interaction-observing tests, stub spies safely, and avoid assertions coupled too tightly to implementation details.

## 1. Where do the two meanings of "spy" differ?

| Perspective | Test Spy in test double taxonomy | `Mockito.spy(...)` in the Mockito library |
|---|---|---|
| Primary meaning | Replaces a dependency and **records calls/arguments** for later inspection | Retains **real behavior by default**, while allowing stubbing and interaction verification |
| How it is created | Write a class that records interactions, or use a helper tool | Call `spy(realObject)` or declare `@Spy` |
| Behavior when called | Decided by the fake/spy author; usually only records without performing external work | Runs the real method unless stubbed |
| Observing calls | Read the list/count of calls recorded by the test spy | Use `verify(spy)` and optionally `ArgumentCaptor` |
| Main risk | Tests check too many internal details | Real methods cause side effects or get invoked during stubbing |

**Key distinction:** `Mockito.verify(...)` also works with **mocks**, not just with `Mockito.spy(...)`. Therefore, "being able to verify calls" is not enough to conclude an object is a *partial mock*. Conversely, a hand-written *Test Spy* does not have to execute the dependency's real logic.

In this lesson, **Test Spy** (capitalized) is used when referring to the test double role; **Mockito spy** is used when referring to creating an object via the Mockito API.

## 2. Test Spy: recording interactions at a system boundary

Suppose `WelcomeService` needs to use a notification gateway after a user registers. A unit test needs to confirm **which notification was requested to be sent**, without sending an actual email.

**Application code** (Java 17+):

```java
interface Mailer {
    void send(String recipient, String body);
}

final class WelcomeService {
    private final Mailer mailer;

    WelcomeService(Mailer mailer) {
        this.mailer = mailer;
    }

    void welcome(String recipient) {
        mailer.send(recipient, "Chào mừng bạn!");
    }
}
```

**Hand-written Test Spy:**

```java
import java.util.ArrayList;
import java.util.List;

record SentMail(String recipient, String body) {}

final class RecordingMailer implements Mailer {
    private final List<SentMail> calls = new ArrayList<>();

    @Override
    public void send(String recipient, String body) {
        calls.add(new SentMail(recipient, body));
        // Do not send a real email.
    }

    List<SentMail> recordedCalls() {
        return List.copyOf(calls);
    }
}
```

**Testing with JUnit 5:**

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import org.junit.jupiter.api.Test;

class WelcomeServiceTest {
    @Test
    void sendsExactlyOneWelcomeMail() {
        RecordingMailer mailerSpy = new RecordingMailer();
        WelcomeService service = new WelcomeService(mailerSpy);

        service.welcome("an@example.com");

        assertEquals(
            List.of(new SentMail("an@example.com", "Chào mừng bạn!")),
            mailerSpy.recordedCalls()
        );
    }
}
```

Here, the spy is a **substitute for `Mailer`** that only stores a trace. `WelcomeService` does not know it is calling a spy. The assertion checks a business-meaningful contract: the system must request sending exactly one notification to the right recipient with the right content. If the test only needs to know a return value from `WelcomeService` and there is no interaction contract to observe, no spy is needed.

> **Distinguishing from stub and fake:** A *stub* mainly returns pre-arranged values to steer execution branches; a *fake* has a working implementation (such as an in-memory repository); a *Test Spy* focuses on recording calls to check interactions. One object can serve multiple roles, but name it according to the purpose the test uses it for.

## 3. Mockito spy: running real code by default

When you need to observe an object **while still executing part of its own logic**, Mockito provides `spy(...)`. The small example below shows that real methods still update state:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;
import org.junit.jupiter.api.Test;

class Counter {
    private int value;

    void increment() {
        value++;
    }

    int value() {
        return value;
    }
}

class CounterTest {
    @Test
    void spyRunsRealMethodsAndCanVerifyCalls() {
        Counter counterSpy = spy(new Counter());

        counterSpy.increment();

        assertEquals(1, counterSpy.value()); // Real logic ran.
        verify(counterSpy).increment();       // Mockito recorded the call.
    }
}
```

The two assertions above illustrate **two distinct capabilities** of a Mockito spy: checking state and verifying interactions. In real tests, you should usually keep only the assertions needed to express the contract of the unit under test; do not force every test to check both.

Note that `spy(realObject)` is not a two-way synchronization mechanism between `realObject` and the spy. Mockito creates a spy object from the state of the passed-in object; subsequent changes to the original object do not necessarily reflect on the spy and vice versa. Perform actions and assertions on **the spy object itself**.

### Stubbing part of real behavior

The value of a partial mock is keeping the logic under test while replacing one hard-to-control method. Consider the following legacy code:

```java
class PriceCalculator {
    int taxPercent() {
        return 10; // Suppose real tax retrieval depends on the environment.
    }

    int totalWithTax(int subtotal) {
        return subtotal + subtotal * taxPercent() / 100;
    }
}
```

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import org.junit.jupiter.api.Test;

class PriceCalculatorTest {
    @Test
    void calculatesTotalUsingControlledTaxRate() {
        PriceCalculator calculatorSpy = spy(new PriceCalculator());
        doReturn(20).when(calculatorSpy).taxPercent();

        assertEquals(120, calculatorSpy.totalWithTax(100));
    }
}
```

`totalWithTax(...)` still runs real code, while `taxPercent()` returns the stubbed value. This technique can be useful when testing **legacy code** whose dependencies are not yet easy to extract. However, if you are designing new code proactively, you should extract tax lookup into an interface such as `TaxPolicy` and inject a stub or mock into `PriceCalculator`; then tests do not need to stub methods inside the class under test itself.

## 4. Pitfall when stubbing a spy: `when(...)` can invoke the real method

With a pure **mock**, `when(mock.method()).thenReturn(...)` is generally safe because calling the mock does not execute business logic. With a **spy**, the expression inside `when(...)` is evaluated immediately during stub setup; therefore, the real method can run before `thenReturn(...)` takes effect.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import java.util.ArrayList;
import java.util.List;

List<String> namesSpy = spy(new ArrayList<>());

// Wrong: the real List is currently empty, so the line below throws IndexOutOfBoundsException.
// when(namesSpy.get(0)).thenReturn("An");

// Technically correct: does not call the real get(0) while setting up the stub.
doReturn("An").when(namesSpy).get(0);
assertEquals("An", namesSpy.get(0));
```

**Practical rule:** when stubbing a spy method that might throw, access I/O, or mutate state, prefer the `doReturn(...).when(spy)...`, `doThrow(...).when(spy)...`, or `doNothing().when(spy)...` (for appropriate `void` methods) API family. Avoiding the real method call **at stubbing time** does not prevent all side effects: *unstubbed* methods still run for real when the test executes.

The example where `get(0)` returns `"An"` on an empty list is an artificial state used solely to illustrate the difference between the two syntaxes. You should not create stubs that violate data invariants in a business test without a clear reason.

## 5. When you only need `verify` and `ArgumentCaptor`, a mock is usually enough

You do not need `Mockito.spy(...)` just to verify that a dependency's method was called. In the `WelcomeService` example, you can use a Mockito **mock** as follows:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

class WelcomeServiceMockitoTest {
    @Test
    void capturesOutgoingMessage() {
        Mailer mailer = mock(Mailer.class);
        WelcomeService service = new WelcomeService(mailer);

        service.welcome("an@example.com");

        ArgumentCaptor<String> body = ArgumentCaptor.forClass(String.class);
        verify(mailer).send(eq("an@example.com"), body.capture());
        assertEquals("Chào mừng bạn!", body.getValue());
    }
}
```

Here, `verify(mailer)` by default requires **one matching call**; you can use `times(n)`, `never()`, or `atLeastOnce()` if the contract requires a specific count. `ArgumentCaptor` is useful when an argument is constructed inside the SUT and the test needs to inspect fields of a complex object. If you are only comparing two simple values, `verify(mailer).send("an@example.com", "Chào mừng bạn!")` is usually shorter and clearer.

A Mockito spy also supports `verify` and `ArgumentCaptor`, but using a spy here creates the risk of calling the real `Mailer` method. Since the goal is only to confirm the email-sending request, a **mock or a recording Test Spy** is the clearer choice.

## 6. Keeping interaction tests resilient during refactoring

Spies make **how objects communicate** visible, but overusing interaction checks makes tests brittle when code structure changes while external behavior remains correct.

| Should check | Avoid unnecessary constraints |
|---|---|
| `Mailer.send(...)` was requested with the right recipient and body | How many times each internal helper ran |
| Payment gateway is not called when an order is invalid | Call order of helpers when business rules do not require an order |
| Only one charge command is sent to prevent double billing | `verifyNoMoreInteractions(...)` on every mock in every test |
| Business state/outcome after the action finishes | Stubbing a series of real methods on the SUT just to make the test pass |

A helpful decision guide:

1. **Is the contract under test an outcome or state?** Prefer direct assertions on the outcome/state.
2. **Is the primary contract an interaction with an external boundary?** Use a recording Test Spy or a Mockito mock + `verify`.
3. **Need to keep an object's real logic while replacing just one part?** Consider a Mockito spy for hard-to-change legacy code; prefer extracting dependencies behind interfaces for long-term design.

When using a spy on an object capable of writing files, sending HTTP requests, updating a database, or producing side effects, remember that **real methods still run by default**. Isolate those boundaries before running unit tests. Avoid merely testing that an internal function was called: a valid refactoring can change code paths without breaking user-facing behavior.

## 7. Self-check

**Scenario A:** The system must call `PaymentGateway.charge(orderId, amount)` exactly once on successful checkout. You do not want to charge real money. Appropriate choice: **Mockito mock + `verify`**, or a **Test Spy** that records calls itself; no need to spy on the real gateway with Mockito.

**Scenario B:** You are modifying a legacy class whose `calculate()` is pure logic, but `readRate()` depends on the environment and cannot yet be extracted. Acceptable temporary choice: **Mockito spy**, stub `readRate()` with `doReturn(...)`, then verify the real `calculate()` result. Consider injecting the dependency afterward.

**Scenario C:** A test verifies 12 calls to private/package-private helpers when the requirement only states "generate the right invoice." How to improve: **assert the generated invoice**, and only verify interactions that are genuinely business contracts worth protecting.

### Takeaways

- **Test Spy** is a test double *role*: recording calls and arguments to observe interactions.
- **`Mockito.spy(...)`** is a *partial mock tool*: invokes real logic by default while allowing stubbing and verification.
- **`verify(...)` does not require a spy**; it is commonly used directly on mocks of external dependencies.
- With a **Mockito spy**, watch out for real method execution, side effects, and `doReturn(...).when(...)` syntax when stubbing.
- Only assert interactions that belong to the **behavioral contract** so tests remain valuable after refactoring.
