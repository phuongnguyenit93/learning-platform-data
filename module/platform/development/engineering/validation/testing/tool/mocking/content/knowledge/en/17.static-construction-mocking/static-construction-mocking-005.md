# Thread Scope and Risks When Static Mocks Cross Threads

## 1. The Problem: A Test Mocks a Static Method, but Work Runs on Another Thread

In Java, a `static` call sometimes retrieves the current time, region code, configuration parameter, or accesses an external system. For legacy code where dependencies cannot yet be passed via the constructor, Mockito allows replacing static behavior with `mockStatic(...)`. This tool is helpful for isolating unit tests, provided you understand **thread scope** properly.

Consider a service that builds a routing label:

~~~java
final class RegionFlags {
    static String region() {
        return "REAL";
    }
}

final class RoutingService {
    String route() {
        return "route:" + RegionFlags.region();
    }
}
~~~

In a test running sequentially on a single thread, we can write:

~~~java
RoutingService service = new RoutingService();

try (MockedStatic<RegionFlags> flags =
         Mockito.mockStatic(RegionFlags.class)) {
    flags.when(RegionFlags::region).thenReturn("TEST");

    assertEquals("route:TEST", service.route());
}
~~~

However, if `RoutingService.route()` executes inside an `ExecutorService` on **another thread**, the static mock currently open on the test thread **does not follow** that call. In Mockito versions supporting scoped static mocking, the `MockedStatic` controller is **thread-local**: calls on the registered thread are intercepted; calls from other threads are not automatically intercepted by that same scope.

Therefore, in this example, a task on another thread will typically see the real `RegionFlags.region()` and return `"REAL"`, not `"TEST"`. In a real system, the consequence is worse than a wrong assertion: the background task might read the real clock, access global configuration, or perform I/O that the unit test assumed was isolated.

**Key takeaway:** `mockStatic` is not a global switch that "replaces all static calls to the class across the entire JVM". It is a mocking scope with a specific lifecycle and owning thread.

## 2. Lifecycle of `MockedStatic`

A standard pattern:

~~~java
try (MockedStatic<RegionFlags> flags =
         mockStatic(RegionFlags.class)) {
    flags.when(RegionFlags::region).thenReturn("TEST");
    // Call the logic under test on the thread that created the scope.
}
// The scope is closed here; normal static behavior resumes.
~~~

`MockedStatic<T>` implements `AutoCloseable`, so `try-with-resources` guarantees calling `close()` even if an assertion throws an exception. This handle **must not be treated as safe to use arbitrarily across multiple threads**: configuring, verifying, and closing the scope should be done on the thread that created it.

Viewed along a timeline:

~~~text
JUnit test thread (A)                  Executor worker thread (B)
-------------------------             ----------------------------
mockStatic(RegionFlags.class)
  |
  | when(region()).thenReturn("TEST")
  |
  | service.route()
  | -> region() is "TEST"
  |
  | supplyAsync(service::route)  -----> service.route()
  |                                     -> region() is "REAL"
  | <------------- future result ------|
  |
close static mock
  |
service.route()
-> region() is "REAL"
~~~

This example uses a real implementation that **deterministically** returns `"REAL"` so the discrepancy is clear. If the real static method reads the environment or makes network calls, behavior on thread B can be flaky, produce side effects, or fail differently across machines.

### What the scope guarantees and does not guarantee

| Scenario | What can be expected |
| --- | --- |
| Call to `RegionFlags.region()` on thread A, within scope and matching stub | Receives `"TEST"`. |
| Call on thread A after scope has called `close()` | Executes the real static method. |
| Call on thread B when only thread A opened the scope | Does not inherit A's static mock; typically runs the real method. |
| Thread B opens its own `mockStatic(RegionFlags.class)` | Separate scope on B applies to calls on B during that lifetime. |
| Test passes the `MockedStatic` handle itself from A to B | Not a safe/valid way to "propagate scope". |
| A task starts after thread A has closed its scope | A's scope no longer exists; prior stubbing cannot be expected to remain active. |

**Do not confuse scope with wall-clock time:** having the scope open **is not enough** if the call to intercept occurs on a different thread.

## 3. Self-Contained JUnit 5 and Mockito Example: Observing the Difference Between Two Threads

The practice below uses **Java 17**, JUnit Jupiter, and Mockito 5 on a JVM supporting the inline mock maker. With Maven, you can declare:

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

The versions are illustrative only, not claimed as the latest. Static mocking requires a compatible runtime and mock maker. The test uses an `ExecutorService` managed by the test itself instead of implicitly running on `ForkJoinPool.commonPool()`, making it clear that the task genuinely runs on another thread.

Create `src/test/java/demo/StaticMockThreadScopeTest.java`:

~~~java
package demo;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.MockedStatic;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class StaticMockThreadScopeTest {

    static final class RegionFlags {
        static String region() {
            // Use a constant so the test does not depend on OS/time/network.
            return "REAL";
        }
    }

    static final class RoutingService {
        String route() {
            return "route:" + RegionFlags.region();
        }

        CompletableFuture<String> routeAsync(Executor executor) {
            return CompletableFuture.supplyAsync(this::route, executor);
        }
    }

    interface RegionProvider {
        String region();
    }

    static final class InjectedRoutingService {
        private final RegionProvider provider;

        InjectedRoutingService(RegionProvider provider) {
            this.provider = provider;
        }

        String route() {
            return "route:" + provider.region();
        }

        CompletableFuture<String> routeAsync(Executor executor) {
            return CompletableFuture.supplyAsync(this::route, executor);
        }
    }

    @Mock
    RegionProvider regionProvider;

    @Test
    void staticMockAppliesOnOwnerThreadAndRestoresAfterClose() {
        RoutingService service = new RoutingService();

        assertEquals("route:REAL", service.route());

        try (MockedStatic<RegionFlags> flags =
                 mockStatic(RegionFlags.class)) {
            flags.when(RegionFlags::region).thenReturn("TEST");

            assertEquals("route:TEST", service.route());
            flags.verify(RegionFlags::region, times(1));
        }

        assertEquals("route:REAL", service.route());
    }

    @Test
    void staticMockOnTestThreadDoesNotApplyOnWorkerThread()
            throws Exception {

        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            RoutingService service = new RoutingService();

            try (MockedStatic<RegionFlags> flags =
                     mockStatic(RegionFlags.class)) {
                flags.when(RegionFlags::region).thenReturn("TEST");

                // Call on the thread owning the scope receives the mocked value.
                assertEquals("route:TEST", service.route());

                // Callable runs on the worker thread, does not receive the scope.
                String asynchronous =
                    service.routeAsync(worker)
                           .get(5, TimeUnit.SECONDS);

                assertEquals("route:REAL", asynchronous);

                // Only one call on the thread tracked by the scope.
                flags.verify(RegionFlags::region, times(1));
            }
        } finally {
            worker.shutdownNow();
        }
    }

    @Test
    void scopeCreatedInsideWorkerAppliesInsideThatWorker()
            throws Exception {

        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            RoutingService service = new RoutingService();

            Future<String> result = worker.submit(() -> {
                // Create, use, verify, and close scope on the same worker.
                try (MockedStatic<RegionFlags> flags =
                         mockStatic(RegionFlags.class)) {
                    flags.when(RegionFlags::region).thenReturn("WORKER");

                    String label = service.route();
                    flags.verify(RegionFlags::region, times(1));
                    return label;
                }
            });

            assertEquals("route:WORKER",
                         result.get(5, TimeUnit.SECONDS));

            // Test thread has no open static mock, so it runs for real.
            assertEquals("route:REAL", service.route());
        } finally {
            worker.shutdownNow();
        }
    }

    @Test
    void injectedProviderWorksAcrossExecutorBoundary()
            throws Exception {

        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            // An ordinary mock dependency injected into the service.
            when(regionProvider.region()).thenReturn("TEST");

            InjectedRoutingService service =
                new InjectedRoutingService(regionProvider);

            String result =
                service.routeAsync(worker).get(5, TimeUnit.SECONDS);

            assertEquals("route:TEST", result);

            // Verify only after the future completes.
            verify(regionProvider).region();
        } finally {
            worker.shutdownNow();
        }
    }
}
~~~

The scenarios illustrate four distinct points:

1. **Scope on the current thread:** static calls are stubbed inside the `try` block, while after `close()` the real value is returned.
2. **Does not cross executors automatically:** thread A has enabled the mock, yet thread B runs the real `RegionFlags.region()`, even while A's scope is still open.
3. **Creating the scope on the right thread:** when the behavior to simulate runs on B, the test can open the scope directly inside the task running on B; it must close the scope there too. This technique demonstrates the limitation, **not** a reason to scatter `mockStatic` into production code.
4. **Dependency injection:** a `RegionProvider` is passed directly to the service, so the service receives the same dependency when running in an executor without relying on a thread-local static mock.

The last test triggers a single call on the worker and only verifies from the test thread **after `Future.get(...)` completes**. In multithreaded unit tests, avoid stubbing/verifying a mock concurrently while other threads are still mutating its interaction history; synchronize the verification point explicitly.

Run the example in a Maven project configured with Surefire supporting JUnit Jupiter:

~~~powershell
mvn -Dtest=StaticMockThreadScopeTest test
~~~

The expected result in a supported environment is **4 tests, 0 failures, 0 errors**. This is the expected outcome based on the illustrative code, not a claim that the test was executed in the current workspace.

## 4. Why Does `CompletableFuture` Easily Cause Test Misunderstandings?

Consider the snippet:

~~~java
try (MockedStatic<RegionFlags> flags =
         mockStatic(RegionFlags.class)) {
    flags.when(RegionFlags::region).thenReturn("TEST");

    CompletableFuture<String> pending =
        CompletableFuture.supplyAsync(service::route);

    assertEquals("route:TEST", pending.join()); // WRONG assumption!
}
~~~

This example **deliberately illustrates an invalid expectation**. `CompletableFuture.supplyAsync(...)` without an `Executor` normally runs on the default executor, such as the common pool, so there is no basis to believe its callback runs on the thread that opened `MockedStatic`. Consequently, an assertion assuming it always returns `"route:TEST"` is conceptually wrong.

Even though both pieces of code are written **inside the same `try` block**, they are not necessarily executed on the same thread. A `MockedStatic` scope is not a value implicitly propagated down an asynchronous call tree.

Do not fix this by doing the following:

- Adding `Thread.sleep(...)` before the assertion hoping the scope applies.
- Increasing timeouts to "give the mock time to take effect".
- Passing a `MockedStatic` handle to the worker and calling `when/verify/close` from there.
- Letting the test rely on `supplyAsync` accidentally running inline or on the same thread.

Rather, **externalize the dependency via the constructor**, or if you must test a legacy static call on a worker, create and close the scope directly inside a test-managed worker.

### With `thenApply`, `thenApplyAsync`, and callbacks

The choice of scheduler affects where code executes:

| How it runs | Guaranteed to run on the thread that opened the static mock? |
| --- | --- |
| Calling method directly on the test thread | Yes, if the method itself continues running on this thread. |
| `CompletableFuture.supplyAsync(...)` | No. Typically runs on another executor. |
| `thenApplyAsync(...)` | No. Actively schedules the task onto an executor. |
| `thenApply(...)` without `Async` | Should not be assumed to always run on one fixed thread; execution location depends on future state and whichever thread completed the prior step. |
| `ExecutorService.submit(...)` | Does not inherit the submitting thread's scope. |
| Callback invoked by a networking library on an event loop | No, unless the scope was actually created on that exact thread and is still open at that moment. |

**Do not equate "same request", "same correlation ID", or "same Java method" with "same thread".** Thread locality is about the thread actually executing the code, not the business semantics of the task.

## 5. Signs of a Thread-Scope Bug

When a static-mocking test runs reliably when invoked synchronously yet fails once an executor is added, check these questions:

| Symptom | Primary hypothesis | How to check |
| --- | --- | --- |
| Returns stubbed value on test thread, real value on worker | Static mock was opened on a different thread. | Inspect exactly where `mockStatic(...)` is called and where the static method executes. |
| `MockedStatic.verify(...)` does not record a call you thought happened | Call may have occurred on a thread outside the scope or did not match the stub. | Check execution thread, arguments, and code location being verified. |
| Async test reads real time / random values | `Clock` or generator sits in an unintercepted static helper. | Inject the time/ID source or create the scope at the call site if refactoring isn't possible yet. |
| Test occasionally passes alone but fails across the full suite | Thread/scheduling, late scope close, shared state, or order assumptions. | Ensure scoped mocks close properly, avoid shared handles, control the executor. |
| Another test starts seeing the static helper return fake values | Scope on a reused thread was not closed. | Use `try-with-resources`; do not hold scopes across multiple tests. |
| Test hangs/flakes waiting for a result | Future never completes, deadlock, or task is performing real I/O. | Bound wait times, inspect the task, isolate I/O with dependency injection. |

**Note:** a failure appearing when switching to async is not necessarily caused by Mockito. It could also stem from a race condition, deadlock, shared state, or an exception inside the future. Check the stack trace and verify which thread actually calls the static helper before drawing conclusions.

### Example that can cause unintended side effects

~~~java
// Suppose real LegacySettings.read() reads a file or makes a network call.
try (MockedStatic<LegacySettings> settings =
         mockStatic(LegacySettings.class)) {
    settings.when(LegacySettings::read).thenReturn("TEST");

    CompletableFuture<String> pending =
        CompletableFuture.supplyAsync(LegacySettings::read, worker);

    // Task on worker may run the REAL read().
    String value = pending.get(5, TimeUnit.SECONDS);
}
~~~

This is a **warning illustration**, not runnable standalone code since `LegacySettings` and `worker` are undeclared. Do not run this experiment with a real helper capable of writing data, sending requests, or performing hard-to-reverse actions.

## 6. Scope and Lifecycle: Avoiding Leaks Between Tests

With static mocks, lifecycle is part of correctness:

~~~java
@Test
void scopedMockIsReleased() {
    try (MockedStatic<RegionFlags> flags =
             mockStatic(RegionFlags.class)) {
        flags.when(RegionFlags::region).thenReturn("TEST");
        assertEquals("TEST", RegionFlags.region());
    }

    // Test runs for real on the same thread after close.
    assertEquals("REAL", RegionFlags.region());
}
~~~

If instead you open the scope manually and forget `close()`, the thread keeps the mock controller. Test runner thread pools frequently reuse threads; a later test can suffer from the forgotten scope. Trying to create a second static mock of the same class on the **same thread while the previous scope is still active** can also raise an error like "static mocking is already registered".

Rules to follow:

1. **Every scope has an owner:** create, configure, use, verify, and close on the same thread.
2. **Shortest possible scope:** open right before the behavior to isolate, close right after assert/verify.
3. **Do not keep static mocks in shared fields or `@BeforeAll`** unless you genuinely control all threads/lifecycles; usually use `try-with-resources` inside each test.
4. **Do not use a closed handle:** calling `when(...)` or `verify(...)` on a handle after `close()` is no longer valid.
5. **Do not pass scopes in a request context or Task:** it is not a mechanism for passing dependencies across threads.
6. **Do not try to close a scope on behalf of another thread:** if a scope is opened inside an executor, use `try-with-resources` inside that task itself.

### Distinguishing scope leaks from "global mocks"

Mockito's scoped static mocking **should not be described as changing a global method for all threads**. A scope left unclosed can leak fake behavior **on its owning thread**, especially when threads are reused. This differs from claiming every thread sees the same stub.

A test suite can run more safely in parallel when each test owns its own resources, though that does not mean every real interaction with shared static state is safe. If a real static method mutates shared state, a static mock on one thread **does not stop** other threads from mutating that state.

## 7. What Should You Do When You Really Need to Test Multiple Threads?

Choose the testing approach based on the contract:

### Option A — Inject an interface or `Supplier` (preferred)

New code can depend on:

~~~java
interface RegionProvider {
    String region();
}

final class RoutingService {
    private final RegionProvider provider;

    RoutingService(RegionProvider provider) {
        this.provider = provider;
    }

    String route() {
        return "route:" + provider.region();
    }
}
~~~

In tests, mock `RegionProvider` with Mockito or use a **simple stub**:

~~~java
RegionProvider fixedRegion = () -> "TEST";
RoutingService service = new RoutingService(fixedRegion);

assertEquals("route:TEST", service.route());
~~~

If it must run asynchronously, pass the service itself into the task or supply `RegionProvider` via the processor's constructor. Necessary data travels **by explicit reference**, independent of static/thread-local scopes. For time, use `Clock.fixed(...)`; for random IDs, consider `Supplier<UUID>`.

**Benefits:** tests rely less on inline instrumentation, no need to create scopes on every worker, dependency flow is easy to follow, and integration tests for the real adapter are easy to add.

### Option B — Intentionally use a synchronous executor to unit test logic

If the goal is purely **the calculation logic after work is dispatched**, rather than testing real thread handling, you can inject an `Executor` into the service and use a direct-running executor:

~~~java
Executor sameThread = Runnable::run;

try (MockedStatic<RegionFlags> flags =
         mockStatic(RegionFlags.class)) {
    flags.when(RegionFlags::region).thenReturn("TEST");

    RoutingService service = new RoutingService();
    assertEquals(
        "route:TEST",
        service.routeAsync(sameThread).join());
}
~~~

This executor runs the task **directly on the thread calling `execute(...)`**, so the static mock applies. However, that test **does not verify concurrency**, thread scheduling, deadlocks, or race conditions. Name the test and describe its objective accurately so readers do not mistake it for real thread testing.

### Option C — Create the scope inside the worker in a dedicated test

When legacy code cannot be refactored, you can create `MockedStatic` inside a task executed by a test-managed executor:

~~~java
Future<String> result = worker.submit(() -> {
    try (MockedStatic<RegionFlags> flags =
             mockStatic(RegionFlags.class)) {
        flags.when(RegionFlags::region).thenReturn("WORKER");
        return new RoutingService().route();
    }
});

assertEquals("route:WORKER",
             result.get(5, TimeUnit.SECONDS));
~~~

This is only an **abbreviated snippet** of the complete test in section 3: you must declare `worker` and shut down the executor in `finally`. It demonstrates an isolated scope working on the worker, not a mechanism for "sending mocks from the test thread to the worker". For production code where task creation is buried deep inside a library, tests often have no control over that thread; in those cases, dependency injection is the more reliable choice.

## 8. Consequences for `MockedConstruction`, Static Utilities, and Thread Context

**Constructor mocking** using `MockedConstruction<T>` is likewise a scoped interception mechanism on supported Mockito environments. When code instantiates objects with `new` on another thread, do not assume a construction scope opened on the test thread will intercept objects created on workers.

~~~java
try (MockedConstruction<LegacyClient> clients =
         mockConstruction(LegacyClient.class)) {
    // Only assume constructor interception within the scope
    // and on threads supported by Mockito.
    service.submitWorkToExecutor(worker);
}
~~~

This is **illustrative code**, without declaring `LegacyClient` or `service`. Do not drop it into a real test without verifying thread behavior, scope lifetime, and the original constructor's effects.

Concepts that are easily confused:

| Concept | Nature |
| --- | --- |
| `MockedStatic<T>` | Controller to replace static calls within a Mockito-managed scope. |
| `MockedConstruction<T>` | Controller to replace objects created by constructors within a Mockito-managed scope. |
| `ThreadLocal<T>` | Mechanism storing values per thread; data does not automatically transfer across executors. |
| `InheritableThreadLocal<T>` | Has specific inheritance rules when spawning new threads; **does not mean** thread pools inherit values from submitting threads. |
| `CompletableFuture<T>` | Result of asynchronous computation; does not automatically carry static mock contexts to the executing thread. |
| Injected dependency | An object passed explicitly via constructor/method, independent of Mockito's thread-local scope. |

Do not try to plug Mockito static scopes into "context propagation" libraries as though they were tracing contexts. Mocking is a test mechanism; real business propagation must go through explicit interfaces, parameters, well-designed request contexts, or dedicated abstractions.

## 9. Mistakes to Avoid When Writing Unit Tests with Static Mocks and Async Code

| Mistake | Why it is dangerous | Better way to write it |
| --- | --- | --- |
| Opening `mockStatic` on test thread then calling `supplyAsync`, expecting worker to read stub | Other threads do not inherit the scope automatically. | Inject dependencies; or create the scope inside the worker in a test-controlled setup. |
| Using `Thread.sleep` to wait for the scope to "spread" to another thread | This is not a latency issue. | Identify and control the thread owning the scope. |
| Using `ForkJoinPool.commonPool()` when deterministic test repeatability is needed | Hard to control scheduling and which thread is used. | Pass an explicit `Executor` with managed lifecycle. |
| Not closing `MockedStatic` | Owning thread stays mocked in subsequent tests. | `try-with-resources` where the scope is opened. |
| Trying to verify a static invocation from another thread via the test thread's handle | History does not belong to the test scope being verified. | Verify in the right scope or test via meaningful output/side effects. |
| Test simultaneously mocks static behavior and triggers external I/O on a worker | Test thinks it is isolated while the worker runs the real implementation. | Inject an I/O port or use an integration test in a safe environment. |
| Test uses a regular mock and verifies before the future completes | Call may not have happened yet; verification depends on a race. | Wait for future completion with a clear timeout, then verify. |
| Shutting down executor before task completes, or skipping cleanup | Drops tasks, leaks threads, hangs tests. | Manage executor in `try/finally`, await results, and shut down. |
| Using `verifyNoMoreInteractions` to lock down every async event | Tests become brittle to scheduling/refactoring. | Only verify effects belonging to the business contract. |

### Observing and diagnosing without making tests brittle

When suspecting the wrong thread, you can **temporarily** log `Thread.currentThread().getName()` in a test, though thread names are not permanently guaranteed identifiers. If an assertion about thread boundaries is needed in a technical test, you can capture `Thread.currentThread()` at scope creation and inside the task and compare the `Thread` instances directly; do not rely solely on thread names or log order as proof.

There is no need to verify every `RegionFlags.region()` call in tests that only care about the `route` output. Verification adds value when an interaction is part of the contract, yet static mocking itself is already a technical detail to keep in check. Avoid turning the current implementation into a rigid chain of assertions.

## 10. Practice Exercises

Perform the following experiments independently with `StaticMockThreadScopeTest`:

1. **Change stubbed output:** in the first test, change `"TEST"` to `"TEST-HCM"` and update the assertion inside the scope. Confirm it is still `"REAL"` after `close()`.
2. **Demonstrate non-propagation of scope:** in the second test, keep `MockedStatic` open and call `service.routeAsync(worker)` multiple times sequentially. Explain why the worker still returns `"route:REAL"`. Do not add `sleep` to try changing the result.
3. **Scope on worker:** change the stub in the third test to `"WORKER-2"`. Verify only the task opening the scope receives this value, while the test thread remains unaffected.
4. **Try two independent workers:** create two different `ExecutorService` instances; each worker opens, uses, and closes its own static scope with different values. Compare with opening only a single scope on the test thread.
5. **Direct executor:** use `Executor direct = Runnable::run` with `routeAsync(direct)` while the scope is open on the test thread. Explain why the test passes with `"TEST"` yet does **not** test concurrency.
6. **Redesign:** convert `RegionFlags.region()` into an injected `RegionProvider`, or use `Supplier<String>`. Compare setup overhead, isolation level, and testability when moving from synchronous to asynchronous execution.
7. **Risk scenario:** suppose the real static method reads a configuration file. Write a test plan ensuring it **is never called on a worker** by changing the architecture, rather than only adding `mockStatic` on the test thread.

**Completion criteria:** learners can explain that a `MockedStatic` belongs to the scope of the thread that created it; does not automatically take effect inside an `ExecutorService`/`CompletableFuture` running on another thread; can manage scope on the right thread when demonstrating the mechanism; and know to prefer dependency injection so tests are clear, deterministic, and independent of thread-local interception.

**Remember:** static mocking in Mockito is a scoped tool, not a global replacement across all threads. **Creating a scope on A does not make static calls on B receive A's stubs**. Always close scopes with `try-with-resources`, avoid verifying before tasks complete, and never assume a unit test using static mocks has isolated all asynchronous work. For new code, passing `Clock`, interfaces, factories, or `Supplier` via dependency injection is usually safer and less brittle during refactoring.
