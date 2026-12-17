# ThreadLocal and Resources Attached to Reused Threads

`ThreadLocal` allows each thread to hold its own value without passing that value through every method parameter. This is useful for request context, transaction context, or objects serving thread-local operations. However, when using a thread pool, a single thread typically serves many tasks sequentially. A `ThreadLocal` value can survive after a task finishes and be seen by the next task.

This is a source of memory retention, resource leaks, and cross-request data leakage. A `ThreadLocal` holding a large buffer can retain heap memory for the entire lifetime of a worker thread. A `ThreadLocal` holding a JDBC connection can keep the connection borrowed from the pool. A `ThreadLocal` holding a tenant, user, or security context can cause a subsequent task to run with the previous task's identity if not cleaned up properly.

This lesson explains how `ThreadLocal` stores values, why thread reuse alters value lifecycles, how to use `remove()` in `finally`, how to handle nested contexts and asynchronous execution, and alternatives such as Scoped Values. The focus is on managing ownership and lifecycles of values bound to threads.

After this lesson, you will be able to:

- Explain the relationship between `ThreadLocal`, `Thread`, and `ThreadLocalMap`.
- Identify why thread pools cause values to persist across multiple tasks.
- Distinguish `remove()`, `set(null)`, and thread termination.
- Prevent memory/resource leaks using cleanup in `finally`.
- Design nestable context scopes that restore prior values.
- Prevent security/tenant context leakage across requests.
- Understand the limitations of `InheritableThreadLocal` and context propagation across executors.
- Evaluate `ThreadLocal` in applications using virtual threads.
- Know when to use Scoped Values or pass context explicitly.

## 1. What Problem Does ThreadLocal Solve?

Normally, data is passed between methods via parameters or object fields. In a deep call chain, some context might have to pass through many methods just to reach one place that needs it.

`ThreadLocal` provides a separate binding per thread:

~~~java
private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

static void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        process();
    } finally {
        REQUEST_ID.remove();
    }
}

static void process() {
    System.out.println("request=" + REQUEST_ID.get());
}
~~~

A thread calling `set()` sees its own value via `get()`. Another thread using the same `ThreadLocal` object has its own separate binding.

### 1.1. ThreadLocal Is Not a Shared Global Variable

A `ThreadLocal` object is often declared `static` so classes can access a single key. However, the value is not shared across threads. Each thread has its own entry.

~~~mermaid
flowchart TD
    K["ThreadLocal key"] --> T1["Thread A"]
    K --> T2["Thread B"]
    K --> T3["Thread C"]
    T1 --> V1["Value A"]
    T2 --> V2["Value B"]
    T3 --> V3["Value C"]
~~~

Threads use the same key, yet each thread holds its own value. If Thread A sets request ID A, Thread B cannot read request ID A through that same key.

### 1.2. ThreadLocal Does Not Automatically Create a Task Context

`ThreadLocal` binds data to the executing thread. It does not automatically bind data to:

- An HTTP request regardless of which thread runs it.
- A `CompletableFuture` chain.
- A reactive pipeline.
- A task submitted to another executor.
- A logical transaction that may span multiple threads.

When a task switches threads, `ThreadLocal` does not follow the task automatically. When a worker is reused, old values can remain on that worker.

## 2. How ThreadLocal Stores Values

In OpenJDK, each `Thread` has its own `ThreadLocalMap` storing entries for the `ThreadLocal` instances used on that thread. The `ThreadLocal` object is the key; the value is stored in the entry.

Conceptual model:

~~~text
Thread
  |
  +-- threadLocals
        |
        +-- Entry(key = ThreadLocal A, value = value A)
        +-- Entry(key = ThreadLocal B, value = value B)
        +-- Entry(key = ThreadLocal C, value = value C)
~~~

This is a common OpenJDK implementation detail, not an API structure applications should depend on directly.

### 2.1. Weak Reference Keys, Strong Reference Values

In the OpenJDK implementation, the key of a `ThreadLocalMap` entry is held via a weak reference. The value is held via a strong reference.

Important consequences:

- If a `ThreadLocal` key has no remaining strong references elsewhere, GC can clear the key.
- An entry whose key has been cleared becomes a stale entry.
- The value can still be retained by the entry until `ThreadLocalMap` expunges that entry.
- Cleanup typically occurs during subsequent operations on the map; do not rely on a deterministic cleanup moment.

Thus, weak keys do not mean values are reclaimed immediately when keys disappear.

### 2.2. Static ThreadLocal Keys

A common pattern:

~~~java
private static final ThreadLocal<byte[]> BUFFER =
        ThreadLocal.withInitial(() -> new byte[1024 * 1024]);
~~~

The static field keeps the `ThreadLocal` key alive for the lifetime of the class loader. Each worker thread can retain a 1 MiB buffer. If a pool has 200 workers and each has called `get()`, total buffers can reach around 200 MiB.

Because the key stays alive, entries are never stale entries. Values are only freed when `remove()` is called, the thread terminates and its map becomes unreachable, or another appropriate lifecycle cleanup runs.

### 2.3. Non-Static ThreadLocal Keys

If a `ThreadLocal` is created inside a method:

~~~java
void process() {
    ThreadLocal<byte[]> local =
            ThreadLocal.withInitial(() -> new byte[4 * 1024 * 1024]);
    local.get();
}
~~~

After the method ends, the local key may have no remaining strong references. Yet the value can remain inside the worker thread's `ThreadLocalMap` via a stale entry until the map cleans it up. This is why creating temporary `ThreadLocal` instances in methods does not automatically solve resource retention.

Do not rely on weak keys as a substitute for `remove()`.

## 3. Why Do Thread Pools Change the Lifecycle?

With a new thread created per task, the thread usually terminates after the task. When the thread terminates, objects attached to it can become unreachable with the thread. Thread pools, by contrast, keep workers alive for reuse.

~~~mermaid
flowchart TD
    A["Worker thread created"] --> B["Task A: sets ThreadLocal"]
    B --> C["Task A finishes"]
    C --> D["Worker stays alive in pool"]
    D --> E["Task B runs on same worker"]
    E --> F["Task B reads leftover value"]
~~~

Task completion does not terminate the worker thread. Therefore, `ThreadLocal` values can persist across task boundaries.

### 3.1. Request Context Leakage Example

~~~java
private static final ThreadLocal<String> CURRENT_USER =
        new ThreadLocal<>();

static void handleRequest(String user) {
    CURRENT_USER.set(user);
    processRequest();
    // Bug: fails to remove value when task completes.
}

static void processRequest() {
    audit(CURRENT_USER.get());
}
~~~

If the worker handles the next request along a code path that does not call `set()`, `get()` may return the previous request's user. This is a correctness bug and can become a security vulnerability if context governs access control or tenancy.

### 3.2. Memory Retention Example

~~~java
private static final ThreadLocal<byte[]> REQUEST_BUFFER =
        new ThreadLocal<>();

static void handleLargeRequest() {
    REQUEST_BUFFER.set(new byte[32 * 1024 * 1024]);
    parseRequest(REQUEST_BUFFER.get());
    // Without remove, the worker retains the buffer after the request ends.
}
~~~

If many workers have processed large requests, each worker can hold onto a large buffer even when no task needs it anymore. Post-GC heap usage can remain high because the buffers stay reachable from worker `ThreadLocalMap` instances.

### 3.3. Resource Leak Example

~~~java
private static final ThreadLocal<Connection> CONNECTION =
        new ThreadLocal<>();

static void handleTransaction(DataSource dataSource)
        throws SQLException {
    Connection connection = dataSource.getConnection();
    CONNECTION.set(connection);
    performDatabaseWork(connection);
    // Bug: connection was not returned to the pool and binding was not removed.
}
~~~

The pool still considers the connection borrowed. Neither the request ending nor a local variable leaving scope returns the connection to the pool. You must close the connection per its ownership contract and then remove the binding.

## 4. remove(), set(null), and Thread Termination

These three actions are not equivalent.

| Action | Result | When to Use |
|---|---|---|
| `remove()` | Deletes the key's binding on the current thread | Scope ends and you want to drop the value |
| `set(null)` | Keeps the entry with value `null` | Only when `null` is a meaningful state under the contract |
| Thread termination | The thread and its map can become unreachable | End of thread lifecycle; unsuitable as pool cleanup |

### 4.1. Why Doesn't set(null) Replace remove()?

`set(null)` sets the value to `null`, but it does not remove the entry from `ThreadLocalMap`. The key remains stored in the map as an active entry.

If the goal is to drop the binding and allow the previous value to be reclaimed when no other references exist, use:

~~~java
THREAD_LOCAL.remove();
~~~

### 4.2. remove() Affects Only the Current Thread

Calling `remove()` on Thread A does not clear Thread B's value. If a context is set across multiple workers, each worker must clean up its own binding.

### 4.3. remove() Does Not Close Resources Automatically

If the value is a `Connection`, `InputStream`, or other resource, `remove()` only removes the `ThreadLocal` binding. It does not replace:

- `Connection.close()`.
- `InputStream.close()`.
- `Socket.close()`.
- Returning a permit to a semaphore.

If the value owns a resource, close the resource first and then remove the binding.

## 5. Basic Pattern: set and remove in finally

The safest pattern for task-scoped context:

~~~java
private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

static void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        process();
    } finally {
        REQUEST_ID.remove();
    }
}
~~~

`finally` runs whether the method exits normally or via an exception. This prevents the current task's binding from being left behind on the worker.

### 5.1. Do Not Remove Only on the Happy Path

Do not do this:

~~~java
REQUEST_ID.set(requestId);
process();
REQUEST_ID.remove();
~~~

If `process()` throws an exception, `remove` never runs. Always place cleanup in `finally` or use a self-closing scope abstraction.

### 5.2. When the Value Holds a Resource

If `ThreadLocal` genuinely must hold a per-thread resource:

~~~java
private static final ThreadLocal<Connection> CURRENT_CONNECTION =
        new ThreadLocal<>();

static void inTransaction(DataSource dataSource) throws SQLException {
    Connection connection = dataSource.getConnection();
    CURRENT_CONNECTION.set(connection);
    try {
        connection.setAutoCommit(false);
        performWork(connection);
        connection.commit();
    } catch (SQLException | RuntimeException e) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            e.addSuppressed(rollbackFailure);
        }
        throw e;
    } finally {
        try {
            connection.close();
        } finally {
            CURRENT_CONNECTION.remove();
        }
    }
}
~~~

This example illustrates ownership: the method acquires the connection, so it is responsible for returning it to the pool and removing the binding. Production code must define the exact exception contract, transaction manager, and close-failure behavior. If implicit access to the connection down a call chain is unnecessary, passing the connection explicitly or using a transaction manager is usually easier to control.

### 5.3. Ensure Cleanup When Acquisition Fails

If acquiring a resource fails before setting the `ThreadLocal`, there is no resource to close. When code has multiple initialization steps, structure `try/finally` so only successfully acquired resources are closed and bindings are always removed if they may have been set.

For resources implementing `AutoCloseable`, try-with-resources is usually clearer than manual close management. `ThreadLocal` should only store a reference when per-thread implicit access is truly needed; it does not replace an ownership model.

## 6. Nested Contexts and Restoring Previous Values

A helper may be called inside another context. If the helper always calls `remove()` at the end, it can wipe out the caller's context.

Example:

1. Caller sets tenant A.
2. Caller invokes a helper that temporarily sets tenant B.
3. Helper finishes.
4. Caller still needs to see tenant A.

### 6.1. Saving and Restoring Context

~~~java
private static final ThreadLocal<String> TENANT =
        new ThreadLocal<>();

static void runWithTenant(String tenant, Runnable action) {
    String previous = TENANT.get();
    if (tenant == null) {
        TENANT.remove();
    } else {
        TENANT.set(tenant);
    }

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

The helper saves the previous value before modifying it and restores it after `action` finishes. If a context can hold `null` as a real domain value, use a sentinel or abstraction that distinguishes "unbound" from "bound to null".

### 6.2. Scope Abstraction

Restoration can be encapsulated as an `AutoCloseable`:

~~~java
final class TenantScope implements AutoCloseable {
    private static final ThreadLocal<String> CURRENT =
            new ThreadLocal<>();

    private final String previous;

    private TenantScope(String tenant) {
        previous = CURRENT.get();
        if (tenant == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(tenant);
        }
    }

    static TenantScope open(String tenant) {
        return new TenantScope(tenant);
    }

    static String current() {
        return CURRENT.get();
    }

    @Override
    public void close() {
        if (previous == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(previous);
        }
    }
}
~~~

Usage:

~~~java
try (TenantScope ignored = TenantScope.open("tenant-A")) {
    service.handle();
}
~~~

This example assumes scopes are opened and closed on the same thread in LIFO order. Do not pass the scope to another thread or close out of order. For multiple context keys and complex nested scopes, use a context object or stack with an explicit contract.

## 7. ThreadLocal.withInitial and Value Lifecycles

`ThreadLocal.withInitial(supplier)` creates a value the first time a thread calls `get()` when unbound or after `remove()`.

~~~java
private static final ThreadLocal<StringBuilder> BUILDER =
        ThreadLocal.withInitial(StringBuilder::new);
~~~

Each thread gets its own `StringBuilder`. This can reduce repeated allocations in a worker pool, yet the value continues to be retained across tasks until removed or the thread terminates.

### 7.1. Initializers Can Create Large Objects

If a supplier allocates a large buffer, parser, or formatter, every worker that ever calls `get` can hold an instance. Account for the total across worker counts and thread lifetimes.

### 7.2. remove() Causes the Initializer to Run Again

After:

~~~java
BUILDER.remove();
StringBuilder next = BUILDER.get();
~~~

`get()` invokes the initializer to create a fresh value. This is useful when each task needs clean state, though it can negate reuse benefits if values are recreated frequently.

### 7.3. Reset vs. Remove

There are two distinct strategies:

- **Reset:** keep the object and reset its contents/state between tasks. Reduces allocations, but you must scrub all sensitive data and stale state.
- **Remove:** drop the binding so `ThreadLocalMap` no longer retains the value. May increase allocations when the next task needs a new value.

Choose based on memory budget, object cost, and security requirements. If the object holds external resources, reset must follow its contract; do not retain resources merely to save allocations if lifecycles become hard to control.

## 8. ThreadLocal and Common Data Types

| Data | Benefit | Risks / Notes |
|---|---|---|
| Request ID | Convenient logging/tracing | Must clear at task end |
| User/tenant/security context | Access context across call chain | Identity/authorization leakage across requests |
| Locale/time zone | Per-request formatting | Must reset when worker is reused |
| JDBC `Connection` | Implicit transaction access | Resource leak, pool exhaustion, transaction cross-talk |
| Parser/formatter | Reuse mutable objects | State must reset; many workers retain many instances |
| `ByteBuffer`/byte array | Reduce allocations | Retains large buffers for entire worker lifetime |
| `SimpleDateFormat` | Avoid sharing non-thread-safe objects | Can be retained long; immutable `DateTimeFormatter` is usually better |
| Security principal | Implicit identity propagation | Severe security risk if not cleaned up |

`ThreadLocal` works best for small, well-scoped data that genuinely needs per-thread binding. Do not use it as a general-purpose storage bucket for requests or resources.

## 9. ThreadLocal and Closeable Resources

Putting a resource in `ThreadLocal` creates two lifecycles that must be synchronized:

1. Resource lifecycle: acquire, use, close/release.
2. Binding lifecycle: set, get, remove.

If you only remove the binding, the resource can leak. If you only close the resource, `ThreadLocal` still holds the wrapper object or a reference to a closed resource.

### 9.1. Correct Cleanup Pattern

~~~java
Resource resource = acquire();
RESOURCE.set(resource);
try {
    use(resource);
} finally {
    try {
        resource.close();
    } finally {
        RESOURCE.remove();
    }
}
~~~

This is a conceptual pattern. If `close()` throws an exception, that exception can affect any exception being propagated; for multiple resources or body exceptions, try-with-resources handles suppressed exceptions better.

### 9.2. Do Not Use ThreadLocal to Hide Resource Ownership

An API like `Database.currentConnection()` may shorten code, yet makes it hard for callers to know:

- Who opened the connection?
- Who commits/rolls back?
- Who closes it?
- Can the connection be used on another thread?
- How do nested transactions behave?

If using per-thread transaction context, you need a transaction manager governing nesting, rollback-only state, exceptions, and cleanup. Do not build a simple static `ThreadLocal` connection and treat it as a transaction framework.

### 9.3. ThreadLocal Resource Caches

Some libraries reuse buffers or objects per thread. If adopting this approach:

- Cap the maximum size of retained objects.
- Discard or replace oversized buffers after anomalous requests.
- Provide lifecycle hooks when workers go idle or terminate if supported by the framework.
- Monitor retained heap relative to worker counts.
- Never retain files, sockets, or connections long-term when resources should close promptly.

## 10. InheritableThreadLocal

`InheritableThreadLocal` allows child threads to receive values from parent threads when the child thread is created. It does not mean every task submitted to an executor receives context at submission time.

~~~java
private static final InheritableThreadLocal<String> TRACE_ID =
        new InheritableThreadLocal<>();
~~~

When a new thread is created, the JVM invokes `childValue()` to determine the child thread's initial value. By default, the child receives the same object reference; it does not automatically deep-copy the object.

### 10.1. Why Is It Unsuitable for Thread Pools?

A thread pool creates workers once and reuses them. A worker might be created when no request context exists or during an older context. Subsequent submitted tasks do not spawn new threads, so `InheritableThreadLocal` does not copy the submitting thread's context into existing workers.

If a worker happens to be created while a sensitive context is active, that worker may retain that context longer than intended.

### 10.2. Mutable Values Can Be Shared

If the value is a mutable object, the parent and child threads can reference the exact same object by default. This creates race conditions or unintended mutations.

You can override `childValue()` to copy, but copying needs explicit semantics and does not guarantee all nested objects are cloned.

### 10.3. Do Not Rely on InheritableThreadLocal for Executor Propagation

With executors, use intentional context propagation:

- Pass context explicitly in the task.
- Use a task decorator/wrapper to capture and restore context.
- Use a framework with supported context propagation.
- Clean up context on the worker on every execution path.

## 11. Propagating Context Across an Executor

When submitting tasks to another worker, the caller's `ThreadLocal` does not appear automatically on the worker. You can capture context and install it inside a wrapper.

~~~java
private static final ThreadLocal<String> TRACE_ID =
        new ThreadLocal<>();

static Runnable withCapturedTrace(Runnable task) {
    String captured = TRACE_ID.get();
    return () -> {
        String previous = TRACE_ID.get();
        if (captured == null) {
            TRACE_ID.remove();
        } else {
            TRACE_ID.set(captured);
        }
        try {
            task.run();
        } finally {
            if (previous == null) {
                TRACE_ID.remove();
            } else {
                TRACE_ID.set(previous);
            }
        }
    };
}
~~~

Usage:

~~~java
executor.execute(withCapturedTrace(() -> service.process()));
~~~

This wrapper:

1. Captures the trace ID at submission time.
2. Saves the previous context on the worker.
3. Installs the captured context.
4. Runs the task.
5. Restores the previous context or removes it.

This example covers one key. With multiple contexts, create an immutable context object and have the wrapper manage the entire binding set as a unit.

### 11.1. Exceptions and Cancellation

The wrapper's `finally` runs whether the task ends by return or exception. If the task is interrupted, it still needs to pass through the cleanup path; tasks must not swallow interrupts and hang indefinitely.

### 11.2. Context Propagation Can Leak Data

Capture only the fields needed. Do not copy full security contexts, credentials, or mutable request objects to background tasks if the task does not need them.

If context contains credentials/tokens, bound their lifetime, avoid logging values, and ensure tasks do not execute after access rights have expired.

### 11.3. Framework-Managed Executors

Web, tracing, logging, and security frameworks may already provide their own context propagation mechanisms. Do not layer a parallel `ThreadLocal` propagation wrapper without understanding built-in mechanisms; two layers can overwrite or mis-restore context.

## 12. ThreadLocal in CompletableFuture and Reactive Code

A `CompletableFuture` chain can execute continuations on different threads:

~~~java
CompletableFuture.supplyAsync(this::load, executor)
        .thenApplyAsync(this::transform, executor)
        .thenAcceptAsync(this::store, executor);
~~~

There is no guarantee that all three stages run on the same thread. Thus, a `ThreadLocal` set in the first stage will not automatically appear in subsequent stages.

### 12.1. Passing Context Explicitly

A straightforward approach:

~~~java
record RequestContext(String traceId, String tenantId) {}

CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(
                () -> load(context),
                executor
        ).thenApplyAsync(
                value -> transform(context, value),
                executor
        );
~~~

Context becomes an explicit dependency. The compiler verifies which methods require context, and the code does not rely on thread identity.

### 12.2. Reactive Pipelines

Reactive frameworks can switch execution between event-loop threads and worker schedulers. A `ThreadLocal` attached to an event-loop thread can be observed by multiple signals/requests in interleaved order if the framework does not manage context.

Use the framework's context mechanism (such as Reactor Context in Project Reactor) instead of assuming each request owns a dedicated thread.

### 12.3. Logging MDC

Some logging frameworks use `ThreadLocal` underneath to store MDC (Mapped Diagnostic Context). With thread pools, context must be cleared or propagated via official integrations. Otherwise, logs for a subsequent request may carry the previous request's ID or user.

Check the framework version and task decorator/MDC adapter. Do not clear only in a controller if tasks can finish on another executor.

## 13. ThreadLocal and Virtual Threads

Virtual threads also have their own `ThreadLocal` bindings. Values bind to the virtual thread, not the carrier platform thread. When a virtual thread unmounts from a carrier and remounts onto another carrier, its `ThreadLocal` bindings remain with that virtual thread.

This differs from a model where one platform worker thread serves many sequential tasks:

- With a platform thread pool, a long-lived worker can retain values from earlier tasks if not removed.
- With virtual-thread-per-task, each task typically gets its own virtual thread, which terminates when the task finishes.
- `ThreadLocal` values still consume memory throughout the virtual thread's lifetime.

### 13.1. Virtual Threads Reduce One Kind of Leak but Do Not Eliminate All Issues

Because virtual threads are typically not reused for subsequent tasks, one task's context is less likely to bleed into another task via the same virtual thread. However:

- Long-running tasks can retain `ThreadLocal` values for a long time.
- Tens of thousands of virtual threads can allocate tens of thousands of values.
- `ThreadLocal` values can retain large object graphs while a virtual thread waits.
- Resources stored in `ThreadLocal` still must be closed.
- Context does not automatically propagate to another independent virtual thread.

### 13.2. Avoid Large Caches per Virtual Thread

Do not assume large `ThreadLocal` buffers are free simply because virtual threads are lightweight. If 50,000 virtual threads each allocate a 64 KiB buffer, theoretical buffer usage can exceed 3 GiB if all are retained simultaneously.

Evaluate memory per task and concurrent in-flight task counts before using `ThreadLocal` caches.

### 13.3. ThreadLocalRandom

`ThreadLocalRandom` is an API designed to generate random numbers with low contention across threads. Use `ThreadLocalRandom.current()` instead of a shared `Random` that causes contention in many scenarios. This is a library-managed per-thread state use case; do not conclude every mutable object belongs in `ThreadLocal`.

## 14. Scoped Values

Scoped Values are a modern alternative for certain kinds of context that need to be read within a bounded execution scope. This API was previewed in earlier JDKs and finalized in JDK 25 (JEP 506).

Unlike mutable `ThreadLocal` bindings, a Scoped Value:

- Is bound within a dynamic scope.
- Is readable within the binding's scope.
- Lets the caller control where the scope starts and ends.
- Has no arbitrary `set` mutation from every method like `ThreadLocal`.
- Fits read-only context propagated down a call chain.

Example on JDK 25:

~~~java
import java.lang.ScopedValue;

public final class ScopedContextDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void handle(String requestId) {
        ScopedValue.where(REQUEST_ID, requestId).run(() -> process());
    }

    static void process() {
        System.out.println("request=" + REQUEST_ID.get());
    }
}
~~~

The binding is valid only within the dynamic scope of `run()`. After the scope ends, outside code cannot read that binding as a leftover `ThreadLocal` on a worker.

### 14.1. When Do Scoped Values Fit?

- Request/trace/security context that only needs to be read down a call chain.
- Values that remain immutable throughout an operation.
- When you want lifetime bounded to a lexical/dynamic scope.
- When using structured concurrency or APIs supporting Scoped Value propagation.

### 14.2. When Is ThreadLocal Still Needed?

- Legacy libraries requiring `ThreadLocal`.
- Mutable state genuinely tied to a thread.
- Legacy APIs built around thread context.
- Small per-thread caches with controlled lifecycles.

Scoped Values are not a replacement for every `ThreadLocal`. They fit scoped read-only context best; closeable resources still require ownership and close protocols.

## 15. Diagnosing ThreadLocal Retention

When suspecting `ThreadLocal` leaks, inspect both object graphs and thread lifecycles.

### 15.1. Symptoms

- Post-GC heap grows with worker count or with large requests processed over time.
- Heap dumps contain many byte arrays, buffers, formatters, or context objects retained from `ThreadLocalMap`.
- Long-lived worker threads hold obsolete `ThreadLocal` values.
- Request logs show wrong tenant/user/trace IDs after worker reuse.
- JDBC pool active count climbs and fails to drop after requests finish.
- Connection acquisition timeouts occur even when request load has not risen proportionally.

### 15.2. Heap Dumps

In a heap analyzer, look for:

- `Thread` objects.
- `ThreadLocalMap`/`Entry` (implementation names depend on the JDK).
- Large values retained from entries.
- Paths to GC roots via worker threads.
- Static `ThreadLocal` keys or stale entries.

If the value is a resource wrapper, heap dumps can reveal who holds the reference. However, heap dumps do not necessarily prove kernel file descriptor or socket state.

### 15.3. JFR and Thread Dumps

JFR helps correlate thread activity, allocations, GC, and blocking in the same time window. Thread dumps show which tasks workers are running and whether stacks are holding contexts/resources.

There is no single standard JFR event reporting a "ThreadLocal leak". Use heap evidence and code-path analysis.

### 15.4. Pool Metrics

For JDBC or resource pools, monitor:

- Active/borrowed resource counts.
- Idle/available counts.
- Pending acquisitions.
- Acquire latency.
- Usage duration.
- Leak detection warnings if supported by the pool.

If active connections do not drop after tasks finish, inspect close paths and `ThreadLocal` bindings.

## 16. Lab A — Reproducing Context Leakage on a Reused Worker

This example uses a single thread to ensure both tasks run on the same worker. The first task sets a value without removing it; the second task does not set a value and reads the leftover value.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class ThreadLocalLeakLab {
    private static final ThreadLocal<String> USER =
            new ThreadLocal<>();

    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newSingleThreadExecutor()) {

            executor.submit(() -> {
                USER.set("alice");
                System.out.println("task A user=" + USER.get());
                // Intentionally missing USER.remove().
            }).get();

            executor.submit(() -> {
                System.out.println("task B user=" + USER.get());
            }).get();
        }
    }
}
~~~

Illustrative output:

~~~text
task A user=alice
task B user=alice
~~~

Task B observes task A's value because the same worker thread was reused.

### 16.1. Fix

Place cleanup in `finally`:

~~~java
executor.submit(() -> {
    USER.set("alice");
    try {
        System.out.println("task A user=" + USER.get());
    } finally {
        USER.remove();
    }
}).get();
~~~

Task B will then observe `null` if it does not set its own context. That is the expected state when task B has no user context.

## 17. Lab B — Testing Memory Retention

The following experiment retains a large buffer on worker threads:

~~~java
import java.util.concurrent.*;

public final class ThreadLocalBufferLab {
    private static final ThreadLocal<byte[]> BUFFER =
            new ThreadLocal<>();

    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newFixedThreadPool(4)) {
            for (int i = 0; i < 4; i++) {
                executor.submit(() -> {
                    BUFFER.set(new byte[16 * 1024 * 1024]);
                    System.out.println(BUFFER.get().length);
                    // Intentionally omit remove to observe retention.
                }).get();
            }

            System.out.println("workers are idle but still alive");
            Thread.sleep(60_000);
        }
    }
}
~~~

Because sequential submit/await calls can execute on the same worker, this may allocate buffers on only some workers. To guarantee allocation across all four workers, use a barrier/latch to run four tasks concurrently and verify the worker count. This is a memory retention experiment, not a benchmark.

Fix with `BUFFER.remove()` in `finally` and compare post-GC heap. Do not call `System.gc()` in production; in a lab you can use a heap dump or profiler to observe reference paths.

## 18. Lab C — Resources Must Close Before Remove

Per-thread resource model:

~~~java
final class ResourceScope implements AutoCloseable {
    private static final ThreadLocal<AutoCloseable> CURRENT =
            new ThreadLocal<>();

    private final AutoCloseable previous;

    ResourceScope(AutoCloseable resource) {
        previous = CURRENT.get();
        CURRENT.set(resource);
    }

    static AutoCloseable current() {
        return CURRENT.get();
    }

    @Override
    public void close() throws Exception {
        AutoCloseable current = CURRENT.get();
        try {
            if (current != null) {
                current.close();
            }
        } finally {
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        }
    }
}
~~~

This illustrates simple ownership for nested scopes. For nested resources, closing order, exception suppression, and ownership transfer must be precisely defined. Do not use this class as a production transaction manager.

Notice: the binding is restored/removed after the resource's `close` is called. If you only remove the binding, the resource can stay open.

## 19. Safe ThreadLocal Design Checklist

### Before Using

- [ ] Does the data genuinely need to be bound to a thread?
- [ ] Can the context be passed explicitly via parameters?
- [ ] Is the data immutable and small?
- [ ] Are there external resources requiring close?
- [ ] Are threads reused in a pool?
- [ ] Can tasks switch threads across executors or reactive stages?

### When Setting

- [ ] Set context only at boundaries with clear lifecycles.
- [ ] Record the previous value if scopes can nest.
- [ ] Capture only necessary context fields.
- [ ] Avoid storing credentials/tokens or large object graphs unnecessarily.
- [ ] Do not assume `InheritableThreadLocal` propagates at submit time.

### When Cleaning Up

- [ ] Clean up inside `finally`.
- [ ] Close resources before removing the binding.
- [ ] Use `remove` instead of `set(null)` when deleting an entry.
- [ ] Restore previous context in nested scopes.
- [ ] Clean up on every participating worker, not just the submitting thread.
- [ ] Never let task exceptions skip cleanup.

### In Operations

- [ ] Monitor post-GC heap and retained object graphs.
- [ ] Monitor active/idle/pending resource pools.
- [ ] Verify request identity/tenant context in logs.
- [ ] Audit worker reuse and executor boundaries.
- [ ] Measure memory per thread/task.
- [ ] Evaluate Scoped Values or explicit context for new code.

## 20. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `ThreadLocal` values disappear automatically when a task finishes | Task completion does not terminate pooled worker threads |
| Weak keys guarantee values are reclaimed immediately | Values are strong references in entries, and stale entries can persist until cleanup |
| `set(null)` is the same as `remove()` | `set(null)` keeps the binding/entry; `remove` deletes the current thread's binding |
| `remove()` closes a `Connection` | `remove` only removes the reference from `ThreadLocalMap`; the resource still needs `close` |
| A static `ThreadLocal` shares values across threads | The static key can be shared, yet each thread has its own binding |
| `InheritableThreadLocal` propagates on executor submit | It copies when a child thread is created, not each time a task is submitted |
| `CompletableFuture` preserves `ThreadLocal` | Continuations can run on different threads |
| Virtual threads use the carrier's `ThreadLocal` | Bindings belong to the virtual thread and follow it across mounts/unmounts |
| Virtual threads make `ThreadLocal` free | Each virtual thread still retains values and object graphs over its lifecycle |
| `Cleaner`/GC replaces `ThreadLocal` cleanup | You must `remove` and `close` per ownership contracts |
| Every context belongs in `ThreadLocal` | Explicit context or Scoped Values can be safer and easier to reason about |

## Key Takeaways

`ThreadLocal` binds values to threads, not to requests or tasks. In a thread pool, workers live long and are reused; values from a previous task can remain after the task ends. In OpenJDK, `ThreadLocalMap` uses weak references for keys while holding values via strong references; stale entries can retain values until the map cleans them up. Therefore, weak keys do not replace explicit cleanup.

For task-scoped context, set values at the boundary and call `remove()` in `finally`. If scopes nest, save and restore the previous value. If a value owns a file, socket, connection, or other resource, close/release the resource before removing the binding. `set(null)` is not equivalent to `remove()`.

`InheritableThreadLocal` copies only at thread creation, without automatically propagating context on every pool submission. `CompletableFuture` and reactive pipelines can switch threads; pass context explicitly or use framework propagation mechanisms. Virtual threads have their own `ThreadLocal`, yet values still consume memory. For well-scoped immutable context, consider Scoped Values (finalized in JDK 25) or explicit parameters. Monitor heap retention, pool metrics, and request identity to catch leaks and context contamination.
