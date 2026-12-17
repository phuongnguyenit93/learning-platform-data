# `ThreadLocal`, Data Scope, and Long-Lived Reference Risks

## Lesson Objectives

In Java applications, certain data only needs to exist for the duration of a thread's processing, such as request context, log correlation IDs, tenant information, or temporary formatters. Instead of passing that data through every method call, an application can use **`ThreadLocal`** so each thread has its own private value.

This approach works well when data naturally belongs to a thread, but it easily causes bugs when threads are reused in a thread pool. A worker can handle request A and then handle request B. If request A's value is not removed or restored, request B can see stale data. That value can also retain an entire large object graph or the class loader of an undeployed application.

This lesson focuses on per-thread data scoping, how `ThreadLocal` works, long-lived reference retention scenarios, and cleanup workflows.

After this lesson, you will be able to:

- Explain how `ThreadLocal` stores a separate value per thread.
- Use `get`, `set`, `remove`, and `withInitial` with proper lifecycles.
- Distinguish thread scope from request or task scope.
- Manage `ThreadLocal` safely in thread pools and executors.
- Explain the risks of `ThreadLocalMap`, weak keys, and strong values.
- Distinguish `ThreadLocal` from `InheritableThreadLocal` and asynchronous context propagation mechanisms.
- Identify risks of retaining large objects, user data, and class loaders.
- Evaluate `ThreadLocal`, virtual threads, and `ScopedValue` by JDK version.
- Investigate retained references using heap dumps, JFR, and thread dumps.

## 1. What Problem Does `ThreadLocal` Solve?

Normally, data is passed explicitly through method parameters:

~~~java
void handle(Request request, RequestContext context) {
    validate(request, context);
    process(request, context);
    writeResponse(request, context);
}
~~~

This makes dependencies explicit and is usually easy to test. However, in a deep call chain, a context value might have to pass through many intermediate methods even though only a few layers actually use it.

`ThreadLocal` provides storage bound to the current thread:

~~~java
private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        processRequest();
    } finally {
        REQUEST_ID.remove();
    }
}

void processRequest() {
    System.out.println("request=" + REQUEST_ID.get());
}
~~~

Each thread has its own value for the same `ThreadLocal` object. If thread A sets `"A"` and thread B sets `"B"`, each thread reads its own value.

`ThreadLocal` does not create a global variable with one shared value. The `ThreadLocal` object acts as a key to access each thread's private data area.

### 1.1. Data Model

This can be visualized as:

~~~mermaid
flowchart TD
    K["One ThreadLocal key"] --> A["Thread A: ThreadLocalMap"]
    K --> B["Thread B: ThreadLocalMap"]
    K --> C["Thread C: ThreadLocalMap"]
    A --> VA["Value A"]
    B --> VB["Value B"]
    C --> VC["Value C"]
~~~

The same `ThreadLocal` key is used to look up the value in the calling thread's map. Values are not automatically shared across threads.

### 1.2. `ThreadLocal` Does Not Mean Request-Local

`ThreadLocal` is bound to a **thread**, not to a request, transaction, or task. If a thread only handles one request and then terminates, the thread's lifetime may closely match the request's lifetime. In modern servers, however, workers are reused to process thousands of requests.

Therefore, never assume that when a request finishes, the `ThreadLocal` value disappears automatically. The application must remove or restore the value before returning the worker to the pool.

## 2. Basic `ThreadLocal` API

`ThreadLocal` provides these primary operations:

| API | Meaning |
|---|---|
| `new ThreadLocal<>()` | Creates a key to store values privately per thread |
| `get()` | Gets the current thread's value; if absent, calls `initialValue()` |
| `set(value)` | Sets the value for the current thread |
| `remove()` | Removes the key's entry on the current thread |
| `withInitial(supplier)` | Creates a `ThreadLocal` with an initializer function invoked on first `get` |

### 2.1. Initial Values

If `initialValue` is not overridden, the first `get` when a thread has no value returns `null`.

~~~java
private static final ThreadLocal<Integer> COUNTER =
        ThreadLocal.withInitial(() -> 0);

void increment() {
    int current = COUNTER.get();
    COUNTER.set(current + 1);
}
~~~

Each thread starts with its own counter at `0`. Thread A incrementing its counter does not change Thread B's counter.

When `remove()` is called, the current entry is deleted. The next `get` re-initializes the value using the `withInitial` supplier.

~~~java
COUNTER.set(5);
System.out.println(COUNTER.get()); // 5

COUNTER.remove();
System.out.println(COUNTER.get()); // 0
~~~

### 2.2. `remove()` and `set(null)` Differ

~~~java
ThreadLocal<String> local = new ThreadLocal<>();

local.set(null);
~~~

`set(null)` retains an entry whose value is `null`. `remove()` deletes the entry from the thread's map. If the `ThreadLocal` has `initialValue` or `withInitial`, a `get` after `remove` re-initializes the value.

To end a value's lifecycle, prefer `remove()` because it clearly expresses intent to delete the entry and allows the map to clear the reference to the value.

### 2.3. `remove()` Only Affects the Current Thread

This is critical when using executors. If thread A set a value, calling `remove()` on thread B does not remove the value sitting in A's map.

Cleanup must run on the exact thread where the context was installed. Hence, the common pattern is setting the value, running the task, and calling `remove` inside the same `Runnable`/`Callable` using `try-finally`.

## 3. `ThreadLocalMap` Inside `Thread`

The Java specification describes `ThreadLocal` behavior without mandating a specific internal structure. In OpenJDK/HotSpot, each `Thread` can hold a private `ThreadLocalMap`. This map stores entries linking a `ThreadLocal` key to the thread's value.

In the common implementation:

- The entry's key is a weak reference to the `ThreadLocal` object.
- The value is held via a strong reference.
- When the key is garbage-collected, the entry can become a stale entry.
- Stale entries are not necessarily purged at the exact moment GC collects the key; cleanup typically happens when `ThreadLocalMap` performs appropriate operations.

This is an OpenJDK implementation detail, not a structural guarantee for every JVM.

~~~mermaid
flowchart TD
    T["GC root: live thread"] --> M["ThreadLocalMap"]
    M --> E["Entry"]
    E -. "weak reference" .-> K["ThreadLocal key"]
    E --> V["Value: RequestContext"]
    V --> C["Objects referenced by context"]
~~~

### 3.1. Why Weak Keys Do Not Automatically Solve Memory Leaks

Weak keys only allow the `ThreadLocal` key to be collected if no other strong references to the key remain. The value is still a strong reference. If the key disappears, the value can still be retained by the stale entry until the map cleans up that entry.

Dangerous example:

~~~java
void process() {
    ThreadLocal<byte[]> temporary = new ThreadLocal<>();
    temporary.set(new byte[10 * 1024 * 1024]);

    // Did not call temporary.remove().
    // After the method returns, the key may be GC'd,
    // but the value may stay in the worker's ThreadLocalMap.
}
~~~

If the worker thread lives long in a pool, the large value can remain retained. When the thread performs subsequent `ThreadLocal` operations, the map may clean up stale entries; however, you should not rely on opportunistic cleanup to manage resources.

### 3.2. Static `ThreadLocal` Keys Still Require Value Cleanup

A common pattern is:

~~~java
private static final ThreadLocal<RequestContext> CURRENT =
        new ThreadLocal<>();
~~~

Because the key is held in a `static` field, it typically lives as long as the class. Weak-key cleanup does not occur because the key remains reachable. Each worker's value continues to be retained until the application calls `remove` on that thread or the thread terminates.

Thus, a `static final ThreadLocal` does not cause a leak by itself; keeping values alive too long on long-lived threads is the issue. Using a `static final` key is the standard pattern, yet values must still be managed per task.

## 4. Thread Pools Change How You Think About Lifecycles

In server applications, worker threads are typically created once and reused. `ThreadLocal` values do not automatically reset when a task ends.

~~~mermaid
sequenceDiagram
    participant Pool as Worker thread
    participant A as Request A
    participant B as Request B
    Pool->>A: Run task A
    A->>Pool: ThreadLocal.set(context A)
    Pool->>A: Complete task A
    Note over Pool: Worker stays alive
    Pool->>B: Run task B
    B->>Pool: ThreadLocal.get()
    Note over Pool: Without remove, may read context A
~~~

Example illustrating context leakage:

~~~java
private static final ThreadLocal<String> USER =
        new ThreadLocal<>();

void handleRequest(String user) {
    USER.set(user);
    process();
    // Bug: did not remove USER when task finished.
}
~~~

If the next request runs on the same worker and fails to set `USER` before reading it, it may receive the previous request's data.

Consequences can be severe:

- Logs tagged with the wrong request ID or user ID.
- Tenant A accidentally used while processing Tenant B's request.
- Old transaction or security contexts reused.
- Sensitive data lingering in workers longer than necessary.
- Large object graphs growing the heap.
- Values retaining old class loaders after an application/plugin is redeployed.

### 4.1. Cleanup with `try-finally`

Basic pattern:

~~~java
void handleRequest(String user) {
    USER.set(user);
    try {
        process();
    } finally {
        USER.remove();
    }
}
~~~

Cleanup still runs if `process` returns early or throws an exception. Do not place `remove` after calling `process` without `finally`, because any exception path can skip cleanup.

### 4.2. Restoring the Previous Value for Nested Scopes

Sometimes code needs to temporarily swap context while already processing an outer context. Calling `remove` unconditionally would erase the outer scope's value. In that case, save the previous value and restore it:

~~~java
private static final ThreadLocal<String> TENANT =
        new ThreadLocal<>();

static void runForTenant(String tenant, Runnable action) {
    String previous = TENANT.get();
    TENANT.set(tenant);
    try {
        action.run();
    } finally {
        if (previous == null) {
            TENANT.remove();
        } else {
            TENANT.set(previous);
        }
    }
}
~~~

This pattern supports nesting scopes. When the inner scope exits, the outer scope's value is restored.

If `null` is a valid business value and must be distinguished from having no entry, use a sentinel or dedicated holder type instead of overloading `null` to represent both states.

## 5. Encapsulating Context as a Closeable Scope

You can build a scope API so callers are unlikely to forget cleanup:

~~~java
public final class RequestContextHolder {
    private static final ThreadLocal<RequestContext> CURRENT =
            new ThreadLocal<>();

    private RequestContextHolder() {
    }

    public static RequestContext current() {
        return CURRENT.get();
    }

    public static Scope install(RequestContext next) {
        RequestContext previous = CURRENT.get();
        CURRENT.set(next);
        return () -> {
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        };
    }

    @FunctionalInterface
    public interface Scope extends AutoCloseable {
        @Override
        void close();
    }
}
~~~

Usage:

~~~java
RequestContext context = new RequestContext("req-42", "tenant-a");

try (RequestContextHolder.Scope ignored =
             RequestContextHolder.install(context)) {
    processRequest();
}
~~~

Upon leaving the `try` block, `close` automatically restores the prior context. This is a cleaner way to manage lexical scope than scattering `set`/`remove` across many methods.

An illustrative `RequestContext` type:

~~~java
public record RequestContext(String requestId, String tenantId) {
}
~~~

Prefer immutable contexts containing only essential data. Avoid holding full `HttpServletRequest`, sessions, entity graphs, or long-lived objects when only a few small values are needed.

## 6. `InheritableThreadLocal` Is Not a Task Context Propagation Mechanism

`InheritableThreadLocal` extends `ThreadLocal`. When creating a child thread, the parent thread's value can be passed to the child thread.

~~~java
private static final InheritableThreadLocal<String> TRACE_ID =
        new InheritableThreadLocal<>();
~~~

By default, the child thread receives the parent's value at the time the child thread is created. The `childValue` method can be overridden to customize how values are passed. By default, the value object passes the same reference; it does not automatically deep-copy object graphs.

### 6.1. When the Thread Is Created Matters

`InheritableThreadLocal` propagates values when a child thread is created, not every time a task is submitted to an executor.

With a thread pool:

1. Request A sets context on the request thread.
2. The executor creates a new worker while submitting task A.
3. The worker may inherit the context at creation time.
4. The worker is reused for task B.
5. The inherited context may still remain when running task B.

This can retain data or use the wrong context. If the worker already existed before the request set a value, new tasks do not automatically receive the context just because the executor was called from the request thread.

### 6.2. Example Illustrating Inheritance Timing

~~~java
private static final InheritableThreadLocal<String> CONTEXT =
        new InheritableThreadLocal<>();

public static void main(String[] args) throws Exception {
    CONTEXT.set("created-from-main");

    Thread child = new Thread(() ->
            System.out.println(CONTEXT.get()));

    child.start();
    child.join();

    CONTEXT.remove();
}
~~~

The child thread is created while the parent holds a value, so it inherits that context. Changing the parent's value after the child has been created does not automatically update the child's value.

### 6.3. Why Avoid Overusing `InheritableThreadLocal`?

- Thread pools have worker lifetimes longer than requests.
- The default value can be the same mutable object shared between parent and child.
- Large or sensitive data can be retained unexpectedly long.
- Asynchronous thread creation does not always happen right where a task is submitted.
- Hard to control propagation across multiple layers of executors and callbacks.

If you need to propagate context across tasks, capture a small immutable context and pass it explicitly using a wrapper or a framework context propagation mechanism.

## 7. Propagating Context Across `Executor` and `CompletableFuture`

`ThreadLocal` does not automatically propagate values to other threads. Example:

~~~java
private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

void submitWork(Executor executor) {
    REQUEST_ID.set("req-100");

    executor.execute(() ->
            System.out.println(REQUEST_ID.get()));
}
~~~

The task may run on a worker without `REQUEST_ID`. If the worker already has a stale value left by another task, the task could even read that wrong value.

### 7.1. Capture and Install Context Around the Task

~~~java
static void executeWithRequestId(
        Executor executor, String requestId, Runnable task) {

    executor.execute(() -> {
        String previous = REQUEST_ID.get();
        REQUEST_ID.set(requestId);
        try {
            task.run();
        } finally {
            if (previous == null) {
                REQUEST_ID.remove();
            } else {
                REQUEST_ID.set(previous);
            }
        }
    });
}
~~~

The wrapper installs the context on the exact worker thread executing the task and restores state after the task ends. This approach does not depend on when the worker was created.

If there are multiple contexts such as request ID, tenant ID, and security principal, combine them into one immutable context object instead of creating too many independent `ThreadLocal`s.

### 7.2. `CompletableFuture`

Asynchronous stages of `CompletableFuture` can run on different threads, often the common `ForkJoinPool` if no executor is specified. Do not assume the calling thread's `ThreadLocal` will be present in an async stage.

~~~java
String requestId = "req-101";

CompletableFuture.supplyAsync(() -> {
    // Do not assume the caller's ThreadLocal is present here.
    return loadData(requestId);
}, executor);
~~~

Pass required data via parameters or capture an immutable context. If a framework provides a `TaskDecorator` or context propagation API, use the framework's mechanism properly and verify that cleanup runs on the worker.

### 7.3. Do Not Accidentally Share Mutable Context

Capturing context via a lambda does not make data thread-safe. If a context object can be mutated from multiple threads, you need an immutable object, an appropriate copy, or synchronization. `ThreadLocal` only isolates where the value is stored; it does not protect an object shared across multiple threads.

## 8. Virtual Threads and `ThreadLocal`

Since Java 21, virtual threads are lightweight threads scheduled by the JVM onto carrier platform threads. Virtual threads have the same `ThreadLocal` API as platform threads: each virtual thread has its own value.

The important difference is lifecycle:

- A platform thread in a pool can live for hours and handle many tasks.
- A virtual thread is typically created for one task and ends when the task finishes.
- When a virtual thread terminates, values bound to it can be collected along with the thread if no other references retain them.
- A long-lived virtual thread can still retain `ThreadLocal` values for a long time.
- Millions of virtual threads simultaneously holding large contexts can consume substantial heap.

You do not need to convert every `ThreadLocal` to another mechanism just because you use virtual threads. However, evaluate value size, concurrent virtual thread count, and usage scope.

### 8.1. `ScopedValue`

`ScopedValue` provides a way to pass immutable data across a bounded execution scope. It suits contexts bound within a scope and only read inside that scope, especially when used with structured concurrency.

`ScopedValue` was finalized in Java 25. In earlier JDK versions, this API was in preview and required enabling preview features per that version.

Example with the finalized API in Java 25:

~~~java
private static final ScopedValue<RequestContext> CONTEXT =
        ScopedValue.newInstance();

void handle(RequestContext context) {
    ScopedValue.where(CONTEXT, context).run(() -> {
        processRequest();
    });
}

void processRequest() {
    RequestContext current = CONTEXT.get();
    System.out.println(current.requestId());
}
~~~

When the scope ends, the binding does not linger on the worker like a `ThreadLocal` value needing manual `remove`. `ScopedValue` is an immutable scoped binding; do not use it as storage for arbitrary mutable state.

When supporting multiple JDKs, check the API version and preview/final status before choosing `ScopedValue`.

## 9. `ThreadLocal` and Long-Lived Reference Retention Risks

`ThreadLocal` can hold any object. If the value references a large object graph, a worker thread can indirectly retain thousands of objects.

For example, a `RequestContext` retaining:

- HTTP request and response.
- Session or security principal.
- Entity graph loaded from a database.
- Large buffers or payloads.
- Classes defined by a plugin/application loader.
- Callbacks, lambdas, or service objects.

If a worker lives long and does not remove the value, the entire graph can remain reachable.

### 9.1. Reference Retention Path

~~~mermaid
flowchart TD
    R["GC root: worker thread in pool"] --> M["ThreadLocalMap"]
    M --> E["Entry"]
    E --> V["RequestContext value"]
    V --> Q["Request / session / entity graph"]
    V --> C["Application or plugin class"]
    C --> L["Class loader"]
~~~

If the value is retained by a long-lived worker's `ThreadLocalMap`, GC cannot reclaim the object graph merely because the request finished.

### 9.2. Class Loader Leaks

In application servers or plugin environments, a container thread can outlive a web application. If a `ThreadLocal` value is an instance defined by the application class loader, the reference path can retain the old loader:

~~~text
Container worker thread
  -> ThreadLocalMap
    -> Entry.value
      -> Web application object
        -> Class
          -> Application class loader
~~~

After undeployment, the old class loader remains reachable. The consequence can be Metaspace growth across redeploys or class loader leak warnings.

The fix is to remove values on the exact worker thread during task processing and stop/clean up application-owned threads on undeploy. Do not merely clear a `static ThreadLocal` field; remove values from the map of every thread that used it.

### 9.3. Cross-Request Data Risks

If a worker fails to clear context, the next request can see the previous user, tenant, or security context. This is not just a logging bug; it can become an authorization failure or cross-user data leak.

Essential safeguards:

- Always install fresh context before processing a task.
- Always `remove` or restore in `finally`.
- Never assume a brand-new worker per request.
- Do not use `InheritableThreadLocal` to pass context across pools.
- Store only minimal data, preferring immutable values.
- Do not retain requests/responses/sessions past processing duration.
- Test paths where tasks throw exceptions or are cancelled.

## 10. Safe `ThreadLocal` Management Pattern

A holder should restrict access and provide a scope API instead of letting many places call `set`/`remove` directly.

~~~java
public final class RequestContexts {
    private static final ThreadLocal<RequestContext> CURRENT =
            new ThreadLocal<>();

    private RequestContexts() {
    }

    public static RequestContext current() {
        return CURRENT.get();
    }

    public static Scope open(RequestContext next) {
        RequestContext previous = CURRENT.get();
        CURRENT.set(next);

        return () -> {
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        };
    }

    public static void clear() {
        CURRENT.remove();
    }

    @FunctionalInterface
    public interface Scope extends AutoCloseable {
        @Override
        void close();
    }
}
~~~

Usage in a request handler:

~~~java
void handle(Request request) {
    RequestContext context =
            new RequestContext(request.id(), request.tenantId());

    try (RequestContexts.Scope ignored =
                 RequestContexts.open(context)) {
        service.process(request);
    }
}
~~~

If `process` throws an exception, the scope still closes. If there are nested scopes, the previous context is restored.

Design notes:

- Do not expose the `ThreadLocal` directly for callers to manipulate.
- Do not use `ThreadLocal` as a grab-bag for all dependencies.
- Do not store large objects when only a few small fields are needed.
- Do not store mutable objects shared across threads without synchronization.
- Provide cleanup at task, request, or transaction boundaries.
- For context propagation, capture values and reinstall them on the target thread.

## 11. Diagnosing `ThreadLocal` Reference Retention

### 11.1. Heap Dumps and Path to GC Roots

When suspecting an object or class loader is retained by `ThreadLocal`, take a heap dump on HotSpot:

~~~bash
jcmd <pid> GC.heap_dump heap.hprof
~~~

Open the dump in Eclipse Memory Analyzer (MAT) or an equivalent tool:

1. Locate the suspect object, such as `RequestContext`, session, or class loader.
2. Select Path to GC Roots to trace strong reference paths.
3. Inspect paths passing through `Thread`, `ThreadLocalMap`, `Entry`, and value.
4. Identify which worker thread still holds the object.
5. Check whether the value object retains further requests, classes, or loaders.
6. Compare multiple heap dumps if needed to confirm objects persist across processing cycles.

A heap dump shows objects live at dump time. It does not record every object previously allocated and collected.

### 11.2. Thread Dumps

Capture a thread dump:

~~~bash
jcmd <pid> Thread.print -l
~~~

A thread dump helps identify which workers are alive, which tasks they are running, or whether they are waiting or blocked. However, a standard thread dump does not list every value inside each `ThreadLocalMap`. Use a heap dump to trace exact retention paths.

### 11.3. JFR and Allocation Profiles

JFR can show which classes are heavily allocated and the call paths creating objects. Example:

~~~bash
jcmd <pid> JFR.start name=threadlocal-study settings=profile duration=60s filename=threadlocal-study.jfr
jfr summary threadlocal-study.jfr
~~~

If the recording includes allocation events, inspect classes and stack traces related to context objects. JFR allocation sampling helps find object creation sources; it does not by itself prove an object is retained by `ThreadLocal`. Use a heap dump to verify retention paths.

### 11.4. Observing via Application Code

You can log context setup and cleanup at boundaries:

~~~java
try {
    CURRENT.set(context);
    process();
} finally {
    CURRENT.remove();
    logger.debug("Request context cleared on {}",
            Thread.currentThread().getName());
}
~~~

Do not log the full context if it contains sensitive information. Log only the processed request ID per logging policy and worker name when needed for diagnostics.

## 12. Lab: Reproducing and Fixing the Bug on a Thread Pool

The goal is to prove that a thread pool reuses workers and `ThreadLocal` values are not automatically bound to tasks.

### Step 1: Create an Executor with One Worker

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();
~~~

A single worker ensures both tasks run sequentially on the exact same worker thread.

### Step 2: Create a `ThreadLocal` and First Task

~~~java
private static final ThreadLocal<String> CONTEXT =
        new ThreadLocal<>();

executor.submit(() -> {
    CONTEXT.set("request-A");
    System.out.println("Task A: " + CONTEXT.get());
}).get();
~~~

Task A sets context and intentionally skips `remove`.

### Step 3: Run the Second Task

~~~java
executor.submit(() -> {
    System.out.println("Task B before set: " + CONTEXT.get());
}).get();
~~~

Because the executor reuses the single worker, Task B can read `"request-A"`. This is a data-scoping bug: the value belonged to the worker rather than ending with Task A.

### Step 4: Fix with `finally`

~~~java
executor.submit(() -> {
    CONTEXT.set("request-C");
    try {
        System.out.println("Task C: " + CONTEXT.get());
    } finally {
        CONTEXT.remove();
    }
}).get();
~~~

Run the next task and verify `get` returns `null` if there is no `initialValue`.

### Step 5: Test the Exception Path

Make a task throw an exception after setting context. Verify `remove` is inside `finally` and the next task does not read the stale value.

### Step 6: Test Nested Scopes

Install an outer context, open an inner scope with another context, close the inner scope, and verify the outer context is restored. After closing the outer scope, verify the `ThreadLocal` has no value left.

### Step 7: Shut Down the Executor

~~~java
executor.shutdown();
if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
    executor.shutdownNow();
}
~~~

In real programs, handle `InterruptedException` and restore interrupt status. Do not leave test executors alive after the lab ends.

## 13. Misconceptions to Avoid

| Misconception | Correct understanding |
|---|---|
| `ThreadLocal` is a method local variable | Values belong to a thread and can persist across many methods/tasks |
| When a request ends, `ThreadLocal` auto-clears | Pool workers stay alive; the app must remove or restore |
| Weak key means the value is also weak | Entries normally hold values by strong reference |
| Calling `remove` on any thread clears the value | `remove` only clears the entry on the current thread |
| `InheritableThreadLocal` propagates context on every task submit | It propagates values when creating child threads |
| `ThreadLocal` auto-propagates to `CompletableFuture` | Async stages may run on another thread; propagate intentionally |
| `set(null)` is equivalent to `remove` | `remove` deletes the entry; `set(null)` can leave an entry behind |
| `ThreadLocal` makes objects thread-safe | It isolates storage location, not shared objects |
| Virtual threads cannot retain memory leaks | Long-lived virtual threads still retain values; many threads can collectively retain large contexts |
| A heap dump shows all allocations that ever occurred | A heap dump only shows objects live at dump time |

## 14. Checklist Before Using `ThreadLocal`

- Is the data truly thread-scoped, or can it be passed explicitly via parameters?
- Who owns the `ThreadLocal` key and who is responsible for cleaning up the value?
- Is the value removed/restored in `finally` on the right thread?
- Are there nested scopes requiring restoration of a prior context?
- Are workers reused by a thread pool?
- Are there asynchronous tasks or `CompletableFuture`s running on other threads?
- Is `InheritableThreadLocal` used inside an executor or server?
- Does the value retain requests, sessions, entity graphs, buffers, or class loaders?
- Is the data sensitive with risk of leaking across requests?
- With virtual threads, are concurrent thread count and context size reasonable?
- Can `ScopedValue` be used for immutable context with clear scope?
- Do you have heap dumps/JFR or reproduction tests if long-lived retention is suspected?

## Takeaways

`ThreadLocal` stores values privately per thread, not per request or task. This fits contexts with a clear thread scope, yet is dangerous when workers are reused. Set context at task boundaries and remove or restore it in `finally` on the exact worker that used it. `ThreadLocalMap` in OpenJDK uses weak keys while holding values strongly, so stale entries can retain object graphs longer than expected. `InheritableThreadLocal` propagates data on thread creation, not on every task submission; consider it carefully with thread pools. `ThreadLocal` does not automatically propagate across executors or `CompletableFuture`. For immutable, bounded-scope contexts, consider `ScopedValue` on supported JDKs. When investigating leaks, use heap dumps and Path to GC Roots to trace from worker threads through `ThreadLocalMap` to retained values; combine thread dumps and JFR to identify involved workers and call paths.
