# `extraInterfaces` and Limits When Adding Types to a Mock

## Learning Objectives

In Mockito, a mock normally has **one primary type**: `CustomerDirectory directory = mock(CustomerDirectory.class)`. Sometimes, however, legacy Java code uses a single object simultaneously through multiple interfaces, or checks `instanceof` to detect an optional capability. Mockito allows creating mocks with additional interfaces via `withSettings().extraInterfaces(...)`. This feature is useful for **existing multi-role contracts**, but it is not a way to arbitrarily attach real behavior, bypass Java's type system, or replace dependency injection design.

In the **Advanced Configuration** chapter of the test doubles and Mockito practice module, you will:

- Distinguish the **declared type** of a Java variable from the **interfaces a mock supports at runtime**.
- Create a multi-interface mock with `mock(Primary.class, withSettings().extraInterfaces(Secondary.class))`.
- Cast to the additional interface, stub, and verify methods of each interface on **the same mock object**.
- Use `@Mock(extraInterfaces = {...})` with JUnit 5 and `MockitoExtension` when appropriate.
- Understand why `extraInterfaces` **does not generate real implementations** and does not replace explicit contract declarations in production.
- Recognize limits with **final classes**, **sealed interfaces**, non-interface types, conflicting methods, generics, and Java modules.
- Choose when to keep a multi-role mock for testing legacy code, and when to use **two independent mocks**, a composite interface, or an injected adapter.
- Write just-enough assertions and verifications so tests do not break solely from internal refactoring.

## 1. What Does It Mean for One Mock to Carry Multiple Interfaces?

Suppose an application has two independent interfaces:

```java
interface CustomerDirectory {
    String displayName(String customerId);
}

interface CorrelationCarrier {
    String correlationId();
}
```

A single Java object can implement both interfaces. For instance, a legacy adapter both looks up customers and carries a correlation ID for tracing. When production code uses that object as a `CustomerDirectory`, it can detect the second role via `instanceof CorrelationCarrier`.

An ordinary mock:

```java
CustomerDirectory directory =
    org.mockito.Mockito.mock(CustomerDirectory.class);
```

is created to act as `CustomerDirectory`. It **does not automatically become `CorrelationCarrier`** just because the interface sits in the same package or has a related name. In Java, whether an object can be cast to another interface depends on the **runtime type of the object**, not what the test wishes to happen.

With Mockito:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

CustomerDirectory directory = mock(
    CustomerDirectory.class,
    withSettings().extraInterfaces(CorrelationCarrier.class)
);
```

Mockito creates a mock whose primary type is `CustomerDirectory`, while also supporting the additional interface `CorrelationCarrier`. Consequently:

```java
boolean supported = directory instanceof CorrelationCarrier; // true
CorrelationCarrier trace = (CorrelationCarrier) directory;
```

**Note the two type levels:**

- The variable `directory` still has the **declared type** `CustomerDirectory`. The compiler will not automatically allow calling `directory.correlationId()`.
- The **runtime object** created by Mockito can be viewed through both `CustomerDirectory` and `CorrelationCarrier`. To call methods of the second interface, you must cast or declare a variable of that type.
- The two variables after casting are **two references to the same object**, not two independent mocks.

## 2. How Does `extraInterfaces` Differ from Creating Two Separate Mocks?

| Question | One mock with `extraInterfaces` | Two separate mocks |
|---|---|---|
| Number of objects Mockito creates | **One** | **Two** |
| Java roles | One object supporting multiple interfaces | Each object supports its mocked interface |
| Stubbing and interactions | Tied to **the same mock** | Per mock |
| `instanceof Secondary` on primary | Can be `true` | Usually `false` if primary was mocked only for the primary interface |
| When code needs **the exact same object** to have two roles | Useful | Does not simulate shared identity |
| When a service needs two independent dependencies | Usually unnecessary | **Easier to understand** |
| Design risk | Hides implicit dependencies; relies on casts/`instanceof` | Explicit dependency contracts |

If a service constructor is `OrderService(Repository repository, EventPublisher publisher)`, the natural approach is creating **two separate mocks**. Do not force one mock to implement both interfaces just to "optimize the number of mocks".

`extraInterfaces` is appropriate when **multi-role identity is part of the behavior under test**, or when working with a legacy API where an object genuinely must support an additional interface at runtime.

## 3. Sample SUT: A Legacy API Checking Extensibility

To see the concrete value of this setting, let us use a service with an optional-interface detection branch. This is an example of **code to maintain**, not a design pattern to apply broadly to new code.

```java
interface CustomerDirectory {
    String displayName(String customerId);
}

interface CorrelationCarrier {
    String correlationId();
}

final class LegacyGreetingService {
    private final CustomerDirectory directory;

    LegacyGreetingService(CustomerDirectory directory) {
        this.directory = directory;
    }

    String greeting(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Invalid customer ID");
        }

        String name = directory.displayName(customerId);
        if (name == null || name.isBlank()) {
            throw new IllegalStateException("Customer name unavailable");
        }

        String greeting = "Xin chào, " + name;

        if (directory instanceof CorrelationCarrier correlation) {
            return "[" + correlation.correlationId() + "] " + greeting;
        }

        return greeting;
    }
}
```

The service has two branches:

1. If `directory` **does not support** `CorrelationCarrier`, return a normal greeting.
2. If `directory` **supports** `CorrelationCarrier`, retrieve the correlation ID to prepend to the result string.

What needs isolation is the **data source and correlation ID**, while validation, branching, and greeting construction logic must run for real. Therefore, **do not mock `LegacyGreetingService`**.

### Branch Without Additional Interface

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class LegacyGreetingPlainMockTest {
    @Test
    void greetingWithoutOptionalCorrelation() {
        CustomerDirectory directory = mock(CustomerDirectory.class);
        when(directory.displayName("u-7")).thenReturn("An");

        String result =
            new LegacyGreetingService(directory).greeting("u-7");

        assertFalse(directory instanceof CorrelationCarrier);
        assertEquals("Xin chào, An", result);
    }
}
```

The line `assertFalse(directory instanceof CorrelationCarrier)` expresses the condition for the **branch lacking the optional capability**. The result assertion verifies the SUT's core logic. There is no need to force an extra `verify` just to prove a stub had a chance to be called when the assertion already protects the main requirement.

## 4. Creating a Multi-Interface Mock with `withSettings().extraInterfaces(...)`

Here is a complete test for the **branch with correlation ID**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

class LegacyGreetingExtraInterfaceTest {
    @Test
    void usesAdditionalInterfaceOnSameMock() {
        // Given: one mock carrying both interfaces at runtime.
        CustomerDirectory directory = mock(
            CustomerDirectory.class,
            withSettings().extraInterfaces(CorrelationCarrier.class)
        );
        CorrelationCarrier correlation =
            (CorrelationCarrier) directory;

        when(directory.displayName("u-7")).thenReturn("An");
        when(correlation.correlationId()).thenReturn("REQ-17");

        // When: keep the SUT real.
        String actual =
            new LegacyGreetingService(directory).greeting("u-7");

        // Then: service recognizes the optional capability.
        assertTrue(directory instanceof CorrelationCarrier);
        assertSame(directory, correlation);
        assertEquals("[REQ-17] Xin chào, An", actual);

        // Then: verify the two calls from the two perspectives.
        verify(directory).displayName("u-7");
        verify(correlation).correlationId();
        assertTrue(Mockito.mockingDetails(correlation).isMock());
    }
}
```

**How to read this test:**

- `withSettings().extraInterfaces(CorrelationCarrier.class)` configures the **runtime type** of the mock.
- `(CorrelationCarrier) directory` is an ordinary Java cast. After casting, the test can stub/verify `correlationId()`.
- `when(directory.displayName(...))` and `when(correlation.correlationId())` are two stubs on **the same mock**.
- `assertSame(directory, correlation)` proves both references point to the exact same object.
- `verify(directory)` and `verify(correlation)` observe the two calls associated with the contracts executed by the SUT.
- `Mockito.mockingDetails(correlation).isMock()` confirms the object viewed through the secondary interface is still a Mockito mock.

**Do not conclude** that Mockito created a full adapter with real logging, distributed tracing, or real customer lookup. All methods still have mock behavior as configured; interface names do not add automatic side effects.

## 5. Static Type Limits: The Compiler Does Not "Understand" Extra Interfaces

Mock configuration is a **runtime concern**. The type of the Java variable still matters:

```java
CustomerDirectory directory = mock(
    CustomerDirectory.class,
    withSettings().extraInterfaces(CorrelationCarrier.class)
);

// Wrong: CustomerDirectory does not declare correlationId().
// directory.correlationId();

// Right: view the object through the additional interface.
CorrelationCarrier correlation = (CorrelationCarrier) directory;
String id = correlation.correlationId();
```

The cast above is safe only **because the test configured and checked** that the mock has the additional interface. If the mock is replaced with `mock(CustomerDirectory.class)` without configuring extra interfaces, the cast can throw `ClassCastException`.

```java
CustomerDirectory plain = mock(CustomerDirectory.class);

// Check before casting if the capability is optional.
if (plain instanceof CorrelationCarrier capability) {
    capability.correlationId();
}
```

In new code, needing to cast a dependency to another interface usually signals that **dependency contracts are not clear enough**. Using `extraInterfaces` can help test legacy code, but should not be used to legitimize implicit casts in new designs.

### Can Mockito Arbitrarily "Mock" `instanceof`?

No. `instanceof` checks the **actual runtime type** of an object. Mockito does not provide a stubbing like `when(object instanceof X).thenReturn(true)` as with a normal Java method.

If you want the SUT to take the `instanceof CorrelationCarrier` branch, create an object **that actually supports that interface**: a real implementation, a fake implementing both interfaces, or a Mockito mock with `extraInterfaces`.

## 6. Using `@Mock(extraInterfaces = ...)` with JUnit 5

If the test class uses `MockitoExtension`, you can also declare additional interfaces directly on the annotation:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class LegacyGreetingAnnotatedMockTest {
    @Mock(extraInterfaces = {CorrelationCarrier.class})
    CustomerDirectory directory;

    @Test
    void usesCorrelationCapabilityFromAnnotatedMock() {
        CorrelationCarrier correlation =
            (CorrelationCarrier) directory;

        when(directory.displayName("u-7")).thenReturn("An");
        when(correlation.correlationId()).thenReturn("REQ-17");

        String actual =
            new LegacyGreetingService(directory).greeting("u-7");

        assertEquals("[REQ-17] Xin chào, An", actual);
        verify(correlation).correlationId();
    }
}
```

Here, `MockitoExtension` initializes `@Mock` fields from annotation metadata. The test does not need to call `MockitoAnnotations.openMocks(this)` separately and does not need a Spring ApplicationContext.

**Do not confuse `@Mock(extraInterfaces = ...)` with `@InjectMocks`:**

- `@Mock(extraInterfaces = ...)` only **creates a mock supporting additional interface types**.
- `@InjectMocks` attempts to instantiate the SUT and pass mocks into the SUT's constructor/setters/fields per Mockito's rules. It **does not** turn a mock into a Spring bean or rewrite dependency contracts.
- If the SUT's constructor is short and clear, `new LegacyGreetingService(directory)` is usually easier to read.

With modern MockitoExtension, strict stubbing still applies. If you stub `correlationId()` but run a branch that does not use the secondary interface, Mockito may treat it as **unused stubbing**. The preferred fix is **placing stubbing inside the test that needs it**, not disabling strictness for the whole class.

## 7. Adding Multiple Interfaces at Once

`extraInterfaces` accepts one or more `Class<?>` arguments **representing interfaces**:

```java
interface CorrelationCarrier {
    String correlationId();
}

interface TenantCarrier {
    String tenantId();
}

CustomerDirectory directory = mock(
    CustomerDirectory.class,
    withSettings().extraInterfaces(
        CorrelationCarrier.class,
        TenantCarrier.class
    )
);

CorrelationCarrier trace = (CorrelationCarrier) directory;
TenantCarrier tenant = (TenantCarrier) directory;

when(trace.correlationId()).thenReturn("REQ-17");
when(tenant.tenantId()).thenReturn("TENANT-A");

assertEquals("REQ-17", trace.correlationId());
assertEquals("TENANT-A", tenant.tenantId());
```

The snippet above illustrates **configuring two additional roles**; include appropriate Mockito/JUnit imports when placing it in a full test method.

Supporting multiple interfaces does not make piling on roles a good default design. If a mock has to play five or six different roles just to test one service, either the service depends on a "do-everything" object or the test is cramming too many responsibilities into one fixture.

**Recommendation:** only add the interfaces that the test scenario genuinely needs to represent an existing multi-role contract.

## 8. Stubbing and Verifying from Two Views Still Share Mock State

Because there is only **one object**, interaction recording is not split into two independent histories simply by casting to another interface.

```java
CustomerDirectory directory = mock(
    CustomerDirectory.class,
    withSettings().extraInterfaces(CorrelationCarrier.class)
);
CorrelationCarrier correlation =
    (CorrelationCarrier) directory;

when(directory.displayName("u-7")).thenReturn("An");
when(correlation.correlationId()).thenReturn("REQ-17");

// Two calls on the same Mockito object.
directory.displayName("u-7");
correlation.correlationId();

verify(directory).displayName("u-7");
verify(correlation).correlationId();
```

Practical consequences:

| Action | Effect on multi-interface mock |
|---|---|
| `when(directory.method())` | Stubs a method belonging to the primary interface |
| `when(correlation.method())` | Stubs a method belonging to the additional interface |
| `verify(directory)...` | Verifies calls from the primary perspective |
| `verify(correlation)...` | Verifies calls from the secondary perspective |
| `clearInvocations(directory)` | Clears invocation history of **the same mock object**, not just one interface |
| `reset(directory)` | Resets stubbing/interactions of **the same mock**, not separated by interface |
| `verifyNoInteractions(directory)` | Evaluates interactions across **the entire mock object** |

Therefore, if the SUT already called `correlation.correlationId()`, `verifyNoInteractions(directory)` cannot PASS just because the test author views variable `directory` as type `CustomerDirectory`. It is a single object.

**Do not use `reset(...)` just to "wipe traces" before running another test.** With JUnit 5, create separate mocks/fixtures per test; resetting typically obscures tests and can mask bad setup. `clearInvocations` also is not a way to split two roles into two independent histories.

## 9. Unstubbed Methods Have No Real Behavior Just Because an Interface Was Added

`extraInterfaces` only affects **type compatibility**; it does not generate useful logic for the new interface.

```java
interface CorrelationCarrier {
    String correlationId();
}

CustomerDirectory directory = mock(
    CustomerDirectory.class,
    withSettings().extraInterfaces(CorrelationCarrier.class)
);
CorrelationCarrier correlation =
    (CorrelationCarrier) directory;

// Nothing configured when correlationId() is not stubbed.
String id = correlation.correlationId(); // Usually null with default answer.
```

With standard Mockito `RETURNS_DEFAULTS`, an unstubbed call can return `null`, `false`, `0`, or corresponding default values. This can cause tests to PASS **for the wrong reason** if SUT logic treats the default value as a valid business state.

For example, if a test only checks:

```java
assertTrue(directory instanceof CorrelationCarrier);
```

then it only proves the **runtime type of the mock**. It has not proven that `LegacyGreetingService` reads the right correlation ID, formats the string properly, or handles empty names properly. Call the **real SUT**, stub distinguishable valid-vs-invalid data, and assert the business outcome.

### What About Interfaces with Default Methods?

An interface can declare a `default` method containing real Java code. However, on a mock using the standard default answer, **do not assume a default method will execute for real** merely because the interface was added. If you need to test default method logic, consider using a real implementation/fake or configuring appropriate real-method calling, then verify the specific behavior.

An additional interface **does not** turn a mock into a spy. A spy has semantics for calling real behavior of a spied object under specific conditions; a multi-interface mock remains primarily a mock whose methods are stubbed/verified.

## 10. When Can `extraInterfaces` Cause Errors or Be Infeasible?

### 10.1. Pass Only Interfaces, Not Ordinary Classes

`extraInterfaces` is for **adding interfaces**. For example:

```java
// Conceptually invalid: String is a class, not an interface.
// withSettings().extraInterfaces(String.class);
```

Mockito may reject invalid configuration upon mock creation. It is not a "multiple class inheritance" mechanism and cannot make an object simultaneously extend two arbitrary Java classes.

### 10.2. Method Conflicts Between Interfaces

Two independent interfaces may declare methods with the same name and parameters but **incompatible return types**:

```java
interface TextStatus {
    String status();
}

interface NumberStatus {
    int status();
}
```

A Java class cannot provide a `status()` method returning both `String` and `int` for the same parameter signature. Attempting to combine two interfaces with conflicting signatures on one mock can cause mock class generation to fail or lack valid Java semantics.

Mockito does not resolve interface design conflicts by generating two independent runtime methods based solely on return type. When encountering conflicts, use **role-separating** adapters, change the contract, or use two independent mocks if the SUT has two separate dependencies.

### 10.3. Final Classes and MockMaker Choice

Modern Mockito can mock many `final` classes through the **inline mock maker** on supported JVMs. However, **that does not mean** mocking a final class allows freely **adding interfaces**.

With common inline mechanisms, certain combinations such as **final class + `extraInterfaces`** are unsupported, because adding interfaces requires a different class-generation/transformation mechanism than merely intercepting methods on a final class.

```java
final class FinalLegacyClient {
    String fetch() {
        return "REAL";
    }
}

// May be rejected by Mockito under the corresponding configuration/mock maker:
// FinalLegacyClient client = mock(
//     FinalLegacyClient.class,
//     withSettings().extraInterfaces(CorrelationCarrier.class)
// );
```

Do not conclude "Mockito 5 can mock final classes so `extraInterfaces` will definitely work too." When an error occurs, check **whether the primary type is final, the extra interfaces list, MockMaker, JDK, and the root error message**, rather than rushing to mark the test lenient.

### 10.4. Sealed Interfaces and Java Constraints

Java 17 supports `sealed interface` with a list of permitted implementing types. A new mock class generated by a framework **does not automatically have permission** to implement any sealed interface; Java's type system enforces the restriction.

If an additional role is `sealed`, do not assume `extraInterfaces(SealedRole.class)` will be supported. The right path may be **using a permitted implementation**, testing through a non-sealed interface at the proper boundary, or designing a real adapter.

### 10.5. Generic Types and Type Erasure

`extraInterfaces` takes `Class<?>` tokens. A class token like `Handler.class` does not carry the full generic argument `Handler<Invoice>` at runtime:

```java
interface Handler<T> {
    void handle(T value);
}

// Handler.class only represents the raw class token at runtime.
// There is no Handler<Invoice>.class syntax in Java.
```

Casting a multi-interface mock to `Handler<Invoice>` may require type checks or emit unchecked warnings depending on the expression. Do not treat casting to a generic interface as proof that the mock guarantees payload type safety at runtime. If generics have business significance, keep type-safe signatures in production and check arguments with appropriately typed matchers/captors.

### 10.6. Module, Classloader, and Environment Constraints

Mockito may need to generate new classes, use proxies, or use instrumentation depending on the mock maker/mock type. Java module systems, classloaders, types without appropriate open access, Android/native-image, or bytecode-restricted environments can cause configuration to fail.

If a test only needs to verify a simple service yet demands multiple JVM flags, agents, and special configuration to combine interfaces, re-evaluate whether **two explicitly injected interfaces** are a better fit.

## 11. `extraInterfaces` Does Not Replace `mockStatic` or `mockConstruction`

Three Mockito APIs address three different problems:

| API | Purpose | Same meaning as extra interface? |
|---|---|---|
| `withSettings().extraInterfaces(...)` | Adds **runtime interfaces** to a **mock instance** | Itself |
| `mockStatic(Utility.class)` | Intercepts **static calls** within an appropriate scope | **No** |
| `mockConstruction(Client.class)` | Intercepts **constructor calls** within an appropriate scope | **No** |
| `@InjectMocks` | Attempts to inject mocks/spies into the SUT | **No** |
| `@MockitoBean` / `@MockBean` | Replaces mock beans in the corresponding Spring Test Context | **No** |

Adding `CorrelationCarrier` to a mock instance does not alter static methods on a class, does not intercept `new Client()`, and does not register beans into Spring. When isolating dependencies, pick **the right boundary**: instance dependency, static API, constructor, or framework bean.

In new code, constructor injection of small interfaces is usually preferable to relying on multiple specialized mocking mechanisms.

## 12. When a Service Takes Two Dependencies, Two Separate Mocks Are Clearer

Compare the legacy case in Section 3 with this cleaner design:

```java
interface CustomerDirectory {
    String displayName(String customerId);
}

interface CorrelationProvider {
    String correlationId();
}

final class GreetingService {
    private final CustomerDirectory directory;
    private final CorrelationProvider correlation;

    GreetingService(
            CustomerDirectory directory,
            CorrelationProvider correlation) {
        this.directory = directory;
        this.correlation = correlation;
    }

    String greeting(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Invalid customer ID");
        }
        String name = directory.displayName(customerId);
        return "[" + correlation.correlationId() + "] Xin chào, " + name;
    }
}
```

Test with **two independent mocks**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class GreetingServiceTest {
    @Test
    void showsNameAndCorrelationId() {
        CustomerDirectory directory = mock(CustomerDirectory.class);
        CorrelationProvider correlation =
            mock(CorrelationProvider.class);

        when(directory.displayName("u-7")).thenReturn("An");
        when(correlation.correlationId()).thenReturn("REQ-17");

        GreetingService service =
            new GreetingService(directory, correlation);

        assertEquals(
            "[REQ-17] Xin chào, An",
            service.greeting("u-7")
        );
        verify(directory).displayName("u-7");
        verify(correlation).correlationId();
    }
}
```

Compared to `LegacyGreetingService`, the dependencies are much clearer:

- **No cast needed** or reliance on `instanceof`.
- Each interface has **one responsibility**; the test is easy to read because each mock has its own role.
- One dependency can be replaced without affecting the other interface.
- No dependence on MockMaker limits when dynamically adding interfaces to the same object.
- Refactoring implementations is less likely to alter branches based on runtime types.

**Legitimate exception:** if the real production contract truly demands **one single object** that is both `CustomerDirectory` and `CorrelationCarrier` (for example, legacy SDK integration), do not create two objects to test an identity requirement that differs from reality. In that case, a multi-interface mock or a fake implementing both is the better choice.

## 13. Use a Fake Implementing Both Interfaces When Stateful Behavior Is Needed

A multi-interface mock can be stubbed and verified, but in tests needing **actually changing state**, a small fake can be easier to understand:

```java
final class FakeCorrelatedDirectory
        implements CustomerDirectory, CorrelationCarrier {

    private final java.util.Map<String, String> names =
        new java.util.HashMap<>();
    private final String correlationId;

    FakeCorrelatedDirectory(String correlationId) {
        this.correlationId = correlationId;
    }

    void putName(String customerId, String name) {
        names.put(customerId, name);
    }

    @Override
    public String displayName(String customerId) {
        return names.get(customerId);
    }

    @Override
    public String correlationId() {
        return correlationId;
    }
}
```

Unit test without Mockito:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class LegacyGreetingWithFakeTest {
    @Test
    void usesSameRealFakeThroughBothInterfaces() {
        FakeCorrelatedDirectory directory =
            new FakeCorrelatedDirectory("REQ-17");
        directory.putName("u-7", "An");

        String result =
            new LegacyGreetingService(directory).greeting("u-7");

        assertEquals("[REQ-17] Xin chào, An", result);
    }
}
```

A fake fits when the test needs real rules, such as looking up stored data, keeping state by ID, or mutating state across multiple calls. However, fakes also carry cost: they are implementations that need maintenance and **do not replace integration tests** against the real directory/SDK.

**Pragmatic selection:**
- Testing an `instanceof` branch and a simple call: a multi-interface mock is usually enough.
- Testing a long stateful flow: a small fake can be more maintainable than chains of `thenReturn(...)`.
- Testing a new service with two independent dependencies: two separate mocks via constructor.

## 14. What Not to Over-Check

Brittle tests often emerge when authors verify every bit of implementation:

```java
verify(directory).displayName("u-7");
verify(correlation).correlationId();
// verifyNoMoreInteractions(directory); // Is this truly needed?
```

Because `directory` and `correlation` point to the same mock, `verifyNoMoreInteractions(directory)` inspects interactions across that entire object, not just the `CustomerDirectory` portion. Use it only when the contract actually stipulates **no other interactions may occur**.

In business tests, usually prioritize:

1. **Keeping the SUT real**, without stubbing the business logic under test.
2. Stubbing input data capable of distinguishing right from wrong, e.g., `"u-7"` and `"REQ-17"`.
3. Asserting the **outcome** observable by the caller.
4. Verifying **meaningful interactions**, such as requesting the correlation ID only when the capability exists, if that is a requirement.
5. Not verifying every internal helper or resetting mocks just because the test uses advanced configuration.

If the service is refactored to prepare the greeting before calling correlation, yet the result stays correct and the contract specifies no ordering, the test **should not fail** just because implementation order changed.

## 15. Troubleshooting Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `ClassCastException` when casting to secondary interface | Mock was not created with required `extraInterfaces` | Check configuration or use `instanceof` before casting |
| `directory.correlationId()` fails to compile | Variable has static type `CustomerDirectory` | Cast to secondary interface or update production contract |
| Mock creation FAILS due to invalid extra type | Passed a **class** instead of an interface | Only pass valid interfaces to `extraInterfaces` |
| Mockito cannot mock final class with extra interface | Combination of final/mock maker/extra interface is restricted | Prefer interfaces/adapters; check MockMaker configuration |
| Mock creation FAILS when combining interfaces | Conflicting methods or sealed/module limits | Split roles, fix contract, use permitted implementation |
| `correlationId()` returns `null` | Method is unstubbed; Mockito uses default answer | Stub specific data before calling SUT |
| `UnnecessaryStubbingException` | Stubbed secondary interface in a test taking a branch that does not use it | Place stubs in the right scenario; do not rush to `lenient()` |
| `verifyNoInteractions(directory)` FAILS even though only secondary interface was used | Both views share the same mock | Verify only the contract; remember shared invocation history |
| Test asserting only `instanceof` PASSES while business logic is wrong | Only checked type, did not run SUT | Call real SUT and assert outcome |
| Test needs many extra interfaces | Object/SUT has too many responsibilities | Split dependencies or use role-clear adapters |
| Used `@Mock` expecting a Spring bean to change | Mockito mocks do not automatically override Spring context | Pick the right Spring Test mechanism if testing context |

## 16. Mutation Exercises: Are Tests Protecting Real Behavior?

### Mutation A — Remove the Optional Capability Branch

In `LegacyGreetingService.greeting(...)`, temporarily change:

```diff
- if (directory instanceof CorrelationCarrier correlation) {
-     return "[" + correlation.correlationId() + "] " + greeting;
- }
  return greeting;
```

The `usesAdditionalInterfaceOnSameMock` test must **FAIL** because the output lacks `[REQ-17]`. A test that only asserts `directory instanceof CorrelationCarrier` will **still PASS**, proving it does not protect SUT logic.

### Mutation B — Use the Wrong Correlation ID

```diff
- return "[" + correlation.correlationId() + "] " + greeting;
+ return "[FIXED]" + greeting;
```

The result assertion must FAIL; `verify(correlation).correlationId()` also catches the missing call. Use stubbed data distinctive enough to spot discrepancies rather than default strings.

### Mutation C — Skip Customer Lookup

```diff
- String name = directory.displayName(customerId);
+ String name = "An";
```

If the test only uses ID `"u-7"` and hardcoded `"An"`, the result assertion might accidentally keep PASSING. Add tests with different IDs/names or verify at the boundary when looking up the exact ID is truly part of the contract; do not assume every helper needs verification.

After each mutation, **restore the correct code**. The goal of mutation is evaluating the test's bug-catching ability, not forcing tests to depend on as many implementation details as possible.

## 17. Checklist Before Using `extraInterfaces`

1. **Is there a real reason for one multi-role object?** If the service just needs two collaborators, usually use two separate mocks.
2. **Are primary type and additional interfaces compatible?** Check final, sealed, method signatures, and mock maker.
3. **Does the test need casting?** Ensure casts rely on controlled runtime type/configuration; avoid blind casts in production.
4. **Is stubbing clear enough?** Which method belongs to which interface, what values does the test need, are there unused stubs?
5. **Are you keeping the SUT real?** Mock dependencies, not the business code under test.
6. **Are you accounting for shared interaction history?** A multi-interface mock is still one mock; do not `reset`/`verifyNoMoreInteractions` indiscriminately.
7. **Could a small fake replace lots of stubs?** Useful when stateful behavior is needed.
8. **Can explicit interfaces/adapters be separated in production?** Prefer testable design over complex mocking configuration.
9. **Are there Java/JVM constraints?** Classloaders, sealed types, module access, final types/mock makers may impose limits.
10. **What contract does the test assert?** Outputs, exceptions, and key interactions, not just `instanceof` types.

## 18. Self-Check Knowledge Quiz

**Question 1.** Does `extraInterfaces(CorrelationCarrier.class)` allow variable `CustomerDirectory directory` to call `directory.correlationId()` directly?

**Answer:** No. The variable's declared type is still `CustomerDirectory`. The runtime object supports `CorrelationCarrier`, so you must cast or view the object via a reference of the secondary interface.

**Question 2.** When casting `CorrelationCarrier trace = (CorrelationCarrier) directory`, does Mockito create a second mock?

**Answer:** No. Both variables point to the same mock object, sharing stubbing and interaction history.

**Question 3.** When a mock has an additional interface, are default methods or real business logic of that interface automatically implemented?

**Answer:** Do not assume so. The mock still uses its configured default answer/stubbing; adding interfaces mainly adds **type compatibility**.

**Question 4.** Is combining two interfaces `String status()` and `int status()` on the same object always valid?

**Answer:** No. They share the same parameter signature with incompatible return types. A Java class cannot implement both normally; creating such a combined mock may fail.

**Question 5.** Since Mockito 5 can mock final classes, will `mock(FinalClient.class, withSettings().extraInterfaces(Extra.class))` always work?

**Answer:** No. Mocking final types does not generally guarantee support for adding interfaces; capability depends on the MockMaker and class-generation/transformation constraints.

**Question 6.** When a service has two constructor parameters `Repository` and `AuditPort`, do we need `extraInterfaces` to mock both?

**Answer:** Usually no. Create two separate mocks and inject them explicitly; it is easier to read and avoids coupling to a multi-role test double.

**Question 7.** Can `verifyNoInteractions(directory)` PASS if only `((CorrelationCarrier) directory).correlationId()` was called beforehand?

**Answer:** No. Because that is still a call on the same mock. `verifyNoInteractions` does not look only at methods of the `directory` variable's type.

**Question 8.** When is using a multi-interface mock most reasonable?

**Answer:** When legacy code or a real contract requires **the same object** to hold two or more roles, and the test must verify that capability/identity branch. For new designs with two independent dependencies, prefer separate interfaces and separate mocks.

### Key Takeaways

- `withSettings().extraInterfaces(...)` adds **interfaces to a mock instance at runtime**, without changing the static type of Java variables.
- You can stub/verify across multiple interfaces, yet **there is still only one mock**, one identity, and a shared interaction history.
- `@Mock(extraInterfaces = {...})` is the annotation variant; it does not automatically create Spring beans, mock statics, or mock constructors.
- Adding interfaces **does not generate real behavior**, does not bypass Java type constraints, and does not guarantee support for final/sealed/incompatible-signature combinations.
- Use this feature when a **multi-role contract is genuinely needed**, especially in legacy code; for new code, prefer **constructor injection, two independent mocks, or explicit adapters/fakes**.
- Keep the SUT real, assert outcomes, and verify interactions **just enough**, avoiding tests that break on every refactor.