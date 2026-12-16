# Identifying Tests Coupled to `private`, `static`, or Special Initialization

## 1. Why Are Some Unit Tests in Legacy Code So Hard to Isolate?

When testing Java with JUnit and Mockito, the most maintainable pattern is usually creating the **real service** and passing in test doubles for external dependencies:

~~~java
ReceiptService service =
    new ReceiptService(clock, remoteStatusPort);

when(remoteStatusPort.fetch("ORD-1"))
    .thenReturn("PAID");

Receipt receipt = service.issue("ORD-1");

assertEquals("PAID", receipt.status());
verify(remoteStatusPort).fetch("ORD-1");
~~~

However, a legacy system may lack clear dependency injection points. A service might read time via a `static` method, instantiate an HTTP client directly with `new`, store a singleton in a `static` field, house business logic inside a `private` method, or initialize state as soon as the class loads. In such cases, ordinary tests struggle to see **which object to replace, when to replace it, and where to observe results**.

For example:

~~~java
final class LegacyReceiptService {
    Receipt issue(String reference) {
        String key = buildKey(reference, LegacyClock.todayUtc());
        LegacyRemoteClient client =
            new LegacyRemoteClient(System.getenv("REMOTE_URL"));
        return new Receipt(key, client.fetch(reference));
    }

    private String buildKey(String reference, String day) {
        return reference.trim() + "@" + day;
    }
}
~~~

Here there are several **hidden dependency paths**:

- `buildKey(...)` is a `private` method: tests cannot invoke it directly through the public API.
- `LegacyClock.todayUtc()` is a `static` call whose output varies over time.
- `System.getenv(...)` reads configuration from process environment state.
- `new LegacyRemoteClient(...)` constructs the dependency inside the method; tests cannot simply pass a mock into `LegacyReceiptService`'s constructor.

Yet **the mere appearance of `private`, `static`, or `new` does not automatically mandate specialized mocking tools**. The real questions are **where non-determinism or external side effects sit on the boundary**, and whether the test verifies the public contract or locks itself onto implementation details.

In the **Other Tools and Legacy Code** chapter of the test-doubles, Mockito, and Java unit-testing module, this lesson shows how to **identify** tests coupled to `private` methods, `static` state, or special initialization mechanisms; assess their risks; apply just enough isolation; and decide when to improve design rather than piling on test complexity.

## 2. Spotting Signs in Source Code and Test Symptoms

Start from observable clues rather than picking a library upfront.

| Clue in Code or Test | Why It Matters | Initial Check |
| --- | --- | --- |
| `getDeclaredMethod(...)`, `setAccessible(true)`, `Method.invoke(...)` in tests | The test reaches directly into `private` implementation. | Can the same behavior be verified through the public API? |
| Tests calling helpers like `Whitebox.invokeMethod(...)` | Tests may be coupled to internal method names, signatures, and structure. | Identify the business rule to protect; try observing via outputs. |
| Service calls `LocalDate.now()`, `Instant.now()`, `UUID.randomUUID()` | Non-deterministic outputs across runs. | Can `Clock` or an ID source be injected? |
| Service calls `LegacyConfig.get(...)`, singleton `getInstance()`, or `static` registries | Dependency lives in global state that can leak across tests. | Determine lifecycle and reset behavior; introduce an abstraction if feasible. |
| Method contains `new HttpClient(...)`, `new FileReader(...)` | Tests cannot swap the dependency via simple constructor injection. | Can it be wrapped in a factory/port and injected? |
| Constructor opens sockets, reads files, accesses DB | Merely instantiating the SUT causes side effects or slows tests. | Move I/O out of constructors; separate construction from use. |
| Complex `static { ... }` or `static final` initialization | Class initialization follows JVM lifecycle; hard to intercept cleanly in time. | Check when the class loads and whether state is shared suite-wide. |
| Test needs `@PrepareForTest`, custom runners/classloaders | Test manipulates bytecode or classloading deeply. | Log compatibility risks and plan incremental seams. |
| Test passes alone, fails in full suite | Possible shared static state, singletons, caches, or initialization order. | Trace state sources and per-test independence. |
| `Wanted but not invoked` despite creating a mock | Service may `new` its own dependency rather than using the test's mock. | Inspect the object graph: which instance actually receives the call? |

A single clue **does not prove a test is wrong**. It indicates where to ask sharper questions about test boundaries and fixture stability.

## 3. Distinguishing Hard-to-Test Dependencies from Normal Java Code

Plenty of code uses `private`, `static`, or `new` **without creating testing barriers**.

| Code Snippet | Needs Special Mocking? | Reason |
| --- | --- | --- |
| `Math.max(a, b)`, `Integer.parseInt(s)` | Usually **no**. | Pure functions with no external state. |
| `private BigDecimal calculateTotal(...)` | Usually **no**. | Can be tested through the public method calling it if behavior is observable. |
| `new Money(100_000L, "VND")` | Usually **no**. | Creates an in-memory value object with no I/O. |
| `LocalDate.now()` | Needs **time control** if results affect assertions. | Test depends on the machine's current date. |
| `new LegacyHttpClient(endpoint)` inside service | May need seam or constructor mocking. | Hidden dependency instantiation; likely triggers I/O. |
| `static final int MAX_RETRY = 3` | No need to mock the constant itself. | Compile-time configuration constant, not an I/O port. |
| `static final Client CLIENT = createNetworkClient()` | Worth inspecting. | Class loading may open connections and shared state. |

Practical rule: **isolate only dependencies with non-determinism or side effects**—clocks, randomness, network, filesystem, database, process environment. Never mock pure calculations just because they sit in a `static` or `private` method.

## 4. Identifying Tests Coupled to `private` Methods

### 4.1. Clues in Tests

In a legacy test, you might see:

~~~java
Method method = LegacyReceiptService.class
    .getDeclaredMethod(
        "buildKey", String.class, String.class);
method.setAccessible(true);

String key = (String) method.invoke(
    service, " ORD-1 ", "2031-03-04");
assertEquals("ORD-1@2031-03-04", key);
~~~

This is an **illustrative snippet reflecting legacy code**, not part of the complete test file in section 8. Compiling it requires reflection imports, a `service` instance, and checked-exception handling.

This test might catch a formatting bug, yet it **locks directly onto the name `buildKey`, `private` modifier, and method signature**. Renaming the helper, moving it to another class, or merging two methods breaks the test even though the public `issue(...)` output is unchanged.

Furthermore, since Java 9, **module encapsulation** can restrict reflective access and cause `setAccessible(true)` to fail in certain setups. Repeatedly adding `--add-opens` JVM flags just to call private helpers is a sign to re-evaluate the testing strategy.

### 4.2. What Should Be Tested Instead?

Identify the **observable contract**:

~~~text
Input:
    reference = " ORD-1 "
    date      = 2031-03-04
    external status = "PAID"

Expected output:
    Receipt("ORD-1@2031-03-04", "PAID")
~~~

We do not need to know whether the helper is named `buildKey` or `formatInvoiceKey`. If the public method returns the right `Receipt`, trimming and date formatting rules are still verified.

If a private helper holds a complex algorithm requiring many test datasets that the public API cannot easily supply, **extract that pure logic** into a class/package-level collaborator with a clear contract and test that class directly. You do not need to make every private method `public` solely for tests.

### 4.3. Can Mockito Mock `private` Methods Directly?

**Standard Mockito does not let you stub or verify a `private` method on the same object via something like `when(spy.privateMethod())`.** Stubbing a public method on a spy also does not prove the underlying private logic ran properly.

Some legacy tools relied on bytecode manipulation, custom runners, or classloaders to reach deeper. Those can be temporary measures for code that cannot yet change, at high compatibility and maintenance cost. Prefer testing public behavior or introducing clear seams whenever possible.

## 5. Identifying `static` Dependencies and Global State

### 5.1. Pure Static vs. Environment-Dependent Static

These two lines look similar syntactically yet carry very different risk:

~~~java
String normalized = TextNormalizer.clean(reference);
String day = LegacyClock.todayUtc();
~~~

If `TextNormalizer.clean(...)` simply trims and manipulates strings in memory, it is a pure function testable directly or through the service. By contrast, `LegacyClock.todayUtc()` reads the system date; assertions become coupled to when the test runs.

Static sources worth analyzing closely:

- Time: `Instant.now()`, `LocalDate.now()`, `System.currentTimeMillis()`.
- Random/IDs: `UUID.randomUUID()` or global random generators.
- Process configuration: `System.getenv()`, `System.getProperty()`.
- Singletons/caches: `LegacyRegistry.getInstance()`, static maps, static clients.
- Loggers/metrics/audit: static calls that may produce side effects or touch shared singletons.

Where injection is possible, prefer `Clock`, `Supplier<UUID>`, an interface, or a configuration object. When only short-term legacy test intervention is allowed, Mockito supports **scoped static mocking**.

### 5.2. Scoped Static Mocks

Example:

~~~java
try (MockedStatic<LegacyClock> clock =
         mockStatic(LegacyClock.class)) {

    clock.when(LegacyClock::todayUtc)
        .thenReturn("2031-03-04");

    // Call the real service needing a fixed date.
    Receipt receipt = service.issue("ORD-1");

    assertEquals(
        "ORD-1@2031-03-04", receipt.referenceKey());
    clock.verify(LegacyClock::todayUtc);
}
~~~

This snippet is abbreviated: the service also needs isolation for the client instantiated via `new`; the full example in section 8 handles both dependencies.

**Key properties:**

- `MockedStatic<T>` is a scope controller and should be closed with `try-with-resources`.
- In modern Mockito, scoped static mocking is bound to the **thread opening the scope**; it does not apply by default to other worker threads.
- One test should never depend on a static mock left behind by an earlier test.
- Scoped mocking of a static method **does not undo side effects of an already-executed class initializer**, does not make mutable static fields thread-safe, and is not a universal substitute for every JVM API.

Avoid broadly mocking core JDK static APIs: tests easily collide with JDK internals, frameworks, or Mockito/Byte Buddy itself. Mock only a well-defined application boundary and prefer adding abstractions when improving code.

## 6. Identifying Dependencies Created via `new`

### 6.1. Why Doesn't an `@Mock` Field Automatically Replace a `new` Object?

Suppose a test declares:

~~~java
@Mock
LegacyRemoteClient remoteClient;
~~~

yet inside the service it writes:

~~~java
LegacyRemoteClient client =
    new LegacyRemoteClient(endpoint);
return client.fetch(reference);
~~~

The test's mock and the object created by `new` are **two distinct instances**. `@Mock` only creates a Mockito-managed object; it does not automatically intercept every `new LegacyRemoteClient(...)` statement in the JVM.

Likewise, `@InjectMocks` can help inject mocks into **the service object created or initialized via Mockito**, but **it does not replace** objects the service itself constructs inside methods. When a test reports `Wanted but not invoked`, check **which instance** the service actually called instead of hastily changing `eq(...)` to `any()`.

### 6.2. When to Suspect Constructor Side Effects?

A constructor might:

- Open a network or database connection.
- Read files, start threads, or register listeners.
- Read environment variables/system properties and cache configuration in fields.
- Access a static registry or create a singleton.
- Throw exceptions when external resources are absent.

Such effects make **merely instantiating the service** require a live environment. Whenever tests have to set environment variables, boot servers, or control class-loading order just to build a fixture, question whether the constructor is doing too much work.

**Long-term design direction:** constructors receive already-built dependencies or explicit factories; I/O occurs in methods with clear contracts and observable lifecycles.

### 6.3. Narrowly Scoped Construction Mocking

Mockito 5 provides `mockConstruction(...)` to replace objects instantiated by matching constructor calls **within the active scope**:

~~~java
try (MockedConstruction<LegacyRemoteClient> created =
         mockConstruction(
             LegacyRemoteClient.class,
             (mock, context) -> {
                 when(mock.fetch("ORD-1"))
                     .thenReturn("PAID");
             })) {

    Receipt result = service.issue("ORD-1");

    assertEquals("PAID", result.status());
    assertEquals(1, created.constructed().size());

    LegacyRemoteClient actualMock =
        created.constructed().get(0);
    verify(actualMock).fetch("ORD-1");
}
~~~

This is an abbreviated snippet; the `LegacyClock` dependency is controlled in the full test below. `context.arguments()` can inspect constructor arguments, and `constructed()` returns the mocks created in scope, allowing verification against the **exact instance used by the service**.

**Limits:** construction mocking does not transform every `new` call across all threads or every JDK class. Instrumentation capability still depends on environment, versions, and JVM restrictions. Outside the scope, constructors execute their normal implementation again.

## 7. "Special Initialization" Can Hide Outside Both `static` and `new`

Legacy code sometimes uses initialization patterns that hinder testing without appearing as a direct constructor inside the service.

| Mechanism | Clue | Testing Risk | Mitigation |
| --- | --- | --- | --- |
| Static initializer | `static { ... }`, `static final CLIENT = createClient()` | Runs during class loading; may trigger external effects before a test opens a mock scope. | Move I/O out of class initialization; inject a holder/client. |
| Singleton | `GlobalRegistry.INSTANCE`, `getInstance()` | Shared state across tests; hard to reset cleanly. | Supply per-test instances or wrappers/injection. |
| Reflection factory | `Class.forName(...)`, `getDeclaredConstructor()` | Classloading, accessibility, and constructor choice depend on config. | Introduce a factory interface; test loader/adapter separately. |
| `ServiceLoader`/plugins | `ServiceLoader.load(...)` | Provider depends on classpath/module path; local tests may differ from CI. | Inject providers or write integration tests for plugin discovery. |
| Framework-managed lifecycle | JPA/Spring/DI proxies, `@PostConstruct`, lifecycle hooks | `new Service(...)` skips real proxies/transactions/interceptors. | Unit-test core logic separately; use context integration tests for wiring/lifecycle. |
| Resource/bootstrap | Embedded server, scheduler, file watcher | Fixture opens threads/files/sockets; hard cleanup. | Separate start/stop and manage resource lifecycles explicitly. |
| Static mutable cache | `static Map<K,V> CACHE` | State leaks across suite and parallel tests. | Avoid global mutable state; reset cleanly or inject cache. |

### Static Initializers Are Not Static Methods

~~~java
final class LegacyBootstrap {
    static final RemoteConnector CONNECTOR = connectToServer();

    private static RemoteConnector connectToServer() {
        // Legacy code may perform I/O during class initialization.
        throw new IllegalStateException(
            "Real infrastructure required to initialize");
    }
}
~~~

This snippet **illustrates the problem** and is not part of the runnable test file below. It shows that if class initialization fails, the JVM can throw `ExceptionInInitializerError` and subsequent uses of the class may break. A static mock opened **after the class has already initialized** cannot "turn back time" to undo side effects that already ran.

Do not treat `MockedStatic` or `MockedConstruction` as a general cure for complex `static { ... }` blocks. Redesigning to defer or relocate I/O is usually far more valuable.

## 8. Self-Contained Example: Identifying and Isolating Two Hidden Dependencies

The example below deliberately puts a **time dependency** and **`new` client instantiation** inside a legacy service. Tests do not invoke the `private` method directly. Afterward, an improved version injects `Clock` and an interface to show how hidden seams are eliminated.

### 8.1. Dependencies and Environment Limits

The example uses **Java 17**, **JUnit Jupiter 5**, and **Mockito 5**. A Maven project with compatible JUnit Platform/Surefire can declare these illustrative test dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>5.15.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Versions here are **pinned examples**, not a claim about the latest releases. Mockito 5 uses an inline-capable mock maker in supported environments, though specific JVM runtimes may still require proper agent/instrumentation setup. **Do not assume** a very old Mockito codebase includes `mockStatic(...)` or `mockConstruction(...)`.

### 8.2. Complete JUnit 5/Mockito File

Create `src/test/java/demo/LegacyTestSeamsTest.java`:

~~~java
package demo;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockedConstruction;
import org.mockito.MockedStatic;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class LegacyTestSeamsTest {

    private static final String ENDPOINT =
        "https://remote.example.invalid/api";

    record Receipt(String referenceKey, String status) {}

    // PURE static: no reason to mock.
    static final class TextNormalizer {
        static String clean(String raw) {
            return raw.trim();
        }
    }

    // TIME-DEPENDENT static: must control in tests.
    static final class LegacyClock {
        static String todayUtc() {
            return LocalDate.now(ZoneOffset.UTC).toString();
        }
    }

    // Dependency hidden behind `new` inside the legacy service.
    static class LegacyRemoteClient {
        private final String endpoint;

        LegacyRemoteClient(String endpoint) {
            if (endpoint == null || endpoint.isBlank()) {
                throw new IllegalArgumentException(
                    "Invalid endpoint");
            }
            this.endpoint = endpoint;
        }

        String fetch(String reference) {
            // Represents an external service call.
            throw new IllegalStateException(
                "Do not call real client in unit tests");
        }
    }

    static final class LegacyReceiptService {

        Receipt issue(String reference) {
            if (reference == null || reference.isBlank()) {
                throw new IllegalArgumentException(
                    "Invalid reference code");
            }

            String normalized = TextNormalizer.clean(reference);
            String key = buildKey(
                normalized, LegacyClock.todayUtc());

            LegacyRemoteClient client =
                new LegacyRemoteClient(ENDPOINT);
            String status = client.fetch(normalized);

            return new Receipt(key, status);
        }

        private String buildKey(String code, String day) {
            return code + "@" + day;
        }
    }

    interface RemoteStatusPort {
        String fetch(String normalizedReference);
    }

    // Improved version: move boundaries to constructor.
    static final class RefactoredReceiptService {
        private final Clock clock;
        private final RemoteStatusPort remote;

        RefactoredReceiptService(
                Clock clock, RemoteStatusPort remote) {
            this.clock = clock;
            this.remote = remote;
        }

        Receipt issue(String reference) {
            if (reference == null || reference.isBlank()) {
                throw new IllegalArgumentException(
                    "Invalid reference code");
            }

            String normalized = TextNormalizer.clean(reference);
            String key = normalized + "@"
                + LocalDate.now(clock);

            return new Receipt(key, remote.fetch(normalized));
        }
    }

    @Mock
    RemoteStatusPort remote;

    @Test
    void testsPrivateFormattingThroughPublicLegacyBehavior() {
        LegacyReceiptService service =
            new LegacyReceiptService();

        try (MockedStatic<LegacyClock> clock =
                 mockStatic(LegacyClock.class);
             MockedConstruction<LegacyRemoteClient> created =
                 mockConstruction(
                     LegacyRemoteClient.class,
                     (mock, context) -> {
                         assertEquals(
                             List.of(ENDPOINT),
                             context.arguments());
                         when(mock.fetch("ORD-1"))
                             .thenReturn("PAID");
                     })) {

            clock.when(LegacyClock::todayUtc)
                .thenReturn("2031-03-04");

            Receipt actual = service.issue(" ORD-1 ");

            assertEquals(
                new Receipt("ORD-1@2031-03-04", "PAID"),
                actual);
            clock.verify(LegacyClock::todayUtc);

            assertEquals(1, created.constructed().size());
            verify(created.constructed().get(0))
                .fetch("ORD-1");
        }
    }

    @Test
    void invalidLegacyInputAvoidsStaticAndConstruction() {
        LegacyReceiptService service =
            new LegacyReceiptService();

        try (MockedStatic<LegacyClock> clock =
                 mockStatic(LegacyClock.class);
             MockedConstruction<LegacyRemoteClient> created =
                 mockConstruction(LegacyRemoteClient.class)) {

            assertThrows(
                IllegalArgumentException.class,
                () -> service.issue(" "));

            clock.verifyNoInteractions();
            assertTrue(created.constructed().isEmpty());
        }
    }

    @Test
    void constructionScopeCanObserveTwoNewInstances() {
        LegacyReceiptService service =
            new LegacyReceiptService();

        try (MockedStatic<LegacyClock> clock =
                 mockStatic(LegacyClock.class);
             MockedConstruction<LegacyRemoteClient> created =
                 mockConstruction(
                     LegacyRemoteClient.class,
                     (mock, context) -> {
                         assertEquals(
                             List.of(ENDPOINT),
                             context.arguments());
                         when(mock.fetch(anyString()))
                             .thenAnswer(invocation ->
                                 "OK:" + invocation.getArgument(
                                     0, String.class));
                     })) {

            clock.when(LegacyClock::todayUtc)
                .thenReturn("2031-03-04");

            assertEquals(
                new Receipt("ORD-A@2031-03-04", "OK:ORD-A"),
                service.issue("ORD-A"));
            assertEquals(
                new Receipt("ORD-B@2031-03-04", "OK:ORD-B"),
                service.issue("ORD-B"));

            assertEquals(2, created.constructed().size());
            verify(created.constructed().get(0))
                .fetch("ORD-A");
            verify(created.constructed().get(1))
                .fetch("ORD-B");
        }
    }

    @Test
    void remoteFailureIsVisibleFromPublicLegacyMethod() {
        LegacyReceiptService service =
            new LegacyReceiptService();

        try (MockedStatic<LegacyClock> clock =
                 mockStatic(LegacyClock.class);
             MockedConstruction<LegacyRemoteClient> created =
                 mockConstruction(
                     LegacyRemoteClient.class,
                     (mock, context) -> {
                         when(mock.fetch("ORD-FAIL"))
                             .thenThrow(
                                 new IllegalStateException(
                                     "remote unavailable"));
                     })) {

            clock.when(LegacyClock::todayUtc)
                .thenReturn("2031-03-04");

            IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.issue("ORD-FAIL"));

            assertEquals(
                "remote unavailable", error.getMessage());
            assertEquals(1, created.constructed().size());
            verify(created.constructed().get(0))
                .fetch("ORD-FAIL");
        }
    }

    @Test
    void pureStaticNormalizerNeedsNoStaticMock() {
        assertEquals(
            "ORD-7",
            TextNormalizer.clean("  ORD-7  "));
        assertEquals(
            "",
            TextNormalizer.clean(" "));
    }

    @Test
    void refactoredServiceUsesFixedClockAndMockPort() {
        Clock fixedClock = Clock.fixed(
            Instant.parse("2031-03-04T08:15:00Z"),
            ZoneOffset.UTC);
        RefactoredReceiptService service =
            new RefactoredReceiptService(fixedClock, remote);

        when(remote.fetch("ORD-9"))
            .thenReturn("PAID");

        Receipt result = service.issue(" ORD-9 ");

        assertEquals(
            new Receipt("ORD-9@2031-03-04", "PAID"),
            result);
        verify(remote).fetch("ORD-9");
    }

    @Test
    void refactoredValidationDoesNotCallDependency() {
        RefactoredReceiptService service =
            new RefactoredReceiptService(
                Clock.systemUTC(), remote);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.issue(" "));

        verifyNoInteractions(remote);
    }

    @Test
    void refactoredServicePropagatesRemoteError() {
        Clock fixedClock = Clock.fixed(
            Instant.parse("2031-03-04T08:15:00Z"),
            ZoneOffset.UTC);
        RefactoredReceiptService service =
            new RefactoredReceiptService(fixedClock, remote);

        when(remote.fetch("ORD-10"))
            .thenThrow(new IllegalStateException(
                "remote rejected"));

        IllegalStateException failure = assertThrows(
            IllegalStateException.class,
            () -> service.issue("ORD-10"));

        assertEquals(
            "remote rejected", failure.getMessage());
        verify(remote).fetch("ORD-10");
    }
}
~~~

The example contains **eight tests**. The first four keep the legacy code intact while substituting `LegacyClock` and `LegacyRemoteClient` objects constructed inside scope; the fifth shows a pure static utility needing no mock; the final three use the refactored service with `Clock` and an interface.

In a Maven project with compatible Surefire, you can run:

~~~powershell
mvn -Dtest=LegacyTestSeamsTest test
~~~

The **expected** result is `8 tests, 0 failures, 0 errors` on Java 17 and inline-capable Mockito. That is the expectation for the illustrative code, **not a build result executed** during authoring.

## 9. Reading the Tests: What Is Each Protecting?

### Testing Public Behavior Instead of Calling `private` Methods

`testsPrivateFormattingThroughPublicLegacyBehavior` calls:

~~~java
Receipt actual = service.issue(" ORD-1 ");

assertEquals(
    new Receipt("ORD-1@2031-03-04", "PAID"),
    actual);
~~~

The service runs through `private buildKey(...)`, yet the test asserts only the output contract. Later, if `buildKey` moves to its own class or merges into another method, the test remains meaningful so long as the returned data stays unchanged.

The strength is that **the test does not depend on private method names**. The limit is that the test covers only private branches **reachable from the public API**; if a rare calculation branch is hard to trigger through public calls, add test inputs or extract the pure algorithm to test it directly.

### Is Testing Construction Count Necessary?

`constructionScopeCanObserveTwoNewInstances` confirms the legacy service instantiates two clients across two calls. That can be useful to characterize current behavior, yet **counting constructor calls is not necessarily a business contract**.

If the service later reuses a thread-safe client while preserving outputs, asserting `constructed().size() == 2` becomes a brittle test. Keep such assertions only when creating a fresh instance per call is a **rule to enforce** or a temporary marker during modernization.

### Client Error Tests Are Not Real Network Error Tests

`remoteFailureIsVisibleFromPublicLegacyMethod` stubs `fetch(...)` to throw an exception and asserts the service propagates it per the example contract. It **does not** check real timeouts, HTTP client retry policies, TLS, DNS, sockets, or serialization.

To verify the real adapter, write separate integration/contract tests. Mocking isolates error sources so the service's error branch executes deterministically—it is not proof that the external service behaves like the stub.

## 10. Minimally Invasive Improvements for Legacy Code

Not every codebase permits an immediate full rewrite. Choose the **smallest intervention sufficient to establish a testing seam**.

| Situation | Temporary Approach | Target Design |
| --- | --- | --- |
| Need to freeze date from static clock | Scoped `MockedStatic<LegacyClock>`. | Inject `Clock`; pass `Clock.fixed(...)` in tests. |
| Need to replace client created by `new` | Scoped `MockedConstruction<Client>`. | Inject `ClientFactory` or a port/interface. |
| Private helper holds complex pure logic | Test via public API/characterization tests. | Extract to a class/value object with its own contract. |
| Singleton holds connections/clients | Wrap singleton or replace access point if seam exists. | Inject managed-lifecycle service/client. |
| Constructor performs I/O | Test via supported seam if maintenance required. | Constructor stores dependencies only; I/O in lifecycle methods. |
| Static initializer allocates resources | Process/integration-level tests with cleanup; minimize classloader tricks. | Move initialization to provider/lazy factory. |
| Framework proxy/interceptor affects behavior | Unit-test core logic separately. | Context integration test for transactions/wiring. |
| Old tests use PowerMock/special runners | Keep stable zones temporarily if needed, logging risk. | Migrate gradually to JUnit Jupiter + Mockito or explicit injected seams. |

### 10.1. Inject `Clock` Instead of a Static Clock

~~~java
final class DateKeyService {
    private final Clock clock;

    DateKeyService(Clock clock) {
        this.clock = clock;
    }

    String key(String reference) {
        return reference.trim() + "@"
            + LocalDate.now(clock);
    }
}
~~~

In tests:

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2031-03-04T10:00:00Z"),
    ZoneOffset.UTC);

DateKeyService service = new DateKeyService(fixed);
assertEquals("ORD-1@2031-03-04", service.key(" ORD-1 "));
~~~

No static mocking and no dependency on the CI runner's date. `Clock` is passed via constructor so every test supplies its own time source.

### 10.2. Inject a Factory or Port Instead of `new` Inside Methods

When you cannot immediately change how a legacy library is used, a factory serves as a transitional seam:

~~~java
interface RemoteClientFactory {
    LegacyRemoteClient create(String endpoint);
}

final class ServiceWithFactory {
    private final RemoteClientFactory factory;

    ServiceWithFactory(RemoteClientFactory factory) {
        this.factory = factory;
    }

    String load(String reference) {
        LegacyRemoteClient client =
            factory.create("https://remote.example.invalid/api");
        return client.fetch(reference);
    }
}
~~~

This is an **architectural illustration**, assuming `LegacyRemoteClient` is defined in the project. Tests can stub `factory.create(...)` to return a mock client without intercepting every constructor. In the final design, a **port** abstracting `fetch` directly is often even simpler if the caller does not need to manage client lifecycles.

### 10.3. Extract Private Logic Instead of Reflexively Widening Visibility

Suppose a private method calculates taxes, converts currency, or evaluates multiple rules. If reaching every scenario through a single public entry point is awkward, extract a class such as `TaxCalculator` or `ReferenceKeyFormatter` taking pure data and returning pure results.

There is no need to change a `private` helper to `public` solely for JUnit to call it. Widening visibility expands the API surface and invites other code to depend on what was meant to be an internal detail.

## 11. Legacy Tools: Do Not Default to Bytecode Interception

Legacy Java projects may use **PowerMock/PowerMockito**, JMockit, or reflection helpers to swap static methods, constructors, or private behavior in ways plain Mockito historically did not.

For example, when seeing `@RunWith(PowerMockRunner.class)`, `@PrepareForTest(...)`, `whenNew(...)`, or `Whitebox.invokeMethod(...)`, recognize that the test relies on an **extended mocking/initialization mechanism**. Such code may have been authored for JUnit 4 and specific Mockito/JDK versions.

### Risks to Document

- **Runners and extensions are not equivalent:** `@RunWith(...)` is JUnit 4; JUnit Jupiter uses `@ExtendWith(...)`. Swapping imports does not make legacy tooling work.
- **Custom classloaders and instrumentation:** altering class loading can conflict with the module system, agents, coverage tools, or frameworks.
- **JDK and Mockito upgrades:** old code may rely on altered APIs or incompatible `MockMaker`s.
- **Static scope and shared state:** tests may need sequential execution to avoid global state cross-talk.
- **Test fragility:** changing a private method signature or object creation mechanism breaks tests even when the public contract is unchanged.

With modern Mockito, **static/constructor mocking and some final classes** work without PowerMock in compatible setups. That **does not mean every PowerMock technique has a 1:1 replacement**, especially when legacy tests hook static initialization, private methods, or custom classloading.

Do not launch a library migration merely because an old tool's name sounds "unpleasant." First determine **which requirement the test protects**, which CI environment currently runs it, and the risk profile of changing it.

## 12. A Controlled Investigation and Modernization Workflow

### Step 1: Rewrite the Public Contract

Pick a meaningful scenario: inputs, simulated dependency states, outputs, exceptions, and observable side effects. Avoid starting with "which private method must we mock?" because that question assumes the implementation is the contract.

### Step 2: Diagram Hidden Dependencies

~~~text
LegacyReceiptService.issue(...)
     |
     +-- TextNormalizer.clean(...)    -> pure static
     |
     +-- LegacyClock.todayUtc()       -> time dependency
     |
     +-- private buildKey(...)        -> internal logic
     |
     +-- new LegacyRemoteClient(...)  -> dependency instantiation
                    |
                    +-- fetch(...)   -> external I/O
~~~

Label each node as **pure**, **non-deterministic**, **side effect**, **global state**, or **framework lifecycle**. Isolate only the nodes that genuinely require isolation.

### Step 3: Prefer Existing Substitution Points

If the service already has constructors or setters taking interfaces, use them directly. If dates come from `Clock`, pass `Clock.fixed`. If clients come from a factory, mock the factory/port. Never use scoped static or construction mocking when ordinary constructor injection already works.

### Step 4: If Production Cannot Change Yet, Scope Workarounds Tightly

Use `try-with-resources` for `MockedStatic`/`MockedConstruction`, open scopes inside the relevant test only, use specific arguments and results, and close scopes right after assertions. Avoid letting mocks outlive the scenario; never turn workarounds into suite-wide registries.

### Step 5: Write Characterization Tests Before Refactoring

A **characterization test** captures the currently observed public behavior of the system, including imperfect quirks relied upon for compatibility. It does not replace clarifying real requirements; it acts as a safety net while changing implementations.

For instance, record: whitespace-padded input yields trimmed output, dates format in UTC, gateway errors propagate. When refactoring, compare **contractual outputs and side effects**, without requiring `new` counts or private helper names to stay identical unless those are explicitly specified.

### Step 6: Separate Dependencies and Keep Two Testing Layers

- **Unit tests** with mocked `Clock`/ports/factories to verify business logic.
- **Integration/contract tests** with real clients, databases, framework contexts, or resources to verify adapters and lifecycles.

Do not delete all old tests the instant new unit tests pass. Ensure at least the critical boundaries of real dependencies remain covered at the appropriate layer.

## 13. Common Pitfalls

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Invoking every private method via reflection | Tests depend on implementation names and signatures. | Prefer public behavior; extract pure logic if needed. |
| Mocking pure static utilities | Complex setup with zero extra bug detection. | Run real code. |
| Failing to close `MockedStatic` | Scope can leak into subsequent tests on the same thread. | Always use `try-with-resources`. |
| Opening static mock on test thread, calling code on another executor | Stub may not apply due to thread scoping. | Inject dependency instance or create proper seams on workers. |
| Adding `@Mock Client` while service still does `new Client` | Service uses a different object; mock `verify` sees nothing. | Inject client/factory, or use temporary construction mocking. |
| Asserting a fixed constructor count | Test breaks when the service reuses clients without changing behavior. | Verify only when lifecycle is contractual; prefer asserting outcomes. |
| Treating construction mocking as a fix for static initializers | Cannot control all JVM classloading/initialization effects. | Move I/O out of static initialization. |
| Forcing `--add-opens` just to test private methods | Increases JVM configuration and module coupling. | Improve seams or test public APIs. |
| Mixing JUnit 4 PowerMock runner with Jupiter extensions | Test discovery and lifecycle may fail incompatibly. | Check versions and choose a step-by-step migration path. |
| Testing only mock clients and claiming real HTTP/DB works | Real adapter never executes. | Add integration/contract tests. |
| Using `reset` to mask leaked singleton/static state | Can miss state and fail under parallel execution. | Eliminate global mutable state; use per-test fixtures. |
| Assuming `final` classes/private constructors force PowerMock | Overgeneralization relative to modern tooling. | Evaluate actual Mockito/JDK APIs and dependency design. |

## 14. Practice Exercises

Complete the following exercises using `LegacyTestSeamsTest` or a similar legacy code example:

1. **Classify clues:** list every `private`, `static`, and `new` in `LegacyReceiptService`. Mark which is pure, which depends on time, and which performs potential I/O.
2. **Do not mock pure statics:** replace `TextNormalizer.clean(...)` with another pure function and test it directly. Explain why `MockedStatic` adds no value for this transformation.
3. **Spot reflection coupling:** sketch a test using `getDeclaredMethod("buildKey", ...)`. If you rename the helper while preserving public output, how do the reflection test and `issue(...)` test react differently?
4. **Control dates:** run the legacy test with `MockedStatic<LegacyClock>` fixing the date, then compare it with `Clock.fixed(...)` in `RefactoredReceiptService`.
5. **Observe constructors:** use `MockedConstruction<LegacyRemoteClient>`, inspect `context.arguments()` and `constructed()`. Why does `@Mock LegacyRemoteClient` alone fail to replace `new` objects?
6. **Invalid input:** verify that when `reference` is blank, the service throws **before** calling the clock or constructor. No client stubbing needed.
7. **External failures:** make the mock client throw an exception from `fetch`, and assert the error via the public API. List real HTTP concerns this test does not check.
8. **Avoid `new`-count coupling:** try switching the client to a factory that reuses instances. Which contract tests should continue passing, and which lifecycle tests need revisiting?
9. **Static initializers:** describe the classloading sequence for `static final CLIENT = connect()`. Why can a scope opened after the class has been used not undo its side effects?
10. **Legacy tools:** upon seeing `@PrepareForTest`, `whenNew`, and a custom runner, build a risk table for upgrading JDK/JUnit/Mockito without assuming 1:1 API translation.
11. **Two test layers:** design a unit test for the service using a mocked port and an integration test for the real HTTP/database adapter. What does each prove?
12. **Multithreading:** suppose the service calls `LegacyClock.todayUtc()` inside `CompletableFuture.supplyAsync(...)`. Explain why a static scope opened on the test thread may have no effect and propose injecting `Clock`.

### Checklist Before Picking a Specialized Testing Tool

- Which **public contract** needs protection: output, exception, or side effect?
- Does the private helper genuinely need direct testing or can it be exercised via the public API?
- Is the static method a **pure function**, or does it depend on time, environment, or global state?
- Does `new` instantiate a pure value object or an I/O dependency?
- Do static initializers, singletons, reflection factories, or framework proxies affect the fixture?
- Is the mock created by the test the **exact instance** used by the service?
- Are static/construction mock scopes properly closed, and could they be hit from other threads?
- Does the test depend unnecessarily on private method names, instantiation counts, or internal order?
- Can a small seam be introduced with `Clock`, an interface, a factory, or a provider?
- Are integration tests needed to verify the real adapter or lifecycle?
- If using legacy tools, have JDK/JUnit/Mockito compatibility and upgrade costs been verified?

**Completion criteria:** learners can spot tests directly coupled to private methods, static state, or special constructors/lifecycles; distinguish pure statics from statics needing control; apply scoped static/constructor mocking within narrow boundaries; and propose refactorings using public behavior, `Clock`, ports, or factories to reduce reliance on invasive instrumentation tools.

**Key takeaway:** seeing `private`, `static`, or `new` does not automatically mean code is untestable. What matters are **hidden dependencies, global state, initialization timing, and side effects**. Start from public behavior, isolate non-determinism just enough, avoid locking tests to implementations, and incrementally move dependencies to explicit boundaries so test suites stay resilient during refactoring.
