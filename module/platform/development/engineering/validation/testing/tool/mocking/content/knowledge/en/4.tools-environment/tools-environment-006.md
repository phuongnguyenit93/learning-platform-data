# Distinguishing Subclass and Inline Mechanisms in the Context of Mocking

When writing Java unit tests with Mockito, we usually start with `mock(SomeDependency.class)` or `@Mock`. The syntax looks almost identical, yet **how Mockito creates and controls the mock** can differ depending on the selected mechanism (*mock maker*). The two most important mechanisms to understand are **subclass** and **inline**.

This difference directly affects the ability to mock `final` classes, `final` methods, `static` calls, and constructors; it also explains why a test suite that runs smoothly on one JVM can encounter configuration errors on another. Understanding the mechanisms helps us choose a suitable testing environment without abusing approaches that reach deeply into bytecode.

> **Scope:** This lesson covers mock creation mechanisms in Mockito/Byte Buddy, not the `inline` keyword in other languages. Regardless of the mechanism used, the goal remains **running the real logic under test, isolating dependencies with side effects, and verifying just enough interactions**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain how the subclass mock maker creates a subclass to intercept method calls.
2. Explain how the inline mock maker uses JVM instrumentation to transform bytecode and why it supports `final`.
3. Compare the capabilities and limitations of both mechanisms across classes, methods, static calls, and constructors.
4. Identify the default mechanism by Mockito release line and know how to choose the appropriate one.
5. Recognize Java agent/Byte Buddy issues in test environments, especially on JDK 21 and later.
6. Choose designs with clear boundaries before reaching for static mocking or constructor mocking to test legacy code.

## 2. Where does the mock maker sit inside a unit test?

A **test double** is a replacement object used during testing, taking the role of a stub, mock, fake, or spy. A **mock maker** is the technical mechanism Mockito uses to create and operate a mock object. The two concepts belong to different levels:

- `when(gateway.load()).thenReturn(value)` is **stubbing**: deciding a dependency's response.
- `verify(gateway).send(command)` is **verification**: checking that a critical interaction occurred.
- **Subclass/inline** determines **how Mockito can intercept those calls**; neither changes the business meaning of assertions.

```mermaid
flowchart TD
    T["JUnit test: mock(), when(), verify()"] --> M["Mockito: MockMaker"]
    M --> S["Subclass maker"]
    M --> I["Inline maker"]
    S --> SC["Generates subclass and overrides methods"]
    I --> BC["Instrumentation / bytecode transformation"]
    SC --> R["Mock records calls and returns responses"]
    BC --> R
```

In both cases, when production code calls a method controlled by Mockito, the mock can return stubbed values, throw exceptions, or record calls for later verification. The difference lies in **which kinds of methods/classes the mechanism can intercept**.

## 3. Subclass mock maker: generating subclasses and overriding

With the subclass approach, Mockito (via a code-generation engine such as Byte Buddy) generates a new type extending the target type. Overridable methods are replaced with implementations that delegate calls to Mockito's mock handler.

Conceptual example:

```java
class PriceGateway {
    long priceOf(String sku) {
        return 100L;
    }
}

// Purely illustrative of the idea, not actual code emitted by Mockito.
class GeneratedPriceGatewayMock extends PriceGateway {
    @Override
    long priceOf(String sku) {
        // Mockito records the call and returns stubbed data.
        return 250L;
    }
}
```

Because it relies on inheritance and overriding, subclassing has two natural Java limitations:

1. You cannot extend a **`final` class**, so a mock of that class cannot be created via subclassing.
2. You cannot override a **`final` method**, so it cannot be stubbed/verified through standard overriding, even if its enclosing class is not `final`.

A `static` method is not an overridable instance method; a constructor is also not an inherited method in that sense. Consequently, **the subclass maker does not provide scoped static mocking or constructor mocking** like the corresponding inline APIs.

Subclass still meets standard needs very well: mocking interfaces, mocking non-`final` classes, stubbing dependency responses, and verifying calls to overridable methods. When an environment does not support instrumentation and all dependencies to mock fall into this category, subclass can be a practical choice.

## 4. Inline mock maker: modifying bytecode via JVM instrumentation

The **inline mock maker** uses the JVM's **instrumentation** capability to transform the bytecode of classes/methods and attach Mockito's call-handling mechanism. Because it does not rely solely on creating a subclass and overriding, inline can mock both `final` classes and `final` methods.

In practice, Mockito inline may combine instrumentation **with subclassing in certain scenarios**. Therefore, you should not interpret the name “inline” strictly as “never creates a subclass”; the decisive point is that it can instrument the original type's code to intercept calls that Java does not allow overriding normally.

Inline also provides extended APIs to intercept **static methods** and **constructor calls** within a bounded test scope. These capabilities are very helpful for third-party libraries or hard-to-change legacy code, though they generally carry higher maintenance cost and risk than injecting an interface normally.

In return, inline depends on JVM instrumentation/Java agent capabilities, so test environment configuration requires attention. It also **does not support every case**: for instance, `native` methods have no Java bytecode to instrument normally; certain JDK types/methods and advanced mock configurations carry specific limitations.

## 5. Comparison table: subclass vs. inline

| Aspect | Subclass mock maker | Inline mock maker |
| --- | --- | --- |
| Primary mechanism | Generates a subclass, overrides overridable methods | Instruments/retransforms bytecode; may combine with subclassing |
| Mock interfaces | Yes | Yes |
| Mock regular, non-`final` classes | Yes | Yes |
| Mock **`final` classes** | No | Yes, if the type/JVM is supported |
| Stub/verify **`final` methods** | Not via overriding | Yes, within supported scope |
| Mock `static` methods via `mockStatic` | No | Yes, within a test scope |
| Mock `new` calls via `mockConstruction` | No | Yes, within a test scope |
| Depends on Java instrumentation/agent | Not required for normal overriding | Yes |
| Agent-restricted JVM environments | Often smoother if target types are non-`final` | May require extra setup or be unavailable |
| Risk of coupling tests to implementation | Present if verifying too granularly | Increases if static/constructor mocking is overused |

Note: this table summarizes **Mockito's standard mechanisms**, not a guarantee that every JDK class or native library can be mocked. You must factor in the Mockito, Byte Buddy, and JDK versions and how tests are executed.

### Default history by version

- In Mockito releases **prior to 5**, subclass was the default mechanism in standard setups; inline was enabled via configuration or the matching artifact in supported releases.
- Starting with **Mockito 5.0**, **inline became the default mock maker**. For Mockito 5 projects running on compatible JVMs, you typically do not need to add a `mockito-inline` dependency just to mock `final` classes.
- Some projects still explicitly select subclass when only mocking interfaces/non-`final` classes and wanting to avoid instrumentation requirements. Before changing settings, check the active version and mock maker.

Upgrading Mockito does not automatically make legacy APIs better designed. Being able to mock additional constructs is a helper tool, not a reason to skip interfaces and dependency injection.

## 6. Example: why subclass cannot mock a `final` class

Consider the following Java 17+ code. `ExchangeRateClient` represents a dependency calling an external exchange-rate service; method bodies are simplified to keep focus on the lesson:

```java
final class ExchangeRateClient {
    final long vndPerUsd() {
        // In production, this could call a real HTTP API.
        return 25_000L;
    }
}

final class PriceConverter {
    private final ExchangeRateClient rates;

    PriceConverter(ExchangeRateClient rates) {
        this.rates = rates;
    }

    long convertUsdToVnd(long amountUsd) {
        if (amountUsd < 0) {
            throw new IllegalArgumentException("Amount must not be negative");
        }
        return Math.multiplyExact(amountUsd, rates.vndPerUsd());
    }
}
```

With Mockito 5 using its default inline configuration, we can mock the `final` dependency and test the conversion logic:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class PriceConverterTest {
    @Mock
    ExchangeRateClient rates;

    @Test
    void convertsUsingStubbedExchangeRate() {
        when(rates.vndPerUsd()).thenReturn(25_500L);
        PriceConverter converter = new PriceConverter(rates);

        long actual = converter.convertUsdToVnd(2);

        assertEquals(51_000L, actual);
        verify(rates).vndPerUsd();
    }

    @Test
    void rejectsNegativeAmountBeforeCallingExchangeRate() {
        PriceConverter converter = new PriceConverter(rates);

        assertThrows(
            IllegalArgumentException.class,
            () -> converter.convertUsdToVnd(-2)
        );
        verifyNoInteractions(rates);
    }
}
```

**What changes if subclass is chosen?** Creating `@Mock ExchangeRateClient` will fail because the class is `final`. This is a **mock creation mechanism limitation**, not a bug in `PriceConverter`'s calculation. Similarly, if the class were non-`final` but `vndPerUsd()` were a `final` method, subclass could not intercept that method via overriding.

The long-term design solution is usually introducing a service-focused interface at the I/O boundary:

```java
interface ExchangeRateProvider {
    long vndPerUsd();
}

final class HttpExchangeRateClient implements ExchangeRateProvider {
    @Override
    public long vndPerUsd() {
        // Call the real exchange-rate API in the production adapter.
        return 25_000L;
    }
}

// PriceConverter accepts ExchangeRateProvider via its constructor.
// In unit tests: ExchangeRateProvider rates = mock(ExchangeRateProvider.class);
```

A mock of `ExchangeRateProvider` is an interface mock and can be created by both subclass and inline. This design keeps tests independent of whether the real adapter is `final`. Still, if the dependency belongs to an unmodifiable third-party library, inline is a pragmatic solution.

## 7. Static mocking: an extended capability of inline

Mocking `static` calls is a case subclass cannot solve via overriding. Mockito provides `mockStatic(...)` to stub and verify static calls **within the current scope**.

Illustrative example:

```java
import java.util.UUID;

final class OrderIds {
    static String next() {
        return UUID.randomUUID().toString();
    }
}

final class BookingService {
    String createBookingId() {
        return "B-" + OrderIds.next();
    }
}
```

Unit test using `MockedStatic`:

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

class BookingServiceTest {
    @Test
    void generatesIdUsingControlledValue() {
        try (MockedStatic<OrderIds> ids = mockStatic(OrderIds.class)) {
            ids.when(OrderIds::next).thenReturn("TEST-42");

            assertEquals("B-TEST-42",
                    new BookingService().createBookingId());
            ids.verify(OrderIds::next);
        }
    }
}
```

`MockedStatic` must be **closed with `try-with-resources`**. Mockito scopes static mocks to the current thread; do not assume a static mock on one thread automatically applies to work dispatched to another thread. Closing the scope restores the normal behavior of the static call.

If you constantly have to mock `OrderIds.next()`, a more testable design might be injecting a `Supplier<String>` or `OrderIdGenerator`. The test then passes a fixed generator without altering static method bytecode.

**Not every static method should be mocked.** Pure functions like `Math.max(...)` can run as-is; identity/date-time operations can be designed as controllable dependencies. Only choose static mocking when it resolves a real constraint, especially when dealing with legacy code.

## 8. Constructor mocking: intercepting `new` calls

With inline, `mockConstruction(...)` lets you intercept object creation for a class within a scope. The following example illustrates a legacy service instantiating its own gateway:

```java
class LegacyTransport {
    String readStatus() {
        return "LIVE";
    }
}

final class LegacyStatusService {
    String load() {
        return new LegacyTransport().readStatus();
    }
}
```

In the test:

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.when;

class LegacyStatusServiceTest {
    @Test
    void overridesResultFromInternallyCreatedDependency() {
        try (MockedConstruction<LegacyTransport> mocked =
                mockConstruction(
                    LegacyTransport.class,
                    (mock, context) ->
                        when(mock.readStatus()).thenReturn("READY")
                )) {
            assertEquals("READY", new LegacyStatusService().load());
            assertEquals(1, mocked.constructed().size());
        }
    }
}
```

This is a useful technique when legacy code cannot be changed right away, but the test now depends on the detail “the service calls `new LegacyTransport()`.” If you refactor the service to receive the gateway via constructor, the constructor-mocking test will have to change even though business behavior did not. **Constructor injection is usually the more maintainable long-term direction**.

## 9. How to choose or configure a mock maker

### 9.1. Selecting the default via Mockito configuration

In Mockito versions supporting this mechanism, you can specify the mock maker through a resource at the relative path:

```text
src/test/resources/mockito-extensions/org.mockito.plugins.MockMaker
```

The file contains **one line**, choosing **one** value:

```text
mock-maker-subclass
```

Or:

```text
mock-maker-inline
```

This is a **configuration illustration**, not a request to create both files. A project should pick a clear default mock maker; note that other test dependencies might also ship a `mockito-extensions` resource and cause classpath contention. In Mockito 5, inline is already the default, so you generally do not need a resource file to re-enable it.

### 9.2. Selecting for a specific mock

Mockito also provides constants `MockMakers.INLINE`, `MockMakers.SUBCLASS`, and `MockMakers.PROXY` (proxy only supports interfaces). When necessary, you can specify the mechanism for one mock instance:

```java
import org.mockito.MockMakers;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

ExchangeRateProvider rates = mock(
        ExchangeRateProvider.class,
        withSettings().mockMaker(MockMakers.SUBCLASS)
);
```

This example is only valid because `ExchangeRateProvider` is an interface. Choosing `MockMakers.SUBCLASS` does **not** make a `final` class mockable. Selecting per-mock also does not automatically change the mechanism used by `mockStatic` or `mockConstruction`.

### 9.3. Versions and dependencies

When configuring JUnit 5, `mockito-core` provides the mocking engine; `mockito-junit-jupiter` provides `@ExtendWith(MockitoExtension.class)`. Ensure versions are compatible, especially with Byte Buddy and the JVM. If your project uses Mockito 5, do not mechanically follow old guides telling you to install `mockito-inline` as in Mockito 2–4.

## 10. Inline and Java agents on modern JDKs

Inline requires JVM **instrumentation** capability. In some environments, Mockito/Byte Buddy can attach an agent dynamically during test execution. However, starting in **JDK 21**, dynamic agent loading is tightened and may emit warnings; in environments restricting attach, inline initialization can fail.

Common messages may mention `Byte Buddy agent`, `dynamic agent loading`, or errors like `Could not initialize inline Byte Buddy mock maker`. Do not immediately conclude the test code is wrong; check step by step:

1. Which JDK are the tests actually running on, which Mockito version, and which mock maker is active?
2. Does the JVM allow instrumentation/agents? Is it running in an attach-restricted environment or special runtime?
3. Are Byte Buddy, Mockito, and the JDK mutually compatible? Are stale test dependencies conflicting on the classpath?
4. Does the project need inline capabilities? If only mocking interfaces or non-`final` classes, subclass can be selected; if inline is needed, configure the agent at test JVM startup.

### Example attaching the Mockito agent when running Gradle tests

The `build.gradle.kts` (Gradle Kotlin DSL) snippet below assumes JUnit 5 is already configured. **Adjust the version value to match your project's actual dependency set**:

```kotlin
val mockitoVersion = "5.22.0" // Example version; adapt to your project.
val mockitoAgent by configurations.creating

dependencies {
    testImplementation("org.mockito:mockito-junit-jupiter:$mockitoVersion")
    mockitoAgent("org.mockito:mockito-core:$mockitoVersion") {
        isTransitive = false
    }
}

tasks.withType<Test>().configureEach {
    jvmArgs("-javaagent:" + mockitoAgent.asPath)
}
```

The `-javaagent` argument instructs the JVM to load the agent when starting tests, avoiding complete reliance on dynamic attach at runtime. For builds using caching or complex setups, prefer passing the argument via `CommandLineArgumentProvider` per Gradle/Mockito guidance to preserve task portability. The snippet above is meant for understanding the mechanism, not as the sole configuration pattern.

Certain environments like Android or specialized JVMs do not support inline the way standard desktop/server JVMs do. In those environments, use a mock maker and test libraries compatible with the platform, or move tests to a standard JVM when Android runtime APIs are not required.

## 11. Typical errors and how to handle them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Mockito reports it cannot mock a `final class` | Subclass maker is selected or Mockito is too old | Check version/mock maker; consider inline or an interface |
| Stubbing a `final` method has no effect | Subclass mechanism cannot override the method | Select inline if needed and supported by the JVM; prefer refactoring the dependency |
| `mockStatic(...)` or `mockConstruction(...)` fails to run | Not using inline or instrumentation unavailable in the runtime | Check mock maker/agent/JVM and keep scopes bounded |
| Dynamic agent loading warning on JDK 21+ | JVM warns about dynamic agent attachment | Configure `-javaagent` for tests when appropriate |
| Inline maker fails to initialize | JVM disallows attach/instrumentation or incompatible versions | Inspect stack trace; check Mockito/Byte Buddy/JDK and agent configuration |
| Static mock affects other tests or reports already registered | `MockedStatic` scope was not closed or used across threads | Use `try-with-resources` and keep scopes localized |
| Tests turn red after changing object creation | Tests depended on constructor mocking or implementation details | Revisit injection boundaries and test observable behavior |

Do not treat every failure by adding unexplained JVM flags or silencing warnings. Read the stack trace, confirm the test environment's limits, and choose the mechanism that meets actual needs.

## 12. Choosing a mechanism by testing need

Several common scenarios:

| Context | Appropriate approach |
| --- | --- |
| Service calls `PaymentGateway` through an interface | Mock the interface; either subclass or inline works |
| Service depends on a `final` class from an unmodifiable library | Consider inline to stub/verify methods; keep tests at contract level |
| Project only has non-`final` collaborators, and JVM forbids instrumentation | Subclass can suffice |
| Legacy code uses static factories or instantiates HTTP clients with `new` | Inline static/constructor mocking can help test temporarily; refactor to injection when possible |
| Service needs deterministic time | Pass `java.time.Clock` and use `Clock.fixed(...)`; do not default to static-mocking time |
| Need to prove real SQL, HTTP, or SMTP runs properly | Corresponding integration/contract tests; neither mock maker substitutes for this evidence |

**Self-check exercise:** Suppose three tests are needed on Java 17:

1. Stub a `UserRepository` interface to test handling of a non-existent user.
2. Stub a `final class LegacyApiClient` provided by a third-party library.
3. Replace `static String SessionIds.next()` in a session creation test.

Try picking the minimal mechanism for each case. Case (1) works with both subclass and inline; case (2) usually requires inline if no wrapper adapter exists; case (3) needs inline's scoped static mocking if refactoring is not yet feasible. Then ask yourself: **is the test verifying behavior the user observes, or checking an incidental internal call path?**

## 13. Takeaways when practicing Mockito

The subclass mock maker relies on **inheritance and overriding**, fitting interfaces and overridable classes/methods. The inline mock maker relies on **bytecode instrumentation**, adding support for `final`, scoped static mocking, and constructor mocking while requiring a suitable JVM environment. Starting with Mockito 5, inline is the default; on modern JDKs, configuring the Java agent properly can be the deciding factor.

Whichever mechanism is chosen, continue prioritizing **testable design**: dependencies passed via constructor, interfaces at I/O boundaries, purposeful stubbing, restrained verification of business interactions, and integration tests for real connections. The mock maker lets the test run; a clear testing contract keeps the test trustworthy across refactoring.

### References

- [Mockito — official documentation on inline mock maker, static/constructor mocking, and Java agent](https://javadoc.io/static/org.mockito/mockito-core/5.22.0/org.mockito/org/mockito/Mockito.html).
- [Mockito — `MockMakers.INLINE`, `SUBCLASS`, and `PROXY`](https://javadoc.io/static/org.mockito/mockito-core/5.22.0/org.mockito/org/mockito/MockMakers.html).
- [OpenJDK JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451).
