# Thread-Local, Static State, and Cross-Test State Leakage

When a test passes in isolation but fails when run inside the full suite, the root cause usually lies in shared state or uncleaned resources. A test may leave a value in a `ThreadLocal`, mutate a static field, overwrite a system property, retain entries in a singleton cache, or create data that a subsequent test inadvertently reads. When parallel execution is enabled, these failures become harder to predict because execution order and thread reuse vary across runs.

To keep a test suite stable, establish **who owns state**, **the lifetime scope of state**, **which tests can access it**, and **when state is restored**. `ThreadLocal` separates values per thread but does not clean up automatically; static fields can be shared across the entire JVM; executors can reuse threads across multiple tests; transaction or request contexts may not propagate automatically to asynchronous threads.

This article focuses on `ThreadLocal`, static state, and cross-test state leakage in Java/JUnit and CI/CD environments. The goal is to design tests that are independent, parallel-safe, reproducible, and backed by sufficient evidence to investigate race conditions or test order dependencies.

## 1. Shared State and Test Isolation

A test is independent when its outcome depends solely on its declared inputs and test-owned fixtures. Its outcome must never change merely because another test ran before it, after it, or concurrently.

### 1.1. Common State Scopes

| Scope | Example | Risk |
|---|---|---|
| Local variable | Variable inside a test method | Usually safe unless sharing mutable references. |
| Instance field | Field on a test class | Can be shared if test instances are reused. |
| Thread-local | Request context, user identity, trace ID | Can linger on reused pool threads. |
| Static field | Cache, counter, singleton, mutable map | Shared within the same classloader/JVM. |
| System/global state | System properties, default timezone, `Locale`, default charset | Affects many tests across the process. |
| External resource | Database, file, queue, port, browser session | Can collide across workers or pipelines. |

Not every static field is dangerous. Immutable constants and shared immutable objects are generally safe. Risk arises when state is mutable, or when an ostensibly immutable object contains mutable components.

### 1.2. Test Isolation Has Multiple Layers

Consider all of these simultaneously:

- **Data isolation:** each test has its own data.
- **State isolation:** tests do not read or write another test's state.
- **Thread isolation:** context stays bound to the intended execution thread.
- **Resource isolation:** files, ports, database schemas, and browser contexts do not collide.
- **Time isolation:** tests control clocks and timeouts.
- **Process isolation:** tests mutating global state run in a dedicated process when necessary.

Separating threads does not mean separating data. Two threads can still update the same static map or the same database row.

### 1.3. Symptoms of Test State Pollution

Common symptoms include:

- A test passes alone but fails when running the full suite.
- Different execution orders produce different outcomes.
- Sequential runs pass while parallel runs fail.
- A second retry passes without any code change.
- A test picks up the user, tenant, or correlation ID from an earlier test.
- A cache returns stale data even though the database was reset.
- One test changes the timezone or a system property, breaking date formatting in another test.
- A thread pool worker handles a new request while still holding an old context.

When you see these symptoms, locate state owners and lifecycles before increasing retries or timeouts.

## 2. Static State in the JVM

A static field belongs to the class loaded in a classloader. Within that classloader, every instance of the class accesses the same field.

### 2.1. Static Immutable vs. Static Mutable

Static immutable example:

~~~java
public final class TestDefaults {
    public static final Duration REQUEST_TIMEOUT =
        Duration.ofSeconds(5);

    private TestDefaults() {
    }
}
~~~

`Duration` is immutable, so sharing it is safe.

Static mutable example:

~~~java
public final class CurrentTenant {
    public static String tenantId;
}
~~~

If two tests write `tenantId`, the final value depends on order and timing. One test can send requests under another test's tenant.

### 2.2. Static Collections Are a Frequent Source of Cross-Test Pollution

~~~java
public final class FeatureCache {
    public static final Map<String, Boolean> FLAGS =
        new ConcurrentHashMap<>();
}
~~~

`ConcurrentHashMap` protects the map's internal structure against certain collection-level races, but it creates zero isolation between tests. Test A can insert a feature flag that Test B reads. If values inside the map are mutable, races can also occur inside those values.

Thread-safe does not mean test-isolated.

### 2.3. Static Singletons and Dependency Injection

A singleton can retain caches, sessions, the current user, or results from a prior run. Because a singleton lives as long as the JVM, tearing down a test instance does not reset the singleton's state.

Prefer:

- Injecting dependencies scoped to the test or scenario lifecycle.
- Using immutable configuration.
- Partitioning caches by tenant/test namespace when needed.
- Exposing explicit test reset APIs if a singleton is unavoidable.
- Creating separate application contexts when isolation demands it and cost permits.

Avoid using reflection to wipe all static fields during teardown. That breaks invariants, masks stateful design, and couples tests to implementation internals.

### 2.4. Classloaders Also Scope Static State

Static fields do not necessarily have a single copy across the entire process. If the same class is loaded by two different classloaders, each classloader can hold its own static copy. This often happens in application servers, plugins, or test frameworks with classloader isolation.

When investigating, log class names and classloader identities if you suspect stale state is held by an old context.

## 3. How `ThreadLocal` Works

`ThreadLocal` provides a separate value per thread. Multiple threads can share the same `ThreadLocal` instance while each sees its own thread-bound value.

### 3.1. Request Context Example

~~~java
public final class RequestContextHolder {
    private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

    private RequestContextHolder() {
    }

    public static void setRequestId(String requestId) {
        REQUEST_ID.set(requestId);
    }

    public static String getRequestId() {
        return REQUEST_ID.get();
    }

    public static void clear() {
        REQUEST_ID.remove();
    }
}
~~~

Thread A can hold request ID A while Thread B holds request ID B. Setting it on Thread A does not alter Thread B's value.

### 3.2. `ThreadLocal` Does Not Clean Up Automatically

When a thread terminates, values bound to it can be reclaimed with the thread. In servers and test runners, however, threads are typically pooled and reused. If a test fails to call `remove`, the value lingers when that thread executes the next test or task.

This is a common source of stale contexts and memory retention.

### 3.3. Calling `remove` in `finally`

~~~java
RequestContextHolder.setRequestId("test-run-42");

try {
    service.execute();
} finally {
    RequestContextHolder.clear();
}
~~~

Cleanup must run even when an assertion or service throws an exception. Placing `clear` after statements that can fail leaves stale state behind on early exit.

If a `ThreadLocal` defines a default value, `remove` resets the thread to uninitialized; the next `get` may re-invoke `initialValue`.

### 3.4. Using a Scope Wrapper to Prevent Forgotten Cleanup

Wrap the lifecycle in an `AutoCloseable`:

~~~java
public final class RequestContextScope implements AutoCloseable {
    private final String previous;

    public RequestContextScope(String requestId) {
        previous = RequestContextHolder.getRequestId();
        RequestContextHolder.setRequestId(requestId);
    }

    @Override
    public void close() {
        if (previous == null) {
            RequestContextHolder.clear();
        } else {
            RequestContextHolder.setRequestId(previous);
        }
    }
}
~~~

Usage:

~~~java
try (RequestContextScope ignored =
         new RequestContextScope("test-run-42")) {
    service.execute();
}
~~~

Saving and restoring the prior value fits nested scopes well. If the contract requires the context to always start empty, assert emptiness before setting to catch state leaks early.

## 4. Thread Pools and `ThreadLocal` Leakage

Thread pools keep worker threads alive across multiple tasks to avoid thread-creation overhead. Consequently, a `ThreadLocal` outlives the task that set it.

### 4.1. Example of Leakage Between Two Tasks

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();

Future<String> first = executor.submit(() -> {
    RequestContextHolder.setRequestId("request-A");
    return RequestContextHolder.getRequestId();
});

Future<String> second = executor.submit(
    RequestContextHolder::getRequestId
);
~~~

Because the executor has a single worker thread and the first task never cleared its context, the second task can read request ID A. The second test is polluted despite never setting a context itself.

This example intentionally omits cleanup to illustrate the bug. In application code, every task setting a `ThreadLocal` needs a `finally` block or wrapper responsible for clearing or restoring it.

### 4.2. Wrapping Tasks at Executor Boundaries

One approach is wrapping tasks to guarantee cleanup:

~~~java
static Runnable withCleanRequestContext(Runnable task) {
    return () -> {
        try {
            task.run();
        } finally {
            RequestContextHolder.clear();
        }
    };
}
~~~

When submitting, apply the wrapper:

~~~java
executor.submit(withCleanRequestContext(() -> {
    RequestContextHolder.setRequestId("request-B");
    service.execute();
}));
~~~

A wrapper should clear blindly only if the task owns the context by contract. If scopes can nest or the executor receives tasks from a framework that already populated a context, snapshot and restore instead of clearing blindly.

### 4.3. `ThreadLocal` Can Retain Large Objects

If the stored value is a request object, security principal, or large object graph, a thread pool can retain references long after the request finishes. This increases memory retention and can keep sensitive data in memory.

Store only minimal data in `ThreadLocal`. Clear immediately at scope end and never treat `ThreadLocal` as long-term storage.

### 4.4. `InheritableThreadLocal` Does Not Solve Pool Context Propagation

`InheritableThreadLocal` copies values to a child thread at thread creation time. Thread pools typically create workers once and reuse them, so inherited values may not reflect the context of tasks submitted later.

It can also pass mutable objects by reference or perform shallow copies. Do not use `InheritableThreadLocal` as a general propagation mechanism for executors.

## 5. Context Propagation Across Asynchronous Tasks

`ThreadLocal` is bound to the current thread. When execution hops to another thread, context does not follow automatically unless the framework provides explicit propagation.

### 5.1. Passing Context Explicitly

The clearest design passes context as an argument:

~~~java
public record ExecutionContext(
    String requestId,
    String tenantId,
    String actorId
) {
}

public void process(ExecutionContext context, Command command) {
    auditService.record(context.actorId(), command.id());
    handler.handle(context.tenantId(), command);
}
~~~

An immutable context makes data provenance obvious and reduces reliance on global state.

### 5.2. Capturing and Restoring Around Tasks

When legacy libraries require `ThreadLocal`, capture the context on submission and restore it on the worker:

~~~java
ExecutionContext captured = contextProvider.current();

executor.submit(() -> {
    ExecutionContext previous = contextProvider.currentOrNull();
    try {
        contextProvider.set(captured);
        service.execute();
    } finally {
        contextProvider.restore(previous);
    }
});
~~~

Critically, capture on the submitting thread, then set and restore/clear on the executing worker thread. Reading `ThreadLocal` inside the worker lambda will not retrieve the caller's context.

### 5.3. Using Wrappers or Executor Decorators

A centralized wrapper can apply to `Runnable`, `Callable`, or configured executors. Ensure it:

- Captures a snapshot at submission time.
- Does not share mutable context across tasks if mutation is possible.
- Restores previous state in `finally`.
- Does not swallow task exceptions.
- Does not overwrite contexts managed by other frameworks.
- Is tested for both failed tasks and canceled tasks.

Frameworks like Spring provide version-specific task decorators or context propagation utilities. Use your framework's official mechanism and verify its lifecycle instead of layering a custom propagation wrapper on top.

### 5.4. Avoid Overly Broad Propagation

Do not forward entire request objects or security contexts into long-lived background jobs when a task only needs `tenantId` and `actorId`. Contexts should carry minimal required fields, be time-bounded, and avoid unnecessary credentials.

## 6. `ThreadLocal` in Frameworks and Logging

Many frameworks use `ThreadLocal` for convenient context access. Tests must know which framework owns initialization and cleanup.

### 6.1. Logging MDC

MDC typically attaches a correlation ID or request ID to the logging context. If a worker thread is reused without clearing or restoring MDC, subsequent tests' logs can carry the prior test's request ID.

Example:

~~~java
String previous = MDC.get("requestId");
try {
    MDC.put("requestId", "test-42");
    service.execute();
} finally {
    if (previous == null) {
        MDC.remove("requestId");
    } else {
        MDC.put("requestId", previous);
    }
}
~~~

MDC APIs and propagation depend on your logging backend and version. For async logging or executors, verify your library's context propagation behavior.

### 6.2. Spring `SecurityContextHolder`

Spring Security stores `SecurityContext` according to a strategy, commonly thread-local by default. When tests populate the context manually, clear or restore it in teardown. Async tests must use supported delegation/propagation mechanisms and avoid leaking request privileges to unrelated tasks.

Do not check only that the `ThreadLocal` is empty; verify the active user/role matches each test and did not carry over from an earlier test.

### 6.3. Transaction Context

Many transaction managers bind transaction resources to the current thread. Switching to an executor thread does not automatically propagate the caller's transaction to the worker.

Do not assume an async task participates in the same transaction merely because it was submitted inside a `@Transactional` method. When an independent transaction is needed, define the boundary inside the worker and test commit/rollback independently.

### 6.4. Request Scope and Framework Contexts

Request-scoped beans, locale contexts, and tracing contexts can all be thread-bound by frameworks. With async executors, use proper propagation mechanisms and verify cleanup when requests are canceled, time out, or throw exceptions.

## 7. State Leakage from Static Caches and Singletons

Caches speed up execution but easily introduce order dependencies. Resetting the database does not clear in-JVM caches.

### 7.1. Cache Keys Must Include the Right Dimensions

If cached output depends on tenant, locale, user, or feature configuration, the key must include every dimension affecting the result. Omitting tenant ID lets Tenant B's test receive Tenant A's data.

Use separate test cache namespaces or instantiate caches per test context. Never share a fixed key across tests if cached values are mutable.

### 7.2. Intentional Invalidation and Resets

If a singleton cache is itself under test, provide explicit APIs to:

- Evict entries by key.
- Clear a test's namespace.
- Reset cache state.
- Await refresh completion if refreshes are asynchronous.

Never clear an entire shared cache while other tests are running. Resetting global state mid-run can cause other tests to observe unexpected misses or missing data.

### 7.3. Distinguishing Production Caches from Test Fixtures

Fixtures are input data owned by the test. Caches are state derived from application execution. These two layers have different lifecycles. Test setup loads fixtures; teardown may need to invalidate caches after fixtures are deleted.

If a test deletes database rows while a cache still holds the objects, subsequent reads can produce false passes.

## 8. Global JVM State Beyond Static Fields

A test can alter process-wide environment state without touching application static fields.

### 8.1. System Properties and Environment Variables

System properties can be mutated inside a JVM via `System.setProperty`. All tests sharing that process observe the new value. Environment variables are usually fixed at process startup, though libraries may cache values they read.

If a test must alter a system property:

1. Save the previous value.
2. Set the test value.
3. Run the operation.
4. Restore in `finally`.
5. Avoid running in parallel with tests reading the same property.

### 8.2. Default Timezone and Locale

`TimeZone.setDefault` and `Locale.setDefault` change process-wide defaults. Tests mutating them can cause formatters or parsers in other tests to return different outputs.

Prefer passing `ZoneId` and `Locale` explicitly. If testing default-dependent behavior is required, run in a dedicated process or lock the resource suite-wide.

### 8.3. Default Uncaught Exception Handlers and Global Registries

Some libraries rely on static registries, shutdown hooks, or default uncaught exception handlers. A test that registers a listener without deregistering it can receive duplicate events in later runs.

Every registration needs a matching cleanup. Record listener/handler counts before and after tests when suspecting leaks.

### 8.4. Random Seeds and UUIDs

A shared `Random` makes tests depend on consumption order. Use per-test generators and log seeds on failure. Random UUIDs can still be used, provided generated IDs are logged for replay.

Never hardcode a single UUID across all tests if records are stored in a shared database.

## 9. JUnit Lifecycle and Parallel Execution

JUnit Jupiter defaults to creating a separate test instance per method via `PER_METHOD`. However, static fields are still shared, and `PER_CLASS` shares a single instance across methods in the class.

### 9.1. `PER_METHOD` Does Not Protect Static State

Creating new instances isolates instance fields between methods. It does not reset static fields, singletons, system properties, or external resources.

Tests still need teardown for out-of-instance state or dependencies with isolated lifecycles.

### 9.2. `PER_CLASS` and Mutable Instance Fields

With `TestInstance.Lifecycle.PER_CLASS`, multiple test methods share the same object. Mutable fields such as `currentUser`, `result`, or temporary resources can be accessed concurrently when parallel execution is enabled.

Use `PER_CLASS` only when state is immutable or methods are synchronized/non-concurrent by design.

### 9.3. Enabling Parallel Execution Deliberately

JUnit Jupiter enables parallel execution through configuration, for example:

~~~properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
~~~

Actual configurations must tune parallelism and strategy to runner capacity. Enabling `concurrent` across all tests before auditing shared state can destabilize the suite.

### 9.4. `ResourceLock` for Global Resources

JUnit provides `@ResourceLock` to mark tests sharing a lockable resource. For example, tests changing the default timezone can share a resource name so they do not run concurrently with other timezone-mutating tests.

Resource locks apply only within that test engine and configuration. They do not lock other processes, pipelines, or external services.

### 9.5. Cleanup in Lifecycle Callbacks

Use `@AfterEach` or extension callbacks to clean up test-created state. Cleanup should run even when assertions fail. When managing multiple resource types, use extensions or fixture abstractions to centralize ownership and teardown.

Never rely on `@AfterAll` to clean `ThreadLocal` values on worker threads if tasks executed across different threads. Cleanup must execute on the exact thread holding the value or via a wrapper surrounding the task.

## 10. Race Conditions and Shared Data

When two tests run concurrently and read/write the same state, outcomes depend on operation interleaving.

### 10.1. Lost Update Example

~~~java
static int counter = 0;

@Test
void incrementsCounter() {
    counter++;
}
~~~

Incrementing is not atomic. Two tests can read the same value and write back the same result, losing an increment. Using `AtomicInteger` makes the increment atomic, yet it does not isolate the tests; the counter remains shared and tests still depend on the starting value.

### 10.2. Atomics and Synchronization Solve Concurrency Correctness, Not Ownership

- Atomic types protect specific atomic operations.
- `synchronized`/`Lock` coordinate critical sections.
- Concurrent collections protect collection structure per contract.
- Test isolation ensures data and state belong to the right test.

These are distinct goals. A static `AtomicInteger` is still state shared across tests.

### 10.3. Use Barriers/Latches Instead of `sleep` to Reproduce Races

When verifying concurrency behavior, use `CountDownLatch`, `CyclicBarrier`, or matching synchronization primitives to coordinate execution. Never use `Thread.sleep` hoping two threads overlap.

Example:

~~~java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Runnable task = () -> {
    ready.countDown();
    try {
        start.await();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Task interrupted before start", e);
    }
    service.updateSharedRecord();
};

Future<?> a = executor.submit(task);
Future<?> b = executor.submit(task);

assertTrue(ready.await(5, TimeUnit.SECONDS));
start.countDown();

a.get(10, TimeUnit.SECONDS);
b.get(10, TimeUnit.SECONDS);
~~~

Handle `InterruptedException` and timeouts according to test conventions. Shared test data should be dedicated to the scenario, and outcomes verified against business invariants.

## 11. Isolating Data and External Resources

Even when `ThreadLocal` and static state are clean, tests can still pollute one another through databases, filesystems, queues, or ports.

### 11.1. Databases

Prefer a separate database/schema/tenant or namespace per test run/worker. When using transaction rollback, verify all operations run inside that transaction; async tasks or separate connections can commit independently.

Resource names should include run ID and test ID. Cleanup removes only the test's own namespace.

### 11.2. Filesystems

Create separate temp directories per test. Avoid fixed filenames in shared directories. Close streams before cleanup and retain failure artifacts per retention policies.

### 11.3. Message Brokers and Consumers

Use dedicated topics, queues, consumer groups, or message keys when needed. If sharing a topic, filter by correlation ID and ensure consumers process only events belonging to the scenario.

Never reset offsets or purge a shared queue while other tests are running.

### 11.4. Ports and Networks

Fixed ports collide when multiple test workers launch simultaneously. Prefer dynamic ports and expose assigned endpoints via fixtures. Never let tests share a mutable mock server if each test modifies response mappings.

### 11.5. Browsers and Sessions

Each UI test should have a dedicated browser context/session when isolation is needed. Cookies, local storage, download directories, and user identities should not be shared across scenarios if tests mutate them.

## 12. Designing Independent and Deterministic Tests

An independent test must not require a specific execution order or state produced by another test.

### 12.1. Arrange, Act, Assert, Cleanup

Structure tests cleanly:

1. Arrange: create private fixtures and resources.
2. Act: execute the behavior under test.
3. Assert: verify outcomes.
4. Cleanup: release resources and restore state.

Each step needs a clear owner. Fixture setup must not mutate global state beyond its declared scope.

### 12.2. Prefer Dependency Injection Over Global Lookups

Instead of reading the current tenant from a static field, pass tenant context via constructor or method parameters when possible. Instead of reading the system clock directly, inject `Clock`. Instead of fetching a global singleton cache, inject a scoped cache instance.

Dependency injection clarifies lifecycles and lets every test create its own dependencies.

### 12.3. Use Immutable Contexts

When context crosses threads, use immutable records/value objects. Avoid mutating `tenantId` or `userId` after a task has been submitted. An immutable snapshot gives tasks consistent data throughout execution.

### 12.4. Replayable Random Seeds

If tests use random data, generate a dedicated seed and log it on failure. Never share one global `Random` across the whole suite. For property-based tests, preserve the seed and shrunk example for replay.

### 12.5. Never Mask State Leaks with Retries

Retries can make a test pass by shifting timing, but they do not prove state was cleaned up. Track first-attempt failures, repeat runs, and run in parallel to expose dependencies.

## 13. Detecting Test Order Dependencies and Leaks

Suites need active independence checks rather than running once in default order.

### 13.1. Running Isolated Tests vs. Full Suites

Compare:

- Test run alone.
- Test run immediately after a suspected test.
- Full class run sequentially.
- Suite run in randomized order.
- Suite run in parallel.
- Same seed repeated multiple times.

If a test fails only when preceded by a specific test, focus on state created or mutated by that preceding test.

### 13.2. Randomize Order with Recorded Seeds

Random order uncovers hidden dependencies. Always log seeds or execution order for replay. Never randomize without recording metadata, or failures may become irreproducible.

### 13.3. Repeating Suites to Catch Flakes

Running multiple iterations exposes rare races. When a test fails, capture worker ID, thread name, run ID, execution order, and relevant state snapshots.

Do not simply increase retries and report a final pass. First-attempt failure rates reflect true stability.

### 13.4. Comparing Before-and-After State

For observable global state, capture before/after snapshots:

- Managed `ThreadLocal` context values.
- MDC keys.
- Relevant system properties.
- Default timezone/locale.
- Cache entry counts or namespaces.
- Listener/handler registrations.
- Resource counts in the test namespace.

Redact sensitive data from snapshots and avoid scanning all static fields via reflection in production tests.

## 14. Collecting Evidence on Leaks

When a test fails due to corrupted state, logs must identify which thread, test, and resource owned the value.

### 14.1. Metadata to Record

- Test run ID, test class, and method.
- Worker/process ID.
- Thread name and thread ID.
- Execution start/end times.
- Safe correlation ID, tenant ID, or actor ID.
- Executor/task ID for async execution.
- Resource namespace.
- Random seed and execution order.
- Cleanup outcome.
- Relevant static/global state where permitted.

Never log credentials, session tokens, or personal data.

### 14.2. Thread Dumps and Heap Evidence

For hangs or memory retention, collect thread dumps and heap dumps per CI policy. Thread dumps reveal which locks or tasks workers wait on; heap dumps reveal object graphs retained by threads or static caches.

Artifacts can contain sensitive data. Restrict access and retention accordingly.

### 14.3. Logging State Transitions with Correlation IDs

When contexts cross-contaminate, log every set, restore, and clear with thread ID and correlation ID. Avoid logging entire context objects if they contain sensitive data; log minimal identifying fields.

## 15. JUnit Example: Verifying `ThreadLocal` Cleanup

A simple test can verify that a scope restores state even when inner code throws an exception:

~~~java
@Test
void restoresPreviousContextAfterFailure() {
    RequestContextHolder.setRequestId("outer");

    try {
        assertThrows(
            IllegalStateException.class,
            () -> {
                try (RequestContextScope ignored =
                         new RequestContextScope("inner")) {
                    assertEquals(
                        "inner",
                        RequestContextHolder.getRequestId()
                    );
                    throw new IllegalStateException("expected");
                }
            }
        );

        assertEquals(
            "outer",
            RequestContextHolder.getRequestId()
        );
    } finally {
        RequestContextHolder.clear();
    }
}
~~~

This test confirms a nested scope restores the prior value and outer cleanup clears state. Add a separate test for the empty-prior-value case to verify `remove` is invoked.

### 15.1. Verifying Worker Thread Reuse

~~~java
@Test
void workerDoesNotRetainContextBetweenTasks() throws Exception {
    ExecutorService executor = Executors.newSingleThreadExecutor();

    try {
        executor.submit(() -> {
            RequestContextHolder.setRequestId("first");
            try {
                service.execute();
            } finally {
                RequestContextHolder.clear();
            }
        }).get();

        String nextValue = executor.submit(
            RequestContextHolder::getRequestId
        ).get();

        assertNull(nextValue);
    } finally {
        executor.shutdownNow();
    }
}
~~~

A single worker thread ensures both tasks reuse the same thread. The test proves the first task cleans up before the second task runs. In real suites, ensure the service and holder are properly initialized by fixtures.

## 16. Remediation and Refactoring Strategy for Stateful Code

When state leaks surface, fix them around ownership and lifecycles rather than scattering ad-hoc resets.

### 16.1. Order of Preference

1. Identify which state is shared and who mutates it.
2. Determine the required scope: method, test, thread, request, application, or process.
3. Narrow scope using instances or dependency injection.
4. Use immutable values for shareable context.
5. If `ThreadLocal` is required, use scope wrappers and `finally` cleanup.
6. If static caches are required, add namespaces or explicit lifecycle/reset APIs.
7. For global JVM state, serialize tests or run in separate processes.
8. Add regression tests proving state does not leak.
9. Enable parallel execution group by group after verifying isolation.

### 16.2. Avoid Overly Broad Resets

Resetting entire singletons or caches before every test can corrupt state of concurrently running tests. Reset only the namespace owned by the test. If ownership cannot be established, consider running the test in a separate process.

### 16.3. When Process Isolation Is Appropriate

Some tests must mutate system defaults, native library state, un-resettable static registries, or global framework singletons. Running those test classes/suites in a forked JVM provides a cleaner boundary.

Forked processes cost more resources and start slower. Reserve them for tests genuinely needing global isolation rather than replacing standard fixture isolation.

## 17. Isolation Testing Matrix

| Scenario | How to trigger | Primary assertion |
|---|---|---|
| `ThreadLocal` cleanup | Task sets context and exits | Next task on the same worker sees no stale context. |
| Nested scope | Set outer then inner, close inner | Outer context is restored. |
| Exception path | Throw exception before cleanup | `finally`/`AutoCloseable` still restores state. |
| Async propagation | Submit task from caller with context | Worker receives the snapshot or explicitly passed context. |
| Async isolation | Two tasks with different tenants | Neither reads the other task's tenant. |
| Static cache | Two tests share key across namespaces | Results do not bleed between tests. |
| Global timezone | One test changes default timezone | Other tests do not run concurrently or remain unaffected. |
| Parallel database | Multiple workers insert data | Worker namespaces and records stay separate. |
| Test order | Randomized order with fixed seed | Reproducible and order-independent. |
| Cleanup failure | Force cleanup to fail | Failure reported distinctly and leftover resources logged. |

You do not need to run the full matrix on every pull request. Run fast checks on every change; run stress/repeat/parallel suites on schedules or before releases.

## 18. Operational Checklist

### Before execution

- [ ] Identified relevant static mutable fields, singletons, caches, and global state.
- [ ] Identified all `ThreadLocal` instances used by frameworks or the application.
- [ ] Assigned clear owners and lifecycles to every context.
- [ ] Defined context propagation/restoration for async tasks.
- [ ] Ensured executor workers are cleaned up after each task.
- [ ] Assigned separate namespaces for databases, files, queues, ports, and browser resources.
- [ ] Serialized or process-isolated tests mutating global state.
- [ ] Made random seeds and execution order replayable.

### During execution

- [ ] `ThreadLocal` values set and removed/restored in `finally`.
- [ ] MDC, `SecurityContext`, and transaction contexts follow their proper lifecycles.
- [ ] `InheritableThreadLocal` not used as default propagation for thread pools.
- [ ] Static collections not treated as isolated merely because they are thread-safe.
- [ ] Parallel tests do not mutate shared global properties or resources.
- [ ] Concurrency race tests use latches/barriers instead of `sleep`.
- [ ] Logs include test ID, worker ID, and thread ID.

### After execution

- [ ] No stale context remains on worker threads.
- [ ] Caches, listeners, and registries cleaned up by namespace.
- [ ] System properties, timezone, and locale restored if altered.
- [ ] Test-created executors and browser contexts closed.
- [ ] External resources deleted strictly within test-owned scope.
- [ ] Failure evidence preserves execution order, seed, and thread metadata.
- [ ] First-attempt failure rate and retry counts tracked.
- [ ] Test order and parallel matrices run on an appropriate schedule.

## Conclusion

`ThreadLocal`, static fields, and singletons manage state with distinct lifetimes. `ThreadLocal` separates values per thread yet still leaks when pool workers are reused; static mutable state is shared across a classloader; contexts do not cross executors automatically; transaction and security contexts can remain bound to the current thread. Thread-safe collections protect collection operations per contract, not test isolation.

A reliable test suite defines ownership, passes context explicitly, uses immutable values, cleans up in `finally` or scope wrappers, isolates external resources, and verifies both randomized order and parallel execution. When each test owns its data and state, and global state is governed by appropriate locks or process boundaries, order dependencies and race conditions become far easier to reproduce, investigate, and prevent from recurring.
