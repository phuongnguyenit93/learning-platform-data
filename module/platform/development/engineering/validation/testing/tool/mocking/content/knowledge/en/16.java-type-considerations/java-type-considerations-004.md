# `final` Methods, `final` Classes, and `MockMaker` Capabilities

## Learning Objectives

When writing Java unit tests with Mockito, you may encounter a dependency in a third-party SDK declared as a `final class`, or a method marked `final`. If you only remember that "Mockito creates subclasses to make mocks," you might conclude those types cannot be mocked. That conclusion **depends on the `MockMaker` in use**: modern Mockito includes an *inline mock maker* capable of mocking many `final` classes and methods, whereas subclass-based mechanisms have different limitations.

In the **Java Type Considerations** chapter of the test doubles and Mockito module, this lesson helps you:

- Understand accurately how Java's `final` restricts **inheritance and overriding**.
- Distinguish `SUBCLASS`, `INLINE`, and `PROXY` in terms of Mockito `MockMaker` capabilities.
- Know why **Mockito 5 on standard JVMs** can usually mock `final class` and `final method` without modifying production code.
- Write JUnit 5 tests using `@Mock`, stubbing, and `verify` on a `final` dependency.
- Recognize environmental, configuration, or special method situations where mocking still fails.
- Know when to **mock a final dependency directly** and when to introduce an **adapter/interface** for clearer tests less coupled to Mockito internals.

## 1. What Does the `final` Keyword Actually Forbid?

In Java, `final` has different meanings depending on where it appears:

| Declaration | Effect in Java | Relation to Testing |
|---|---|---|
| `final class` | Cannot declare a subclass with `extends` | A subclass-based mock maker cannot subclass this type |
| `final` on an instance method | Subclasses cannot **override** that method | An override-based mock maker cannot intercept calls to that method |
| `final` on a variable/parameter | Cannot be reassigned after proper initialization | Does **not** mean the referenced object is immutable or unmockable |
| `static final` on a constant | Field cannot be reassigned after initialization, typically for constants | Not equivalent to an instance `final` method; mocking static methods is a separate topic |

Example:

```java
final class ClosedClient {
    String load(String id) {
        return "REAL-" + id;
    }
}

class OpenClient {
    final String load(String id) {
        return "REAL-" + id;
    }
}

// Invalid: ClosedClient does not allow inheritance.
// class Child extends ClosedClient {}

// Invalid: load(...) in OpenClient is final.
// class Child extends OpenClient {
//     @Override String load(String id) { return "TEST"; }
// }
```

These are **Java language rules**. Mockito does not make `extends ClosedClient` valid, nor does it let Java source code override a `final` method. Instead, certain `MockMaker`s use other techniques to intercept calls at runtime.

> Do not confuse `final` with `private`: a `private` method cannot be overridden and is not an extension point for Mockito to stub directly in normal usage. Being able to mock a `final` method **does not mean** you can mock every `private` method.

## 2. Where Does `MockMaker` Sit in Mockito?

`MockMaker` is an **internal SPI extension point** in Mockito responsible for creating mocks and supporting call interception and observation. How mocks are realized varies by engine.

```mermaid
flowchart TD
    T["JUnit 5 test: mock(Client.class) / @Mock"] --> M["Mockito"]
    M --> C{"Selected MockMaker"}
    C --> S["SUBCLASS: generates subclass / overrides"]
    C --> I["INLINE: instrumentation, runtime bytecode interception"]
    C --> P["PROXY: Java dynamic proxy for interfaces"]
    S --> L["Limited on final classes / final methods"]
    I --> F["Can support many final classes / final methods"]
    P --> A["Suitable only for interfaces, not final classes"]
```

Commonly referenced `MockMaker`s:

| `MockMaker` | Approach | Capability with `final` |
|---|---|---|
| **SUBCLASS** | Generates a subclass and overrides overridable methods | **Cannot** directly mock a `final class`; cannot stub/verify a `final method` like normal overridden methods |
| **INLINE** | Uses JVM instrumentation to intercept calls at runtime | **Can** mock many `final class` and `final method` types; depends on JVM, bytecode, method kind, and configuration |
| **PROXY** | Relies on Java proxies for interfaces | Used for interfaces; **cannot** mock a concrete `final class` |

### Important Note About Versions

- In older Mockito versions, a subclass-based mock maker was common; `final` support required enabling the inline mock maker.
- **Starting with Mockito 5**, `INLINE` is the default mock maker on standard Java JVMs. As a result, many `@Mock SomeFinalClass` cases work out of the box when a project uses modern Mockito dependencies and an environment supporting instrumentation.
- **Which `MockMaker` a project uses** cannot be deduced from `@Mock` syntax alone. Check versions, plugin configuration, runtime, and test dependencies that might select another mock maker.

Examples are written for **Java 17+, JUnit Jupiter, and Mockito 5 on a JVM supporting inline mocking**. This lesson does not assume every environment (Android, native image, restricted JVM sandboxes, etc.) has identical instrumentation capabilities.

## 3. Example of a `final class` With a `final method`: Mockable With INLINE

Suppose a shipping SDK provides a non-inheritable client:

```java
final class RemoteShippingClient {
    final long feeFor(String zone) {
        // Simulates code that must not run in unit tests.
        throw new IllegalStateException("Real remote shipping must not run");
    }
}
```

A service computes the total cost by calling that client:

```java
import java.util.Objects;

final class ShippingQuoteService {
    private final RemoteShippingClient remote;

    ShippingQuoteService(RemoteShippingClient remote) {
        this.remote = Objects.requireNonNull(remote);
    }

    long total(String zone, long subtotal) {
        if (zone == null || zone.isBlank() || subtotal < 0) {
            throw new IllegalArgumentException("Invalid shipping request");
        }
        long shippingFee = remote.feeFor(zone);
        return Math.addExact(subtotal, shippingFee);
    }
}
```

**Unit test using JUnit 5 and Mockito:**

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ShippingQuoteServiceTest {
    @Mock RemoteShippingClient remote;

    @Test
    void usesStubbedFinalMethodToCalculateQuote() {
        // Given: a mock of a final class and final method.
        when(remote.feeFor("REMOTE")).thenReturn(15_000L);
        ShippingQuoteService service = new ShippingQuoteService(remote);

        // When: the real SUT executes business logic.
        long total = service.total("REMOTE", 100_000L);

        // Then: outcome and boundary interaction.
        assertEquals(115_000L, total);
        verify(remote).feeFor("REMOTE");
    }

    @Test
    void rejectsInvalidRequestBeforeCallingRemoteClient() {
        ShippingQuoteService service = new ShippingQuoteService(remote);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.total(" ", 100_000L)
        );
        verifyNoInteractions(remote);
    }
}
```

In an environment where the inline mock maker supports this type, `when(remote.feeFor(...))` **does not run the real implementation**, so `"Real remote shipping must not run"` is not thrown. Mockito returns the stubbed response and records the invocation for `verify`.

Conversely, with a subclass-only mock maker, Mockito cannot mock `RemoteShippingClient` because the class is `final`. With a **non-final class having a `final` method**, a subclass mock maker can create a mock object for the class yet **cannot reliably intercept the final method** via overriding. That can cause real code to run unexpectedly.

**Key point:** the test must invoke the **real `ShippingQuoteService`**. If you mock `ShippingQuoteService` itself, you are no longer testing the sum calculation. `remote` is the dependency to isolate; `ShippingQuoteService` is the SUT.

## 4. A `final` Method Inside a Non-`final` Class

A class does not have to be `final` as a whole to hit restrictions. Consider:

```java
class LegacyRateProvider {
    final int baseRatePercent() {
        return 10;
    }

    int totalWithRate(int amount) {
        return amount + amount * baseRatePercent() / 100;
    }
}
```

If you want to **keep `totalWithRate(...)` logic real** while overriding the result of `baseRatePercent()`, you can use a Mockito spy when the inline mock maker supports intercepting final methods:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;

import org.junit.jupiter.api.Test;

class LegacyRateProviderTest {
    @Test
    void stubsFinalMethodOnSpyWhenInlineMockingIsSupported() {
        LegacyRateProvider provider = spy(new LegacyRateProvider());
        doReturn(20).when(provider).baseRatePercent();

        assertEquals(120, provider.totalWithRate(100));
    }
}
```

**Why use `doReturn(...).when(spy)...`?** `when(spy.baseRatePercent()).thenReturn(20)` can **invoke the real method during stub setup**. With legacy code that performs I/O or throws exceptions, that can trigger unwanted side effects. `doReturn` avoids calling the real method during stubbing, while other unstubbed methods on the spy can still run for real.

A spy is only a fallback when **partial mocking** is genuinely needed, such as maintaining legacy code. For new designs, extracting rate retrieval into an interface and injecting it into the calculator usually yields simpler, more stable tests.

## 5. Why Can One Project Mock `final` While Another Cannot?

A test running on older Mockito, a JVM that restricts attach/instrumentation, or a different mock maker may report an error like:

```text
Cannot mock/spy class ... (final class)
```

Or an initialization error related to the **inline Byte Buddy mock maker** / instrumentation. The two errors do not necessarily share the same cause:

| Symptom | What to Check | Resolution |
|---|---|---|
| Reports cannot mock because class is final | Using `SUBCLASS`, older Mockito, or another mock maker config | Confirm version and mock maker; consider `INLINE` if the environment allows |
| Inline mock maker fails to initialize | JVM lacks or restricts instrumentation/agent mechanisms | Check Java environment and agent setup guidance for your Mockito version |
| Test passes on desktop JVM but fails on Android | Different mock maker/runtime capabilities | Use test doubles via interfaces/adapters; choose a framework supporting the target platform |
| Can mock the final class, but cannot mock a special method | Limits on `native`, `private`, or other method kinds | Design seams at appropriate public APIs; do not assume every method is mockable |
| Mock runs, yet returns `0`/`null` unexpectedly | Wrong method/overload or arguments stubbed | Check stubbing, argument matchers, assertions, and `verify` |

### Mock Makers and Plugin Configuration

Mockito supports plugin selection via a resource named:

```text
mockito-extensions/org.mockito.plugins.MockMaker
```

In supported configurations, the resource contents can select, for example:

```text
mock-maker-inline
```

or:

```text
mock-maker-subclass
```

These are **configuration identifier examples**, not a requirement to create this resource in every project. On **Mockito 5 / standard JVMs**, inline is already the default, so adding configuration to re-enable it is usually unnecessary. When troubleshooting errors, avoid creating overlapping extension resources or copying outdated instructions about the `mockito-inline` artifact without checking the version in use.

Some Mockito versions also allow choosing a `MockMaker` per mock via `MockSettings`; this is helpful for compatibility checks, though **it does not give SUBCLASS the capabilities of INLINE**. Consult your project's Mockito version documentation before using specialized configuration APIs.

### Agent Issues on Newer JDKs

INLINE relies on instrumentation, typically via a Java agent / Byte Buddy. On some newer JDKs, **dynamic agent attachment** may emit warnings or face configuration restrictions; consequently, inline mock maker initialization may require adjusting how the agent is supplied according to current Mockito and JVM guidance.

Do not remove `final` from production code simply because tests encounter an environment error. First identify the **mock maker**, JDK, and how the test runner launches the JVM. Adjusting JVM flags, test dependencies, or CI environments is a project-level engineering choice, not an inherent part of `@Mock`.

## 6. `final` Does Not Mean Mocking Everything Is a Good Idea

Being able to mock a type does not mean that type **should** be mocked.

```java
record Money(long cents, String currency) {}
```

A `record` is a **final** class by design. Inline Mockito can mock eligible final types, yet `Money` is a **value object**: instead of writing `@Mock Money money`, instantiate a real value:

```java
Money amount = new Money(100_000L, "VND");
```

Benefits: tests exercise real `equals`, accessors, validation, and value object invariants, instead of error-prone stubbing of every accessor. An unstubbed `Money` mock can return `0` or `null`, causing tests to pass or fail for reasons unrelated to the goal.

| Type Used | Usually Reasonable Choice | Why? |
|---|---|---|
| Final SDK client calling network/external systems | `@Mock` if inline is supported, or mock an adapter interface | Isolates side effects |
| Record / value object `Money`, `OrderId` | **Real object** | Stable data; no need to simulate behavior |
| Final domain service containing logic to test | **Real object** | Usually the SUT; mocking it skips the logic |
| Final utility with pure functions | **Call real functions** | Output assertions are clearer than interaction verification |
| Legacy class without decoupled dependencies | Intentional `@Spy`, if needed and supported by environment | Preserves part of real logic; improve design long-term |

`static` methods, constructors, `equals`/`hashCode`, `native` methods, and bytecode-specific constructs each have **their own rules and limits**; being able to mock a `final` instance method does not imply all advanced mocking techniques apply everywhere. In unit test modules, prefer understandable dependency boundaries over trying to intercept every piece of code.

## 7. Design Alternative: Adapter/Interface Instead of Mocking a Final Client

If code uses a `final` SDK and you want tests less coupled to Byte Buddy, you can place an **application-owned interface** at the boundary.

```java
interface ShippingRates {
    long feeFor(String zone);
}

final class RemoteShippingAdapter implements ShippingRates {
    private final RemoteShippingClient client;

    RemoteShippingAdapter(RemoteShippingClient client) {
        this.client = client;
    }

    @Override
    public long feeFor(String zone) {
        return client.feeFor(zone);
    }
}
```

The service accepts the interface:

```java
final class PortableShippingQuoteService {
    private final ShippingRates rates;

    PortableShippingQuoteService(ShippingRates rates) {
        this.rates = rates;
    }

    long total(String zone, long subtotal) {
        if (zone == null || zone.isBlank() || subtotal < 0) {
            throw new IllegalArgumentException("Invalid shipping request");
        }
        return Math.addExact(subtotal, rates.feeFor(zone));
    }
}
```

Unit tests only need to mock the `ShippingRates` interface:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class PortableShippingQuoteServiceTest {
    @Test
    void calculatesQuoteWithoutMockingFinalSdkClass() {
        ShippingRates rates = mock(ShippingRates.class);
        when(rates.feeFor("REMOTE")).thenReturn(15_000L);
        PortableShippingQuoteService service =
            new PortableShippingQuoteService(rates);

        assertEquals(115_000L, service.total("REMOTE", 100_000L));
        verify(rates).feeFor("REMOTE");
    }
}
```

**Trade-off:** the adapter approach adds an extra interface/class and requires production wiring, but in return the SUT does not depend directly on the SDK's final class. Service-level tests do not need to mock `final` classes either, improving portability across platforms.

An adapter does not by itself prove the SDK client works correctly: add separate tests for `RemoteShippingAdapter`, such as contract or integration tests against the real SDK or a test environment. Introduce abstractions only when they form a **meaningful business/technical boundary**, not mechanically wrapping every `final class`.

## 8. Common Misconceptions

**"Mockito cannot mock `final` at all."** False in many modern setups. The inline mock maker allows mocking many final classes and methods.

**"Using Mockito 5 guarantees every `final class` on every JVM can be mocked."** Inaccurate. Capabilities still depend on mock maker configuration, JVM/agent, platform, and the kind of element being mocked.

**"Mocking a final class means running its real logic and recording the results."** No. A regular **mock** skips real logic for unconfigured methods and returns default values; a **spy** is what executes real behavior by default.

**"If final classes can be mocked, we should mock the SUT itself."** No. If the SUT contains the formula under test, run the real SUT and mock dependencies that cause side effects.

**"Removing `final` in production code is the best fix when a test fails."** Not necessarily. First check the environment, mock maker, and the option of using an interface/adapter.

**"Verifying all final methods makes a good test."** `verify` only proves interactions. Protect **business outcomes** first, then verify only interactions belonging to the contract; otherwise tests break easily on refactoring.

## 9. Practical Diagnostic Workflow

When a unit test hits trouble with a `final` type, follow this order:

1. **Identify exactly what is being mocked.** Is it an I/O dependency to isolate, or a SUT/value object that should be real?
2. **Read the Java signature.** Is it a `final class`, an instance `final` method, `static`, `native`, or `private`? Different cases do not share one solution.
3. **Determine the Mockito version and active mock maker.** Pay special attention to `SUBCLASS` vs. `INLINE`.
4. **Check the test execution platform.** Desktop/server JVMs, Android, native images, and agent policies can differ.
5. **Create a small isolated probe for one dependency.** Stub a public method with a clear return value; if it fails, read the root cause in the exception rather than modifying the SUT.
6. **Pick a design with appropriate cost.** Use inline to mock the client directly if valid, or wrap behind an interface/adapter if portability and decoupling matter.
7. **Once mocking works, verify actual business behavior.** Stubbing is preparation; assertions and selective verification evaluate the SUT's behavior.

One way to test whether a test truly protects the formula is to temporarily replace `return Math.addExact(subtotal, shippingFee)` with `return subtotal;`. The test `usesStubbedFinalMethodToCalculateQuote` must FAIL because it expects `115_000L` and receives `100_000L`. Then restore the correct code. That checks **assertion quality**, not the `MockMaker` version.

## 10. Knowledge Self-Check

**Question 1.** Can `final class RemoteShippingClient` be extended with `class Child extends RemoteShippingClient`?

**Answer:** No. Java forbids inheriting from a final class in source code; INLINE mocking capability does not alter that `extends` rule.

**Question 2.** Why cannot `SUBCLASS` handle a `final method` like regular methods?

**Answer:** Because Java forbids overriding a final method. SUBCLASS relies on subclass generation and overriding, whereas INLINE uses instrumentation to intercept calls in supported cases.

**Question 3.** Which default mock maker does Mockito 5 typically use on standard JVMs?

**Answer:** INLINE. Still, pay attention to plugins/configuration, JVM, and specific runtime constraints.

**Question 4.** A test with `@Mock RemoteShippingClient remote` passes; does that prove the real client successfully made a network call?

**Answer:** Not yet. Mockito only simulates responses and records interactions. Separate integration tests for the adapter/client are needed to verify real I/O.

**Question 5.** Should you create `@Mock Money money` for a pure value record just because records are final?

**Answer:** Usually no. Instantiate a real `new Money(...)` because it is data; an unstubbed mock can return defaults and hide bugs.

**Question 6.** When is an interface/adapter preferable to mocking a final SDK client directly?

**Answer:** When the project needs to swap SDKs easily, enforce clear boundaries, run across varying mock maker environments, or avoid coupling unit tests to instrumentation mechanisms. Adapters add code overhead, so have a concrete design reason.

### Key Takeaways

- `final class` prevents **inheritance**; `final method` prevents **overriding**, though neither rules out all runtime mocking capabilities.
- `SUBCLASS` is limited by `final`; modern Mockito's `INLINE` can mock many final classes/methods on JVMs supporting instrumentation.
- **Mockito 5** typically uses inline by default; specific environments, plugins, and JDKs can still impose limits or require different configuration.
- Even when a final class can be mocked, **keep the SUT real**, stub external dependencies, and assert business outcomes.
- `@Spy` executes real logic by default; when stubbing a spy, consider `doReturn(...).when(spy)...` to avoid running real code during setup.
- Mocking value objects is unnecessary in most cases; an interface/adapter is a helpful option when reducing dependence on a final SDK.
- The goal is not "being able to mock everything," but **tests that are meaningful, deterministic, and resilient to refactoring**.
