# Tool Limitations with System Classes and Static Initialization

In the **Static and Construction** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we practice using test doubles and Mockito to isolate dependencies in Java unit tests. With modern Mockito, `mockStatic(...)` and `mockConstruction(...)` make it possible to test certain hard-to-modify seams in legacy code. However, not **every JVM class** or **every behavior during class initialization** can or should be mocked.

Specifically, Java distinguishes **ordinary static methods**, **static fields**, **static initializers**, and **constructors**. A static mock can replace **matching static method calls** within an open scope, yet it is not a tool to reverse JVM class loading/initialization, block all startup side effects, change the values of inlined constants, or safely replace foundational classes like `System` and `Thread`.

This lesson focuses on **tool limitations**, how to recognize test failures originating from JVM/class initialization rather than business logic, and how to design code with `Clock`, ID sources, and dependency injection so tests are readable, stable, and resilient to refactoring.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **class loading**, **linking**, **initialization**, `static` methods, and constructors in the context of Mockito.
2. Explain why `MockedStatic` **cannot mock a `static { ... }` block** and cannot restore once-initialized state.
3. Recognize the limits and risks of trying to mock core JDK classes, especially `System`, `Thread`, and APIs that the JVM itself or Mockito depends on.
4. Explain the roles of the **inline mock maker**, Java agents/instrumentation, Java modules, Mockito versions, and runtime environments.
5. Write unit tests with short `MockedStatic` scopes and know when to replace them with `Clock.fixed(...)`, `Supplier`, interface ports, or fakes.
6. Distinguish `ExceptionInInitializerError`, `NoClassDefFoundError`, and errors caused by Mockito lacking instrumentation support; avoid poisoning the class loader or shared state across tests.

## 2. Static Methods, Static Fields, and Static Initializers Are Not the Same Thing

Consider an old application class:

```java
final class LegacyRuntimeSettings {
    // Not a compile-time constant: read when the class initializes.
    static final String ROUTE;

    static {
        ROUTE = System.getProperty(
                "demo.route", "STANDARD");
        // In real legacy code, this is also sometimes where
        // connections are opened, files are read, or global hooks are registered.
    }

    private LegacyRuntimeSettings() {}

    static String currentRoute() {
        return ROUTE;
    }
}
```

We must distinguish the following parts:

| Component | When does it take effect? | What can Mockito `mockStatic(LegacyRuntimeSettings.class)` handle? |
| --- | --- | --- |
| `static String currentRoute()` | When the method is called. | Can stub/verify calls within the static mock scope if the class and runtime are supported. |
| `static final String ROUTE` | Assigned once when the class initializes. | `mockStatic` cannot be used to reassign a field as if stubbing a method. |
| `static { ... }` | Executed by the JVM when **class initialization** occurs. | **Not** an ordinary static method to replace via `MockedStatic.when`. |
| `private LegacyRuntimeSettings()` | Constructor called when creating an instance (if any). | Not directly tied to static mocking; constructor mocking is a separate mechanism. |
| `System.getProperty(...)` | Call into a system API; here located inside the initializer. | Do not mock `System` to dodge initialization side effects. Injecting config via an adapter is more durable. |

**Core point:** if `LegacyRuntimeSettings` has already initialized and read `ROUTE = "STANDARD"`, a subsequent test changing the `demo.route` property will not cause `ROUTE` to re-read automatically. Even if `currentRoute()` is mocked inside a `try` block, that only **replaces the method call's return value** inside the scope; it does not change the `ROUTE` field or undo an initializer that already ran.

Do not confuse the "mock static method" feature with the ability to "mock the JVM's initialization of a class".

### Class lifecycle in the JVM, at the level needed for testing

```mermaid
flowchart LR
    A["Class loading<br/>Find and load class definition"] --> B["Linking<br/>Verify, prepare, resolve"]
    B --> C["Initialization<br/>Run static field inits and static blocks"]
    C --> D["Normal method calls"]
    D --> E["MockedStatic can intercept<br/>matching method calls in scope"]
```

The JVM decides **when a class is initialized** based on class usage rules (*active use*), not on whether a test wishes to defer it. Certain instrumentation or mock-creation operations may also require the class to already be loaded/initialized for Mockito to work. **You cannot rely on `mockStatic` to keep an initializer unexecuted.**

## 3. Why Is a Static Initializer a Special Boundary?

Class initialization is executed by the JVM under dedicated rules and synchronization locks. It occurs successfully **only once per class per class loader**. You cannot use `MockedStatic.when(...)` to choose a "branch" for a block:

```java
static {
    // This is a class initialization block, not an API method.
    // There is no Mockito syntax like:
    // mocked.when(SomeClass::<clinit>).thenReturn(...);
}
```

`<clinit>` is the bytecode name associated with class initialization in the JVM, **not a Java method that a `MockedStatic.when` lambda can invoke or verify**. A static initializer can also execute **before** the test has a chance to set up meaningful stubbing.

### Example of an initializer that can break test cases

```java
final class FragileBootstrap {
    static final String CONNECTION_MODE;

    static {
        if (Boolean.getBoolean("demo.fail.bootstrap")) {
            throw new IllegalStateException(
                    "Bootstrap configuration unavailable");
        }
        CONNECTION_MODE = System.getProperty(
                "demo.connection.mode", "LOCAL");
    }

    private FragileBootstrap() {}

    static String connectionMode() {
        return CONNECTION_MODE;
    }
}
```

If the `demo.fail.bootstrap` property is `true` when the JVM initializes the class, the initializer throws an exception. Mockito **cannot rescue the class** simply by writing:

```java
// NOT a way to neutralize a static initializer failure:
try (MockedStatic<FragileBootstrap> bootstrap =
             Mockito.mockStatic(FragileBootstrap.class)) {
    bootstrap.when(FragileBootstrap::connectionMode)
             .thenReturn("TEST");
}
```

This is a **counterexample**; execution is not guaranteed to reach `bootstrap.when(...)` if the class fails to initialize. Do not run it inside the same JVM/test suite just to "try it out"; once a class is in a failed-initialization state, subsequent tests cannot recover by closing the mock.

### Understanding two common JVM error types

- **`ExceptionInInitializerError`:** an `Error` typically raised when static initialization fails due to an exception in the initializer. The first trigger may report this error (or an appropriate underlying `Error`).
- **`NoClassDefFoundError: Could not initialize class ...`:** subsequent uses may encounter this error because the JVM has marked the class as failed initialization for that class loader.
- **`MockitoException` or instrumentation errors:** may appear when Mockito cannot create a static mock or modify a class's bytecode. This is a different category of root cause; do not blame every failure on wrong stubbing.

**Closing `MockedStatic` does not reset JVM initialization state.** `close()` terminates static mocking on the current thread; it does not re-run `static { ... }`, recover a failed class initialization, or roll back initializer side effects.

## 4. Core JDK Classes: Why Shouldn't You Try to Mock `System` and `Thread`?

Mockito static mocking usually relies on bytecode instrumentation to intercept calls. However, classes like `java.lang.System` and `java.lang.Thread` participate in the core mechanics of the JVM, frameworks, and Mockito itself. Attempting to mock them risks **infinite recursion loops**, initialization failures, or breaking test infrastructure.

Example **never to write**:

```java
// ANTI-PATTERN — do not run this example to experiment:
// try (MockedStatic<System> system = Mockito.mockStatic(System.class)) {
//     system.when(System::currentTimeMillis).thenReturn(0L);
// }
```

In common Mockito configurations, static mocking on `System` or `Thread` may be **intentionally rejected** to prevent dangerous loops. Do not try to bypass guardrails by escalating agent permissions or patching foundational classes. A test demanding interception of these classes usually indicates an **unisolated design seam**, not a missing Mockito feature.

| Target to control | Why is mocking directly risky? | Safer alternative |
| --- | --- | --- |
| `System.currentTimeMillis()` | Core JVM class; Mockito also needs timing infrastructure. | `Clock`, an abstracted time source. |
| `System.getenv(...)` / `System.getProperty(...)` | Process-wide shared configuration state; static initializers may read once. | `ConfigurationProvider`, configuration snapshot passed via constructor. |
| `Thread.currentThread()` / `Thread.sleep(...)` | Touches thread and scheduling infrastructure; can break frameworks. | Controllable Executor/`ScheduledExecutorService`; synchronize via futures/completion signals. |
| `ClassLoader`, class init, agent classes | Can affect loading/instrumenting Mockito itself. | Place startup logic behind a small interface; use integration tests for real lifecycles. |
| `UUID.randomUUID()` | Directly simulating a foundational static API when simpler options exist. | `Supplier<UUID>` or `ReferenceIdGenerator`. |
| `Math` or pure static helpers | Replacing real arithmetic usually adds no testability. | Run real code and assert outputs. |

This is a **design selection guide**, not an exhaustive list of which JDK classes Mockito can or cannot instrument across all versions. Each mock maker/JVM has its own limits; inspect error messages and version-specific documentation when issues arise.

## 5. Limits from Mock Maker, Agent, and Runtime Environment

`MockedStatic` is not merely a normal Java `Proxy` object. Mockito needs a **mock maker** capable of controlling static methods, typically via the **inline mock maker** and JVM instrumentation.

Differences to recognize:

| Environment component | Possible impact | Appropriate response |
| --- | --- | --- |
| Older Mockito version or `subclass mock maker` configuration | Does not support `mockStatic`. | Check which mock maker is actually active, version compatibility, and runtime. |
| Mockito 5 in supported JVM environments | Inline mock maker is usually the default. | Do not assume every configuration or custom plugin behaves identically. |
| JVM restricting Java agent/attach | Instrumentation may be unavailable or require startup configuration. | Check recommendations for your Mockito/Byte Buddy/JDK version and environment policy. |
| Java module / access restrictions | Some classes/methods may be hard to instrument or inaccessible as expected. | Do not bypass JVM restrictions with class-loader hacks; consider an adapter. |
| Android or specialized runtime environments | Mock maker/inline instrumentation may differ from desktop/server JVMs. | Use compatible testing tools/environments or adjust the design. |
| Native methods, special classes, bootstrap classes | No guarantee static mocking works or makes sense. | Avoid mocking system APIs; test across a separate boundary. |

Do not try to "quick-fix" an instrumentation error by replacing a failing static mock with an **even deeper static mock** on the JVM class used for instrumentation. That usually makes the issue harder to diagnose.

### Symptoms to separate

- **"The used MockMaker does not support the creation of static mocks"**: check the mock maker and Mockito version.
- **"Could not initialize class ..."**: check static initialization and the class loader first rather than tweaking matchers.
- **Agent attach warning / agent startup error**: check JDK environment, runtime flags, and corresponding Mockito guidance.
- **"Static mocking is already registered in the current thread"**: an unclosed scope for the same class or invalid nested scope may exist.

In practice, exact wording varies between versions; what matters is reading the **root cause** and classifying it as class initialization, instrumentation, scope lifecycle, or test logic.

## 6. Proper Scope Management Prevents Leaks, Yet Does Not Solve Static Initializers

For an application class with static methods simple enough to mock safely, use `try-with-resources` to manage `MockedStatic`:

```java
import org.mockito.MockedStatic;
import static org.mockito.Mockito.mockStatic;

try (MockedStatic<LegacyReferenceIds> ids =
             mockStatic(LegacyReferenceIds.class)) {
    ids.when(LegacyReferenceIds::newReference)
       .thenReturn("REF-TEST");

    // Run SUT and verify within this scope.
}
// ids.close() is called by Java when exiting the try block.
```

Difference between **mock** lifecycle and **class** lifecycle:

| Event | What changes? | Restored upon `close()`? |
| --- | --- | --- |
| Opening `MockedStatic` | Activates interception of static calls on the target class on the opening thread. | **Yes:** mocking scope ends. |
| `mocked.when(...).thenReturn(...)` | Defines response for matching static calls. | **Yes:** stubbing belonging to that scope ceases to apply after closing. |
| `static { ... }` initializes fields/resources | Mutates JVM/class state or external systems. | **No:** not undone by `MockedStatic.close()`. |
| `System.setProperty(...)` in a test | Mutates process-wide shared configuration. | **No:** must be restored manually if changed, and still carries parallelism risks. |
| A static mock opened on thread A | Controls corresponding static calls on **thread A**. | Closing on A ends A's scope; do not arbitrarily pass the scope to another thread. |

`MockedStatic` is a **thread-scoped** resource. If SUT code sends work to `CompletableFuture.supplyAsync(...)` on a worker thread, a static mock opened on the JUnit thread **does not automatically apply** to the worker. Sleeping with `Thread.sleep(...)` will not cure thread-scope issues. For asynchronous workflows, inject a dependency so all threads share the controlled contract.

**Remember:** `mocked.verifyNoInteractions()` only states that Mockito saw no **static method** calls within scope; it **does not prove the static initializer did not run**, nor does it measure side effects outside Mockito's scope.

## 7. Controlled Example: Mocking an Application Static Helper, Not the JVM

Although this lesson focuses on **limitations**, a valid example helps distinguish *when static mocking is still useful*. Suppose legacy code directly calls the application's reference ID generator class.

The Java 17 types below can go into separate files in the same package:

```java
import java.util.UUID;

final class LegacyReferenceIds {
    private LegacyReferenceIds() {}

    static String newReference() {
        return "REF-" + UUID.randomUUID();
    }
}

interface PaymentPort {
    void reserve(String reference, long amountVnd);
}

final class LegacyPaymentService {
    private final PaymentPort payments;

    LegacyPaymentService(PaymentPort payments) {
        this.payments = payments;
    }

    String submit(long amountVnd) {
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        String reference = LegacyReferenceIds.newReference();
        payments.reserve(reference, amountVnd);
        return reference;
    }
}
```

The **SUT** is the real `LegacyPaymentService`; `PaymentPort` is a mockable interface; `LegacyReferenceIds.newReference()` is the hard-to-replace static seam.

### A JUnit 5 + Mockito class demonstrating safe scoping

Assume the project has `mockito-core` supporting inline static mocking, JUnit Jupiter, and `mockito-junit-jupiter`:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockedStatic;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
class LegacyPaymentServiceTest {
    @Mock PaymentPort payments;

    @Test
    void controlsApplicationStaticHelperWithinOneScope() {
        LegacyPaymentService sut = new LegacyPaymentService(payments);

        try (MockedStatic<LegacyReferenceIds> ids =
                     mockStatic(LegacyReferenceIds.class)) {
            ids.when(LegacyReferenceIds::newReference)
               .thenReturn("REF-TEST-001");

            String actual = sut.submit(250_000L);

            assertEquals("REF-TEST-001", actual);
            verify(payments).reserve("REF-TEST-001", 250_000L);
            ids.verify(LegacyReferenceIds::newReference);
        }

        // Exiting the try block: real static method works again.
        assertTrue(LegacyReferenceIds.newReference().startsWith("REF-"));
    }

    @Test
    void validationRejectsInputBeforeAnyStaticInvocation() {
        LegacyPaymentService sut = new LegacyPaymentService(payments);

        try (MockedStatic<LegacyReferenceIds> ids =
                     mockStatic(LegacyReferenceIds.class)) {
            assertThrows(IllegalArgumentException.class,
                    () -> sut.submit(0L));

            // Neither static method nor payment port was called.
            ids.verifyNoInteractions();
            verifyNoInteractions(payments);
        }
    }
}
```

**What the test protects:** on valid input, the SUT sends the exact reference ID and exact amount to the payment port; on invalid input, it calls neither the helper nor the I/O port. The test **does not replace** `System`, `Thread`, or `UUID`. It simply uses a short static mock on an application helper.

At the same time, this test **says nothing about whether another class's complex static initializer can be skipped**. `LegacyReferenceIds` intentionally contains no I/O static block, because static mocking is not designed to tame dangerous bootstrap code.

## 8. A More Durable Approach for Time: Inject `Clock` Instead of Mocking `System`

When logic needs the "current time", you can use `java.time.Clock`—an ordinary object where tests can supply a fixed clock without mocking any core class.

```java
import java.time.Clock;
import java.time.Instant;

record TimedReceipt(String reference, Instant createdAt) {}

final class ReceiptService {
    private final Clock clock;

    ReceiptService(Clock clock) {
        this.clock = clock;
    }

    TimedReceipt create(String reference) {
        if (reference == null || reference.isBlank()) {
            throw new IllegalArgumentException("Reference is required");
        }
        return new TimedReceipt(reference, Instant.now(clock));
    }
}
```

Standalone test:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReceiptServiceTest {
    @Test
    void usesControlledClockWithoutMockingSystem() {
        Instant fixed = Instant.parse("2026-09-15T08:30:00Z");
        Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);
        ReceiptService sut = new ReceiptService(clock);

        TimedReceipt actual = sut.create("REF-123");

        assertEquals(new TimedReceipt("REF-123", fixed), actual);
    }
}
```

**Why is this better?** No need for `Mockito.mockStatic(System.class)` or `mockStatic(Instant.class)`; time data is an explicit dependency and runs stably on any thread given the same clock. Tests do not depend on real time, CPU speed, or execution order.

Use `Clock.systemUTC()` in production config; use `Clock.fixed(...)` or `Clock.offset(...)` in tests depending on the goal. If the product needs **monotonic time** to measure durations rather than wall-clock timestamps, design an abstraction tailored to a monotonic time source; do not assume wall-clock time is always suitable.

## 9. More Durable Approaches for Configuration and ID Generation

Static initialization is often problematic because it **reads environment config too early**. Move configuration reading out of domain service initializers.

### 9.1. Configuration provider instead of frozen static fields

Instead of:

```java
final class LegacyConfig {
    static final String ENDPOINT =
            System.getProperty("app.payment.endpoint", "http://localhost");

    private LegacyConfig() {}
}
```

you can create an adapter:

```java
interface PaymentConfiguration {
    String endpoint();
}

final class SystemPropertyPaymentConfiguration
        implements PaymentConfiguration {

    @Override
    public String endpoint() {
        return System.getProperty(
                "app.payment.endpoint", "http://localhost");
    }
}

final class PaymentConnector {
    private final PaymentConfiguration config;

    PaymentConnector(PaymentConfiguration config) {
        this.config = config;
    }

    String targetEndpoint() {
        return config.endpoint();
    }
}
```

Tests create a small fake or interface mock:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

PaymentConfiguration config = mock(PaymentConfiguration.class);
when(config.endpoint()).thenReturn("http://example.test");

PaymentConnector sut = new PaymentConnector(config);
assertEquals("http://example.test", sut.targetEndpoint());
```

This is an **excerpt inside a test method**. The production app can construct `SystemPropertyPaymentConfiguration` once in the **composition root** and supply it to domain objects; tests supply suitable values without mutating shared `System.setProperty(...)` across tests.

If configuration must be an immutable snapshot, passing a configuration record into the constructor is even clearer. Which option fits better depends on the system's config-reload requirements.

### 9.2. ID source instead of mocking `UUID.randomUUID()`

```java
interface ReferenceIdSource {
    String nextReference();
}

final class UuidReferenceIdSource implements ReferenceIdSource {
    @Override
    public String nextReference() {
        return "REF-" + java.util.UUID.randomUUID();
    }
}

final class PaymentService {
    private final ReferenceIdSource references;
    private final PaymentPort payments;

    PaymentService(ReferenceIdSource references, PaymentPort payments) {
        this.references = references;
        this.payments = payments;
    }

    String submit(long amountVnd) {
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        String ref = references.nextReference();
        payments.reserve(ref, amountVnd);
        return ref;
    }
}
```

Test with meaningful stub and verification:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

ReferenceIdSource references = mock(ReferenceIdSource.class);
PaymentPort payments = mock(PaymentPort.class);

when(references.nextReference()).thenReturn("REF-TEST");
PaymentService sut = new PaymentService(references, payments);

assertEquals("REF-TEST", sut.submit(250_000L));
verify(payments).reserve("REF-TEST", 250_000L);
```

Because the ID source is a normal interface, the test needs neither inline instrumentation nor `MockedStatic`. The same idea applies to `Supplier<UUID>` if the codebase prefers concise functional interfaces.

**Role distinction:** a record like `TimedReceipt` is real data, `Clock.fixed` is a real dependency with deterministic behavior, `ReferenceIdSource` is a stubbed port, and `PaymentPort` is a verified mock. There is no need for spies or `ArgumentCaptor` when direct comparison suffices.

## 10. Static Mocking and Constructor Mocking Do Not Replace Class Initialization

In legacy code, the SUT sometimes calls `new LegacyClient(...)` directly. Mockito has `mockConstruction(...)` with the scoped interface `MockedConstruction<T>`. This tool differs from static mocking:

| Issue | Tool that may help | Limit to remember |
| --- | --- | --- |
| SUT calls `LegacyIds.next()` | `MockedStatic<LegacyIds>` | Does not disable the class's `static { ... }`. |
| SUT calls `new LegacyClient(...)` | `MockedConstruction<LegacyClient>` | Does not prevent class initialization; constructor interception still depends on mock maker/JVM. |
| Class reads config in `static final FIELD` | Refactor to configuration adapter | Mocking methods does not directly alter field values or initializers. |
| SUT calls `System.currentTimeMillis()` | Inject `Clock` | Static-mocking `System` is not an appropriate solution. |
| SUT initializes a global singleton inside a static block | Extract initialization into lifecycle/instance dependency | Mockito scopes do not reset singletons or real created resources. |

To distinguish them, an **illustrative syntax example**, not a standalone Java file:

```java
// Suppose LegacyClient is a class constructed when SUT calls new LegacyClient().
try (MockedConstruction<LegacyClient> construction =
             Mockito.mockConstruction(LegacyClient.class)) {
    // Run SUT inside scope; supported constructions
    // can be replaced with mock instances.
    // construction.constructed() shows which mocks were created.
}
```

Even when constructors are intercepted, **the class may already have initialized earlier**, and side effects inside `static { ... }` are not undone. If a constructor opens sockets itself, prefer moving client creation into an injectable factory rather than stacking hard-to-trace instrumentation.

## 11. Initialization Order and Parallel Testing: Real Pitfalls

A test can pass in isolation yet fail in a larger suite because class initialization and global state are inherently **order-dependent**:

- **Test A** loads `LegacyConfig` and the static initializer reads a property. **Test B** changes the property expecting the class to re-read it; the result differs because the class is already initialized.
- **Test A** causes the initializer to fail. **Test B** in the same class loader receives `NoClassDefFoundError` even after fixing the property.
- Two tests both call `System.setProperty` and restore in `finally`, yet run **in parallel**; between setting and reading, a race occurs.
- One test forgets to close `MockedStatic`; another test on the **same thread** encounters an already-registered static mock or gets unexpected fake responses.
- One test opens a static mock on the main thread; the SUT computes on another executor and never sees the stub.
- Mocking a foundational class skews the engine/mock maker's own behavior, potentially leading to errors seemingly unrelated to business code.

The best fix is usually **removing global state from the SUT**, rather than forcing every test into one fixed order. When you actually need to test JVM bootstrap itself, use an **integration test with a separate JVM process or properly controlled class loader**, rather than a unit test trying to reset class initialization in the same class loader.

### When you must test global configuration

If you cannot refactor yet, isolate cases touching global configuration, do not run them indiscriminately in parallel, save old state, and restore in `finally`. However, that **does not make an already-initialized static class run again**, and `finally` does not guard against races with concurrent tests. Treat it as a temporary mitigation, not a substitute for injection.

## 12. Diagnostic Workflow When `mockStatic` Fails

Identify the failure at the right abstraction layer before changing test code:

| Symptom | What to suspect | What to check |
| --- | --- | --- |
| Creating static mock fails before `when` | Class initialization error, unsupported runtime instrumentation, or forbidden system class. | Read root cause; check if initializer has side effects. |
| First `ExceptionInInitializerError`, later `NoClassDefFoundError` | JVM marked the class failed in the class loader. | Fix bootstrap; re-run in a fresh JVM/class loader to verify; do not expect `close` to reset. |
| Error "mock maker does not support static mocks" | Wrong mock maker or version selected. | Check Mockito/JVM config for the active version. |
| Mockito rejects `System` or `Thread` | Foundational class dangerous for instrumentation. | Replace with `Clock`/executor/provider instead of trying to bypass safeguards. |
| Stub works on test thread but not on worker | Static mocking is thread-scoped. | Inject dependencies or control the executor. |
| Error "already registered in current thread" | A static mock for the same class is still open on that thread. | Check `try-with-resources`/fixtures; close scope before opening a new one. |
| Method returns default value even though only one method was mocked | Static mock can affect other static methods on the same class. | Narrow scope; stub needed behavior or extract class/port. |
| Test green alone, red in suite | Static state, class initialization, process-global properties, leaked scope. | Eliminate global state; investigate class loading order and parallel execution. |

**Do not fix tests by mocking ever more foundational classes.** That usually erases the boundary between test doubles and JVM infrastructure.

## 13. Checklist Before Choosing Static Mocking

Before writing a test case, answer:

1. **Is this an application static method call, or an initializer side effect?** If an initializer, `MockedStatic` does not solve the root issue.
2. **Does the class belong to core JVM/Mockito/Thread/ClassLoader?** If yes, avoid mocking and find an instance boundary.
3. **Can `Clock`, `Supplier`, an interface port, or config be supplied via constructor?** If yes, prefer doing so.
4. **Is the static mock scope short and guaranteed to close?** Prefer `try-with-resources` inside the exact test method.
5. **Do the calls happen on the same thread that opened the static mock?** For async code, check the executor and how dependencies are passed.
6. **Are other methods on the same class affected by default answers?** Do not assume only a single method changed.
7. **Is the test protecting a contract or every implementation detail?** Only verify meaningful interactions such as right reference code, right amount, and blocking event send on failure.
8. **If static initialization fails, will the suite be "poisoned"?** Do not try to reuse a broken class in the same class loader.
9. **Do the Mockito/JDK/mock maker versions support this environment?** Check config and error messages.
10. **Is an integration test needed instead of a unit test?** Bootstrap, class loaders, and Java agents are usually system-level topics in a separate scope.

## 14. Self-Check

**Question 1.** Does calling `mockStatic(LegacyConfig.class)` and stubbing `LegacyConfig.currentRoute()` make Java re-run `static { ROUTE = ... }` with a new property?

**Hint:** No. Class initialization follows JVM rules, normally running once successfully per class/class loader. Mockito can replace method calls within scope, not reassign fields or re-run initializers.

**Question 2.** Why shouldn't you create `MockedStatic<System>` to control `System.currentTimeMillis()`?

**Hint:** `System` is a core JVM class; Mockito may reject static mocking on it to avoid dangerous loops. Use `Clock.fixed(...)` or a time abstraction instead.

**Question 3.** An initializer throws `IllegalStateException` on first run. Later the same class loader reports `NoClassDefFoundError`. Does calling `MockedStatic.close()` resolve it?

**Hint:** No. Closing a mock does not reset failed class initialization. Fix the bootstrap condition and test in an appropriate fresh environment/class loader.

**Question 4.** A static mock is created on thread A; the SUT runs `CompletableFuture.supplyAsync(...)` on B and calls the static method inside. Does it receive A's stub by default?

**Answer:** No. Mockito's static mocking is thread-scoped; it is better to supply a provider via constructor or control synchronization/executors.

**Question 5.** `ids.verifyNoInteractions()` passes. Does that prove the class's static initializer did not run?

**Answer:** No. It verifies static method interactions within Mockito's scope; it neither measures nor blocks the JVM initialization block.

**Question 6.** Does `mockConstruction(LegacyClient.class)` reliably skip `static { ... }` on `LegacyClient`?

**Answer:** No. Constructor mocking intercepts instance creation, not class initialization.

**Question 7.** A test needs the timestamp September 15, 2026 at 08:30 UTC to generate a receipt. Write a way to control time without mocking system classes.

**Hint:**

```java
Clock clock = Clock.fixed(
        Instant.parse("2026-09-15T08:30:00Z"),
        ZoneOffset.UTC);
ReceiptService sut = new ReceiptService(clock);
```

**Question 8.** Two tests run in parallel, both changing `System.setProperty("demo.route", ...)` and restoring it in `finally`. What can still go wrong?

**Answer:** A race can occur because properties are shared process-wide; one test reads the value written by the other. Additionally, an already-initialized static class will not re-read the property automatically.

**Question 9.** Can Mockito mock `PaymentPort` without mocking `LegacyReferenceIds` once `ReferenceIdSource` is injected?

**Answer:** Yes. The SUT receives `ReferenceIdSource` as an ordinary collaborator, making it easy to stub in tests and eliminating the need to instrument static helpers.

**Question 10.** What should tests protect instead of checking every helper call?

**Answer:** Return values, proper exceptions, and important business interactions: e.g., right reference ID, right amount sent to the payment gateway, and not calling the gateway when input is rejected. That is the goal of right-sized interaction testing.

## Takeaways

**`MockedStatic` intercepts matching static method calls within a managed scope; it does not turn Mockito into a controller over the entire JVM.** It does not disable `static { ... }`, does not reset failed class initialization or already-assigned static values, cannot safely mock foundational classes like `System`/`Thread`, and does not carry thread-bound scopes across other executors. Use short-lived static mocking with `try-with-resources` for hard-to-fix application seams; for time, configuration, identifiers, and I/O, prefer **`Clock`, providers, fakes, and dependency injection**, asserting outcomes and verifying business interactions rather than implementation details.
