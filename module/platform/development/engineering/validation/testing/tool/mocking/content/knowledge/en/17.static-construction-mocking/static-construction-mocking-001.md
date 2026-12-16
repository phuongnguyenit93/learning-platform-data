# Identifying Scenarios That Require Replacing Static or `new` Calls

## 1. Why Do `static` and `new` Calls Make Unit Testing Difficult?

When writing Java unit tests with Mockito, we usually create **mocks** for collaborators passed via the constructor. That way, the real service still executes its business logic without needing a real database, network, or notification system.

However, legacy code sometimes **looks up dependencies directly** inside the method body:

~~~java
class LegacyArchiveService {
    boolean archive(String reportId) {
        String objectKey = reportId + "/" + DateSource.today();
        LegacyArchiveClient client =
            new LegacyArchiveClient("https://archive.example.invalid");
        return client.upload(objectKey);
    }
}
~~~

Two hard-to-control points here are:

1. `DateSource.today()` is a **static call**. The test cannot pass a fake `Clock` into the service to fix the date.
2. `new LegacyArchiveClient(...)` is **direct object instantiation**. The test cannot pass a pre-created mock into `LegacyArchiveService`'s constructor to avoid calling an external storage system.

When a test calls `archive(...)`, the service may depend on the actual date or create an I/O-capable client. A good unit test needs to **identify which boundaries must be isolated**, rather than mocking everything that appears in the code by default.

Mockito can replace behavior using **`mockStatic(...)`** and **`mockConstruction(...)`** in supported environments. However, these are typically tools for **handling hard-to-replace boundaries in legacy code**, not the first choice for new designs.

## 2. Identifying Which Cases Truly Need Replacement

Not every `static` or `new` is a "code smell" or needs to be mocked. Look at the role of the call in the test contract:

| Production call | Should it be replaced in a unit test? | Reason |
| --- | --- | --- |
| `LocalDate.now()`, `Instant.now()`, or a static clock-reading helper | **Usually yes**, if the result depends on time. | Fix the date so tests are deterministic and independent of the machine clock. Prefer injecting `Clock` if the code can be modified. |
| `UUID.randomUUID()` or a random code generator helper | **Possibly**, if a specific ID needs to be asserted. | Prefer injecting `Supplier<UUID>` or an ID generator. |
| Static helper calling the network, files, or global state | **Usually yes**, when tests should not touch infrastructure. | Isolate external side effects and hard-to-reproduce errors. |
| `new LegacyHttpClient(...)`, `new DatabaseConnector(...)` | **Usually yes** for legacy code where dependencies cannot be injected. | Avoid real I/O execution; control return values and exceptions. |
| `Math.max(a, b)`, `Objects.requireNonNull(x)` | **No** in ordinary tests. | Pure, deterministic functions; replacing them with mocks usually makes tests meaningless. |
| `new Money(100, "VND")`, `new ArrayList<>()` | **No**, unless there is a special requirement. | These create data/collections, not integration boundaries that need isolation. |
| `new Order(...)` or `new PaymentRequest(...)` | **No** if they are only domain objects. | Assert the object's contents instead of replacing object instantiation. |
| `System.currentTimeMillis()` or standard JDK classes that are hard to intercept | Prefer **changing the design to inject a time source**. | Not every JVM/JDK call is appropriate or supported for interception. |

**Pragmatic rule:** only consider static/constructor mocking when a call introduces **nondeterminism**, **side effects**, **external dependencies**, or **results that are hard to produce via test data**, and there is currently no injection path available as an alternative.

A pure static function returning the same result for the same inputs should usually run for real in a unit test. When inputs are fixed and everything runs in memory, `new` itself is not a problem.

## 3. Before Mocking: Identify What Unit Is Under Test

Consider three different goals:

- **Testing the service's rules:** you need to run the real `LegacyArchiveService`, while the date or external client can be faked.
- **Testing the object key generation logic:** you only need to assert the object key name when time is fixed; you do not need to imitate the entire client.
- **Testing `LegacyArchiveClient` itself:** you need to run the real client in an appropriate **integration/contract test**, rather than using a mock of the client itself to prove it works.

Boundary diagram in a unit test:

~~~text
               JUnit / Mockito
                     |
           Real LegacyArchiveService
                 /         \
                v           v
     DateSource.today()   new LegacyArchiveClient(...)
        [static mock]         [construction mock]
                \           /
                  Assertion
          (key, result, interactions)
~~~

A test like this can prove **the service handles simulated responses correctly**. It **does not prove** that the real client can connect, that the real constructor configures resources properly, or that the server accepts the data.

## 4. Mockito Tools: `MockedStatic` and `MockedConstruction`

### Replacing static calls with `mockStatic(...)`

~~~java
try (MockedStatic<DateSource> dates =
         mockStatic(DateSource.class)) {

    dates.when(DateSource::today)
         .thenReturn(LocalDate.of(2030, 1, 15));

    assertEquals(LocalDate.of(2030, 1, 15),
                 DateSource.today());
    dates.verify(DateSource::today);
}
~~~

`MockedStatic<DateSource>` is a **scope**. While the scope is open, matching static calls on the thread where it was created are controlled by Mockito. `try-with-resources` calls `close()` at the end of the block, restoring normal behavior and preventing other tests from being affected.

**Do not use** `verify(DateSource.class)` like verifying an instance mock. For static mocking, the API to use is `dates.verify(() -> DateSource.method(...))` or the corresponding method reference.

### Replacing object creation with `mockConstruction(...)`

~~~java
try (MockedConstruction<LegacyArchiveClient> clients =
         mockConstruction(LegacyArchiveClient.class,
             (clientMock, context) -> {
                 when(clientMock.upload(anyString()))
                     .thenReturn(true);
             })) {

    // Any matching new LegacyArchiveClient(...) within the scope
    // on the current thread creates a constructed mock.

    LegacyArchiveClient client =
        new LegacyArchiveClient("https://archive.example.invalid");
    assertTrue(client.upload("INV-8/2030-01-15"));
    assertEquals(1, clients.constructed().size());
}
~~~

`mockConstruction(...)` does not return a single client. It returns a **scope controller**; each instantiation of the tracked class within the scope can create a new mock. `clients.constructed()` provides the list of instances created via constructor mocking in that scope.

Constructor interception should not be misunderstood as intercepting **every form of object creation in the JVM**, including before the scope opens or across all threads. Constructor mocking also depends on the mock maker, JVM instrumentation capabilities, and the supported execution scope.

## 5. Self-Contained JUnit 5/Mockito Example: When Both `static` and `new` Must Be Replaced

The following example uses **Java 17**, **JUnit Jupiter**, and **Mockito 5**. A Maven project with a test runner supporting JUnit Jupiter can use the illustrative dependencies:

~~~xml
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
~~~

These are **pinned reference versions**, not claims of the latest releases. On JVMs/Mockito setups that do not support inline instrumentation, static or construction mocking may be unavailable; section 9 discusses how to choose and handle this limitation.

Create `src/test/java/demo/StaticAndConstructionBoundaryTest.java`:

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
class StaticAndConstructionBoundaryTest {

    private static final String ENDPOINT =
        "https://archive.example.invalid";
    private static final LocalDate FIXED_DATE =
        LocalDate.of(2030, 1, 15);

    // Static time source: hard to control when legacy code calls it directly.
    static class DateSource {
        static LocalDate today() {
            return LocalDate.now(ZoneOffset.UTC);
        }
    }

    // External class directly created by the service via new.
    static class LegacyArchiveClient {
        private final String endpoint;

        LegacyArchiveClient(String endpoint) {
            this.endpoint = endpoint;
        }

        boolean upload(String objectKey) {
            // Illustrative code: must not be called for real in unit tests.
            throw new IllegalStateException(
                "Do not call real client in unit tests: " + endpoint);
        }
    }

    static final class LegacyArchiveService {
        private final String endpoint;

        LegacyArchiveService(String endpoint) {
            this.endpoint = endpoint;
        }

        String objectKey(String reportId) {
            return reportId + "/" + DateSource.today();
        }

        boolean archive(String reportId) {
            if (reportId == null || reportId.isBlank()) {
                throw new IllegalArgumentException(
                    "Invalid reportId");
            }

            String key = objectKey(reportId);
            LegacyArchiveClient client =
                new LegacyArchiveClient(endpoint);
            return client.upload(key);
        }
    }

    // Dependency-injected design for comparison.
    interface ArchivePort {
        boolean upload(String objectKey);
    }

    static final class RefactoredArchiveService {
        private final Clock clock;
        private final ArchivePort port;

        RefactoredArchiveService(Clock clock, ArchivePort port) {
            this.clock = clock;
            this.port = port;
        }

        boolean archive(String reportId) {
            String key = reportId + "/" + LocalDate.now(clock);
            return port.upload(key);
        }
    }

    @Mock ArchivePort archivePort;

    @Test
    void staticMockMakesDateDependentKeyDeterministic() {
        LegacyArchiveService service =
            new LegacyArchiveService(ENDPOINT);

        try (MockedStatic<DateSource> dates =
                 mockStatic(DateSource.class)) {

            dates.when(DateSource::today).thenReturn(FIXED_DATE);

            assertEquals("INV-8/2030-01-15",
                         service.objectKey("INV-8"));
            dates.verify(DateSource::today, times(1));
        }
    }

    @Test
    void constructorMockAvoidsRealClientAndInspectsItsArguments() {
        LegacyArchiveService service =
            new LegacyArchiveService(ENDPOINT);

        try (MockedStatic<DateSource> dates =
                 mockStatic(DateSource.class);
             MockedConstruction<LegacyArchiveClient> clients =
                 mockConstruction(LegacyArchiveClient.class,
                     (clientMock, context) -> {
                         assertEquals(List.of(ENDPOINT),
                                      context.arguments());
                         when(clientMock.upload(anyString()))
                             .thenReturn(true);
                     })) {

            dates.when(DateSource::today).thenReturn(FIXED_DATE);

            assertTrue(service.archive("INV-8"));

            assertEquals(1, clients.constructed().size());
            LegacyArchiveClient created =
                clients.constructed().get(0);

            verify(created).upload("INV-8/2030-01-15");
            dates.verify(DateSource::today);
        }
    }

    @Test
    void mockedConstructedClientCanSimulateRemoteFailure() {
        LegacyArchiveService service =
            new LegacyArchiveService(ENDPOINT);

        try (MockedConstruction<LegacyArchiveClient> clients =
                 mockConstruction(LegacyArchiveClient.class,
                     (clientMock, context) ->
                         when(clientMock.upload(anyString()))
                             .thenThrow(new IllegalStateException(
                                 "Archive unavailable")))) {

            IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.archive("INV-9"));

            assertEquals("Archive unavailable", error.getMessage());
            assertEquals(1, clients.constructed().size());
        }
    }

    @Test
    void invalidRequestDoesNotCreateClient() {
        LegacyArchiveService service =
            new LegacyArchiveService(ENDPOINT);

        try (MockedConstruction<LegacyArchiveClient> clients =
                 mockConstruction(LegacyArchiveClient.class)) {

            assertThrows(IllegalArgumentException.class,
                () -> service.archive(" "));
            assertTrue(clients.constructed().isEmpty());
        }
    }

    @Test
    void dependencyInjectionUsuallyNeedsNoStaticOrConstructionMock() {
        Clock fixedClock = Clock.fixed(
            Instant.parse("2030-01-15T12:00:00Z"),
            ZoneOffset.UTC);

        when(archivePort.upload("INV-10/2030-01-15"))
            .thenReturn(true);

        RefactoredArchiveService service =
            new RefactoredArchiveService(fixedClock, archivePort);

        assertTrue(service.archive("INV-10"));
        verify(archivePort).upload("INV-10/2030-01-15");
    }
}
~~~

With Maven Surefire configured for JUnit Jupiter, you can run:

~~~powershell
mvn -Dtest=StaticAndConstructionBoundaryTest test
~~~

The expected result for the example is **5 tests, 0 failures, 0 errors** when the environment supports static and construction mocking. This lesson does not require running the build during content creation.

### Understanding Each Test

1. **Fixing the date:** the first test only needs `mockStatic(DateSource.class)` because the goal is the `objectKey` format. Do not create or mock a client to test a helper that does not use the client.
2. **Isolating constructor and I/O:** the second test needs both a fixed date and a fake client. The `mockConstruction` initializer callback confirms the constructor received the right endpoint; `constructed()` lets us retrieve the mock actually created by the service to call `verify(upload)`.
3. **Simulating failure:** the third test configures the `upload` method on each constructed mock to throw an exception. Since the service does not catch the exception, the error propagates to the caller. This is a **failure from the mocked upload operation**, not testing the real constructor.
4. **Not creating a client on invalid input:** the fourth test opens a construction scope and asserts no instance was created. This is meaningful if the contract requires validation before any external operation.
5. **Redesigned version:** the final test injects `Clock` and `ArchivePort`. No `mockStatic` or `mockConstruction` is needed, and the mock dependency is explicit in the service constructor.

## 6. Choosing the Right Scope and How to Verify Interactions

### For static mocking

When using `MockedStatic<T>`, save the handle, stub, and verify **on that handle**:

~~~java
try (MockedStatic<DateSource> dates = mockStatic(DateSource.class)) {
    dates.when(DateSource::today).thenReturn(FIXED_DATE);

    service.objectKey("INV-8");

    dates.verify(DateSource::today);
}
~~~

Do not open `mockStatic(DateSource.class)` in `@BeforeAll` and leave it alive across multiple tests unless there is a very specific reason. If you forget `close()`, the static mock can affect other calls on the same thread; tests running in different orders may behave unpredictably.

A normal static mock does not invoke the real implementations of all unstubbed static methods on the mocked class; it applies the default answer to calls without a matching stub. If you only need to replace **one** behavior in a helper with many methods, consider the impact on the other static methods or use a design that allows injection.

### For construction mocking

`MockedConstruction<T>.constructed()` shows **the constructed mocks created within the scope**, which does not mean every `new T(...)` across the entire JVM was replaced. To inspect constructor arguments, use `context.arguments()` in the initializer; to verify object behavior, retrieve the instance from `constructed()` and use `verify(...)`.

Example:

~~~java
try (MockedConstruction<LegacyArchiveClient> clients =
         mockConstruction(LegacyArchiveClient.class,
             (clientMock, context) -> {
                 assertEquals(1, context.arguments().size());
                 assertEquals(ENDPOINT, context.arguments().get(0));
                 when(clientMock.upload(anyString())).thenReturn(true);
             })) {

    service.archive("INV-8");
    assertEquals(1, clients.constructed().size());
    verify(clients.constructed().get(0)).upload(anyString());
}
~~~

This is how to verify **outbound boundary calls** when the business requirement genuinely needs to know they happened. If the service could swap the client for an equivalent factory without changing the result, asserting too tightly on `new` and the instantiation count will make the test brittle.

### Scopes do not automatically propagate across all threads

Mockito's static and construction mocks are **scoped to the thread that created the scope** in typical mechanisms. If production code spawns another thread and calls `DateSource.today()` or `new LegacyArchiveClient(...)` there, do not assume the scope on the test thread will intercept it.

For multithreaded tasks, asynchronous interactions, or constructor calls inside callbacks running on a real executor, prefer a design that injects `Clock`, a factory, or a client via an interface, and use an appropriate test to verify asynchronous behavior. Do not fix a test by opening a global scope or relying on accidental execution ordering.

## 7. When Should You Refactor Instead of Using Static/Constructor Mocks?

A maintainable unit test usually has its dependencies **visible in the constructor**:

~~~java
interface ArchivePort {
    boolean upload(String objectKey);
}

final class ArchiveService {
    private final Clock clock;
    private final ArchivePort port;

    ArchiveService(Clock clock, ArchivePort port) {
        this.clock = clock;
        this.port = port;
    }

    boolean archive(String reportId) {
        String key = reportId + "/" + LocalDate.now(clock);
        return port.upload(key);
    }
}
~~~

This is a **standalone design version** for comparison, not a snippet to paste into the test file that already has `RefactoredArchiveService`. With this design:

- Tests use `Clock.fixed(...)` to fix the date; they do not mock a JDK static method.
- Tests use `@Mock ArchivePort` or an in-memory fake; there is no need to intercept client `new` calls.
- Production can pass a real adapter for `ArchivePort` and `Clock.systemUTC()`.
- A separate integration test verifies that the real adapter uses the endpoint, authentication, serialization, or network as promised.

If the client needs a fresh instance per request, you can inject a **factory** such as `ArchiveClientFactory` or `Supplier<ArchiveClient>`. Then tests mock the factory and the client without mocking constructors via instrumentation.

**No need to refactor every `new`:** creating DTOs, collections, value objects, or objects containing pure business rules inside the service is normal Java. Only extract **dependencies with external effects or nondeterminism** so tests can control them.

## 8. Static Mocking and Constructor Mocking Do Not Replace Other Tests

| Scenario to test | Appropriate test | Why |
| --- | --- | --- |
| Service builds the right key for a predetermined date | Unit test with `Clock.fixed` or scoped `MockedStatic`. | Verifies key-building logic deterministically. |
| Service sends the right data through the archive port | Unit test with mocked `ArchivePort` or construction mock in legacy code. | Verifies interaction at the boundary. |
| Real client serializes data and calls the right HTTP endpoint | Integration/contract test with real adapter and test server. | Mocks do not perform real HTTP. |
| Real constructor configures TLS, credentials, or connections | Integration test for the real implementation. | Construction mocks skip the initialization logic that needs verification. |
| Logic handling races, timeouts, or worker-thread calls | Async test / integration test with proper synchronization. | Scoped mocking has thread limits and does not prove scheduling by itself. |

**Especially:** `mockConstruction(...)` may **not run the real constructor** of mocked instances inside the scope. A test passing thanks to construction mocking **does not prove** the constructor can run successfully with production configuration. If the goal is to test the constructor, instantiate the real object in a separate test instead of replacing the constructor of the object under test.

## 9. Environment Requirements and Technical Limitations

With modern Mockito on a **supported desktop JVM**, static and constructor mocking typically rely on the **inline mock maker** and bytecode instrumentation. Mockito 5 uses the inline mock maker by default in many common JVM setups, but **not every runtime** has identical support—for example, certain Android environments, JVMs with restricted instrumentation, or different mock maker configurations.

Errors such as *static mocks are not supported* or *mock maker does not support construction mocks* indicate that you should check the Mockito version, JDK, mock maker configuration, and the environment's ability to attach a Java agent. Do not automatically add arbitrary dependencies or instrumentation flags just to make a static-mock-dependent test run.

Limitations to keep in mind:

- **Applies only within scope:** calls that already occurred before `mockStatic/mockConstruction` do not have history rewritten.
- **Thread-scoped:** do not assume calls from another thread are replaced.
- **Static initializers:** mocking is not a safe way to disable all static initialization that has already run or may run when the JVM loads a class.
- **Static final constants:** compile-time constants like `public static final String BASE = "x"` are typically inlined by the compiler, not method calls for `mockStatic` to intercept.
- **Special JDK code:** do not assume every class/method in the standard library is appropriate or allowed to be mocked; replacing time/randomness sources with abstractions is usually clearer.
- **Does not cover real contracts:** static/constructor mocks only confirm how the service calls a dependency in a unit test.

Test documentation should clearly state **why** interception had to be used. If the project still allows modifying production code, moving to constructor injection usually yields clearer testability and architecture.

## 10. Common Errors and Misconceptions

| Symptom | Misconception or cause | How to handle |
| --- | --- | --- |
| Test changes result depending on the date it runs | Calling a real static clock or using `LocalDate.now()` directly. | Inject `Clock`; if stuck with legacy code, use a scoped `MockedStatic`. |
| Unit test accidentally connects to the network | Service directly `new`s the real client. | Inject an interface/factory, or scope `mockConstruction`. |
| After one test, the static helper stays mocked | Forgot to `close()` the static mock. | Use `try-with-resources` in each test. |
| `verify(mock)` does not see the static call | Static methods are not verified through an instance mock. | Use `MockedStatic.verify(...)`. |
| `constructed().isEmpty()` even though the service calls the client | Client may have been created on another thread, before the scope, or on a different class than intercepted. | Identify the exact thread/scope/class; consider injecting a factory. |
| Test passes but the real constructor fails | Constructor mock does not execute real initialization logic. | Test the real constructor/adapter at the integration level. |
| Having to mock even `Math.max` and `new ArrayList` | Over-isolating pure computations or data. | Let these run for real; only mock nondeterministic boundaries. |
| Test is hard to read due to many nested static/constructor scopes | Service implicitly depends on many external sources. | Prefer refactoring to dependency injection and separating responsibilities. |
| Static test passes alone but fails when run in parallel | Scope, thread, or test configuration invalidates assumptions. | Keep scopes short, do not share handles, and check thread scope and mock maker. |

## 11. Practice Exercises and Decision Checklist

Practice with `StaticAndConstructionBoundaryTest`:

1. In `staticMockMakesDateDependentKeyDeterministic`, change `FIXED_DATE` to another date and update the expected key. Explain why the test does not depend on the actual date.
2. In `constructorMockAvoidsRealClientAndInspectsItsArguments`, change the endpoint passed to `LegacyArchiveService` while keeping the old `context.arguments()` assertion. Observe the failure and identify the exact argument the constructor must receive.
3. Remove the construction scope of the second test in a separate experiment: the real client will execute `upload(...)` and throw the exception simulating external effects; restore the scope after observing. **Do not perform this experiment if your application's real client can hit the network or write data**.
4. Configure the constructed mock so `upload(...)` returns `false`, then verify the service returns `false`. Do not change verification to assume "success" when the port rejected it.
5. Add a test checking `LegacyArchiveService.archive(" ")`: it must throw `IllegalArgumentException` and not create a client. Consider whether verifying constructor count truly belongs to the service's contract.
6. Compare the test using `Clock.fixed` + `@Mock ArchivePort` against the test using both `MockedStatic` and `MockedConstruction`. Evaluate code readability, breakage when changing implementation, and amount of setup.

Before deciding to use static/constructor mocking, ask yourself:

- **Is there an external dependency or nondeterministic source that truly needs isolation?**
- **Can we pass `Clock`, `Supplier`, an interface, or a factory via the constructor instead of intercepting?**
- **Is this a unit test of the service or an integration test of the real client/constructor?**
- **Does the current Mockito/JVM setup support instrumentation, and are the calls in the same thread/scope?**
- **Are assertions verifying business outcomes, or accidentally locking onto the service using `static`/`new`?**

**Completion criteria:** learners can look at Java code and distinguish a pure `static` or a `new` creating a value object from a **hard-to-control call that needs replacement**; understand the role of `MockedStatic`/`MockedConstruction` and `try-with-resources`; and know when to prefer injecting `Clock`, an interface, or a factory for stable unit tests.

**Remember:** not every `static` or `new` needs mocking. Only replace calls that introduce time dependence, randomness, I/O, or side effects that the test must isolate. For legacy code, `mockStatic` and `mockConstruction` help build controlled scenarios; for new designs, dependency injection is usually clearer and makes tests less brittle during refactoring.
