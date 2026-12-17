# Context Classloaders and Per-Thread Contextual Data

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to resolve bottlenecks or leaks. A platform thread does not consume only CPU and stack. It can also retain a context classloader, `ThreadLocal`, MDC, security information, tenant, transaction, and request-bound objects. If threads are reused in a pool without properly setting and cleaning up context, applications can leak classloaders, retain memory longer than intended, or expose one request's data inside another request.

This lesson distinguishes **context classloaders** from **per-thread contextual data**, explains why they persist across tasks, how to propagate context across executors, and how to clean up safely. The focus is on thread lifetimes and the objects threads retain, because a long-lived thread can inadvertently keep an entire stopped application or a large request data graph alive.

## 1. What Does a Thread Retain Beyond Its Stack?

A Java platform thread holds execution state and references attached to the `Thread` object. Beyond its stack and runtime structures, a thread can retain:

- **Context classloader (TCCL):** the classloader libraries/frameworks can use to resolve classes or resources in the current context.
- **`ThreadLocal` values:** thread-private data such as request context, security context, locale, transaction context, or temporary buffers.
- **`InheritableThreadLocal` values:** values inherited when creating child threads, per `InheritableThreadLocal` rules.
- **MDC/logging context:** thread-attached log fields adding request ID, trace ID, or tenant ID to log output.
- **References from running tasks:** closures, `Runnable`, `Callable`, callbacks, and objects currently processed by the task.
- **Thread contexts and library state:** some frameworks cache temporary state per thread or bind resources to threads.

These references can outlive the original request. In a thread pool, a worker thread can serve thousands of requests over the process lifetime. If one request sets context on a thread without clearing it, the next request can observe stale data.

A long-lived thread can also keep a web application/plugin classloader alive after undeploy. Hence, a thread budget covers more than thread counts and stack memory; it must also account for context objects, task queues, and classloaders/resources retained by threads.

## 2. Classloaders in Java

Classloaders are responsible for loading class definitions and resources into the JVM. A Java class is not identified solely by its fully qualified name; its runtime identity is also tied to the defining classloader that loaded it. Two classes with identical names defined by two different classloaders can be incompatible types.

### Delegation and Classloader Hierarchy

The common model is delegation: a child classloader asks its parent before attempting to load a class itself. This keeps core platform classes and shared libraries on one consistent definition. However, some containers/plugin frameworks use child-first loading or custom precedence rules for certain packages to isolate dependencies.

Common classloaders:

- JVM and application bootstrap/platform/application classloaders.
- Application server or servlet container classloaders.
- Dedicated classloaders per web application, plugin, module, or deployment.
- Framework-created classloaders for dynamic scripts, bytecode, or modules.

Exact names and relationships depend on JDK, framework, and container. Do not assume every application shares the same classloader tree.

### Classloaders and Application Lifecycles

In an application server, each web application can have its own classloader. On undeploy, the container needs to release the application's classloader and classes so memory can be reclaimed. If a long-lived thread managed by the container or a library still holds a reference to the application's classloader, the old classloader cannot be garbage collected.

Common retention paths:

- `Thread.contextClassLoader` pointing to the web application's classloader.
- `ThreadLocal` on a long-lived thread holding an object defined by the application classloader.
- Running threads or queued executor tasks holding application classes, lambdas, callbacks, or contexts.
- Static registries in parent-loaded libraries holding application-registered listeners/drivers.
- Timers, schedulers, shutdown hooks, or native callbacks holding classes/objects from an old deployment.

This is a form of classloader leak: a thread or registry outlives the application classloader while still retaining objects from that shorter-lived classloader.

## 3. What Is the Context Classloader (TCCL)?

Every Java `Thread` has a **context classloader**, accessed via:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();
Thread.currentThread().setContextClassLoader(loader);
```

The TCCL is a classloader supplied as context for code executing on that thread. Certain APIs and frameworks use the TCCL to locate classes or resources instead of the caller class's own classloader. This helps when a shared library loaded by a parent classloader needs to locate providers or resources belonging to a specific application/plugin.

The TCCL does not alter the defining classloader of already-loaded classes, nor does it replace the classloader hierarchy. It is simply a contextual reference that code may choose to consult.

### APIs That May Use the TCCL

Common examples:

- `ServiceLoader.load(Service.class)` typically uses the thread's TCCL to locate providers.
- Framework/plugin loaders may use the TCCL to locate configuration files, service providers, or resources.
- Some logging, serialization, XML, JDBC, or JNDI libraries may consult the TCCL depending on implementation/API.
- Code calling `ClassLoader.getSystemResource()` or a specific classloader has different semantics; not every resource lookup uses the TCCL.

When exact behavior matters, read the API contract or library source. You can pass an explicit classloader to avoid implicit context dependency, such as `ServiceLoader.load(MyService.class, pluginLoader)`.

### TCCL Is Inherited on Thread Creation

New threads typically inherit the context classloader from their creating thread unless explicitly configured via an appropriate builder/constructor API. Consequently, if an application creates a worker thread while the TCCL points to a deployment classloader, that worker can hold that classloader for its entire lifetime.

Thread pools usually create workers at startup or under load. A worker's TCCL may reflect whichever thread happened to create the worker, and it does not automatically change per subsequent request. If a task needs a specific TCCL, set and restore it within the scope of that task.

## 4. Setting and Restoring TCCL Safely

If a task must run under a specific classloader, save the current classloader, set the target classloader briefly, and restore it in `finally`:

```java
import java.util.concurrent.Callable;

public <T> T withContextClassLoader(
        ClassLoader target,
        Callable<T> action) throws Exception {
    Thread thread = Thread.currentThread();
    ClassLoader previous = thread.getContextClassLoader();

    try {
        thread.setContextClassLoader(target);
        return action.call();
    } finally {
        thread.setContextClassLoader(previous);
    }
}
```

This example assumes `target` stays valid for the full duration `action` runs. Restoring `previous` is better than setting TCCL to `null`, because the caller may have held a valid context classloader beforehand. Skipping restoration lets a thread pool retain the classloader of the handled request/deployment and pass it onto the next task.

### Do Not Change TCCL Broader Than Necessary

Do not set the TCCL of an entire worker pool to one plugin's classloader if the pool also serves tasks for other plugins. When tasks require different classloaders, wrap each task and restore on completion.

If `action` submits an async task and returns immediately, `finally` restores the TCCL before the async task finishes. In that case, pass the classloader explicitly into the async task wrapper and keep it alive until the task completes; do not rely on the submitting thread's TCCL.

## 5. `ThreadLocal`: Per-Thread Private Data

`ThreadLocal<T>` provides a separate value per thread. Multiple threads use the same `ThreadLocal` variable while each holds its own value. Common uses include:

- Request contexts or correlation IDs.
- Security principals/authorization contexts.
- Tenant IDs or locales.
- Framework transaction/session contexts.
- Non-thread-safe formatters or temporary buffers.
- MDC or additional logging metadata.

Simple example:

```java
public final class RequestContextHolder {
    private static final ThreadLocal<RequestContext> CURRENT =
        new ThreadLocal<>();

    public static RequestContext current() {
        return CURRENT.get();
    }

    public static void set(RequestContext context) {
        CURRENT.set(context);
    }

    public static void clear() {
        CURRENT.remove();
    }
}
```

`ThreadLocal` is unaware of request boundaries. If code calls `set()` without calling `remove()` or restoring the old value, the value can persist until the thread dies or gets overwritten/removed.

### `remove()` vs. `set(null)`

`remove()` deletes the current thread's entry from `ThreadLocal`'s internal map. `set(null)` can still leave an entry holding a `null` value. At scope end, `remove()` makes cleanup intent explicit and lets the map drop the entry per JVM mechanics.

Do not call `remove()` on another thread to clear that thread's value; each thread manages its own `ThreadLocal` map. To clear worker context, cleanup must execute on the worker itself or through framework-provided context propagation/cleanup.

## 6. Using `ThreadLocal` in Thread Pools: Leak and Cross-Contamination Risks

Thread pools reuse workers. `ThreadLocal` values do not automatically reset when a task finishes. If task A sets tenant `alpha` without clearing it, task B running on the same worker can erroneously read tenant `alpha`.

Faulty example:

```java
private static final ThreadLocal<String> TENANT = new ThreadLocal<>();

void handle(Request request) {
    TENANT.set(request.tenantId());
    process(request);
    // Missing remove: worker can retain this request's tenant.
}
```

Consequences can include:

- Logs of a new request carrying the old request ID/tenant ID.
- Query logic selecting the wrong tenant or schema.
- Stale security context affecting authorization of a later request.
- Transaction/session context getting reused wrongly or holding connections open.
- Large request objects staying reachable from `ThreadLocal` and inflating heap.
- Application classloaders being retained via values from an old deployment.

This is both a correctness/isolation bug and a memory-retention risk. Especially with tenant and security data, contexts must be cleared or restored even when processing throws an exception.

## 7. Setting and Restoring `ThreadLocal` by Scope

A safe pattern saves the prior value, sets task context, and restores it in `finally`. This supports nested calls too:

```java
public Response handle(Request request) {
    RequestContext previous = RequestContextHolder.current();
    try {
        RequestContextHolder.set(RequestContext.from(request));
        return process(request);
    } finally {
        if (previous == null) {
            RequestContextHolder.clear();
        } else {
            RequestContextHolder.set(previous);
        }
    }
}
```

If a method is always a standalone request entry point disallowing nested contexts, calling `remove()` in `finally` suffices. Whenever code may run inside an existing context, restoring the prior value prevents erasing the caller's context.

### Using a Scope Object to Avoid Forgetting Cleanup

You can encapsulate set/restore into an `AutoCloseable` scope:

```java
public final class RequestContextScope implements AutoCloseable {
    private final RequestContext previous;

    public RequestContextScope(RequestContext next) {
        previous = RequestContextHolder.current();
        RequestContextHolder.set(next);
    }

    @Override
    public void close() {
        if (previous == null) {
            RequestContextHolder.clear();
        } else {
            RequestContextHolder.set(previous);
        }
    }
}
```

Usage:

```java
try (RequestContextScope ignored =
         new RequestContextScope(RequestContext.from(request))) {
    process(request);
}
```

A scope must be closed on the same thread that opened it. Never pass `RequestContextScope` to another thread to close, because `ThreadLocal.remove/set` affects only the current thread.

## 8. `InheritableThreadLocal` and Why Thread Pools Often Misuse It

`InheritableThreadLocal<T>` propagates values from parent thread to child thread at the moment the child thread is created. By default, the passed value is usually the same reference, not a deep copy. You can override `childValue()` to clone or transform data.

Crucial point: **inheritance occurs when a thread is created**, not each time a task is submitted to a thread pool.

If a pool creates workers at startup, those workers may never receive contexts from later requests. Conversely, if a worker is created while a request has context active, that worker can keep that context across many unrelated tasks. Hence, `InheritableThreadLocal` is generally unsuitable for automatically propagating request contexts through shared pools.

Risks include:

- Inherited values are mutable objects modified concurrently by multiple threads via the shared reference.
- Worker threads retain context from whichever request originally spawned the worker.
- Contexts containing security/tenant data get misapplied to other tasks.
- Large object graphs or application classloaders are retained by long-lived workers.
- No automatic cleanup when a task finishes.

With thread pools, pass context explicitly into tasks or use task decorators/framework-supported context propagation. Use `InheritableThreadLocal` only when thread lifetime and inheritance semantics truly fit, such as child threads spawned and joined inside a controlled scope.

## 9. Propagating Context Across Executors and Async Tasks

`ThreadLocal` does not automatically cross to another thread. When submitting a `Runnable`/`Callable` to an executor, the task runs on a worker thread and reads the worker's `ThreadLocal`, not the submitting thread's value.

### Capturing a Snapshot and Restoring on the Worker

An explicit approach captures an immutable context at submission time, installs it on the worker, and restores afterward:

```java
import java.util.concurrent.Executor;

public void submitWithContext(Executor executor, Runnable action) {
    RequestContext captured = RequestContextHolder.current();

    executor.execute(() -> {
        RequestContext previous = RequestContextHolder.current();
        try {
            if (captured == null) {
                RequestContextHolder.clear();
            } else {
                RequestContextHolder.set(captured);
            }
            action.run();
        } finally {
            if (previous == null) {
                RequestContextHolder.clear();
            } else {
                RequestContextHolder.set(previous);
            }
        }
    });
}
```

This is an illustrative pattern. `RequestContext` should be immutable or snapshot only required fields rather than sharing mutable objects the submitting thread might mutate later. If tasks queue for long periods, captured contexts stay held in the queue; bound queue depth and avoid snapshots containing large payloads/object graphs.

### Task Decorators for Executors

For many tasks, create a shared decorator applying consistent capture/restore rules. The decorator must specify which contexts propagate: request ID, tenant, principal, locale, tracing baggage, or classloader. Avoid blindly copying every `ThreadLocal` on a thread because doing so can drag along transactions, locks, or resources unsafe to use on another thread.

### Do Not Arbitrarily Propagate Transaction Contexts

Transactions are usually tied to connections/sessions and framework thread-bound resources. Moving a transaction `ThreadLocal` to another worker does not make the transaction thread-safe. For async transactions, use framework/database-supported transaction propagation or start a separate transaction for the async task.

## 10. MDC and Logging Context

MDC (Mapped Diagnostic Context) attaches key/value pairs to log events, such as `requestId`, `traceId`, `tenantId`, or `jobId`. Many implementations store MDC per thread or provide `ThreadLocal`-like semantics.

In thread pools, MDC must be set and cleaned up per task. Otherwise, subsequent tasks' logs can carry the previous task's context. Use your logging framework's API to capture/restore maps; do not assume all MDC implementations behave identically.

A general pattern:

1. Capture the MDC map on the submitting thread.
2. On the worker, save the current MDC map.
3. Install the task's map before execution.
4. In `finally`, restore the prior map or clear if previously empty.

Never place access tokens, passwords, session secrets, or sensitive personal data into MDC. Log contexts can be copied across services and retained longer than the request.

## 11. Context Classloaders and `ThreadLocal` Can Jointly Cause Classloader Leaks

These two mechanisms are independent yet can combine to retain a classloader.

### TCCL Retaining a Classloader

A thread pool created by a container or parent-loaded library can outlive a web application. If a worker's TCCL is set to an application classloader and never restored, the thread continues retaining that classloader after undeploy.

### `ThreadLocal` Retaining Application Objects

`ThreadLocalMap` lives on the thread object. Keys to `ThreadLocal` are held via weak references, while values are strongly held. If a key is collected while the thread stays alive, the value can persist until the map cleans stale entries. If the value belongs to the application's classloader, it can keep the old classloader alive.

### Other Retention Paths

- Unstarted tasks in executor queues holding lambdas/callbacks from the application classloader.
- Threads still executing tasks from an old deployment.
- Static registries in parent-loaded libraries holding app-registered listeners or drivers.
- Timers/schedulers or shutdown hooks still referencing application objects.
- JNI callbacks/global references retaining Java objects after deployment stops.

Therefore, calling `ThreadLocal.remove()` alone is insufficient if TCCL, queues, threads, or registries still hold references. Handle the complete lifecycle of executors, listeners, drivers, callbacks, and threads.

## 12. Cleanup at Request End and at Shutdown

### End of Each Task

At task/request boundaries:

- Restore or remove `ThreadLocal` contexts in `finally`.
- Restore MDC maps and context classloaders.
- Complete transactions/sessions and return connections to pools per framework rules.
- Close task-scoped resources.
- Ensure callbacks or child tasks do not keep holding context after the request finishes without an explicit contract.

### Application Shutdown or Undeploy

At application lifecycle boundaries:

1. Stop accepting new work.
2. Cancel schedulers/consumers or stop producers from generating tasks.
3. Drain or cancel queued/running tasks within the graceful shutdown window.
4. Wait for workers to terminate; handle timed-out tasks per policy.
5. Deregister listeners, drivers, MBeans, callbacks, and hooks registered by the application.
6. Clear contexts on application-owned threads; restore worker TCCLs to an appropriate parent classloader before reuse or exit.
7. Shut down application-owned executors and resource pools.
8. Confirm no remaining threads, queued tasks, or registries hold the old deployment's classloader.

Do not attempt to mutate the TCCL or `ThreadLocal` of an arbitrary thread from another shutdown thread. Cleanup must run on the owning thread or use lifecycle APIs provided by the executor/container. If workers cannot stop or native tasks cannot cancel, identify and address the resource blocking them.

## 13. Platform Threads, Virtual Threads, and Contextual Data

Platform threads are usually tied to native OS threads with substantial stack/runtime overhead. Thread pools enable reusing platform threads, yet cause `ThreadLocal`/TCCL to persist across tasks. Hence, inter-task cleanup is mandatory.

Virtual threads usually have task-scoped short lifetimes and are scheduled onto carrier platform threads. A virtual thread is still a `Thread` object and can hold its own `ThreadLocal` and context classloader. Even so, creating vast numbers of virtual threads can inflate total context memory if each thread retains large data.

Key points to keep in mind:

- A virtual thread's `ThreadLocal` values belong to the virtual thread, not the carrier thread's `ThreadLocal`.
- `InheritableThreadLocal` can copy values upon virtual thread creation depending on builder settings; mutable objects may still be shared unless copied.
- Do not stash large payloads, native buffers, or long transactions in `ThreadLocal` merely because virtual threads are cheaper than platform threads.
- Do not assume carrier and virtual thread TCCLs are identical; code should use the currently executing thread's context and restore it per scope.
- When child tasks must share context, use explicit context propagation with appropriate lifetimes.

On JDKs supporting `ScopedValue` (standardized in JDK 25), immutable contextual data can be bound to an execution scope instead of mutable `ThreadLocal`s. Scoped values suit scoped data propagation only and do not replace all `ThreadLocal`s, transaction contexts, or resource lifecycles. Check your JDK's APIs and structured concurrency model before choosing.

## 14. Contextual Data and Thread Budgets

A thread pool limits worker count, yet each worker can retain a context graph after tasks. In addition, queues can retain context snapshots for waiting tasks.

An estimation model:

\[
M_{context} \approx N_{workers} \times S_{workerContext} + N_{queued} \times S_{taskSnapshot}
\]

Where:

- `N_workers` is the number of live worker threads.
- `S_workerContext` is the context size remaining attached per worker after tasks.
- `N_queued` is the number of waiting tasks in executor queues.
- `S_taskSnapshot` is the context size captured per task.

For instance, 400 workers each retaining an average 128 KiB context equals roughly 50 MiB of object graphs. With 2,000 tasks in the queue each holding a 32 KiB snapshot, the queue can retain another ~62.5 MiB. These are payload/object-graph estimates, excluding object headers, references, stacks, executor nodes, and other memory regions.

Thread stacks are a separate budget. `-Xss` generally affects stack size for platform threads; do not mechanically multiply `Xss × thread count` as exact RSS since reservation/commitment and residency depend on JVM/OS. Nevertheless, rising thread counts can increase virtual address space, native memory, and RSS significantly.

### Bounding Context Is Also Resource Bounding

- Store only truly needed fields in context.
- Prefer IDs or small immutable metadata over retaining entire large requests/payloads.
- Do not store connections, streams, buffers, or transactions across tasks in context without clear lifetimes.
- Bound queues so waiting task snapshots do not accumulate indefinitely.
- Clear/restore context immediately upon task completion.
- Monitor thread counts, queue depth, retained heap size, and classloader counts together.

## 15. Diagnosing Context Leaks and Classloader Leaks

### Operational Symptoms

- Thread count increases after every deploy or traffic wave.
- Heap grows with request volume even after throughput returns to normal.
- Classloader count rises after every redeploy and never drops.
- Worker TCCL points to an old deployment's classloader.
- Thread dumps show threads from an old application still alive after undeploy.
- Heap dumps show `ThreadLocalMap`, executor queues, listener registries, or threads retaining objects of an old classloader.
- Logs/tenant/security contexts of new requests carry values from previous requests.

### Diagnostic Tools

Inspect thread dumps:

```bash
jcmd <PID> Thread.print
```

Inspect classloader statistics on supported JDKs:

```bash
jcmd <PID> VM.classloader_stats
```

Use JFR to observe thread start/end, thread parks, task execution, and allocations; use heap dumps with MAT to trace reference paths from threads to `ThreadLocal` values or classloaders. Event names and visibility depend on JDK/JFR configuration.

In debuggers/heap analyzers, inspect:

- `java.lang.Thread.contextClassLoader` on long-lived threads.
- `Thread.threadLocals` and `Thread.inheritableThreadLocals`.
- `ThreadLocalMap.Entry.value` and the value's classloader.
- Executor queues and task closures.
- Static registries, listeners, JDBC drivers, or callbacks.
- Old classloaders and paths to GC roots.

Do not conclude a leak merely because a thread's TCCL differs from the system classloader. In containers, that can be normal design. Determine whether that classloader still belongs to an active deployment and whether the thread outlives the deployment.

## 16. Comprehensive Example: Shared Multi-Tenant Thread Pool

A service runs a 32-platform-thread pool serving multiple tenants. Each request sets `tenantId` and `requestId` in `ThreadLocal`/MDC before submitting a processing task. An error branch throws an exception before cleanup, leaving the worker holding stale context. The next request executing on that worker logs under the wrong tenant or reads the wrong tenant configuration.

Safe design requires:

1. Capture small, immutable context upon task submission.
2. Worker saves current context before installing task context.
3. Install task context and needed TCCL within task scope.
4. Execute the work.
5. In `finally`, restore MDC, `ThreadLocal`, and TCCL.
6. Do not pass transactions/connections to other workers unless supported by the framework.
7. Bound queues and context snapshot sizes.
8. Test two consecutive tenants on the same worker across success, exception, timeout, and cancellation paths.

If the service runs inside an application server, executors and workers may belong to the container rather than the application. In that case, follow container executor APIs and never shut down shared pools yourself. At the same time, ensure context classloaders are restored after every task.

## 17. Code Review Checklist

When reviewing code that creates threads, uses `ThreadLocal`, or modifies TCCL, ask:

1. Was the thread created by the application, container, or framework; who owns its lifecycle?
2. Where does the current TCCL come from and which APIs rely on it?
3. If TCCL is changed, is it saved and restored in `finally`?
4. Are `ThreadLocal` values removed/restored on all success, exception, timeout, and cancel paths?
5. Does the context contain mutable objects, large payloads, connections, transactions, or native buffers?
6. Do async tasks capture context explicitly or mistakenly rely on the submitting thread's `ThreadLocal`?
7. Are queues bounded so snapshots cannot accumulate indefinitely?
8. Is `InheritableThreadLocal` misused with a thread pool?
9. Can security/tenant context leak across requests?
10. Does shutdown/undeploy stop tasks, clean up listeners, and release classloaders?
11. Is reusing the same worker across distinct contexts tested?
12. Are metrics or diagnostics in place to catch abnormal thread/classloader/context growth?

## 18. Key Takeaways

- TCCL is a thread's contextual classloader; some APIs like `ServiceLoader.load(service)` use it to locate providers.
- TCCL does not change a class's defining classloader; it is a contextual reference consulted by libraries/frameworks when needed.
- New threads usually inherit TCCL from their creator; pool workers can retain old TCCLs across tasks.
- `ThreadLocal` holds per-thread values and does not self-clear when a task ends.
- `InheritableThreadLocal` passes values at thread creation time, not per pool task submission; default values may share the same reference.
- In thread pools, always set and restore/clear context in `finally`; ensure cleanup runs on the worker thread itself.
- Capture context explicitly for async tasks; pass only small, immutable fields and never transfer transactions/resources arbitrarily.
- TCCL, `ThreadLocal` values, task queues, listeners, and callbacks can keep application classloaders alive after undeploy.
- Virtual threads still have their own contexts; large numbers of virtual threads can inflate memory if each retains large contexts.
- Thread budgets must include stacks, `ThreadLocal` contexts, task snapshots, and queues; monitor thread counts alongside heap/classloaders.

Managing TCCL and per-thread data properly makes worker pool reuse safe, prevents cross-request context leaks, and avoids retaining classloaders after an application's lifecycle ends. Treat context as a resource with a clear owner, scope, and cleanup point.
