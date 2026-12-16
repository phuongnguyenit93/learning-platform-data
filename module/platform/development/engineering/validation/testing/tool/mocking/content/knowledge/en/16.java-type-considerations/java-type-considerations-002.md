# Mocking Concrete Classes and Abstract Classes

In Java, a dependency does not have to be an `interface`. Many projects have collaborators that are **concrete classes** or **abstract classes** with some methods already implemented. Mockito can create mocks for these types so unit tests do not have to instantiate real services, access databases, or perform external operations.

A common misconception is: **mocking a class that contains real code does not mean calling its real code**. Under the default configuration of `Mockito.mock(...)`, both implemented methods in a concrete class and concrete methods in an abstract class are normally replaced by Mockito's default answers, unless the test explicitly stubs them or requests real method execution. When deliberately using `CALLS_REAL_METHODS`, we must account for constructors and object state—parts that are **not automatically initialized** on a normal mock.

This lesson belongs to the **Java Type Considerations** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module. It focuses on practical test doubles and Mockito in Java unit tests: choosing a mock, stub, fake, or spy for the right boundary; configuring return values; using argument matchers, `verify`, and `ArgumentCaptor` only when truly needed; and avoiding tests tightly coupled to implementation details during refactoring.

## 1. How Do Concrete Classes, Abstract Classes, and Interfaces Differ?

### Concrete Class

A concrete class can be instantiated directly if an accessible constructor exists. It can contain real logic and mutable state:

```java
class ShippingCalculator {
    int feeInCents(int weightKg) {
        return weightKg * 1_500;
    }

    String provider() {
        return "LOCAL";
    }
}
```

Production code can call `new ShippingCalculator()` and get real results. Yet a unit test can call `mock(ShippingCalculator.class)` to use it as a fake dependency.

### Abstract Class

An abstract class cannot be instantiated directly with `new AbstractType()`. It may declare both unimplemented abstract methods and methods with bodies:

```java
abstract class DiscountPolicy {
    abstract int discountInCents(int subtotal);

    int finalPrice(int subtotal) {
        return subtotal - discountInCents(subtotal);
    }

    String policyName() {
        return "DEFAULT";
    }
}
```

Here `discountInCents` is abstract; `finalPrice` and `policyName` have implementations. To use it in production, you must create a concrete subclass implementing the missing part. Mockito can create a mock of `DiscountPolicy.class` without forcing you to write a test subclass manually.

### Interface

An `interface` describes a contract; since Java 8 it can include `default` methods with bodies. Mockito can also mock interfaces. However, mocking an interface with default methods **does not mean all default methods run for real**. The rules for default answers, stubbing, and calling real methods still matter.

| Java Feature | Concrete Class | Abstract Class | Interface |
| --- | --- | --- | --- |
| Direct `new` when typed as such | Yes, if constructor is accessible | No | No |
| Can contain implemented methods | Yes | Yes | Yes, via `default`/`static` and certain forms |
| Can have instance fields and constructors | Yes | Yes | No instance fields/constructors |
| `mock(Type.class)` in Mockito | Usually yes | Yes | Yes |
| Does `mock(...)` run real logic by default? | No | No | No |
| Can `CALLS_REAL_METHODS` run methods with bodies? | Yes, when supported | Yes, when supported | Yes, for applicable default methods |

## 2. Foundational Rule: Mocks Do Not Run Real Methods by Default

Let us check `ShippingCalculator`:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ConcreteClassMockTest {
    @Test
    void unstubbedMethodsReturnMockitoDefaults() {
        ShippingCalculator shipping = mock(ShippingCalculator.class);

        // Methods with real bodies are still not called by default.
        assertEquals(0, shipping.feeInCents(3));
        assertNull(shipping.provider());

        verify(shipping).feeInCents(3);
        verify(shipping).provider();
    }

    @Test
    void stubsConcreteMethodWithoutCallingRealImplementation() {
        ShippingCalculator shipping = mock(ShippingCalculator.class);
        when(shipping.feeInCents(3)).thenReturn(7_000);

        assertEquals(7_000, shipping.feeInCents(3));
    }
}
```

The real method `feeInCents(3)` would return `4_500`, but the unstubbed mock returns `0` for `int`. This proves Mockito **does not automatically forward** calls to the real implementation just because the mocked type is a concrete class.

`verify(...)` checks that the invocation was recorded, not that the real method body ran. On a mock, method invocation and real logic execution are **two distinct concepts**.

Default values also depend on the return type and active default answer:

| Return Type (unstubbed, standard default answer) | Common Result |
| --- | --- |
| `int`, `long`, `double`, and numeric primitives | `0` in the corresponding type |
| `boolean` | `false` |
| `String` or most domain object types | `null` |
| `void` | Body does not execute |
| Some collections or standard types like `Optional` | Appropriate empty value, depending on type and Mockito version |

Do not let default values accidentally make a test **pass by mistake**. If a scenario requires a specific fee, explicitly stub that number and assert the output of the **object under test**, rather than relying on a mocked method coincidentally returning `0`.

## 3. Mocking an Abstract Class: Both Abstract and Concrete Methods Are Intercepted

With `DiscountPolicy` defined in Section 1, we can mock it directly:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class AbstractClassMockTest {
    @Test
    void defaultMockDoesNotRunImplementedMethods() {
        DiscountPolicy policy = mock(DiscountPolicy.class);

        assertEquals(0, policy.discountInCents(1_000));
        assertEquals(0, policy.finalPrice(1_000));
        assertNull(policy.policyName());

        when(policy.finalPrice(1_000)).thenReturn(850);
        assertEquals(850, policy.finalPrice(1_000));
    }
}
```

An easily overlooked point: even though `finalPrice` has a body computing `subtotal - discountInCents(subtotal)`, the default mock **does not execute that formula**. It returns `0` for the `int` method if no matching stub exists.

Mockito can produce an object compatible with `DiscountPolicy`, but doing so **does not turn the abstract class into a concrete class in application source code**. In production, you still follow Java rules and supply a concrete subclass to instantiate with `new`.

### Two Different Testing Directions

- **Only want the dependency to return a value:** use a normal abstract mock and stub the needed method, e.g., `when(policy.finalPrice(1_000)).thenReturn(850)`.
- **Want to test the real logic of an implemented method inside an abstract class:** use a real subclass/fake as appropriate, or deliberately configure `CALLS_REAL_METHODS`. Do not expect `mock(DiscountPolicy.class)` to automatically run the formula by default.

This distinguishes **isolating a dependency** from **testing a real implementation**. In a service test, `DiscountPolicy` is typically just a collaborator; we do not need to simultaneously test the policy's algorithm.

## 4. Using an Abstract Class Mock as a Dependency in Unit Tests

Consider a service that calculates the final amount based on `DiscountPolicy`:

```java
import java.util.Objects;

final class InvoiceService {
    private final DiscountPolicy discountPolicy;

    InvoiceService(DiscountPolicy discountPolicy) {
        this.discountPolicy = Objects.requireNonNull(discountPolicy);
    }

    int amountDue(int subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be >= 0");
        }
        return discountPolicy.finalPrice(subtotal);
    }
}
```

Testing the service using an abstract class mock:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class InvoiceServiceTest {
    @Test
    void returnsAmountProvidedByPolicy() {
        DiscountPolicy policy = mock(DiscountPolicy.class);
        when(policy.finalPrice(1_000)).thenReturn(850);

        InvoiceService service = new InvoiceService(policy);

        assertEquals(850, service.amountDue(1_000));
    }

    @Test
    void rejectsInvalidSubtotalWithoutConsultingPolicy() {
        DiscountPolicy policy = mock(DiscountPolicy.class);
        InvoiceService service = new InvoiceService(policy);

        assertThrows(IllegalArgumentException.class,
            () -> service.amountDue(-1));
        verifyNoInteractions(policy);
    }
}
```

The first test isolates `InvoiceService` from the real discount algorithm and only verifies that the service **returns the result supplied by the dependency**. The second test verifies the requirement "negative input must not touch the dependency." It uses `verifyNoInteractions` because the contract on this branch forbids any interaction with `policy`.

**Note:** Do not verify every internal call just because a mock exists. If assertions on `amountDue(...)` already protect the expected behavior, `verify(policy).finalPrice(...)` may be unnecessary; add it only if call count or invocation details genuinely belong to the contract.

## 5. `CALLS_REAL_METHODS`: Calling Implemented Methods on an Abstract Class

If you want to run the real logic of `DiscountPolicy.finalPrice(...)` while controlling the result of the abstract method `discountInCents(...)`, you can use the `CALLS_REAL_METHODS` default answer:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Answers.CALLS_REAL_METHODS;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class AbstractRealMethodTest {
    @Test
    void callsImplementedMethodAndStubsAbstractMethod() {
        DiscountPolicy policy = mock(
            DiscountPolicy.class,
            CALLS_REAL_METHODS
        );

        // discountInCents is abstract; configure the desired return value for the test.
        doReturn(150).when(policy).discountInCents(1_000);

        // finalPrice has a real body and can call the stubbed abstract method.
        assertEquals(850, policy.finalPrice(1_000));
        assertEquals("DEFAULT", policy.policyName());
        verify(policy).discountInCents(1_000);
    }
}
```

Two mechanisms work together here:

1. `CALLS_REAL_METHODS` allows Mockito to invoke the real logic of **methods that have bodies** (in cases where the method can be invoked).
2. `discountInCents(...)` is abstract, so it **has no real body to invoke**. Mockito uses an appropriate default answer for unstubbed abstract methods, or uses the stub configured by the test.
3. When the real `finalPrice(...)` method calls `discountInCents(1_000)` on the mock, Mockito applies the stub returning 150.
4. `finalPrice(1_000)` computes 1,000 − 150 = 850.

This is **partial mocking**. It is useful for illustrating the relationship between concrete and abstract methods, though it is not always the preferred testing approach: tests can become coupled to the assumption that `finalPrice` calls `discountInCents` specifically.

### `doCallRealMethod()` for One Method Instead of All Methods

If you only want a specific real method to run on a mock with a regular default answer:

```java
import static org.mockito.Mockito.doCallRealMethod;

DiscountPolicy policy = mock(DiscountPolicy.class);
doReturn(150).when(policy).discountInCents(1_000);
doCallRealMethod().when(policy).finalPrice(1_000);

assertEquals(850, policy.finalPrice(1_000));
```

This snippet belongs inside a test with the relevant APIs imported. `doCallRealMethod` only applies when the method has a real implementation. **You cannot ask Mockito to call the real body of an abstract method that has no body.**

## 6. Constructors and Fields: The Most Dangerous Pitfall With `CALLS_REAL_METHODS`

Mockito creates a mock of a class **without running its constructor by default**. Therefore, when a real method accesses fields that must be initialized by a constructor, the result can be wrong or throw a `NullPointerException`.

Consider an abstract class with a required handling fee:

```java
abstract class FeeRule {
    protected final int handlingFee;

    protected FeeRule(int handlingFee) {
        if (handlingFee < 0) {
            throw new IllegalArgumentException("handlingFee must be >= 0");
        }
        this.handlingFee = handlingFee;
    }

    protected abstract int discountInCents();

    int amountDue(int subtotal) {
        return subtotal + handlingFee - discountInCents();
    }
}
```

### 6.1. Mock Calls Real Method, but Constructor Never Ran

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Answers.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;

FeeRule rule = mock(FeeRule.class, CALLS_REAL_METHODS);

// handlingFee holds the default int field value of 0 because the constructor did not run.
// The unstubbed abstract method also returns default 0.
assertEquals(100, rule.amountDue(100));
```

If the test author assumes `handlingFee` was initialized to a business value (such as 25), the assertion can lead to false conclusions. A class whose state depends on a constructor **should not be partially mocked carelessly**.

### 6.2. Telling Mockito to Run the Constructor With `useConstructor(...)`

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Answers.CALLS_REAL_METHODS;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

class FeeRuleConstructorTest {
    @Test
    void initializesStateBeforeCallingRealMethods() {
        FeeRule rule = mock(
            FeeRule.class,
            withSettings()
                .useConstructor(25)
                .defaultAnswer(CALLS_REAL_METHODS)
        );

        doReturn(5).when(rule).discountInCents();

        assertEquals(120, rule.amountDue(100));
    }
}
```

`useConstructor(25)` instructs Mockito to instantiate via the matching constructor, even though the mocked type is an abstract class subclassed by Mockito. After initialization, `handlingFee` is 25; the stub for `discountInCents` returns 5; the real formula produces `100 + 25 - 5 = 120`.

**Warning:** running a real constructor can open resources, read environment state, call services, or cause side effects. Use `useConstructor` only when safe and necessary. Whenever possible, create a **simple test subclass** or extract dependencies to avoid stateful partial mocks.

### 6.3. For Concrete Classes, `spy(new Concrete(...))` Is Usually Clearer

```java
class FlatFeeCalculator {
    private final int handlingFee;

    FlatFeeCalculator(int handlingFee) {
        this.handlingFee = handlingFee;
    }

    int total(int subtotal) {
        return subtotal + handlingFee;
    }
}
```

```java
FlatFeeCalculator calculator = spy(new FlatFeeCalculator(25));
assertEquals(125, calculator.total(100));
```

Here Java calls the constructor explicitly, and Mockito creates a spy with the corresponding initial state. A spy **should not be assumed to automatically forward every call to the original instance**; their states can diverge if the two objects are modified independently.

If you only want to test the real addition, you do not even need Mockito:

```java
FlatFeeCalculator calculator = new FlatFeeCalculator(25);
assertEquals(125, calculator.total(100));
```

Testing a pure real object is far simpler than testing a mock calling real methods just to run an addition.

## 7. When to Choose `mock`, `spy`, Real Subclass, or Fake?

| Goal | Preferred Approach | Notes |
| --- | --- | --- |
| Isolate a concrete class dependency | `mock(Concrete.class)` | No real constructor needed if only stubbing methods |
| Isolate an abstract class dependency | `mock(Abstract.class)` | No need to write a test subclass |
| Test built-in algorithm of an abstract class | Small real subclass or controlled `CALLS_REAL_METHODS` | Mind state and constructors |
| Keep real logic on an already constructed object | `spy(realInstance)` | Unstubbed methods run for real |
| Simulate a stateful repository across multiple operations | In-memory fake | Can be clearer than dozens of stubs |
| Only need an object as a parameter that is never used | Dummy | Mockito is not needed if it produces no values |
| A real class is overly complex and depends on many external services | Extract an interface/port, use constructor injection, and mock the port | Reduces coupling, eases refactoring |

**Do not automatically use `CALLS_REAL_METHODS` to "cover more code."** In a unit test for a service, dependencies should be controlled: mixing half real logic and half stubs can produce unexpected state and blur test boundaries.

### Real Subclass Approach for an Abstract Class

If you need to test `DiscountPolicy.finalPrice(...)` as real behavior, you can write a short subclass in the test:

```java
class FixedDiscountPolicy extends DiscountPolicy {
    private final int fixedDiscount;

    FixedDiscountPolicy(int fixedDiscount) {
        this.fixedDiscount = fixedDiscount;
    }

    @Override
    int discountInCents(int subtotal) {
        return fixedDiscount;
    }
}
```

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

DiscountPolicy policy = new FixedDiscountPolicy(150);
assertEquals(850, policy.finalPrice(1_000));
```

This subclass clearly expresses that the abstract part returns 150 and `finalPrice` runs for real. It does not rely on Mockito intercepting internal calls.

**Trade-off:** if writing custom subclasses requires complex conditionals that turn the test into a second business implementation, revisit the design structure and desired test suite.

## 8. `@Mock`, `@Spy`, `@InjectMocks`: How Do Java Types Affect Them?

JUnit 5 can use `MockitoExtension` to initialize `@Mock` fields:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class AnnotatedTypeMockTest {
    @Mock
    DiscountPolicy discountPolicy; // Abstract class.

    @Mock
    ShippingCalculator shippingCalculator; // Concrete class.

    @Test
    void supportsBothKindsOfFields() {
        when(discountPolicy.finalPrice(1_000)).thenReturn(850);
        when(shippingCalculator.feeInCents(3)).thenReturn(4_500);

        assertEquals(850, discountPolicy.finalPrice(1_000));
        assertEquals(4_500, shippingCalculator.feeInCents(3));
    }
}
```

`@Mock` does not require the type to be an interface. Mockito can create mocks of concrete or abstract classes as supported by the runtime and mock maker.

Distinguishing them:

- `@Mock`: creates a mock; unstubbed methods usually receive default answers.
- `@Spy`: creates a spy on an instance or appropriately instantiable class; unstubbed methods can run for real.
- `@InjectMocks`: instructs Mockito to attempt injecting mocks/spies into the **object under test** via an appropriate constructor, setter, or field. It is **not** a full DI container and does not guarantee every dependency is injected properly.

If the target of `@InjectMocks` is an **abstract class**, Mockito cannot infer the right business subclass to instantiate as the SUT in all cases. You should normally instantiate the appropriate **concrete subclass** under test and pass dependencies via its constructor, rather than expecting annotations to turn an abstract class into a working service.

`@Spy` also requires care with constructors: an uninitialized field may require a no-argument constructor. For classes requiring constructor arguments, explicitly constructing the instance first or creating the spy directly is clearer. In JUnit 5, **do not mix `MockitoExtension` and `MockitoAnnotations.openMocks(this)`** to initialize the same set of annotations.

## 9. Choosing Between `when/thenReturn` and `doReturn/when` When Mocks Have Real Methods

On a **normal mock** of a concrete or abstract class, `when(mock.method()).thenReturn(value)` is usually readable and compile-time type-safe:

```java
ShippingCalculator shipping = mock(ShippingCalculator.class);
when(shipping.feeInCents(3)).thenReturn(4_500);
```

However, with a `spy` or a mock using `CALLS_REAL_METHODS`, the call inside `when(...)` can execute the real method **while declaring the stub**:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

class PartialMockStubbingTest {
    @Test
    void avoidsRealMethodExecutionDuringSetup() {
        List<String> values = spy(new ArrayList<String>());

        assertThrows(IndexOutOfBoundsException.class,
            () -> when(values.get(0)).thenReturn("READY"));

        doReturn("READY").when(values).get(0);
        assertEquals("READY", values.get(0));
    }
}
```

In the test above, the real list is empty, so `get(0)` throws an exception if executed for real. `doReturn` intercepts the call during stub declaration without running the real method.

### For `void` Methods

`when(mock.voidMethod())` cannot be passed as an argument to `when(...)` because the expression has type `void`. Use the appropriate API:

```java
interface AuditLog {
    void record(String message);
}

AuditLog audit = mock(AuditLog.class);
audit.record("PAYMENT_OK"); // Regular mock: unstubbed void method does nothing.
verify(audit).record("PAYMENT_OK");
```

If you need to simulate an error:

```java
import static org.mockito.Mockito.doThrow;

doThrow(new IllegalStateException("Audit unavailable"))
    .when(audit).record("PAYMENT_OK");
```

If using a spy and you want to suppress side effects of a real `void` method, consider `doNothing()` or `doAnswer(...)`. These APIs **do not execute the real method during setup** the way `when(spy.method())` can.

## 10. Java Types, Interception Capabilities, and Technical Limits

Mockito is flexible, but not every Java type and method shares the same limits.

### `final` Classes and `final` Methods

Modern versions of Mockito with a compatible mock maker can mock many `final` classes and methods. However, **actual support depends on the Mockito version, mock maker, bytecode instrumentation, and Java environment**. Older projects or different setups may not support it.

If `mock(FinalClass.class)` fails, do not randomly switch between `when` and `doReturn`: those are *stubbing* APIs and cannot fix *mock creation* errors. Check your Mockito/Byte Buddy setup and consider isolating the dependency behind an interface.

### `private`, `static`, and Constructors

- `private` methods cannot be stubbed or verified directly with standard Mockito syntax. Test the class's **public/observable behavior** or extract an appropriate dependency.
- `mock(SomeClass.class)` mocks an **instance**; it does not mock all static methods of the class. Mockito provides a separate static mocking API with scopes that must be closed properly when genuinely needed.
- Creating a class mock **does not automatically run its constructor**, unless configured via appropriate settings. Do not treat the output of a real method touching uninitialized state as proof of correct logic.
- For `sealed` hierarchies, custom classloaders, Java modules, `native` methods, or special framework proxies, mockability depends on runtime and mock maker technical limits; do not assume they always behave like ordinary classes.

### Checked Exceptions and Type Contracts

When stubbing a method that declares checked exceptions:

```java
import java.io.IOException;

abstract class FileImporter {
    abstract String importFile(String path) throws IOException;
}
```

Mockito can configure errors matching the contract:

```java
FileImporter importer = mock(FileImporter.class);
when(importer.importFile("missing.csv"))
    .thenThrow(new IOException("File not found"));
```

This snippet must be inside a test method declaring `throws IOException` or catching the checked exception during setup per Java rules. Do not configure a checked exception incompatible with the method signature and expect Mockito to accept it.

**Rule:** Java's type checking still applies to test code. Mockito does not allow returning an incompatible type or violating checked exception contracts just because the dependency is a mock.

## 11. Test Design Traps With Classes Instead of Interfaces

| Common Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Assuming `mock(Concrete.class)` runs real code | Unstubbed methods return default values | Use a real object if testing logic; or stub explicitly |
| Assuming concrete methods in an abstract mock run for real | `mock(Abstract.class)` intercepts methods with bodies by default | Use a real subclass, or `CALLS_REAL_METHODS` with clear justification |
| Using `CALLS_REAL_METHODS` on a class with many uninitialized fields | Can yield wrong results or NPE | Use an appropriate constructor, spy an instance, or redesign the dependency |
| Putting `@InjectMocks` on an abstract SUT expecting auto-subclassing | No information about which concrete implementation to pick | Instantiate the real concrete subclass and inject dependencies explicitly |
| Using `when(spy.method())` on a method with I/O | The real method can run during stub declaration | Use `doReturn` or mock the dependency at the boundary |
| Mocking a class when writing a test for that class's own formula | The test may end up verifying only its own stub | Test the real object with business inputs/outputs |
| Verifying every internal method of a partial mock | Refactoring breaks tests even when external behavior is unchanged | Assert outcomes and verify contract-level interactions |
| Adding `verifyNoMoreInteractions` by default | Forbids valid auxiliary calls | Use only when having no further interactions is a genuine constraint |
| Using mocks instead of fakes for multi-state workflows | Overlapping stubs become hard to follow | Use a simple in-memory fake if the contract allows |
| Ignoring runtime limits with final/sealed/inline | Mock creation fails on CI or different JDKs | Check dependencies/mock maker and design clear ports |

### Sign That a Test Is Verifying Its Own Stub

```java
ShippingCalculator shipping = mock(ShippingCalculator.class);
when(shipping.feeInCents(3)).thenReturn(4_500);
assertEquals(4_500, shipping.feeInCents(3));
```

This test proves **Mockito stubbing works**, but **does not verify the real class's `weightKg * 1_500` formula**. If you need to test `ShippingCalculator`, create `new ShippingCalculator()` and assert real values. If you need to test an `OrderService` that uses `ShippingCalculator` as a dependency, stub the mock and invoke the **real `OrderService`**, then assert the service's result.

Which object is the SUT and which dependencies are being isolated must be clear before creating mocks.

## 12. Decision Pattern When Encountering Concrete/Abstract Classes

```mermaid
flowchart TD
    A["Encounter a class or abstract class dependency"] --> B{"Want to test this class's own logic?"}
    B -- "No: only isolate dependency" --> C["mock(Type.class) + minimal stubs"]
    B -- "Yes" --> D{"Can the real implementation run safely?"}
    D -- "Yes" --> E["Create real object or real subclass"]
    D -- "No / must keep part of it" --> F["Consider spy or CALLS_REAL_METHODS"]
    F --> G{"Do real methods depend on fields/constructors?"}
    G -- "Yes" --> H["Prepare constructor/state via instance or useConstructor"]
    G -- "No" --> I["Stub required abstract parts"]
    H --> I
    C --> J["Call SUT and assert observable behavior"]
    E --> J
    I --> J
```

Checklist:

1. **What is the Java type?** Interface, concrete class, or abstract class? Which methods have bodies and which are abstract?
2. **What is the test's objective?** Testing a SUT using the dependency, or testing the dependency's own algorithm?
3. **Are real methods actually needed?** If not, `mock(Type.class)` and stubbing concrete values suffices.
4. **Do real methods read state?** Ensure constructors/fields are valid before choosing `CALLS_REAL_METHODS` or spy.
5. **Do methods have side effects?** Do not enable real methods by default for HTTP, database, or filesystem calls without control.
6. **Need to mock an abstract method?** Stub the required calls; if you want surrounding concrete methods to run, consider a real subclass.
7. **Need to verify interactions?** Verify only contract-level calls; use matchers and `ArgumentCaptor` when data sent across a boundary matters.
8. **Is the test resilient to refactoring?** Avoid forcing real methods to invoke specific helper/internal methods that might change.

## 13. Self-Check Questions

**Question 1.** Why can `mock(ShippingCalculator.class).feeInCents(3)` return `0` even though the real method computes `4_500`?

**Answer:** Because a mock does not execute the real body by default; an unstubbed `int` method receives the default value.

**Question 2.** Can you write `DiscountPolicy policy = mock(DiscountPolicy.class)` even though it is an abstract class?

**Answer:** Yes. Mockito creates a mock compatible with that abstract type; you do not need to write a test subclass just to create a mock. However, implemented methods still do not run for real under the default answer.

**Question 3.** With `mock(DiscountPolicy.class, CALLS_REAL_METHODS)`, how does `finalPrice(...)` execute?

**Answer:** If the method has a real implementation, Mockito can invoke its real body; when it calls a stubbed abstract method, Mockito applies the stub. You cannot execute the "real body" of an abstract method because it has no body.

**Question 4.** Why is `useConstructor(25)` needed when partially mocking `FeeRule`?

**Answer:** Because `CALLS_REAL_METHODS` alone does not ensure the constructor runs. `handlingFee` could remain at default 0 if the constructor is skipped; `useConstructor(25)` initializes state according to the contract.

**Question 5.** Are `mock(SomeClass.class, CALLS_REAL_METHODS)` and `spy(new SomeClass())` always equivalent?

**Answer:** No. A spy created from an instance uses an object already initialized by its constructor; a mock with `CALLS_REAL_METHODS` does not automatically have that initialized state.

**Question 6.** To test the real formula of `ShippingCalculator`, should you mock it and stub `feeInCents`?

**Answer:** No. Instantiate the real object and assert the calculation result; mocking the very method under test only proves the test's own stub.

**Question 7.** Why should you avoid using `@InjectMocks` on an abstract SUT expecting Mockito to pick an application subclass?

**Answer:** `@InjectMocks` is not a tool for generating business implementations for an abstract class. Typically you should instantiate the right concrete subclass directly and inject dependencies explicitly.

**Remember:** Mockito can mock **concrete classes** and **abstract classes**, yet `mock(Type.class)` **does not run real methods by default**, including methods with bodies. To intentionally run real logic, consider a real object/subclass, a spy, or `CALLS_REAL_METHODS`; with partial mocks, control constructors and state. Mock only the dependencies that need isolation, assert observable business behavior, and verify interactions selectively so Java unit tests remain clear, trustworthy, and resilient to refactoring.
