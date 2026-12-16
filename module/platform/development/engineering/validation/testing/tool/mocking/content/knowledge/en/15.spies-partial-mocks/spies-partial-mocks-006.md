# Object State and Preconditions for Calling Real Methods Safely

## 1. Spies Run Real Code, So Object State Matters Greatly

In Java unit testing, Mockito can create a **spy** from a real object. Unlike regular mocks whose behavior is primarily simulated, a spy lets certain methods run the **real implementation**, while stubbed calls can return test-specified data.

That is useful when we want to retain part of an existing behavior, yet it introduces a crucial requirement: **a real method is safe only when the object is in a valid state and the method's preconditions are satisfied**.

For example, an invoice calculator may hold a list of line items in memory. Its `totalWithTax(...)` method requires at least one line item and a valid tax rate. If called while the list is still empty, tax configuration is missing, or a real collaborator points to an external service, the spy will still execute that code and may throw an exception, mutate state, or produce side effects.

This lesson focuses on:

- What state a spy actually uses and how spies differ from mocks.
- Conditions under which a real method can be called safely in a test.
- Differences between `when(spy.method()).thenReturn(...)` and `doReturn(...).when(spy).method(...)`.
- How to prepare state before calling real methods, isolate parts that should not run, and recognize when partial mocks hide design issues.

## 2. How Do Mocks, Spies, and Partial Mocks Differ?

| Creation style | Default behavior | When appropriate |
| --- | --- | --- |
| `mock(MyClass.class)` | Most calls do not run real business logic; returns default answers or declared stubs | Isolating collaborators and controlling responses |
| `spy(realObject)` | Retains real behavior of the spied object, except for stubbed methods | Needing to keep part of a real implementation in a clearly scoped test |
| `@Spy` | Mockito initializes the spy via annotation/extension; the real object backs unstubbed calls | Tests declaring spies via the JUnit lifecycle |
| Partial mock | Some methods run for real while other methods are replaced by stubs | Transitional/legacy scenarios with a clear reason; revisit design if used often |

A spy is not a "mock with preloaded data" in the sense of automatically controlling every dependency. **Unstubbed methods can execute full real code**, including reading files, accessing databases, making HTTP calls, mutating collections, or updating internal state.

### 2.1. A Mockito Spy Is Not Simply a Proxy Forwarding to the Original Object

According to Mockito documentation, when creating a spy from an instance, Mockito creates a spy with **state copied from the initial instance** rather than merely delegating every call back to the original object. Therefore, if you keep both references and mutate the original object after creating the spy, do not expect the spy to always see those changes; conversely, interacting with the spy does not necessarily update the original object.

```java
InvoiceCalculator original = new InvoiceCalculator(Map.of());
InvoiceCalculator calculatorSpy = spy(original);

// From here on, operations on calculatorSpy are on the spy itself.
// Do not use original to infer the current state of calculatorSpy.
```

Construct the real object in the desired state, create the spy from it, and then interact only through **that single spy reference** in the test. In our main example, we create the spy directly and add invoice lines to the spy.

## 3. Conditions for Calling Real Methods Safely

Before calling an unstubbed method on a spy, review these conditions:

| Condition | Question to answer | Risk if unmet |
| --- | --- | --- |
| **Complete object initialization** | Did the constructor set required fields? Are any fields still `null`? | `NullPointerException`, undefined behavior |
| **Valid invariants** | Are lists, states, configuration, and cross-field relationships consistent? | Exceptions or wrong results |
| **Method preconditions** | Are required data, permissions, or states already present? | Method invoked in an invalid situation |
| **Safe collaborators** | Are internal dependencies mocks/fakes or real connections to external systems? | Unintended network calls, DB writes, emails |
| **Controlled side effects** | Does the method write files, send messages, update singletons, or mutate shared data? | Test pollutes environment or affects other tests |
| **Determinism** | Does the outcome depend on clock time, randomness, env vars, or execution order? | Flaky tests |
| **State isolation** | Is a fresh object created per test to avoid sharing mutable state? | Inter-test coupling, parallel test failures |

A method is usually safer when it performs pure calculations on prepared data, makes no outbound calls, and does not mutate shared state. Still, **"no side effects" is not enough**: the object must also be in a valid state and satisfy the method's preconditions.

### 3.1. Distinguishing Three States

- **Valid state:** Object is properly initialized, data satisfies invariants, and required dependencies are configured.
- **Not-ready state:** Object is missing data or mid-initialization; the method is not yet allowed to run.
- **Terminated state:** Object is closed, submitted, or disposed; only certain methods may still be called.

A spy will not move an object from a not-ready state to a valid state on its own. Tests must perform the proper preparation steps or choose another test double.

## 4. Java Example: An Invoice Calculator with Internal State

Let us use a small example showing how a real method depends on object state. Assumed rules:

- An invoice holds line items; each line has a SKU, unit price in VND, and quantity.
- Totals cannot be computed when the invoice has no line items.
- Tax is looked up by region; the tax rate must be between 0 and 1.
- The post-tax total is rounded to the nearest VND using `HALF_UP`.

These rules are for instructional purposes, not real-world tax policy.

### 4.1. Invoice Line Data

Place `InvoiceLine.java` in package `com.example.invoice`:

```java
package com.example.invoice;

import java.math.BigDecimal;
import java.util.Objects;

public record InvoiceLine(
        String sku,
        BigDecimal unitPriceVnd,
        int quantity) {

    public InvoiceLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        Objects.requireNonNull(unitPriceVnd, "unitPriceVnd");
        if (unitPriceVnd.signum() < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid invoice line");
        }
    }

    public BigDecimal lineTotal() {
        return unitPriceVnd.multiply(BigDecimal.valueOf(quantity));
    }
}
```

### 4.2. Invoice Calculator

Place `InvoiceCalculator.java` in the same package:

```java
package com.example.invoice;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public class InvoiceCalculator {
    private final List<InvoiceLine> lines = new ArrayList<>();
    private final Map<String, BigDecimal> taxRates;

    public InvoiceCalculator(Map<String, BigDecimal> taxRates) {
        this.taxRates = Map.copyOf(taxRates);
    }

    public void addLine(InvoiceLine line) {
        lines.add(java.util.Objects.requireNonNull(line, "line"));
    }

    public BigDecimal subtotal() {
        return lines.stream()
                .map(InvoiceLine::lineTotal)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public BigDecimal totalWithTax(String region) {
        if (lines.isEmpty()) {
            throw new IllegalStateException("Invoice has no lines");
        }

        BigDecimal rate = taxRateFor(region);
        if (rate.signum() < 0 || rate.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalStateException("Tax rate is outside [0, 1]");
        }

        return subtotal()
                .multiply(BigDecimal.ONE.add(rate))
                .setScale(0, RoundingMode.HALF_UP);
    }

    protected BigDecimal taxRateFor(String region) {
        BigDecimal rate = taxRates.get(region);
        if (rate == null) {
            throw new IllegalArgumentException(
                    "No tax rate configured for region: " + region);
        }
        return rate;
    }
}
```

`totalWithTax(...)` is a real method with preconditions:

1. `lines` must contain at least one item.
2. `region` must have a rate in `taxRates`.
3. The tax rate must fall within the valid range.

Calling the method on an empty invoice throws `IllegalStateException`. If the region is missing from configuration, `taxRateFor(...)` throws `IllegalArgumentException`. A spy does not bypass these conditions automatically.

## 5. Preparing State Before Calling Real Methods on a Spy

In the test, we want to keep the real logic of `totalWithTax(...)` and `subtotal()`, while isolating only the tax lookup. To illustrate `doReturn(...)`, we construct the calculator with an empty tax map and stub `taxRateFor("HCM")`.

Place the test in `InvoiceCalculatorSpyTest.java`:

```java
package com.example.invoice;

import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;

class InvoiceCalculatorSpyTest {
    @Test
    void callsRealTotalMethodWithInitializedInvoiceState() {
        // Arrange: create spy, then prepare state on the spy itself.
        InvoiceCalculator calculator =
                spy(new InvoiceCalculator(Map.of()));
        calculator.addLine(new InvoiceLine(
                "BOOK-1", new BigDecimal("10000"), 1));

        // Replace only the tax lookup method.
        doReturn(new BigDecimal("0.10"))
                .when(calculator).taxRateFor("HCM");

        // Act & Assert: totalWithTax still runs the real implementation.
        assertEquals(new BigDecimal("11000"),
                calculator.totalWithTax("HCM"));
    }

    @Test
    void realTotalMethodRejectsAnEmptyInvoice() {
        InvoiceCalculator calculator =
                spy(new InvoiceCalculator(Map.of("HCM", new BigDecimal("0.10"))));

        assertThrows(IllegalStateException.class,
                () -> calculator.totalWithTax("HCM"));
    }
}
```

In the first test:

- The constructor initializes an empty yet valid `lines` list and an empty `taxRates` map.
- `addLine(...)` is called on the **spy**, so required state is prepared on the exact object that will run the real method.
- `doReturn(...).when(calculator).taxRateFor("HCM")` configures the tax lookup response without running the real implementation during stubbing.
- `calculator.totalWithTax("HCM")` is unstubbed, so it runs real logic: checks the invoice, fetches the stubbed tax rate, and computes subtotal and total.

The second test shows that even with a spy, calling a real method when preconditions are missing still fails normally. That behavior should be preserved: **a spy is not a way to bypass object invariants**.

## 6. Why Can `when(spy.method())` Be Dangerous?

With a regular mock, the expression `when(mock.method())` typically only records the invocation to declare a stub. With a spy, however, the real method can run right during configuration.

In the example above, if you write:

```java
when(calculator.taxRateFor("HCM"))
        .thenReturn(new BigDecimal("0.10"));
```

Mockito must invoke `taxRateFor("HCM")` to create the stubbing. Because the calculator's `taxRates` map is empty, the real implementation throws `IllegalArgumentException` **before `thenReturn(...)` can execute**. Setup cannot finish that way.

Replace it with:

```java
doReturn(new BigDecimal("0.10"))
        .when(calculator).taxRateFor("HCM");
```

Mockito configures the method without invoking the real implementation at stubbing time. Related API forms in the same family:

| Goal on spy | Syntax | Meaning |
| --- | --- | --- |
| Return a value instead of the method | `doReturn(value).when(spy).method(...)` | Does not run the real method during setup |
| Throw an exception instead of the method | `doThrow(exception).when(spy).method(...)` | Configures failure without calling the real method during setup |
| Run a custom Answer | `doAnswer(answer).when(spy).method(...)` | Customizes response/execution |
| Make a `void` method do nothing | `doNothing().when(spy).method(...)` | Replaces real `void` behavior |

`doReturn(...)` can also be used on regular mocks, though `when(...).thenReturn(...)` is usually easier to read on them. Reserve the `do...` family for cases where invoking a method during setup could cause unwanted effects, especially spies and `void` methods.

## 7. When Is Calling a Real Method on a Spy Safe?

Evaluate each **specific** method rather than declaring an entire class "safe to spy."

### 7.1. Safe to Call When

- The object has been initialized using a valid constructor/factory.
- Internal state satisfies preconditions: required data is present, lifecycle state is right, and required configuration exists.
- The method only computes or reads prepared data without causing unwanted side effects.
- Any collaborators invoked by the method are configured not to access real systems outside test scope.
- The test owns its own instance without sharing mutable state with other tests.
- The result does not depend on wall-clock time, randomness, network, or uncontrolled environment state.

### 7.2. Should Not Be Called When

- The object was just created yet lacks required fields or has not completed business initialization.
- The method might send emails, process payments, write to a database, delete files, or publish real messages.
- The method reads global state, environment variables, or mutable singletons.
- The method might close resources, submit invoices, or cause irreversible state transitions.
- The test does not know which downstream collaborators the method invokes.
- The method being called is not the logic under test, and a boundary mock/fake would make the test clearer.

A method that merely reads a field is not safe if that field points to a real repository. Conversely, a method that mutates an internal collection can be safe if the collection belongs solely to the test, the object is in a valid state, and that mutation is the exact behavior being tested.

## 8. Partial Mocking Is a Deliberate Choice, Not the Default

In our example, we kept `totalWithTax(...)` running for real and stubbed `taxRateFor(...)`. That illustrates partial mocking, while also prompting a design question: **why was `taxRateFor` an overridable method under test in the first place?**

If tax lookup is an independent dependency, the design is usually clearer when extracted into an interface:

```java
public interface TaxRateProvider {
    BigDecimal rateFor(String region);
}
```

`InvoiceCalculator` receives `TaxRateProvider` via its constructor. Tests can then instantiate a real calculator with a mocked provider:

```java
TaxRateProvider taxRateProvider = mock(TaxRateProvider.class);
when(taxRateProvider.rateFor("HCM"))
        .thenReturn(new BigDecimal("0.10"));

InvoiceCalculator calculator = new InvoiceCalculator(taxRateProvider);
```

This is a design sketch; if applied, `InvoiceCalculator`'s constructor and implementation would be updated accordingly. The key idea is that **dependency injection clearly separates the replaceable part** without spying on the business class itself.

Prefer extracting a collaborator when:

- The stubbed method represents an external service or data source.
- Multiple tests must stub the same internal method to control outcomes.
- The spy must call multiple real methods with complex state.
- Changing an internal helper breaks many tests even though public behavior has not changed.

Keep partial mocking when there is a concrete reason, such as testing a legacy class that cannot be refactored immediately or preserving stable logic during a transitional test. Document why the method is stubbed and why the remaining methods are safe to execute for real.

## 9. Avoid Confusing Spy State with Mock State

| Question | Mock | Spy |
| --- | --- | --- |
| What does an unstubbed method return? | Mockito default answer | Runs the real implementation |
| Can a method's response be replaced? | Yes, via stubbing | Yes, though other methods can still run for real |
| Can invocations be observed? | Yes, via `verify` | Yes, via `verify` |
| Must object state be prepared? | Only need to prepare SUT/collaborator data as needed by the test | **Yes**, if real methods read or mutate state |
| Is there side-effect risk from unstubbed methods? | Lower, because mocks do not run real logic by default | **Yes**, because real implementations may be invoked |

Example:

```java
InvoiceCalculator mockCalculator = mock(InvoiceCalculator.class);
InvoiceCalculator spyCalculator =
        spy(new InvoiceCalculator(Map.of("HCM", new BigDecimal("0.10"))));
```

Calling `subtotal()` unstubbed on the mock returns Mockito's default answer for `BigDecimal` (usually `null`). Calling `subtotal()` on the spy runs real logic and computes the result from the current `lines` list. When `lines` is empty, `subtotal()` in this implementation returns `BigDecimal.ZERO`; meanwhile `totalWithTax(...)` throws an error because its precondition forbids an empty invoice. **On the same object, each method has its own preconditions.**

## 10. Common Errors and How to Handle Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Test throws an exception right at `when(spy.method())` | Real method ran during setup | Use `doReturn`, `doThrow`, or `doAnswer` as appropriate |
| `NullPointerException` inside real method | Object or collaborator was not initialized | Create valid state; check constructors and invariants |
| Test accidentally calls real database/API | An unstubbed method on the spy ran the real implementation | Stub at the proper boundary or use a mock/fake instead of a spy |
| Mutating original object is invisible to spy | Spy has copied state rather than always delegating to `original` | Interact only through the spy reference after creation |
| Tests fail when run in parallel | Spies share mutable state | Create a dedicated instance per test; avoid shared state |
| Spy has many stubbed methods | Class carries too many responsibilities or test depends on implementation | Extract collaborators or split unit tests along boundaries |
| Stubbing internal helpers makes refactoring hard | Test is locked to private/protected details | Test through public APIs and meaningful dependencies |

## 11. Safety Checklist Before Using a Spy

1. **Define the goal:** Which part of real logic needs to be kept? Why are a regular mock or fake insufficient?
2. **Read preconditions:** Does the method require populated line items, an open state, or valid configuration?
3. **Construct a valid object:** Use real constructors/factories; add data or transition state through public APIs where possible.
4. **Check side effects:** List collaborators that real methods might invoke; isolate or replace them before Act.
5. **Choose stubbing syntax:** If `when(spy.method())` would run the real method and trigger side effects or exceptions, use `doReturn`/`doThrow`/`doAnswer`.
6. **Call real methods deliberately:** Only invoke methods verified to be safe and with satisfied preconditions.
7. **Assert observable behavior:** Verify contract outcomes or side effects rather than every internal helper.
8. **Re-evaluate design:** If many internal methods must be stubbed, consider extracting dependencies instead of expanding partial mocking.

## 12. Practice Exercises

1. **Missing state:** Create a spy from `new InvoiceCalculator(Map.of())` and call `totalWithTax("HCM")` before adding any line item. Identify the violated precondition and expected exception.
2. **Proper state preparation:** Add a 10,000 VND line item, stub `taxRateFor("HCM")` with `doReturn(0.10)`, and verify the total is 11,000 VND.
3. **Observe stubbing differences:** Try `when(spy.taxRateFor("HCM")).thenReturn(...)` with an empty map. Why is the real implementation called and why does it throw before `thenReturn`?
4. **Spot side effects:** Suppose `InvoiceCalculator.submit()` sends an invoice to an accounting system. Should the real method be called on a spy in a unit test? Describe how to replace the sender collaborator with an interface and mock.
5. **Detect excessive partial mocking:** If a test must stub `taxRateFor`, `roundingMode`, `loadExchangeRate`, and `writeAuditLog` on the same spy, propose which boundaries should be extracted.

### Self-Assessment Checklist

- [ ] I know a spy can run real implementations for all unstubbed methods.
- [ ] I understand spy state can be detached from the original instance passed in.
- [ ] I prepare invariants and preconditions before calling real methods.
- [ ] I check whether methods have side effects, real dependencies, or shared state.
- [ ] I use `doReturn`/`doThrow` when I do not want the real method running during stubbing.
- [ ] I keep partial mocking only when there is a specific reason and clear scope.
- [ ] I prefer extracting collaborators if internal methods need stubbing repeatedly.

**Key takeaway:** A spy lets you keep part of the real code, so object state and method preconditions determine whether a test is safe. Initialize and prepare state on the spy itself, isolate side effects, use `doReturn` when avoiding real method calls during stubbing, and retain partial mocking only for a clear reason. If too many internal methods need replacement, extract dependencies so tests verify contracts across stable boundaries.
