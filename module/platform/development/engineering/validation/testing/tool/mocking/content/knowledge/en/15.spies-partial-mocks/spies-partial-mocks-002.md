# Creating Spies from Existing Objects and Eligible Classes

In Java unit testing, we sometimes want to keep **part of the real behavior** of a collaborator while deliberately replacing a specific method to isolate side effects or supply special data. Mockito provides **spies** for this style of testing: unstubbed calls usually run the real method, whereas stubbed calls can return results specified by the test.

The two key ways to create one are:

```java
MyComponent component = new MyComponent(/* configuration */);
MyComponent fromInstance = Mockito.spy(component);

MyComponent fromClass = Mockito.spy(MyComponent.class);
```

These two approaches are **not completely interchangeable**: the first creates a spy from the state of an **existing object**, while the second asks Mockito to **instantiate an eligible class**, typically via a no-argument constructor. In addition, a spy is **not a wrapper that automatically forwards every call back to the exact original instance**; Mockito creates a separate spy object whose initial state is copied when using `spy(existing)`.

This lesson belongs to the **Spies and Partial Mocks** chapter in the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module. We will practice creating spies from instances and from classes, using `@Spy` with JUnit Jupiter, choosing safe stubbing, distinguishing spies from mocks/stubs/fakes, and recognizing when spies tightly couple tests to implementation details and make them brittle under refactoring.

## 1. What Is a Spy and How Does It Differ from a Regular Mock?

With Mockito, a mock created via `mock(SomeClass.class)` usually **does not execute the real logic** of unstubbed methods. It returns default answers such as `0`, `false`, `null`, or empty collections depending on the return type and Mockito version.

In contrast, a spy usually has a default answer equivalent to **calling the real method**. That means:

- Unstubbed calls to a spy can execute real calculation logic.
- Unstubbed calls can also **mutate state, read files, access the network, or throw exceptions** if the real method does so.
- Mockito can still record calls to the spy for verification with `verify(...)`.
- Selected methods can be stubbed to create a **partial mock**: stubbed parts return simulated results, while other parts continue running real code.

| Characteristic | Regular mock | Spy from instance/class |
| --- | --- | --- |
| Unstubbed methods | Return default answers without running real logic | Usually run the real method |
| Initial class state | Usually not initialized via constructor unless configured otherwise | Has state from the existing instance or invoked constructor |
| Using `when(...).thenReturn(...)` | Usually appropriate | Can run the real method **right when declaring the stub** |
| Using `doReturn(...).when(...)` | Usable, though often unnecessary | Usually the safer choice to avoid real calls during setup |
| Risk of I/O or side effects | Low for a pure mock | Higher because real methods can run |
| Suitable scenarios | Isolating external ports and verifying contracts | Intentionally keeping part of the real behavior in a test |

**A spy does not mean a test double "better than a mock."** It is a tool with a narrower scope that requires caution regarding what is allowed to run for real.

## 2. Approach 1: `spy(existingInstance)` — Starting from an Existing Object

This is the intuitive option when an object **has already been constructed and configured**. For example, a counter whose initial state is passed via its constructor:

```java
class VisitCounter {
    private int visits;

    VisitCounter(int initialVisits) {
        if (initialVisits < 0) {
            throw new IllegalArgumentException("initialVisits must be >= 0");
        }
        visits = initialVisits;
    }

    int increment() {
        return ++visits;
    }

    int current() {
        return visits;
    }
}
```

In the test, create the real object first, then pass it to Mockito:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

class ExistingInstanceSpyTest {
    @Test
    void createsSpyWithInitialStateAndCallsRealMethods() {
        VisitCounter original = new VisitCounter(5);
        VisitCounter counterSpy = spy(original);

        assertNotSame(original, counterSpy);
        assertEquals(5, counterSpy.current());
        assertEquals(6, counterSpy.increment());
        assertEquals(6, counterSpy.current());

        // The original object does not increment alongside the spy.
        assertEquals(5, original.current());

        verify(counterSpy).increment();
    }
}
```

Key takeaways:

1. `new VisitCounter(5)` runs the real constructor, creating an initial state of 5.
2. `spy(original)` creates a spy starting from the state of `original`; **do not assume every call to the spy is forwarded to the `original` instance**.
3. `counterSpy.increment()` runs real logic on the **spy**, updating the spy's state to 6.
4. `original.current()` remains 5 because it is a different object.
5. `verify(counterSpy).increment()` verifies an interaction on the spy; in this example the result assertions are already strong evidence, so `verify` is used only to demonstrate Mockito's capability, not as an always-required step.

**Note on copying state:** saying "Mockito creates a copy of the existing object" does not mean Mockito performs a *deep clone* of the entire object graph. Fields holding references to collections or other mutable objects may still share those inner objects depending on class structure. Therefore, **do not infer that the spy and original completely isolate all nested data**. When isolation is needed, prefer creating independent test data or designing classes with immutable state.

### When to Choose This Approach?

`spy(existingInstance)` fits when:

- The class has a constructor requiring arguments, such as `new VisitCounter(5)`.
- Real state needs to be prepared before using the spy.
- You have a lightweight collaborator with no external resource connections, where some real methods add value in the test.
- You want to retain most of the real behavior and replace one controlled method.

Do not call `spy(existing)` and then keep mutating `existing` expecting the spy to synchronize state. Use **one consistent spy reference** in the test and pass the spy itself into the SUT if you want the SUT to call the spy.

## 3. Approach 2: `spy(SomeClass.class)` — Mockito Instantiates the Class

Mockito also supports creating a spy **directly from an instantiable concrete class**, without writing `new` beforehand:

```java
FeeCalculator calculatorSpy = spy(FeeCalculator.class);
```

For this to work in the usual way, the class needs an **accessible no-argument constructor**, and invoking that constructor must be safe in the test environment. This mechanism creates an object with constructor-initialized state rather than taking modified state from another instance.

Example:

```java
class FeeCalculator {
    private final int fixedFee;

    FeeCalculator() {
        this.fixedFee = 20;
    }

    int subtotal(int units, int priceEach) {
        return units * priceEach;
    }

    int total(int units, int priceEach) {
        return subtotal(units, priceEach) + fixedFee;
    }
}
```

Test:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;

class ClassSpyTest {
    @Test
    void constructsSpyAndUsesRealMethodUnlessStubbed() {
        FeeCalculator calculator = spy(FeeCalculator.class);

        assertEquals(220, calculator.total(2, 100));

        // Only replace subtotal; total still runs real code.
        doReturn(150).when(calculator).subtotal(2, 100);

        assertEquals(170, calculator.total(2, 100));
    }
}
```

On the first call, `total(2, 100)` uses the real `subtotal` (200) and the real `fixedFee` (20). After `doReturn(150)`, calling `total(...)` still runs the real method, but the internal call to `subtotal(2, 100)` on the spy gets Mockito's stubbed value, yielding 170.

This is an **illustration of partial mocking**. In production code, if `FeeCalculator` is pure and easily testable logic, a test using a real instance is usually better than a spy. Do not extract or stub internal methods solely to force an expected outcome; doing so couples tests to implementation structure.

### Quick Comparison of the Two Creation Styles

```java
FeeCalculator a = spy(new FeeCalculator()); // Java calls constructor via new.
FeeCalculator b = spy(FeeCalculator.class);  // Mockito instantiates via constructor.
```

Both can create a spy with `FeeCalculator`'s default state. Important differences appear when you have **custom state prior to spying** or a **constructor requiring parameters**:

| Question | `spy(existingInstance)` | `spy(MyClass.class)` |
| --- | --- | --- |
| Need an existing instance? | Yes | No |
| Use pre-configured state? | Yes, via state copied at spy creation | No; uses constructor-created state |
| Class only has parameterized constructors? | Suitable: `spy(new MyClass(args))` | Not directly usable in the usual way; choose another constructor option |
| Can the constructor have side effects? | Constructor runs when creating `existing` | Constructor can run when Mockito creates the spy |
| Expect the spy to mutate the exact original object? | Should not assume so | There is no original instance |

## 4. When a Class Has No Default Constructor

Consider a pricing engine that requires a configured fee:

```java
class PricingEngine {
    private final int baseFee;

    PricingEngine(int baseFee) {
        this.baseFee = baseFee;
    }

    int quote(int price) {
        return price + baseFee;
    }
}
```

The simplest and clearest way:

```java
PricingEngine pricing = spy(new PricingEngine(30));
assertEquals(230, pricing.quote(200));
```

If there is a need to configure a partial mock via Mockito settings, you can instruct Mockito to **use a constructor with arguments** and call real methods by default:

```java
import static org.mockito.Answers.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

PricingEngine pricing = mock(
    PricingEngine.class,
    withSettings()
        .useConstructor(30)
        .defaultAnswer(CALLS_REAL_METHODS)
);

assertEquals(230, pricing.quote(200));
```

This is an **advanced Mockito option**, not a `spy(Class)` overload that takes constructor parameters. There is no need to use complex settings when `spy(new PricingEngine(30))` already expresses what you want clearly.

Also distinguish this from:

```java
PricingEngine partial = mock(
    PricingEngine.class,
    CALLS_REAL_METHODS
);
```

`mock(..., CALLS_REAL_METHODS)` **does not automatically run a constructor**. If a real method relies on initialized state (such as `baseFee` or a collection created in the constructor), the object may hold default field values and produce wrong results or a `NullPointerException`. When properly initialized state is required, prefer `spy(new ...)`, `spy(Class)` with an eligible constructor, or explicit `useConstructor(...)` configuration.

## 5. Why `doReturn(...).when(spy)` Is Usually Safer Than `when(spy.method())`

This is the difference most likely to cause bugs when learning spies. Java evaluates the expression inside `when(...)` **before Mockito sets up `thenReturn(...)`**. If the object is a spy, that expression can execute the real method right during setup.

Example with an empty list:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

class SpyStubbingTest {
    @Test
    void whenThenReturnEvaluatesRealGetDuringSetup() {
        List<String> items = spy(new ArrayList<String>());

        assertThrows(IndexOutOfBoundsException.class, () ->
            when(items.get(0)).thenReturn("READY")
        );
    }

    @Test
    void doReturnAvoidsCallingRealGetDuringSetup() {
        List<String> items = spy(new ArrayList<String>());

        doReturn("READY").when(items).get(0);

        assertEquals("READY", items.get(0));
    }
}
```

The first test shows that `items.get(0)` is a call to the real method of an empty `ArrayList`, throwing `IndexOutOfBoundsException` **before** any stub exists. The second test uses `doReturn` so Mockito intercepts the call during stub definition; when `get(0)` is called afterward, the spy returns `"READY"`.

### Do Not Confuse Setup-Time Calls with Test-Execution Calls

```mermaid
flowchart TD
    A["Need to stub a method on a spy"] --> B{"Use when(spy.method())?"}
    B -- "Yes" --> C["Java evaluates spy.method() during setup"]
    C --> D["May run real code / throw errors / cause side effects"]
    B -- "No: doReturn(...).when(spy).method()" --> E["Mockito records the call to declare the stub"]
    E --> F["Does not run real logic for that setup call"]
    D --> G["If setup succeeds, stub is registered"]
    F --> H["When SUT calls matching method, return stubbed value"]
    G --> H
```

`doReturn` **does not block all real calls on the spy**. Only methods/arguments matching the stub are replaced; unstubbed methods can still perform I/O or mutate state. Because `doReturn(Object)` has weaker compile-time type checking than `thenReturn(T)`, use it deliberately for spies and special cases; for regular mocks, `when(...).thenReturn(...)` is still usually clearer.

## 6. Stubbing `void` Methods on a Spy to Avoid Real Side Effects

With a spy, an unstubbed `void` method can still execute. Suppose a notifier writes to an internal list:

```java
import java.util.ArrayList;
import java.util.List;

class InMemoryNotifier {
    private final List<String> sent = new ArrayList<>();

    void send(String message) {
        sent.add(message);
    }

    int count() {
        return sent.size();
    }
}
```

When you want to skip a conditional call while still using the real logic of `count()`:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

class VoidSpyTest {
    @Test
    void suppressesOnlyOneKindOfSend() {
        InMemoryNotifier notifier = spy(new InMemoryNotifier());

        doNothing().when(notifier).send("DRY_RUN");

        notifier.send("DRY_RUN");  // Does not execute real add.
        notifier.send("READY");    // Unstubbed call, runs for real.

        assertEquals(1, notifier.count());
        verify(notifier).send("DRY_RUN");
    }
}
```

`send("DRY_RUN")` is still **recorded** by Mockito even though the real body does not run. Therefore, `verify(...)` only tells you **the call happened**, not that an external system received the notification or that real side effects occurred.

To simulate an exception:

```java
import static org.mockito.Mockito.doThrow;

doThrow(new IllegalStateException("Transport offline"))
    .when(notifier).send("FAIL");
```

When dynamic handling by argument or callback invocation is needed, use `doAnswer(...)`. Do not use `doReturn(...)` for `void` methods: they have no return value to stub. On a **regular mock**, unstubbed `void` calls already do nothing by default; `doNothing` is primarily useful with spies or when overriding an existing `void` stub.

## 7. `@Spy` with JUnit 5: Initializing from a Field or Default Constructor

Beyond calling `spy(...)` directly, Mockito provides the `@Spy` annotation. In JUnit Jupiter, the common approach is to use `MockitoExtension` so Mockito initializes annotated fields before each test.

### 7.1. Field Assigned an Already-Initialized Object

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

@ExtendWith(MockitoExtension.class)
class AnnotatedExistingSpyTest {
    @Spy
    private VisitCounter counter = new VisitCounter(10);

    @Test
    void usesInitializedState() {
        assertEquals(11, counter.increment());
        verify(counter).increment();
    }
}
```

The field already holds an instance with value 10; the extension processes the annotation and creates the corresponding spy. This style is useful when multiple tests share the same fixture setup pattern, though you should still keep each test independent and avoid hiding complex setup in fields.

### 7.2. Unassigned Field

For a class with a suitable no-argument constructor:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Spy;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;

@ExtendWith(MockitoExtension.class)
class AnnotatedClassSpyTest {
    @Spy
    private FeeCalculator calculator;

    @Test
    void createsSpyFromNoArgConstructor() {
        assertEquals(220, calculator.total(2, 100));
    }
}
```

When the field is unassigned, Mockito must instantiate an object of that class. If the class only has constructors that require arguments, either initialize the field explicitly (as in the `VisitCounter` example) or create the spy using `spy(new ...)` inside the test.

**Lifecycle note:** `@Spy` does not work on its own without an annotation initialization mechanism. You can use `MockitoAnnotations.openMocks(this)` and close the `AutoCloseable` properly, but with JUnit 5, `MockitoExtension` is usually simpler. **Do not initialize annotations twice** using both the extension and `openMocks` in the same test class.

## 8. Boundaries of Classes Suitable for Spying

Do not equate "a Java class can be passed to `spy`" with "that class is suitable by design to be a spy."

**Suitable classes typically have these traits:**

1. A constructor that can run safely in tests without opening external connections or starting threads.
2. A small, understandable portion of real logic that is worthwhile to exercise.
3. Remaining methods that can be stubbed without hiding the core business logic.
4. Stable, controllable state that does not leak across tests.
5. No strong reliance on wall-clock time, the filesystem, the network, or global singletons.

**Unsuitable classes** include HTTP clients that connect in the constructor, real repositories accessing a database, services starting background jobs upon creation, or classes containing large amounts of mutable shared state. An unstubbed method can inadvertently cause unintended side effects.

### Technical Limitations

- `spy(SomeClass.class)` requires a class that can be instantiated under Mockito's configuration. It is not an arbitrary instantiation mechanism for interfaces or classes lacking a suitable constructor.
- `private` methods cannot be stubbed or verified directly using standard Mockito syntax.
- For `final` methods, `final` classes, `static` methods, constructors, or special framework proxies, mocking/spying support depends on the Mockito version, mock maker configuration, and runtime constraints. Do not assume they are always supported like ordinary instance methods.
- A Mockito spy does not automatically bypass classloader constraints, native methods, or hard-to-mock object designs.

In difficult cases, you can **extract dependencies behind interfaces via constructor injection** and use regular mocks to isolate external systems, rather than forcing a spy onto a complex class.

## 9. When Does a Spy Make Tests Fragile?

Revisit the `FeeCalculator` example:

```java
doReturn(150).when(calculator).subtotal(2, 100);
assertEquals(170, calculator.total(2, 100));
```

This test relies on the fact that `total` **internally calls** `subtotal` with the exact arguments `(2, 100)`. If `total` is later optimized to compute the same result 220 directly from a formula without calling `subtotal`, the stub stops taking effect. The test can fail even though `FeeCalculator`'s real behavior remains correct.

This is **partial mocking of the system under test itself** — a sign worth examining. If the goal is to test the fee calculation formula, use a real object:

```java
FeeCalculator calculator = new FeeCalculator();
assertEquals(220, calculator.total(2, 100));
```

If `FeeCalculator` must call a remote pricing service, extract pricing into a `PricePort` and **inject a mocked `PricePort` into `FeeCalculator`** rather than spying on `FeeCalculator`:

```java
interface PricePort {
    int subtotal(int units, int priceEach);
}

class FeeService {
    private final PricePort prices;

    FeeService(PricePort prices) {
        this.prices = prices;
    }

    int total(int units, int priceEach) {
        return prices.subtotal(units, priceEach) + 20;
    }
}
```

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class FeeServiceTest {
    @Test
    void addsFixedFeeToExternalSubtotal() {
        PricePort prices = mock(PricePort.class);
        when(prices.subtotal(2, 100)).thenReturn(150);

        FeeService service = new FeeService(prices);

        assertEquals(170, service.total(2, 100));
    }
}
```

In this design, the dependency is isolated at a **clear boundary**. The test verifies the business outcome without stubbing an internal method of the `FeeService` under test.

## 10. Comparing Spy, Mock, Stub, and Fake by Goal

Within a test, a Mockito mock can be used as a **stub** to supply values and as a **mock** to verify interactions. A spy is a type of test double that preserves real behavior by default; a fake is a simplified implementation with its own logic.

| Need | Option to consider |
| --- | --- |
| Need to isolate an external API without running real logic | `mock(ExternalPort.class)` + required stubbing |
| Need to proactively return simple data from a dependency | Mock used as a stub, with `when(...).thenReturn(...)` |
| Need to keep some real methods and replace a chosen method | Spy, with `doReturn` or `doNothing` as appropriate |
| Need to simulate a stateful repository across multiple operations | An in-memory fake with a clear contract may be easier to control |
| Only need to fill an unused parameter | Simple dummy |
| Need to verify payment is not called on invalid input | Mockito mock and `verifyNoInteractions` or `never()` within scope |
| Need to inspect an event emitted by the SUT | Mock + `verify`/`ArgumentCaptor` |

Do not use a spy merely because "you can inspect more things." For many unit tests, a mock at the dependency boundary plus assertions on the result will be shorter and more reliable. A spy is most useful when **keeping part of the real logic is a clear, deliberate choice**.

## 11. Common Mistakes When Creating and Using Spies

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Thinking `spy(existing)` invokes on the original instance itself | Mutating spy state and reading `original` shows different data | Use the spy itself in the SUT and assertions; do not assume delegation |
| Thinking a spy deep-clones every field | Nested collections may share references | Use independent fixtures, immutable state, avoid shared mutable data |
| `spy(Class)` on a class without a suitable constructor | Mockito cannot create the spy | `spy(new Class(args))` or constructor settings when needed |
| Using `when(spy.method()).thenReturn(...)` when the real method throws | Error occurs **during setup** | Use `doReturn(...).when(spy).method(...)` |
| Spying on a real HTTP/database client | Unstubbed calls may hit external environments | Mock an interface at the I/O boundary |
| Stubbing a `void` method with `doReturn` | Wrong API since the method has no return value | `doNothing`, `doThrow`, `doAnswer` depending on the scenario |
| `@Spy` without `MockitoExtension`/`openMocks` | Annotation is not initialized properly | Configure a single clear lifecycle mechanism |
| `mock(Class, CALLS_REAL_METHODS)` while assuming the constructor ran | Fields are not initialized as in a real object | Use `spy(new ...)` or `useConstructor(...)` |
| Verifying every internal call on a spy | Test depends on how the implementation calls itself | Verify business boundaries; prefer asserting outcomes |
| Using a spy to work around hard-to-test design issues | Complex tests dependent on side effects | Refactor via dependency injection and proper mocks/fakes |

### About `verify` on a Spy

`verify(spy).method(...)` only proves that the call was recorded by Mockito; it **does not prove that external system side effects completed**. For instance, `verify(spy).send("PAYMENT")` does not guarantee the real notification system successfully delivered the message.

A real method can call another method inside the spy; Mockito can record those calls too. If you verify every internal step, tests easily break when the implementation changes while outcomes remain right. Prioritize **observable behavior** and verify only contract-level interactions.

## 12. Checklist for Choosing How to Create a Spy

```mermaid
flowchart TD
    A["Want to use part of real behavior?"] --> B{"Is a spy truly needed?"}
    B -- "No" --> C["Use real object, mock dependency, or fake"]
    B -- "Yes" --> D{"Already have a pre-configured instance?"}
    D -- "Yes" --> E["spy(existingInstance)"]
    D -- "No" --> F{"Does class have a suitable no-arg constructor?"}
    F -- "Yes" --> G["spy(MyClass.class)"]
    F -- "No" --> H["spy(new MyClass(args)) or useConstructor(...)"]
    E --> I["Stub dangerous methods with doReturn/doNothing"]
    G --> I
    H --> I
    I --> J["Assert business behavior, verify judiciously"]
```

Before finalizing a test, check:

1. **Starting state:** was the spy created from a properly configured instance or via an eligible constructor?
2. **Correct object used:** was the **spy** passed to the SUT, not a forgotten original?
3. **Side effects:** are all unstubbed methods safe to run for real?
4. **Setup:** are methods needing replacement stubbed with `do...().when(...)` when calling the real method during setup is undesirable?
5. **Data types:** does the value in `doReturn` match the method's return type?
6. **Lifecycle:** is `@Spy` properly initialized by the extension or `openMocks`?
7. **Assertions:** what does the test prove at the business level, rather than merely checking a chain of internal calls?
8. **Design:** could the spy be eliminated by extracting a dependency via an interface and constructor injection?

## 13. Self-Check Questions

**Question 1.** Given `VisitCounter original = new VisitCounter(5); VisitCounter s = spy(original);` followed by `s.increment();`, can we conclude `original.current() == 6`?

**Answer:** No. Mockito creates a separate spy from the instance's initial state; changes on the spy are not automatically applied to `original`. Note that both objects can still reference some shared mutable sub-objects if the class design allows it.

**Question 2.** What condition makes `spy(MyClass.class)` simple to use?

**Answer:** The class can be safely instantiated under Mockito's default configuration, typically having an accessible no-argument constructor. When constructor arguments are needed, `spy(new MyClass(args))` is usually more intuitive.

**Question 3.** Why can `when(spyList.get(0)).thenReturn("X")` throw `IndexOutOfBoundsException` if the list is empty?

**Answer:** Java evaluates `spyList.get(0)` before `thenReturn` completes; the spy calls the real method during setup. `doReturn("X").when(spyList).get(0)` avoids calling the real method at that time.

**Question 4.** Are `mock(MyClass.class, CALLS_REAL_METHODS)` and `spy(new MyClass())` always equivalent?

**Answer:** No. `mock(..., CALLS_REAL_METHODS)` does not automatically invoke constructors to initialize state. A spy from an existing instance or an eligible class has initialized state; with a mock, `useConstructor(...)` may be needed.

**Question 5.** Why can stubbing `subtotal(...)` on a spy of `FeeCalculator` make a test fragile?

**Answer:** The test depends on `total(...)` calling the exact internal method `subtotal(...)`. A valid refactor that changes the implementation formula can render the stub ineffective even though business behavior stays correct. You should test the real logic or isolate dependencies at an interface.

**Question 6.** If a spy of a client has a `void send(...)` method that makes a real network call, what is the appropriate way to avoid sending during tests?

**Answer:** Prefer mocking a boundary interface instead of the real client. If a spy must actually be used, stub `send(...)` with `doNothing` or a safe `doAnswer` for expected calls; remember that **calls not matching the stub can still run for real**.

**Key takeaway:** `spy(existingInstance)` creates a spy from the state of an existing object; `spy(MyClass.class)` lets Mockito instantiate a spy from an eligible class. Because spies call real methods by default, constructors, state, and side effects must be controlled; use `doReturn`/`doNothing` when avoiding real method execution during stubbing. Treat a spy as a deliberate choice for partial mocking, not a default replacement for mocks or fakes. Testing business behavior and verifying judiciously makes Java unit tests more resilient to refactoring.
