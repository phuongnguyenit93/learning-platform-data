# `doCallRealMethod` and `CALLS_REAL_METHODS`

In Mockito, a regular mock **does not run the real implementation** of unstubbed methods: it returns default values such as `false`, `0`, `null`, or certain empty containers. By contrast, a **spy** usually executes real methods unless the test replaces specific behavior with stubbing.

Between those two choices, Mockito also supports *partial mocking* — allowing only **selected methods or calls** to run the real implementation. Two tools to distinguish in this lesson are:

- `doCallRealMethod().when(mock).method(args)`: selects a specific method/call to **run real code**.
- `mock(MyType.class, CALLS_REAL_METHODS)` or `withSettings().defaultAnswer(CALLS_REAL_METHODS)`: uses **calling real methods as the default behavior** for the mock, except for calls that have been stubbed.

Critically: **running a real method on a mock does not mean possessing a fully initialized real object**. Mockito typically does not invoke constructors when creating class mocks. A real method may observe uninitialized fields, invoke another method that is still mocked, or perform unintended side effects.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between a pure mock, a spy, `doCallRealMethod`, and `CALLS_REAL_METHODS`.
2. Configure a specific call to run real code using `doCallRealMethod().when(...)`.
3. Understand the difference between `doCallRealMethod` and `when(...).thenCallRealMethod()` during the stubbing phase.
4. Create a mock with `CALLS_REAL_METHODS` as its default answer and override selected calls with `doReturn`.
5. Understand how real methods invoke other methods on the same mock, even when the called method remains stubbed.
6. Detect risks involving constructors, instance fields, exceptions, and I/O when running part of a real implementation.
7. Write Java 17 tests with JUnit 5 and Mockito, choosing mocks, spies, or real test objects according to the goal.
8. Avoid partial mocking that locks tests to implementation details and hinders refactoring.

## 2. Four Behavioral Modes to Distinguish

| Creation / configuration | Behavior when a method is unstubbed | Object state |
| --- | --- | --- |
| `mock(FeeCalculator.class)` | Returns **Mockito defaults**, does not run real methods | The class constructor normally does not run; fields may hold JVM defaults |
| `mock(FeeCalculator.class)` + `doCallRealMethod` for `total(...)` | **Only matching calls** to `total(...)` run the real implementation; everything else stays mocked | Still **mock** state, not an object configured via constructor |
| `mock(FeeCalculator.class, CALLS_REAL_METHODS)` | Methods with a real implementation are called by default; stubbed calls use stubbing | Still a **mock**, constructor normally does not run |
| `spy(new FeeCalculator())` | Real methods run by default unless stubbed | Spy originates from an initialized real instance; note Mockito usually **copies state** from the original instance |

`CALLS_REAL_METHODS` is a Mockito **default `Answer`**. It does not turn an object into a complete production instance or initialize dependencies requiring constructor injection. For abstract methods lacking an implementation, Mockito may use a default response instead of "calling real code" that does not exist.

**Quick selection rule:** testing a service with external dependencies → prefer **real service + mocked dependencies**; testing pure calculations → prefer **real instance**; use spies/partial mocks only when deliberately keeping part of an implementation while replacing the rest.

## 3. Priority Diagram Between Stubbing and Default Behavior

```mermaid
flowchart TD
    A["SUT or test calls method on mock"] --> B{"Matching stubbing?"}
    B -- "Has thenReturn / doReturn" --> C["Use stubbed value"]
    B -- "Has thenThrow / doThrow" --> D["Throw stubbed exception"]
    B -- "Has doCallRealMethod / thenCallRealMethod" --> E["Run real method for that call"]
    B -- "No" --> F{"Mock's default answer?"}
    F -- "RETURNS_DEFAULTS" --> G["Return default, do not run implementation"]
    F -- "CALLS_REAL_METHODS" --> H["Run method with real implementation"]
    H --> I["Real method may call other methods on the same mock"]
    E --> I
```

Example: a `CALLS_REAL_METHODS` mock is stubbed with `doReturn(30_000L).when(calc).baseFee("REMOTE")`. When `calc.total("REMOTE", 2)` runs for real and calls `baseFee("REMOTE")`, the `baseFee` call **matches the stubbing** and receives 30,000 VND without running the real `baseFee`.

This interaction enables partial mocking, yet also forces tests to know the class's **internal method-call structure** if overused.

## 4. Java 17 Example: A Class with Two Business Methods

To observe behavior without involving a database or network, we use a purely in-memory fee calculation class:

```java
class FeeCalculator {
    public long baseFee(String zone) {
        if ("CITY".equals(zone)) {
            return 10_000L;
        }
        if ("REMOTE".equals(zone)) {
            return 20_000L;
        }
        throw new IllegalArgumentException("Invalid delivery zone");
    }

    public long total(String zone, int packages) {
        if (packages <= 0) {
            throw new IllegalArgumentException("Package count must be positive");
        }

        long handling = Math.multiplyExact(1_000L, packages);
        return Math.addExact(baseFee(zone), handling);
    }
}
```

Suppose `total("CITY", 2)` must equal **12,000 VND**: 10,000 VND base fee plus 2,000 VND handling fee.

This class **does not need a mock** to test the calculation itself. It serves as a simple object to compare partial mocking techniques; the end of the lesson presents the testing approach to prefer in real applications.

## 5. `doCallRealMethod`: Running Exactly One Selected Call

On a pure mock, unstubbed `total(...)` **does not run** the formula and usually returns `0L`. We can select the call that should run for real:

```java
import static org.mockito.Mockito.doCallRealMethod;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.junit.jupiter.api.Assertions.assertEquals;

FeeCalculator calculator = mock(FeeCalculator.class);

// baseFee on the mock stays stubbed and does not run the real method.
when(calculator.baseFee("CITY")).thenReturn(10_000L);

// Only total("CITY", 2) delegates to the real implementation.
doCallRealMethod().when(calculator).total("CITY", 2);

long actual = calculator.total("CITY", 2);

assertEquals(12_000L, actual);
verify(calculator).baseFee("CITY");
```

Step-by-step analysis:

1. `calculator` is a **mock** of `FeeCalculator`; the class constructor does not run automatically under standard mock creation.
2. `baseFee("CITY")` is stubbed to return 10,000 VND.
3. `doCallRealMethod().when(calculator).total("CITY", 2)` configures this specific call.
4. While `total(...)` runs, real code calls `baseFee("CITY")` via a **virtual call on the mock itself**.
5. Because `baseFee("CITY")` is stubbed, it returns 10,000 VND; the real formula in `total` adds 2,000 VND.
6. `verify(...)` shows that the internal call to `baseFee` is also recorded by Mockito in this example.

If `total("REMOTE", 2)` is called on the same mock **without additional configuration**, that call does not match the `doCallRealMethod` rule and, by the mock's default answer, usually returns `0L`. This illustrates the mechanism only, **not a valid business value**. Production tests must not accidentally rely on such default values.

### Distinguishing Method Selection from Argument-Set Selection

`doCallRealMethod().when(calculator).total("CITY", 2)` matches two specific arguments. If you want `total` to run for real for **any** non-null zone and any package count, matchers can be used:

```java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;

doCallRealMethod().when(calculator)
        .total(anyString(), anyInt());
```

In practice, however, `total(...)` will call `baseFee(zone)`; if that method is neither stubbed nor configured to run for real, the result may be wrong. Broad matchers should be used only when the test fully controls downstream behavior and intentionally allows varied inputs.

## 6. Complete JUnit 5 Test: Selective Behavior

The tests below illustrate partial mocking in JUnit Jupiter and Mockito. Only `junit-jupiter`, `mockito-core`, and the JUnit 5 test runner are required; since `mock(...)` is called manually, **`MockitoExtension` is not mandatory**.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doCallRealMethod;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class FeeCalculatorSelectiveRealMethodTest {

    @Test
    void chiTotalDuocChayThatKhiKhopDoiSo() {
        FeeCalculator calculator = mock(FeeCalculator.class);
        when(calculator.baseFee("CITY")).thenReturn(10_000L);
        doCallRealMethod().when(calculator).total("CITY", 2);

        assertEquals(12_000L, calculator.total("CITY", 2));
        verify(calculator).baseFee("CITY");
    }

    @Test
    void methodThatVanKiemTraDauVao() {
        FeeCalculator calculator = mock(FeeCalculator.class);
        doCallRealMethod().when(calculator).total("CITY", 0);

        assertThrows(IllegalArgumentException.class,
                () -> calculator.total("CITY", 0));
    }
}
```

In the second test, the validation error comes from the **real method** `total`. There is no need to stub `baseFee` because the method throws **before** reaching the base fee calculation.

The first test inspects the partial mocking mechanism. In real production code, it can be replaced with a `new FeeCalculator()` instance and output assertions to reduce coupling to internal `baseFee` calls.

## 7. `doCallRealMethod` for `void` Methods

`doCallRealMethod` works with methods returning `void`. This is also why `do...when(...)` syntax is important: `when(mock.voidMethod(...))` is invalid in Java because `void` produces no value to pass to `when`.

```java
import java.util.List;

class EventTagger {
    public void addTag(String event, List<String> tags) {
        tags.add("event:" + event);
    }
}
```

Illustrative test:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doCallRealMethod;
import static org.mockito.Mockito.mock;

class EventTaggerTest {
    @Test
    void chayMethodVoidThatTrenMockKhiDuocChon() {
        EventTagger tagger = mock(EventTagger.class);
        List<String> tags = new ArrayList<>();

        doCallRealMethod().when(tagger)
                .addTag(eq("PAID"), anyList());

        tagger.addTag("PAID", tags);

        assertEquals(List.of("event:PAID"), tags);
    }
}
```

Because the real method mutates `tags` supplied by the **test**, the change is observable via assertion. In real applications, do not let a real method on a mock send HTTP requests, write files, write to a database, or touch production data just to "verify" partial mocking.

## 8. `thenCallRealMethod` and Why `doCallRealMethod` Is Usually Safer

Mockito also provides:

```java
when(calculator.total("CITY", 2)).thenCallRealMethod();
```

On a **pure mock** with no existing stubbing for `total(...)`, this can yield the same final result as `doCallRealMethod().when(calculator).total("CITY", 2)`. However, there is an important difference during the **Arrange phase**:

`when(calculator.total(...))` is a Java expression. Before Mockito receives the `when(...)` call, Java must **evaluate `calculator.total(...)`**. When `calculator` is a **spy**, or a `CALLS_REAL_METHODS` mock, the real method can run **right while declaring stubbing**.

Counterproductive example on a spy:

```java
FeeCalculator calculator = spy(new FeeCalculator());

// AVOID: real method runs as soon as the when(...) expression is evaluated.
// If "UNKNOWN" zone is used, the real method throws before thenReturn.
when(calculator.baseFee("UNKNOWN")).thenReturn(30_000L);
```

How to avoid calling the real method during setup:

```java
import static org.mockito.Mockito.doReturn;

doReturn(30_000L)
        .when(calculator).baseFee("UNKNOWN");
```

Similarly, when you want to **select a real method** to execute during Act without touching the method during setup, write:

```java
doCallRealMethod().when(calculator).total("CITY", 2);
```

**Not every `when(...).thenCallRealMethod()` is wrong.** On a pure mock with the standard default answer, it can be convenient. However, `doCallRealMethod` has the advantage of avoiding accidental real method execution during Arrange on a spy or a mock configured to call real code by default.

## 9. `CALLS_REAL_METHODS`: Running Real Methods by Default

`org.mockito.Answers.CALLS_REAL_METHODS` is an `Answer` used as a mock's default behavior. There are two ways to write it:

```java
import static org.mockito.Answers.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;

FeeCalculator calculator =
        mock(FeeCalculator.class, CALLS_REAL_METHODS);
```

or:

```java
import static org.mockito.Answers.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

FeeCalculator calculator = mock(
        FeeCalculator.class,
        withSettings().defaultAnswer(CALLS_REAL_METHODS));
```

Choose **one** declaration style per test, as both illustrate the same intent.

On stateless `FeeCalculator`:

```java
assertEquals(12_000L, calculator.total("CITY", 2));
assertEquals(22_000L, calculator.total("REMOTE", 2));
```

Here **both `total` and `baseFee` execute real code** unless overridden by stubbing. There is no need to call `doCallRealMethod` for each argument set.

### When Overriding a Branch on a `CALLS_REAL_METHODS` Mock

Because real methods will run inside `when(...)` on a `CALLS_REAL_METHODS` mock, prefer `doReturn` to stub without triggering the real method during Arrange:

```java
import static org.mockito.Mockito.doReturn;

doReturn(30_000L).when(calculator).baseFee("REMOTE");

// total runs for real, but baseFee("REMOTE") uses the stubbed value.
assertEquals(33_000L, calculator.total("REMOTE", 3));
```

Just like with spies, this avoids running real code **at response-declaration time**. This is a key difference from a pure mock using `RETURNS_DEFAULTS`.

## 10. Testing `CALLS_REAL_METHODS` with JUnit 5

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Answers.CALLS_REAL_METHODS;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class FeeCalculatorDefaultRealMethodsTest {

    @Test
    void khongStubThiGoiMethodThat() {
        FeeCalculator calculator =
                mock(FeeCalculator.class, CALLS_REAL_METHODS);

        assertEquals(12_000L, calculator.total("CITY", 2));
        assertEquals(22_000L, calculator.total("REMOTE", 2));
    }

    @Test
    void stubGhiDeDuocPhanHoiMacDinhGoiMethodThat() {
        FeeCalculator calculator =
                mock(FeeCalculator.class, CALLS_REAL_METHODS);
        doReturn(30_000L).when(calculator).baseFee("REMOTE");

        long actual = calculator.total("REMOTE", 3);

        assertEquals(33_000L, actual);
        verify(calculator).baseFee("REMOTE");
    }
}
```

These two tests illustrate the **order of precedence**: when unstubbed, the result comes from the real method; once a method is stubbed, the stubbed result is used even though the outer calling method still runs for real.

**Note on testing goals:** We are observing Mockito mechanics on a very small class. To test `FeeCalculator`'s correctness in a project, a test using `new FeeCalculator()` is usually a better choice because it does not alter execution semantics.

## 11. `CALLS_REAL_METHODS` Does Not Guarantee Constructors or Real State

A common mistake: thinking `mock(MyClass.class, CALLS_REAL_METHODS)` is equivalent to `spy(new MyClass(...))`. That is incorrect.

Consider a class storing configuration in a field assigned by its constructor:

```java
class ReferenceFormatter {
    private final String prefix;

    ReferenceFormatter(String prefix) {
        this.prefix = java.util.Objects.requireNonNull(prefix);
    }

    public String format(String reference) {
        return prefix.concat(reference);
    }
}
```

With a real object:

```java
ReferenceFormatter real = new ReferenceFormatter("ORDER-");
assertEquals("ORDER-7", real.format("7"));
```

If creating a mock that calls real methods by default:

```java
ReferenceFormatter partial =
        mock(ReferenceFormatter.class, CALLS_REAL_METHODS);

// Dangerous: ReferenceFormatter("ORDER-") constructor was not run.
// prefix may be null; format("7") will throw NullPointerException.
// partial.format("7");
```

The `prefix` field being `final` **does not make Mockito initialize it** when bypassing the constructor. Therefore:

- **Real methods** running on the mock may read fields that are `null`, `0`, or `false`.
- Real methods may access uninjected dependencies and throw errors.
- A class with invariants established by its constructor **should not** be considered safe to partial mock merely because `CALLS_REAL_METHODS` is enabled.

When invoking a constructor on a mock is strictly required, Mockito offers `withSettings().useConstructor(...)` in compatible scenarios, though this option needs careful consideration as it does not turn a partial mock into an ordinary object. In many cases, **using a real object or spying on an already-constructed instance** is preferable to piling on mocking configuration.

## 12. Spying on an Initialized Object: How Does It Differ from `CALLS_REAL_METHODS`?

`spy(realObject)` is initialized from an existing real object:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.spy;

ReferenceFormatter real = new ReferenceFormatter("ORDER-");
ReferenceFormatter formatter = spy(real);

assertEquals("ORDER-7", formatter.format("7"));
```

Unlike `CALLS_REAL_METHODS` on a mock, a spy starts with the **configuration and state** of the created instance. However, a Mockito spy **does not necessarily delegate to the original instance**: with standard `spy(real)` creation, Mockito copies state at the moment the spy is created. If you subsequently mutate `real`, the spy does not automatically reflect all changes; do not rely on the assumption that both objects share one state.

For classes with mutable state, control both instantiation timing and the relationship between the real object and the spy. If the goal is not to test a spy, a real instance can be simpler.

### A Spy Also Runs Real Code Inside `when(...)`

```java
FeeCalculator spyCalculator = spy(new FeeCalculator());

// AVOID: baseFee("UNKNOWN") runs immediately and throws.
// when(spyCalculator.baseFee("UNKNOWN")).thenReturn(30_000L);

// Prefer this to avoid calling the real method during stubbing:
doReturn(30_000L)
        .when(spyCalculator).baseFee("UNKNOWN");
```

This is similar to using `doReturn` to override responses on a `CALLS_REAL_METHODS` mock.

## 13. Abstract Methods and Interface Default Methods

`CALLS_REAL_METHODS` means "call the real implementation when possible," not "every method has an implementation."

With an abstract class:

```java
abstract class ApprovalPolicy {
    protected abstract boolean isAllowed(String userId);

    public boolean approve(String userId) {
        if (userId == null || userId.isBlank()) {
            return false;
        }
        return isAllowed(userId);
    }
}
```

Test:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Answers.CALLS_REAL_METHODS;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;

ApprovalPolicy policy =
        mock(ApprovalPolicy.class, CALLS_REAL_METHODS);

// Abstract method has no real implementation to call.
doReturn(true).when(policy).isAllowed("U-7");

// approve(...) has a real implementation and calls stubbed isAllowed(...).
assertTrue(policy.approve("U-7"));
```

For an interface with a `default` method, Mockito can also invoke the default implementation when configured to call real methods:

```java
interface LabelPort {
    String id();

    default String display() {
        return "ID:" + id();
    }
}

LabelPort labels = mock(LabelPort.class, CALLS_REAL_METHODS);
doReturn("A-1").when(labels).id();

assertEquals("ID:A-1", labels.display());
```

These examples highlight that **methods with real code can call stubbed abstract methods**, whereas methods without real code cannot magically produce correct business logic just because the default answer is `CALLS_REAL_METHODS`.

## 14. When Do Real Methods on a Mock Cause Dangerous Side Effects?

Switching a call to "real method" can make a test do much more than expected:

| Scenario | Risk | Better design |
| --- | --- | --- |
| Real method calls HTTP client | Unit test depends on network, auth, timeouts | Inject HTTP port and mock the port; run real SUT |
| Real method writes database | Mutates data, requires transactions/cleanup | Integration test with a controlled environment |
| Real method writes files | Causes local side effects, path-dependent | Separate file I/O, or use a temp directory in integration-style tests |
| Real method uses `Instant.now()` | Test depends on wall-clock time | Pass a fixed `Clock` or `Instant` |
| Real method mutates internal fields on mock | Constructor never initialized fields | Use a real object or properly initialized spy |
| Real method calls other methods on mock | Receives unexpected default values | Stub dependencies accurately or drop partial mocking |
| Spy on a mutable collection | Mutates copied state, not guaranteed synced with original | Use a real collection or a simple fake |

Mockito helps **isolate dependencies**; using `CALLS_REAL_METHODS` or `doCallRealMethod` carelessly can undo that very isolation.

**Control mindset:** before letting a method run for real, trace what it will do — which fields it reads, which collaborators it calls, which objects it creates, and whether it performs I/O or throws external errors. If the answer is unclear, do not enable `CALLS_REAL_METHODS` for the whole class.

## 15. Alternative to Partial Mocking: Test the Real Service, Mock the Boundary

In most application unit tests, we do not need to partial mock the class under test itself. Let us illustrate by separating an external fee source from the total-calculation logic:

```java
interface BaseFeePort {
    long feeFor(String zone);
}

final class DeliveryService {
    private final BaseFeePort baseFees;

    DeliveryService(BaseFeePort baseFees) {
        this.baseFees = java.util.Objects.requireNonNull(baseFees);
    }

    long total(String zone, int packages) {
        if (packages <= 0) {
            throw new IllegalArgumentException("Package count must be positive");
        }
        long base = baseFees.feeFor(zone);
        return Math.addExact(base, Math.multiplyExact(packages, 1_000L));
    }
}
```

Unit test:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class DeliveryServiceTest {
    @Test
    void tinhPhiTuNguonNgoaiDuocMock() {
        BaseFeePort fees = mock(BaseFeePort.class);
        DeliveryService service = new DeliveryService(fees);

        when(fees.feeFor("CITY")).thenReturn(10_000L);

        assertEquals(12_000L, service.total("CITY", 2));
        verify(fees).feeFor("CITY");
    }
}
```

Here `DeliveryService` runs **completely for real** and only `BaseFeePort` is mocked. The test protects the calculation and the argument sent outward, without needing to know whether the service uses one or several internal helpers. This is usually a **more maintainable design** than mocking `DeliveryService` itself and selecting a few methods to run for real.

Another option, if `FeeCalculator` is truly a pure class with no external dependencies, is:

```java
FeeCalculator realCalculator = new FeeCalculator();
assertEquals(12_000L, realCalculator.total("CITY", 2));
```

There is no significant benefit to partial mocking a pure calculation just to add stubbing.

## 16. Avoiding Locking Tests to Implementation Details

Partial mocking often places tests close to the **internal structure of a class**:

```java
when(calculator.baseFee("CITY")).thenReturn(10_000L);
doCallRealMethod().when(calculator).total("CITY", 2);
verify(calculator).baseFee("CITY");
```

If later `total` no longer calls `baseFee` and instead looks up fees from another table, the test can turn red even though business behavior stays right. This **does not mean every partial mock is wrong**; it means you are paying the cost of an internal coupling.

Ask yourself:

1. Can the object under test use a **real instance**?
2. Is the part you want to replace an **explicit dependency** that should be injected via constructor?
3. Can a **small fake** be used instead of simulating complex state across many methods on a spy?
4. If an internal method is refactored without changing outputs, should the test stay green?
5. When verifying an internal call, is it an **observable contract** or merely an intermediate calculation step?

These questions help choose appropriately among black-box tests, partial mocks, spies, fakes, and integration tests.

## 17. Common Errors and How to Handle Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Real method does not run | Pure mock without `doCallRealMethod`, or stubbing does not match arguments | Check configuration and argument matchers |
| Method unexpectedly returns `0`/`null` | Real method calls another unstubbed method on the mock | Configure the dependent method or use a real instance |
| `NullPointerException` when `CALLS_REAL_METHODS` is enabled | Real method reads a field not initialized by constructor | Use a spy on a real object or design with dependency injection |
| Exception occurs **in Arrange** at `when(...)` | Spy or `CALLS_REAL_METHODS` ran the real method during stubbing | Use `doReturn`, `doThrow`, or `doCallRealMethod` as appropriate |
| Mock behaves differently from production object | Mixing real execution with default answers; incomplete state | Reduce partial mocking, use real SUT |
| Test turns red after renaming an internal helper | Test stubs/verifies too deeply into internal methods | Check outcomes; extract external dependencies |
| Real method performs unexpected I/O | `CALLS_REAL_METHODS` runs every unstubbed method with an implementation | Do not enable this default on classes with uncontrolled I/O |
| Test turns red after modifying field on original | Spies generally do not auto-sync state with the original instance | Manage state on the spy or avoid sharing mutable objects |
| Cannot call real abstract method | No implementation exists to execute | Stub the abstract method or provide a concrete implementation |
| Test only verifies mock was called, runs no logic | Mocked the entire SUT without enabling needed real methods | Use a real SUT and mock collaborators |
| `InvalidUseOfMatchersException` | Mixed matchers and literals in one invocation | Use `eq(...)` for remaining arguments |

When a partial-mock test fails, identify **which method runs for real, which method is mocked, and which method only returns a default value**. That is usually the fastest way to uncover why an outcome or exception is wrong.

## 18. Practice Exercises

Given a class that formats transaction references:

```java
class TransactionReference {
    public String normalize(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Empty code");
        }
        return raw.trim().toUpperCase(java.util.Locale.ROOT);
    }

    public String format(String raw, int year) {
        if (year < 2020) {
            throw new IllegalArgumentException("Invalid year");
        }
        return year + "-" + normalize(raw);
    }
}
```

### Tasks

1. Create `mock(TransactionReference.class)`; use `doCallRealMethod` so `format("abc", 2026)` runs for real, while stubbing `normalize("abc")` to return `"ABC"`. Assert `"2026-ABC"`.
2. Keep the pure mock and try calling `format("xyz", 2026)` unstubbed. Observe the default value; explain why it is **not** production logic.
3. Create `mock(TransactionReference.class, CALLS_REAL_METHODS)`; verify `format(" abc ", 2026)` produces `"2026-ABC"` without stubbing `normalize`.
4. On the `CALLS_REAL_METHODS` mock, try `doReturn("SPECIAL").when(ref).normalize("abc")`. Verify `format("abc", 2026)` returns `"2026-SPECIAL"`.
5. Create `spy(new TransactionReference())` and compare the behavior with the two mock variants above.
6. Write an error test for `format("abc", 2019)` and analyze when the real method must run for validation to happen.
7. Refactor into a real object with `format` and an injected `Normalizer` port. Write a test with the real object and mocked `Normalizer`. Compare coupling to internal helpers between the two testing styles.

### Self-Check Questions

- Why does `doCallRealMethod().when(mock).format("abc", 2026)` not make **every** call to `format(...)` run for real?
- Why can `mock(Type.class, CALLS_REAL_METHODS)` read a `null` field even though the running method is the real implementation?
- Why can `when(spy.method())` mutate state right inside Arrange?
- When does `verify(mock).internalMethod(...)` produce brittle tests?
- In what situation is `new RealObject()` better than both a spy and a partial mock?

## 19. Summary

`doCallRealMethod()` allows a **selected call/method** on a mock to execute real code. `CALLS_REAL_METHODS` sets **calling real methods as the default response** for a mock, though explicit stubbing still takes precedence. `spy(realObject)` also usually calls real methods, yet starts from the state of an initialized instance, unlike mocks whose constructors are normally skipped.

Remember especially the difference between `when(...).thenCallRealMethod()` and `doCallRealMethod().when(...)`: the expression inside `when` can execute the real method **right during configuration** on a spy or `CALLS_REAL_METHODS` mock. The `do...when(...)` forms help mitigate that risk.

Partial mocking is a useful tool in certain legacy cases, hard-to-split code, or intentional verification scenarios. However, in everyday unit tests, **running the real business object, mocking external dependencies, asserting outcomes, and verifying interactions judiciously** usually produces clearer, more reliable tests that break less during refactoring.
