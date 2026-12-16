# MockMaker: Mock Generation Mechanisms and Choosing by Required Capability

> **Tools and Environment — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Mockito enables using *test doubles* to isolate dependencies when writing Java unit tests: configuring responses via stubbing, matching parameters with argument matchers, checking interactions with `verify`, and reading arguments with `ArgumentCaptor`. Yet for a call like `mock(MyType.class)` to work, Mockito also needs a **MockMaker**: the component that decides *how* mock objects are created and their calls intercepted. This lesson helps you choose the right mechanism for the types you need to mock and your test environment, while avoiding overusing mocking power in ways that make tests brittle during refactoring.

## 1. Where does MockMaker sit in Mockito?

**`MockMaker`** is a Mockito SPI (*Service Provider Interface*), represented by `org.mockito.plugins.MockMaker`. It is an infrastructure-level extension used to construct mocks, intercept invocations, and support special operations depending on the implementation. Most unit tests **do not need to implement** this interface manually; developers simply need to know what the active implementation supports.

Consider this test snippet:

```java
PaymentGateway gateway = mock(PaymentGateway.class);
when(gateway.charge("order-1")).thenReturn(true);

boolean charged = gateway.charge("order-1");

assertTrue(charged);
verify(gateway).charge("order-1");
```

From the test's perspective, we see `mock`, `when`, `thenReturn`, and `verify`. Underneath, MockMaker participates in creating an object that can record calls and route them through Mockito. Mockito manages stubbing metadata and invocation history for later verification. **MockMaker is a technical mechanism, not a new kind of test double**.

```mermaid
flowchart TD
    A[JUnit test] --> B[Mockito: mock / spy / when / verify]
    B --> C[Selected MockMaker]
    C --> D[Interface-based proxy]
    C --> E[Subclass generation]
    C --> F[Inline bytecode instrumentation]
    D --> G[Mock object used by SUT]
    E --> G
    F --> G
    G --> H[Invocations and stubbing managed by Mockito]
```

Two layers must be kept separate:

| Layer | Question | Example |
| --- | --- | --- |
| **Test design** | Should this dependency be replaced? Do we need to stub inputs, assert outputs, or verify an effect? | Mock `PaymentGateway` and check that payment is only called for valid orders. |
| **Mock creation mechanism** | Can calls on this class/method be intercepted on the current JVM? | Use the inline maker if mocking a `final` class or static method is genuinely needed. |

Changing the MockMaker may allow Mockito to mock a previously restricted class, but **it does not make a test better by itself**: overusing `verify` on internal calls still produces fragile tests regardless of which maker is active.

## 2. Three mechanisms to know: proxy, subclass, and inline

Mockito offers mechanisms with different capabilities. In Mockito versions that support the corresponding constants, you can reference them via `org.mockito.MockMakers.PROXY`, `SUBCLASS`, and `INLINE`.

| MockMaker | High-level mechanism | Best suited when | Main limitations |
| --- | --- | --- | --- |
| **PROXY** (`mock-maker-proxy`) | Uses Java proxies for **interfaces**; forwards calls through an invocation handler. | Interface-based design where avoiding class bytecode generation/modification is desired. | Cannot directly mock concrete classes, even non-`final` ones. |
| **SUBCLASS** (`mock-maker-subclass`) | Generates a subclass of the target type and overrides overridable methods to intercept calls. | Primarily mocking interfaces and regular classes; environments unsuitable for inline instrumentation. | Cannot mock `final` classes or `final` methods; does not handle static/construction mocking. |
| **INLINE** (`mock-maker-inline`) | Relies on JVM class instrumentation/redefinition to intercept calls, including cases that cannot be overridden via subclassing. | Needing to mock `final` classes, `final` methods, static methods, or constructor calls in legacy code. | Depends on instrumentation/agent capabilities and restrictions of specific JVMs, JDKs, Android, or runtimes. |

**PROXY** here refers to Mockito's MockMaker implementation for interfaces; it is distinct from the general *mock object* concept in test design. **SUBCLASS** is not synonymous with Java dynamic proxy; it must generate a subtype and only intercepts methods permitted by inheritance. **INLINE** is typically implemented with Byte Buddy and Java instrumentation and carries stricter environment requirements.

### Capability matrix

| Capability | PROXY | SUBCLASS | INLINE |
| --- | :---: | :---: | :---: |
| Mock interfaces | ✓ | ✓ | ✓ |
| Mock non-`final` concrete classes | — | ✓ | ✓ |
| Mock `final` classes | — | — | ✓* |
| Stub/verify `final` methods | — | — | ✓* |
| Mock static methods via `mockStatic` | — | — | ✓* |
| Mock object creation via `mockConstruction` | — | — | ✓* |
| Requires no JVM class instrumentation mechanism | ✓ | ✓ | — |

*The `✓*` mark means **supported when the environment and Mockito version permit**, not a guarantee that every Java type can be mocked. For example, native methods, certain core JDK classes, special class loaders, or environments disallowing instrumentation may still impose limits.*

The matrix helps make decisions at the **technical boundary**. It does not mean you should mock static methods and constructors everywhere simply because inline makes it possible.

## 3. Defaults depend on version and environment

One source of confusion is that Mockito tutorials from different eras describe different default MockMakers.

- In **Mockito 5 on standard JVMs**, the **inline mock maker is the default**. Most projects do not need to add a `mockito-inline` dependency just to mock `final` classes.
- In **older Mockito generations**, the subclass maker was the default; mocking `final`/static members required enabling the inline maker or adding the matching artifact for that generation.
- **Android, restricted JVMs, native images, and custom build environments** may lack the instrumentation capabilities of a standard server JVM. Verify the actual active maker and runtime instead of inferring from API names alone.
- Modules, classpaths, and mismatched Mockito dependency versions can cause a different maker than expected to be selected.

Therefore, whenever reading blog examples or troubleshooting project errors, always ask three questions: **which Mockito version, which JVM is running, and which MockMaker is active?** In particular, an error stating “cannot mock final class” can indicate that the active maker is actually subclass or that inline failed to initialize.

## 4. Choosing by required capability

### Case A: the dependency is an interface

Suppose a service receives `UserDirectory` via its constructor:

```java
interface UserDirectory {
    boolean exists(String email);
}

final class RegistrationService {
    private final UserDirectory directory;

    RegistrationService(UserDirectory directory) {
        this.directory = directory;
    }

    boolean canRegister(String email) {
        return !directory.exists(email);
    }
}
```

The test only needs business-data stubbing and result assertions:

```java
UserDirectory directory = mock(UserDirectory.class);
when(directory.exists("a@example.com")).thenReturn(false);

RegistrationService sut = new RegistrationService(directory);
assertTrue(sut.canRegister("a@example.com"));
```

No static mocking or real class modification is needed. PROXY, SUBCLASS, and INLINE all work; the choice usually follows the project's global setup. If a project intentionally uses the proxy maker for interfaces, there is no reason to switch to inline simply because tests use `when(...)` or `verify(...)`.

### Case B: `final` class or `final` method

In Java, `final` classes cannot be subclassed, and `final` methods cannot be overridden. Consequently, the subclass maker has no interception point; the inline maker can handle many such cases:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

import org.junit.jupiter.api.Test;
import org.mockito.MockMakers;

class FinalTypeMockTest {
    static final class FinalGreetingClient {
        final String greet(String name) {
            return "Hello " + name;
        }
    }

    @Test
    void stubAndVerifyFinalMethod() {
        FinalGreetingClient client = mock(
                FinalGreetingClient.class,
                withSettings().mockMaker(MockMakers.INLINE));

        when(client.greet("Lan")).thenReturn("Xin chào Lan");

        assertEquals("Xin chào Lan", client.greet("Lan"));
        verify(client).greet("Lan");
    }
}
```

This test uses **per-mock maker configuration** via `withSettings().mockMaker(...)`, if your Mockito version provides this API. The goal is explicitly demonstrating inline; on Mockito 5 with a standard JVM, `mock(FinalGreetingClient.class)` already uses inline by default.

If `FinalGreetingClient` is code you own, before choosing to mock a `final` class consider introducing a small interface at the business boundary and injecting it into the SUT. That usually helps tests express a more stable contract. For third-party libraries with unmodifiable `final` APIs, inline can be a practical option.

### Case C: static methods in legacy code

A static call is a hidden dependency when it reads a clock, network, file, or shared state. The inline maker can support `Mockito.mockStatic(...)` to control that call within the test's scope:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class LegacyClock {
    static Instant now() {
        return Instant.now();
    }
}

class ExpiryService {
    Instant expiresAt() {
        return LegacyClock.now().plusSeconds(900);
    }
}

class ExpiryServiceTest {
    @Test
    void fixTimeForLegacyCode() {
        Instant fixed = Instant.parse("2026-01-15T10:00:00Z");

        try (MockedStatic<LegacyClock> clock = mockStatic(LegacyClock.class)) {
            clock.when(LegacyClock::now).thenReturn(fixed);

            assertEquals(fixed.plusSeconds(900),
                    new ExpiryService().expiresAt());
            clock.verify(LegacyClock::now);
        }
    }
}
```

`MockedStatic` is a scoped resource; the `try-with-resources` block guarantees the static mock is closed even if an assertion fails. Mockito's static mocking operates within the registered thread, so do not assume calls dispatched to another thread will also be intercepted. Also avoid attempting to mock core APIs like `System` or `Thread` when Mockito/the JVM warns they are unsupported.

**Better design choice when code can be modified:** inject `java.time.Clock` into `ExpiryService` and test with `Clock.fixed(...)`. Then the test does not need to know whether the business class calls `LegacyClock.now()` or uses another helper.

### Case D: constructors invoked directly in legacy code

When legacy code hardcodes `new ExternalClient()` inside a method, the inline maker can support `mockConstruction(ExternalClient.class)` to intercept objects created within a defined scope. Conceptual example:

```java
try (MockedConstruction<ExternalClient> created =
        mockConstruction(ExternalClient.class,
                (mock, context) -> when(mock.fetch()).thenReturn("ok"))) {

    String result = legacyService.load(); // load() calls new ExternalClient().fetch()
    assertEquals("ok", result);
    assertEquals(1, created.constructed().size());
}
```

The example assumes `ExternalClient` and `legacyService` are existing application components; you must import `org.mockito.MockedConstruction`, `Mockito.mockConstruction`, `Mockito.when`, and JUnit assertions. Constructor mocking should be kept in a tight scope and closed immediately after the test. If you control the production code, injecting `ExternalClient` or a factory via the constructor is simpler and couples the test less to object creation mechanics.

## 5. Configuring MockMaker: default, per-mock, via classpath

Three configuration levels should be distinguished:

| Selection level | Example | Meaning |
| --- | --- | --- |
| **Library/runtime default** | Mockito 5 on standard JVMs typically defaults to inline. | Applies when a test simply calls `mock(Foo.class)` without overriding configuration. |
| **Per-mock setting** | `mock(Foo.class, withSettings().mockMaker(MockMakers.SUBCLASS))` | Specifies the mechanism for **that specific mock**, in versions supporting the API. |
| **Plugin on test classpath** | File `mockito-extensions/org.mockito.plugins.MockMaker` | Selects the implementation across the configuration/plugin scope for that Mockito run. |

With the plugin mechanism, the file is usually placed at:

```text
src/test/resources/mockito-extensions/org.mockito.plugins.MockMaker
```

The file contains **one** maker identifier, for example:

```text
mock-maker-subclass
```

When another maker is needed, replace the content with `mock-maker-inline` or `mock-maker-proxy` if supported by the version and runtime; a `MockMaker` implementation class name can also be used depending on configuration. Do not put all three values in the same file. Artifacts/plugins providing makers can also activate them via the classpath mechanism.

**Important:** If multiple libraries or test resource directories supply plugin files at the same path, the classpath may pick an unintended resource depending on resolution order. When behavior looks strange, inspect both the dependency graph and `mockito-extensions` files. A per-mock maker choice does not automatically turn the maker configured for `mockStatic` or `mockConstruction` into one that supports those two APIs.

Some projects on Mockito 5 that wish to revert to subclass to run in restricted environments can configure the subclass maker or use a compatible Mockito plugin artifact. Lock Mockito module versions consistently and avoid mixing configuration from different Mockito generations.

### Example selecting PROXY when only interfaces are needed

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.withSettings;

import org.mockito.MockMakers;

UserDirectory directory = mock(
        UserDirectory.class,
        withSettings().mockMaker(MockMakers.PROXY));
```

This shows how to make an explicit infrastructure choice in an illustrative test. In regular application code, use the default maker if it already satisfies requirements; avoid repeating `mockMaker(...)` across hundreds of tests just “to be safe.”

## 6. Common environment errors and narrowing down the cause

MockMaker can be affected by Mockito, Byte Buddy, JDK versions, Java agent policies, the module system, CI environments, or Android. The errors below must be read by their **exact error messages**, rather than blindly adding libraries.

| Symptom | What to check | How to handle |
| --- | --- | --- |
| Cannot mock a `final class` or `final method`. | Is the active maker SUBCLASS/PROXY? Does the Mockito version support inline? | If mocking final is needed, choose INLINE on an appropriate JVM; or inject an interface instead of the final type. |
| `mockStatic(...)` or `mockConstruction(...)` reports maker unsupported. | Is subclass/proxy enabled? Which plugins appear on the classpath? | Use a compatible inline maker; if you control production code, replace static/constructor calls with injected dependencies. |
| `Could not initialize inline Byte Buddy mock maker` or missing instrumentation error. | Does the JVM allow attaching/redefining classes? Are JDK/Mockito/Byte Buddy compatible? | Inspect the root log, real CI runtime, agent policy, and documentation for the version in use. |
| Dynamic agent loading warning on newer JDKs. | Is the JVM warning about self-attaching an agent during tests, or actively blocking it? | Distinguish warning from failure; consider configuring a Mockito-supported startup Java agent per your version/JDK docs. |
| Passes on dev machine but fails on CI or Android. | Differences in JDK, classpath, runtime, instrumentation limits, and test forking. | Identify the exact runtime; select a runtime-supported maker or isolate dependencies behind interfaces. |
| Active maker differs from expected despite configuration. | Are there multiple Mockito versions or multiple `org.mockito.plugins.MockMaker` files? | Remove duplicate configurations, align dependencies, and verify which plugin gets loaded. |

On newer JDKs, dynamic agent loading may trigger warnings or restrictions depending on configuration. Adding `-javaagent` should follow the instructions of the active Mockito version, using the exact artifact path in the build environment. Avoid copying JVM flags from another project without first identifying the root cause.

**Short diagnostic sequence:**

1. Identify the failing call: `mock`, `spy`, `mockStatic`, or `mockConstruction`.
2. Identify the characteristics of the target type: interface, concrete, `final`, static, or constructor.
3. Verify the Mockito/JDK versions and which maker configuration is actually loaded.
4. Cross-reference the capability matrix in section 2 and read the exception's *root cause*.
5. Only change the maker or JVM flags when test requirements demand that capability; if possible, improve seams in the application design.

## 7. Do not confuse MockMaker with other testing features

| Feature | Role | Must you choose inline just to use it? |
| --- | --- | --- |
| `mock()` / `@Mock` | Creates a mock object. | No, if mocking interfaces or regular classes. |
| `when(...).thenReturn(...)` | Defines responses (*stubbing*). | No; multiple makers support this same API. |
| `any()`, `eq()`, `argThat()` | Matches parameters for stubbing/verification. | No. |
| `verify(...)`, `times(...)`, `never()` | Checks calls and interaction counts. | No. |
| `ArgumentCaptor` | Captures arguments passed to a mock for assertions. | No. |
| `spy(...)` | Observes/optionally stubs an object based on real behavior. | Depends on object/method type; spying `final` classes may need inline. |
| `mockStatic(...)`, `mockConstruction(...)` | Intercepts static calls or object creation in test scope. | Usually requires the inline maker and a compatible runtime. |
| JUnit 5 `MockitoExtension` | Manages mock lifecycle/strictness in JUnit tests. | Does not decide the MockMaker mechanism on its own. |

A test can use `when(...)` on a mock created with PROXY, then `verify(...)` and `ArgumentCaptor` completely normally. **Using matchers, captors, or verification is not a reason to choose INLINE**. The reason to choose a maker is mainly the kind of bytecode/calls being intercepted and what the environment supports.

## 8. Choosing a MockMaker and test design quality

A maintainable test mocks at **meaningful dependency boundaries**: out-of-process APIs, payment gateways, data stores, or notification services. It does not need to mock every Java object in the execution path.

For example, if `InvoiceService` accepts `PaymentGateway` via its constructor, a test can configure:

```java
when(paymentGateway.charge(any(PaymentRequest.class)))
        .thenReturn(PaymentResult.approved("tx-123"));

Invoice invoice = sut.issue(order);

assertEquals(InvoiceStatus.PAID, invoice.getStatus());
verify(paymentGateway).charge(any(PaymentRequest.class));
```

The `PaymentRequest`, `PaymentResult`, and `InvoiceService` APIs above are illustrative application types. The test checks the invoice status and the communication effect with the gateway; it does not care how many internal helpers `InvoiceService` calls. If you need to verify the request payload, use `ArgumentCaptor<PaymentRequest>` and assert business fields. This usage of matchers, captors, and verify **does not specifically depend on the inline maker** when `PaymentGateway` is an interface.

Conversely, if tests have to `mockStatic` numerous internal utilities, intercept every constructor, and indirectly `verify` every private method, that can be a sign the SUT holds too many hidden dependencies. Inline helps test legacy code during transitions, yet by itself it does not solve the root cause of tight coupling.

### Practical selection rules

1. **Start from the SUT's contract.** Whenever an interface can be injected, test through the interface and assert observable behavior.
2. **Use the default maker when sufficient.** Avoid per-mock infrastructure configuration without special requirements.
3. **Choose PROXY/SUBCLASS when there is a clear environment reason.** Accept interface/`final` limits to reduce class instrumentation needs.
4. **Choose INLINE when final/static/construction mocking is genuinely needed.** Check JDK, plugins, and agent policies; keep static/constructor mocks scoped.
5. **Do not let tools dictate design.** A unit test verifying the right outcomes and required interactions outlives a test verifying internal steps, regardless of the MockMaker.

## 9. Self-check questions

**1. Mockito can already mock an interface using `mock()`. To use `verify()`, must you switch to INLINE?**  
No. `verify` is Mockito's interaction verification API and works on mocks created by appropriate makers. Only switch makers if the **kind of call being intercepted** or the environment requires it.

**2. Why can SUBCLASS not mock a `final` class?**  
Because this mechanism needs to generate a subclass to intercept methods; Java forbids inheriting from `final` classes.

**3. What problem occurs if a test uses `mockStatic(LegacyClock.class)` and forgets to close the static mock?**  
The static mock can outlive the intended test scope on the registered thread, affecting subsequent calls. Use `try-with-resources` to bound its lifecycle.

**4. Does a Mockito 5 project on a standard JVM always need to add `mockito-inline` to mock final classes?**  
No. Inline is the default in Mockito 5 on standard JVMs; check for exceptions caused by custom plugins, runtimes, or project settings.

**5. A unit test just needs to freeze time to check an expiration date. Should you choose `mockStatic(Instant.class)` or `Clock.fixed(...)`?**  
When the design can be adjusted, inject `Clock` and use `Clock.fixed(...)`. The test checks business outcomes without depending on internal static APIs.

**6. If a test cannot run in an environment that disallows instrumentation, how should you handle it?**  
Identify the capabilities truly needed; use PROXY/SUBCLASS for supported types or route dependencies through interfaces/adapters. Avoid applying JVM flags blindly.

**Remember:** MockMaker is the layer responsible for creating and intercepting mock calls, not a replacement for test design thinking. **PROXY** is for interfaces, **SUBCLASS** is for inheritable types, and **INLINE** extends capability to final/static/constructors when the JVM supports it. Choose according to required capability, understand your versions and test runtime, and dedicate most attention to stubbing inputs, asserting outcomes, and verifying interactions at the right level.
