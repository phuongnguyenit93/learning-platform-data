# Static Mocks, Construction Mocks, and Thread Boundaries

## Learning Objectives

A Java unit test can open `Mockito.mockStatic(...)` or `Mockito.mockConstruction(...)` on the **JUnit runner thread**, and then invoke a service that uses `CompletableFuture.supplyAsync(...)` to execute work on a **worker thread**. If you expect `static` calls or `new` expressions inside the worker to automatically be mocked as well, the test can mislead you: these scoped mocks **do not automatically propagate their scope to other threads**.

In the **Asynchronous and Multithreaded** chapter of the test double and Mockito practice module, you will:

- Distinguish a **mock instance** passed as an object from thread-scoped `MockedStatic<T>` and `MockedConstruction<T>`.
- Know when `static` and constructor calls are intercepted versus when real code continues to run.
- Write deterministic JUnit 5 tests using `ExecutorService`, `Future.get(timeout, ...)`, `MockedStatic`, and `MockedConstruction`.
- Understand why `CompletableFuture.thenApply(...)` has no fixed thread guarantee, whereas `thenApplyAsync(..., executor)` makes the callback executor explicit.
- Use `try-with-resources` to close scoped mocks and avoid leaking configuration into another test on the same thread.
- Replace brittle `static`/`new` mocking with **constructor injection**, `Clock`, factories/interfaces, and Mockito `@Mock` in asynchronous code.
- Assert `CompletableFuture` outcomes and interactions after work completes, avoiding `Thread.sleep` and premature verification.
- Recognize the boundaries of unit tests: they do not by themselves prove code is safe against race conditions, transactions, or external resources.

## 1. Context: The Test Caller Thread Is Not the Worker Thread

In an application:

```java
CompletableFuture<String> result =
    CompletableFuture.supplyAsync(
        () -> SomeUtility.readValue(),
        workerExecutor
    );
```

`supplyAsync` is invoked on the current thread, yet the lambda is **handed off to the executor**. When the executor runs the task on another worker, `SomeUtility.readValue()` executes on the **worker's thread**, not the thread that called `supplyAsync`.

This affects mechanisms tied to thread context, especially Mockito's scoped static/constructor mocking.

```mermaid
sequenceDiagram
    participant T as JUnit thread
    participant M as Mockito scoped controller
    participant E as Executor
    participant W as Worker thread
    T->>M: mockStatic(BuildTag.class)
    T->>M: stub BuildTag.value() = "MOCK"
    T->>E: supplyAsync(BuildTag::value)
    E->>W: run lambda
    W->>W: real BuildTag.value()
    W-->>T: "REAL" via Future
    Note over T,M: Scoped mock is still open on JUnit thread
    T->>M: close()
```

**Do not assume** Mockito automatically propagates scope just because a task is a "child" of the thread that created the mock. An executor accepting a task and a thread owning a static mock are two separate scopes.

## 2. Three Mock Types Have Different Ownership Mechanisms

| Tool | What does it control? | Practical scope to watch out for |
|---|---|---|
| `@Mock Gateway` or `mock(Gateway.class)` | **A concrete mock object** passed to the SUT | Workers can invoke that same mock object if the SUT passes/holds the reference |
| `MockedStatic<Utility>` | Calls to `Utility.staticMethod(...)` | **Registered on the thread creating the scope**; does not apply to worker threads |
| `MockedConstruction<Client>` | `new Client(...)` calls intercepted inside the scope | **Registered on the thread creating the scope**; does not intercept constructors on worker threads |

Points not to confuse:

- `MockedStatic` and `MockedConstruction` are **closeable controllers** (`AutoCloseable`), not mock instances to pass across threads.
- A regular instance mock **can be invoked by the SUT from a worker**. Still, **stub before starting the task** and only verify **after the task completes**; avoid resetting or re-stubbing while a worker is still using the mock.
- A scoped mock is active for **the thread executing the call**, not tied to the `CompletableFuture` object, the `ExecutorService`, or the `@Test` annotation.
- `@ExtendWith(MockitoExtension.class)` manages mock creation, strictness, and the JUnit lifecycle; it **does not propagate `MockedStatic` or `MockedConstruction` to worker threads**.

The examples below assume **Java 17+, JUnit Jupiter 5, Mockito 5**, and a JVM supporting the **inline mock maker** and instrumentation required for static/constructor mocking. On platforms or mock makers that do not support them, scoped mock initialization failure is an **environment issue**, distinct from scope not applying across threads.

## 3. Static Example: Same Class, Different Threads, Different Results

We create a pure, deterministic utility with **no network or real clock calls**:

```java
final class BuildTag {
    private BuildTag() {}

    static String value() {
        return "REAL";
    }
}
```

This is a clean illustration because the test always knows the real result is `"REAL"`, with no reasoning needed about timing or machine state.

### 3.1. Complete Test with `mockStatic`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class StaticMockThreadBoundaryTest {
    @Test
    void staticMockAffectsOwnerThreadButNotWorkerThread()
            throws Exception {
        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            assertEquals("REAL", BuildTag.value());

            try (MockedStatic<BuildTag> scoped =
                     mockStatic(BuildTag.class)) {
                scoped.when(BuildTag::value).thenReturn("MOCK");

                // Direct call on the JUnit thread is intercepted.
                assertEquals("MOCK", BuildTag.value());

                // Lambda is executed by a different worker thread.
                CompletableFuture<String> asynchronous =
                    CompletableFuture.supplyAsync(
                        BuildTag::value, worker
                    );

                // Scope is still open, yet does not apply to the worker.
                assertEquals(
                    "REAL", asynchronous.get(3, TimeUnit.SECONDS)
                );

                // Only calls within this thread's static mock scope
                // are recorded by the controller for verification.
                scoped.verify(BuildTag::value);
            }

            // After closing the scope, the JUnit thread also reverts to real code.
            assertEquals("REAL", BuildTag.value());
        } finally {
            worker.shutdownNow();
        }
    }
}
```

When reading the test above, distinguish **three execution positions**:

1. Before `mockStatic`: `BuildTag.value()` returns `"REAL"`.
2. Inside the scope on the **JUnit thread**: `BuildTag.value()` returns `"MOCK"`.
3. Inside the scope, yet called on the **worker thread**: `BuildTag.value()` still returns `"REAL"`.

The test needs no `Thread.sleep`. `get(3, TimeUnit.SECONDS)` waits for the worker task to complete or report errors/timeout within a bound; the `finally` block shuts down the executor.

**Important:** `scoped.verify(BuildTag::value)` only verifies calls recorded by the owning thread's scoped mock. It cannot reliably observe every static call made from other threads in the JVM.

## 4. Construction Mocking: `new` on a Worker Is Not Intercepted by the JUnit Scope

For constructor mocking, the same difference appears even when a class has no static methods.

```java
class LegacyClient {
    String fetch(String id) {
        return "REAL:" + id;
    }
}
```

In a unit test, when `new LegacyClient()` occurs **on the scope-owning thread**, Mockito replaces the new object with a mock; however, if the exact same `new` expression runs on another worker, that interception does not automatically apply.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;

class ConstructionMockThreadBoundaryTest {
    @Test
    void constructorMockAffectsOnlyConstructionsInOwnerThread()
            throws Exception {
        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            try (MockedConstruction<LegacyClient> scoped =
                     mockConstruction(
                         LegacyClient.class,
                         (mock, context) ->
                             when(mock.fetch("R-1"))
                                 .thenReturn("MOCK:R-1")
                     )) {

                // Constructor called from JUnit thread: intercepted.
                LegacyClient localClient = new LegacyClient();
                assertEquals("MOCK:R-1", localClient.fetch("R-1"));

                // Constructor called from worker thread: runs real code.
                Future<String> workerResult = worker.submit(
                    () -> new LegacyClient().fetch("R-1")
                );
                assertEquals(
                    "REAL:R-1",
                    workerResult.get(3, TimeUnit.SECONDS)
                );

                // Only constructions intercepted in scope are listed.
                assertEquals(1, scoped.constructed().size());
                verify(scoped.constructed().get(0)).fetch("R-1");
            }

            // Scope closed: constructor on JUnit thread runs real code again.
            assertEquals(
                "REAL:R-1", new LegacyClient().fetch("R-1")
            );
        } finally {
            worker.shutdownNow();
        }
    }
}
```

Explanation:

- `MockedConstruction<LegacyClient>` tracks objects created **by constructor calls intercepted by this thread's scope**.
- `scoped.constructed()` is not a list of every `LegacyClient` instantiated across the entire JVM.
- `when(mock.fetch("R-1"))` in the initializer stubs **the mock** Mockito creates for an intercepted constructor; it does not patch `LegacyClient.fetch` globally.
- `new LegacyClient()` inside the worker invokes the class's real constructor, returning `"REAL:R-1"`.
- If the production constructor performs network calls, file I/O, or opens connections, calls from the worker **can trigger real side effects** even while the JUnit static/constructor scope is open.

**Design implication:** do not rely on `mockConstruction` placed on the test thread to isolate a service that calls `new` on a client inside another executor. Turn client creation into an **injectable factory**, or test at the appropriate infrastructure level.

## 5. Why Are These Two Tests More Meaningful Than One Using `sleep`?

To support a claim about threads, a test must establish **where the call runs** and **when it finished**.

In the two examples above:

- `Executors.newSingleThreadExecutor()` creates an executor with a dedicated worker to run the task.
- `Future.get(timeout)` confirms the task finished before the test asserts the result.
- `try-with-resources` keeps the scope open throughout task execution and closes it right afterward.
- `shutdownNow()` is called inside `finally`, even if an assertion fails.

By contrast, the following snippet provides no solid evidence:

```java
// Flaky pattern: should not be used to demonstrate thread boundaries.
try (MockedStatic<BuildTag> scoped =
         mockStatic(BuildTag.class)) {
    scoped.when(BuildTag::value).thenReturn("MOCK");

    worker.execute(() -> BuildTag.value());
    Thread.sleep(100);
    scoped.verify(BuildTag::value);
}
```

`Thread.sleep(100)` does not guarantee the worker ran, and `scoped.verify` only checks the owning thread's scope. If there happened to be a `BuildTag.value()` call on the JUnit thread inside the scope, verification could even **PASS due to the other call**, proving nothing about the worker being mocked.

## 6. `CompletableFuture`: Which Thread Runs the Callback?

Do not assume all `CompletableFuture` callbacks follow the same threading rule.

| How the stage is created | Where does the callback run? | What to be careful about |
|---|---|---|
| `thenApply(fn)` | Non-async semantics: may run on the thread completing the source stage or a thread joining completion; no guarantee it's always the JUnit thread | Do not rely on a scoped mock on the callback-registering thread |
| `thenApplyAsync(fn)` | Via `CompletableFuture`'s default executor (usually the common pool) | Do not assume it's the JUnit thread |
| `thenApplyAsync(fn, executor)` | Via the **supplied executor** | Execution path is explicit, yet does not propagate scoped mocks |
| `supplyAsync(supplier, executor)` | Supplier is handed to the **supplied executor** | Static/constructor calls occur on the thread running the supplier |
| `CompletableFuture.completedFuture(value)` | Source stage is already done | Non-async callback can run immediately upon registration |

Deterministic example because an executor is supplied:

```java
ExecutorService worker = Executors.newSingleThreadExecutor();
try {
    try (MockedStatic<BuildTag> scoped =
             mockStatic(BuildTag.class)) {
        scoped.when(BuildTag::value).thenReturn("MOCK");

        CompletableFuture<String> result =
            CompletableFuture.completedFuture("READY")
                .thenApplyAsync(
                    value -> BuildTag.value() + ":" + value,
                    worker
                );

        assertEquals(
            "REAL:READY", result.get(3, TimeUnit.SECONDS)
        );
    }
} finally {
    worker.shutdownNow();
}
```

This snippet illustrates **a test body** using imports from previous examples. The callback executes via the worker executor; it is not intercepted by the scoped static mock created on the test thread.

**Do not conclude that `thenApply(...)` always runs on the thread completing the future** in every situation. Non-async APIs allow multiple callback execution paths; both code and tests should avoid depending on non-contractual thread assumptions.

## 7. A Scope Can Also End **Before** the Task Runs

Beyond thread boundaries, there is a **lifecycle** boundary. A test can enqueue work while a mock scope is open, yet run the task **after the scope has closed**.

To test this without real threads, create a queued fake executor:

```java
import java.util.ArrayDeque;
import java.util.Objects;
import java.util.Queue;
import java.util.concurrent.Executor;

final class QueuedExecutor implements Executor {
    private final Queue<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable command) {
        tasks.add(Objects.requireNonNull(command));
    }

    int size() {
        return tasks.size();
    }

    void runNext() {
        Runnable next = tasks.remove();
        next.run(); // Runs on the thread calling runNext().
    }
}
```

With this fake, the test can control the order **open scope → enqueue → close scope → run task**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.mockStatic;

import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class StaticMockScopeLifetimeTest {
    @Test
    void taskExecutedAfterScopeCloseUsesRealMethod() {
        QueuedExecutor executor = new QueuedExecutor();
        CompletableFuture<String> result;

        try (MockedStatic<BuildTag> scoped =
                 mockStatic(BuildTag.class)) {
            scoped.when(BuildTag::value).thenReturn("MOCK");

            result = CompletableFuture.supplyAsync(
                BuildTag::value, executor
            );
            assertFalse(result.isDone());
            assertEquals(1, executor.size());
            assertEquals("MOCK", BuildTag.value());
        }

        // runNext on the JUnit thread, yet the scope is already closed.
        executor.runNext();
        assertEquals("REAL", result.join());
    }
}
```

This is a **lifecycle** test, not multithreading: `runNext()` executes on the JUnit thread itself. It demonstrates that **when the real method call executes** determines whether the scope applies; merely scheduling the task inside the scope is not enough.

Conversely, if you call `executor.runNext()` **before exiting `try`**, the task runs on the JUnit thread while the static mock is open and will observe `"MOCK"`. Hence, a fake executor is handy for testing sequencing, yet **cannot be used to conclude a real worker thread will see the scoped mock**.

## 8. Risk of Ending a Test While Background Work Still Runs

Consider a test that spawns a task and exits immediately:

```java
// Missing completion observation:
CompletableFuture<Void> result =
    CompletableFuture.runAsync(() -> gateway.send("EVENT"), worker);
verify(gateway, timeout(500)).send("EVENT");
// Test finishes while remaining pipeline steps may still be running.
```

Even when `verify(timeout(...))` sees the `gateway.send` call, it does not guarantee **all remaining steps in the pipeline** are done. If the test closes its mock/lifecycle session while the worker still uses the mock, timing-dependent errors, confusing strict-stubbing failures, or post-verification interactions can occur.

A safer workflow:

1. Stub mocks **before** starting work.
2. Call the real SUT and retain the **future representing the completion contract**.
3. Wait on `future.get(timeout, unit)` or a deterministic synchronization mechanism.
4. Assert the future's value or exception.
5. Verify meaningful interactions **after** the relevant work finishes.
6. Close scoped mocks and shut down test-owned executors, even when the test fails.

**A completed `Future` only proves the stage it represents has completed.** If the SUT returns `CompletableFuture.completedFuture(null)` right after queuing a task, waiting on that future does not prove the task ran. Check the API contract and avoid *premature completion*.

## 9. Design Solution: Inject `Clock` and Factories Instead of Mocking `static`/`new`

Suppose an async service needs to read time and create a client:

```java
CompletableFuture<Report> runAsync(String id) {
    return CompletableFuture.supplyAsync(() -> {
        LegacyClient client = new LegacyClient();
        String body = client.fetch(id);
        return new Report(id, body, Instant.now());
    }, executor);
}
```

If a test opens `mockConstruction(LegacyClient.class)` and a static mock on the JUnit thread, code inside `supplyAsync` running on a worker can still construct the real client and read the real time. To avoid depending on per-thread interception, promote non-deterministic sources into **constructor-injected dependencies**.

### 9.1. Defining Ports and the Real Service

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

record Report(String id, String body, Instant observedAt) {}

interface ReportClient {
    String fetch(String id);
}

interface ReportClientFactory {
    ReportClient open();
}

final class AsyncReportService {
    private final Executor executor;
    private final ReportClientFactory factory;
    private final Clock clock;

    AsyncReportService(
            Executor executor,
            ReportClientFactory factory,
            Clock clock) {
        this.executor = Objects.requireNonNull(executor);
        this.factory = Objects.requireNonNull(factory);
        this.clock = Objects.requireNonNull(clock);
    }

    CompletableFuture<Report> runAsync(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid report id");
        }

        return CompletableFuture.supplyAsync(() -> {
            String body = factory.open().fetch(id);
            return new Report(id, body, Instant.now(clock));
        }, executor);
    }
}
```

Key points:

- The SUT still runs **real code**, both validation and processing pipeline.
- `factory` replaces the SUT directly calling `new LegacyClient()`.
- Java's `Clock` lets tests create `Clock.fixed(...)` without static-mocking `Instant.now()`.
- `ReportClient` is an explicit dependency that Mockito can stub before running threads.
- No `MockedStatic` or `MockedConstruction` needs to cross thread boundaries.

### 9.2. Unit Test with a Real Worker Thread and Mockito Instance Mocks

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class AsyncReportServiceTest {
    @Mock ReportClientFactory factory;
    @Mock ReportClient client;

    private ExecutorService worker;
    private AsyncReportService service;

    @BeforeEach
    void setUp() {
        worker = Executors.newSingleThreadExecutor();
        Clock fixedClock = Clock.fixed(
            Instant.parse("2026-01-02T03:04:05Z"),
            ZoneOffset.UTC
        );
        service = new AsyncReportService(worker, factory, fixedClock);
    }

    @AfterEach
    void tearDown() {
        if (worker != null) {
            worker.shutdownNow();
        }
    }

    @Test
    void returnsDeterministicReportFromWorker() throws Exception {
        // Given: configure stubs on the JUnit thread before submitting.
        when(factory.open()).thenReturn(client);
        when(client.fetch("R-9")).thenReturn("PAYLOAD");

        // When: SUT executes on the worker thread.
        Report actual =
            service.runAsync("R-9").get(3, TimeUnit.SECONDS);

        // Then: SUT future completes and output is deterministic.
        assertEquals(
            new Report(
                "R-9", "PAYLOAD",
                Instant.parse("2026-01-02T03:04:05Z")
            ),
            actual
        );

        // Verify after Future completes, not prematurely.
        verify(factory).open();
        verify(client).fetch("R-9");
    }
}
```

In this test, `factory` and `client` are **mock instances referenced by the SUT**. The worker can call them because it holds references passed via the service, **not because Mockito propagated a static/constructor scope**.

Still distinguish `verify(factory).open()` from **a real client actually being constructed**; unit tests only check interaction with the mock factory. Testing the real factory adapter is a separate test.

### 9.3. Worker Errors Reflected via the Future

If the client throws an exception, the async stage must also surface the error per contract:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

// Add to AsyncReportServiceTest with fields/fixture from section 9.2.
@Test
void workerFailureIsVisibleToCaller() {
    when(factory.open()).thenReturn(client);
    when(client.fetch("R-9"))
        .thenThrow(new IllegalStateException("remote unavailable"));

    ExecutionException error = assertThrows(
        ExecutionException.class,
        () -> service.runAsync("R-9").get(3, TimeUnit.SECONDS)
    );
    IllegalStateException cause =
        assertInstanceOf(IllegalStateException.class, error.getCause());
    assertEquals("remote unavailable", cause.getMessage());
}
```

With `Future.get(...)`, errors from the task are typically wrapped in `ExecutionException`; with `CompletableFuture.join()`, errors are typically wrapped in `CompletionException`. Whichever API you choose, **assert completion and errors**, not merely that a call happened.

A similar case is invalid input: `AsyncReportService.runAsync("  ")` throws **synchronously before enqueuing**, so tests can `assertThrows(IllegalArgumentException.class, ...)` and `verifyNoInteractions(factory, client)`; no worker needs to be spawned just to test validation.

## 10. Controlling Order Without Running Real Threads

Depending on the goal, a test can inject a fake `Executor` such as `QueuedExecutor` from section 7 instead of a real `ExecutorService`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

class AsyncReportQueuedExecutorTest {
    @Test
    void onlyRunsClientAfterQueuedJobIsExecuted() {
        QueuedExecutor executor = new QueuedExecutor();
        ReportClientFactory factory = mock(ReportClientFactory.class);
        ReportClient client = mock(ReportClient.class);
        when(factory.open()).thenReturn(client);
        when(client.fetch("R-9")).thenReturn("PAYLOAD");

        Clock fixed = Clock.fixed(
            Instant.parse("2026-01-02T03:04:05Z"),
            ZoneOffset.UTC
        );
        AsyncReportService service =
            new AsyncReportService(executor, factory, fixed);

        CompletableFuture<Report> result = service.runAsync("R-9");

        assertFalse(result.isDone());
        assertEquals(1, executor.size());
        verifyNoInteractions(factory, client);

        executor.runNext();
        assertEquals("PAYLOAD", result.join().body());
    }
}
```

A note on **Mockito `STRICT_STUBS`**: in this test, all stubs are used **within the same test** after `runNext()`; omitting `runNext()` leaves work incomplete and can leave unused stubs behind.

A fake executor is good for verifying **"queued but not yet run,"** rather than proving the SUT is safe when multiple threads contend on data. With the fake, `runNext()` still runs on the JUnit thread—very different from the real worker example in section 9.2.

## 11. `try-with-resources` Closes Scopes, `shutdown` Cleans Up Executors

The lifecycles of `MockedStatic`/`MockedConstruction` and `ExecutorService` are **independent**:

| Resource | Created with | Cleaned up with | What is released |
|---|---|---|---|
| Static mock scope | `mockStatic(Utility.class)` | `close()` / `try-with-resources` | Owning thread's static interception registration |
| Construction mock scope | `mockConstruction(Client.class)` | `close()` / `try-with-resources` | Owning thread's constructor interception registration |
| Worker executor | `Executors.newSingleThreadExecutor()` | `shutdown()`/`shutdownNow()`, consider awaiting termination | Thread/task resources managed by the executor |
| Instance mock | `mock(Client.class)`/`@Mock` | No `close()` needed merely for being a regular mock | Normal test fixture reference lifecycle |

**Closing a static/constructor scope does not stop an executor.** Conversely, calling `shutdownNow()` on an executor does not release an open static mock scope on the JUnit thread. If a test uses both, it must manage **both responsibilities**.

Safety guidelines:

1. Keep scopes as **local** as possible; open and close on the same thread.
2. Do not pass `MockedStatic`/`MockedConstruction` itself to a worker to call `when`/`verify`/`close` from another thread.
3. If tasks can run asynchronously, await **the contract-defined future** before closing fixtures or reading results.
4. Do not open a second scope for the same class while the first scope on that thread is still open; Mockito can report that a mock is already registered for that class.
5. Do not use `reset()` or `clearInvocations()` as a substitute for `close()`.
6. For a real `ExecutorService`, `shutdownNow()` only requests interruption of interruptible tasks; tasks **do not necessarily stop immediately**. If the test environment requires it, use `awaitTermination` and a proper cleanup policy.

Sometimes you can open a scoped mock in `@BeforeEach` and close it in `@AfterEach`, but this requires careful management of fields and **the owning thread**. When only one test needs special mocking, `try-with-resources` is usually clearer.

## 12. Another Misconception: If a Worker Calls a Mock Instance, Is Everything Guaranteed Thread-Safe?

Do not generalize from a worker being able to call a mock instance to assuming every Mockito operation is thread-safe under all conditions.

Well-behaved tests should:

- Set up `when(...)` or `doReturn(...)` **before** submitting tasks.
- Pass mock references into the SUT via constructors or factories.
- Never modify stubbing, reset, or clear invocations **concurrently** with threads using the mock.
- Wait for all related tasks to finish before calling `verify`, so verification does not observe intermediate states.
- Use `verify(timeout(...))` only if the contract is that a call must **appear within a deadline**; it does not prove the whole pipeline succeeded.

If you want to test true concurrency (such as two tasks mutating shared data), you need synchronization, thread-safe data structures, or appropriate integration tests. A mock recording two calls does not by itself prove the code avoids data races.

## 13. Common Mistakes

| Symptom | Common cause | Fix |
|---|---|---|
| Static stub works directly, fails inside `supplyAsync` | Scoped mock opened on JUnit thread, static call runs on worker | Inject dependency or test at the right boundary |
| `mockConstruction` intercepts `new` in test, worker still calls real constructor | Interception does not cross threads | Inject factory/client instead of intercepting `new` from test thread |
| `constructed().size()` is smaller than real instantiations | Only lists constructions intercepted by that scope | Do not treat the list as a global counter |
| Task queued in scope, runs after scope closes | Scope already expired at execution time | Control lifetime or eliminate scoped mock via injection |
| `thenApply` sometimes sees the mock, sometimes doesn't | Execution thread of non-async callbacks is not fixed to test assumptions | Do not rely on ambient scope; pass dependencies explicitly |
| `verify(timeout)` PASSES yet pipeline fails | Only observed the invocation, didn't check future completion | Call `future.get(timeout)` and assert errors/results |
| Test hangs on `join()` on incomplete future | Task never ran, worker blocked, or fake executor wasn't drained | Control executor and use bounded timeouts |
| `UnnecessaryStubbingException` in async test | Worker didn't run or task hadn't finished before test ended | Await completion, avoid unused stubs |
| Error that static mock is already registered for the class | Previous scoped mock wasn't closed on the current thread | Use `try-with-resources`; never `reset` instead of `close` |
| CI has lingering threads after test ends | Executor not shut down or tasks won't stop | Clean up `ExecutorService`, await termination when needed |

## 14. Mutation Exercises: Proving What Your Tests Protect

### Mutation A — Removing Asynchrony While Returning the Same Result

Suppose `AsyncReportService.runAsync` is changed to run `factory.open().fetch(id)` **right on the JUnit thread** and return `completedFuture(report)`. The test in section 9.2 may **still PASS** because it only protects values and interactions, without forcing execution onto a specific worker.

This does not necessarily mean the test is weak: if the contract only requires **returning the right future and data**, thread choice is internal. If the contract genuinely forbids blocking the caller, write a separate test with an executor/fake controlling execution timing, rather than verifying just to pin implementation details.

### Mutation B — Not Using the Injected `Clock`

```diff
- return new Report(id, body, Instant.now(clock));
+ return new Report(id, body, Instant.now());
```

The test in section 9.2 must FAIL (barring the astronomical coincidence of the real clock matching the fixed timestamp), because `observedAt` is no longer controlled by `Clock.fixed(...)`. This is an example of checking a meaningful **data contract** without static mocks.

### Mutation C — Passing the Wrong ID to the Client

```diff
- String body = factory.open().fetch(id);
+ String body = factory.open().fetch("WRONG-ID");
```

Since the test only stubs `client.fetch("R-9")`, `fetch("WRONG-ID")` on the mock will not match; assertions and `verify(client).fetch("R-9")` will detect the discrepancy. An overly broad stub like `when(client.fetch(anyString())).thenReturn("PAYLOAD")` could mask this bug.

**After each mutation, restore the correct code.** Do not modify production code just to make a test reliant on Mockito's thread-specific mechanism pass.

## 15. Checklist Before Concluding an Async Test Is Sound

1. **Identify which thread runs the mocked call:** JUnit thread, executor worker, or future completion callback?
2. **Identify the test double kind:** constructor-injected mock instance, or thread-scoped `MockedStatic`/`MockedConstruction`?
3. **Never expect scopes to propagate to workers:** static/constructor interception is not forwarded across `CompletableFuture` or executors.
4. **Separate invocation from completion:** tests must await the future per contract before asserting results or verifying side effects.
5. **Prefer explicit seams:** inject `Clock`, factory/client interfaces, ID generators, or I/O ports.
6. **Control ordering with a fake executor when appropriate**, noting explicitly that the fake does not test thread safety.
7. **Do not use `Thread.sleep` for synchronization**; use futures with timeouts or deterministic synchronization primitives.
8. **Manage lifecycles:** scoped mocks need `close()`; worker executors need shutdown/cleanup.
9. **Avoid over-verification:** count/check only contract-relevant calls; avoid coupling to internal helpers.
10. **Distinguish unit from integration tests:** Mockito does not prove databases, brokers, HTTP, or production race conditions.

## 16. Self-Check Questions

**Question 1.** `mockStatic(BuildTag.class)` is opened on the JUnit thread; `BuildTag.value()` is called from `supplyAsync(..., worker)`. Will it use the JUnit thread's stub by default?

**Answer:** No. `MockedStatic` registers interception on the thread creating the scope; worker threads do not automatically inherit that static mock.

**Question 2.** Does `MockedConstruction<LegacyClient>.constructed()` count every `new LegacyClient()` across the whole JVM?

**Answer:** No. It lists mock instances created by constructor calls **intercepted by that scope**; constructors executing on other threads can be completely real.

**Question 3.** If `QueuedExecutor.runNext()` runs on the JUnit thread while a static mock is open, how does that differ from a real worker thread?

**Answer:** A job run by the fake on the JUnit thread itself will see the open scoped mock; another worker thread will not. Thus fake tests verify ordering/lifetime, not cross-thread propagation.

**Question 4.** Why is `thenApply(...)` not a reliable basis for claiming a callback runs on the registering thread?

**Answer:** Non-async `CompletableFuture` stages allow callbacks to execute on the thread joining completion; there is no fixed contract guaranteeing the registering thread. Avoid relying on thread-scoped mocks.

**Question 5.** If you want to test a service running on a worker with deterministic time, what should you use instead of mocking `Instant.now()`?

**Answer:** Inject `java.time.Clock`, pass `Clock.fixed(...)` in tests, and call `Instant.now(clock)` in the SUT.

**Question 6.** Why can an instance mock still be called from a worker?

**Answer:** Because the worker receives/holds the same Java reference to the injected mock instance. This differs from the thread-scoped registration of `MockedStatic`/`MockedConstruction`. Still complete stubbing before execution and verification after the task finishes.

**Question 7.** `verify(mock, timeout(500))` PASSED. Does that prove the SUT's `CompletableFuture` succeeded?

**Answer:** No. It only waits for the call to appear; the pipeline may still be running or may have failed. Inspect the future and assert per the completion contract.

**Question 8.** Does closing `MockedStatic` automatically stop an executor?

**Answer:** No. `close()` releases scoped interception; executors have their own lifecycle requiring shutdown/cleanup.

### Key Takeaways

- **`MockedStatic` and `MockedConstruction` are scoped to their owning thread**; they do not automatically apply to worker threads.
- **Regular instance mocks** can be passed to asynchronous services, provided you stub before execution and verify after completion.
- **Execution time matters:** a task queued inside a scope but executed after `close()` is no longer governed by that scope.
- **`thenApply` does not promise the callback runs on the JUnit thread**; passing an explicit executor to `thenApplyAsync` clarifies where it runs without propagating Mockito scopes.
- Replace static/constructor mocking with **injected `Clock`, factories, and interfaces** for clear, deterministic, refactor-friendly tests.
- **`Future.get(timeout)` / `CompletableFuture` completion** protects processing outcomes; `verify(timeout)` only checks that an invocation appeared.
- Always **close scoped mocks**, **clean up executors**, and separate ordering tests from true thread-safety tests.
