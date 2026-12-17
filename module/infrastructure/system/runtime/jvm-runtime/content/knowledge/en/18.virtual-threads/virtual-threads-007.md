# ThreadLocal and Context Management with Large Task Volumes

## Learning objectives

After this lesson, you will be able to:

- Explain how `ThreadLocal` stores per-thread values and distinguish value lifetime from task/request lifetime.
- Identify the risk of retaining stale data when worker threads are reused in a thread pool.
- Use `remove()` and `try/finally` to manage context safely across task boundaries.
- Distinguish `ThreadLocal` from `InheritableThreadLocal` and understand why inheritance does not solve propagation through executors.
- Evaluate memory cost when thousands or millions of virtual threads retain `ThreadLocal` values.
- Choose between explicit context passing, `ThreadLocal`, `ScopedValue`, and framework context propagation mechanisms.
- Diagnose leaked context, wrong tenant/request, wrong trace ID, or memory growth caused by `ThreadLocal`.

## 1. What is context and why do applications need to manage it?

In a server application, many concurrent tasks may need access to shared contextual information across the call stack:

- Request ID or trace ID to correlate logs and distributed traces.
- User identity, tenant ID, or access permissions.
- Locale, timezone, or formatting details.
- Transaction context or current connection info.
- Metadata used by logging frameworks, such as MDC.

If every method receives these values as parameters, method signatures can grow longer. Some frameworks therefore attach context to the thread so code deep in the call stack can access the information without passing parameters through every layer.

`ThreadLocal` provides a variable with an independent value per thread. Each thread reads and writes its own value through the same `ThreadLocal` object.

The key point is that **`ThreadLocal` binds data to the thread, not to the request or task**. If a thread handles multiple requests sequentially, the previous request's value can remain when the next request begins unless the application actively replaces or removes it.

## 2. How `ThreadLocal` works

### 2.1. Each thread has its own value

Simple example:

```java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        serviceCall();
    } finally {
        REQUEST_ID.remove();
    }
}

void serviceCall() {
    String requestId = REQUEST_ID.get();
    System.out.println("request=" + requestId);
}
```

Two threads calling `handle()` concurrently can store two different request IDs in the same `REQUEST_ID` variable. One thread calling `set()` does not overwrite another thread's value.

### 2.2. `ThreadLocal` is not a static variable with a single shared value

The `REQUEST_ID` field in the example is `static` so code layers can access the same key. The actual value is managed separately per thread. Conceptually:

```text
Thread A  -> REQUEST_ID = "req-101"
Thread B  -> REQUEST_ID = "req-202"
Thread C  -> REQUEST_ID = null / not yet set
```

This is a conceptual view. In OpenJDK/HotSpot, each `Thread` has its own `ThreadLocalMap` structure to store `ThreadLocal` entries. This is an implementation detail; applications should rely on the `ThreadLocal` contract, not on the internal layout or algorithms of the map.

### 2.3. `get()`, `set()`, `remove()`, and `withInitial()`

- `set(value)` sets the value for the current thread.
- `get()` retrieves the current thread's value. If the thread does not have an entry yet, `initialValue()` is called to create the initial value.
- `remove()` deletes the entry for the current thread. A subsequent `get()` may invoke `initialValue()` again.
- `ThreadLocal.withInitial(supplier)` creates a `ThreadLocal` with an initial-value supplier function.

Example:

```java
private static final ThreadLocal<StringBuilder> BUFFER =
        ThreadLocal.withInitial(StringBuilder::new);

void format() {
    StringBuilder buffer = BUFFER.get();
    buffer.setLength(0);
    buffer.append("hello");
    consume(buffer.toString());
}
```

The `StringBuilder` is created the first time a thread calls `get()`. With a platform thread pool, the value can persist for the worker's lifetime and be reused across many tasks. With virtual threads, each virtual thread can create its own `StringBuilder`; this must be considered when concurrent task counts are very large.

## 3. ThreadLocal value lifetime and task lifetime are not the same

### 3.1. Worker threads are reused

A thread pool typically creates a set of workers and reuses them across many tasks:

```mermaid
flowchart TD
    A[Worker thread created] --> B[Task A: set context A]
    B --> C[Task A finishes]
    C --> D{Was context removed?}
    D -->|Yes| E[Worker ready with clean context]
    D -->|No| F[Context A remains on worker]
    E --> G[Task B: set context B]
    F --> H[Task B may accidentally read context A]
    G --> I[Task B finishes and cleans up]
```

If task A sets a request ID and does not remove it, the worker can retain that request ID after the task ends. When task B runs on the same worker and B's code reads the `ThreadLocal` before setting a new value, it may observe the stale context.

Consequences can include:

- Logs for request B carrying request A's request ID.
- A tenant or user identity being mistakenly used in a subsequent task.
- Request data or large object graphs being retained on a worker longer than intended.
- Tests passing in isolation while failing when run in parallel or repeatedly.

### 3.2. Removing at task boundaries

For context meaningful only within a single task, set and remove it inside `try/finally`:

```java
void executeRequest(Request request) {
    REQUEST_CONTEXT.set(RequestContext.from(request));
    try {
        application.handle(request);
    } finally {
        REQUEST_CONTEXT.remove();
    }
}
```

`finally` runs whether processing succeeds, throws an exception, or returns early. Place cleanup at the task's lifecycle boundary, ensuring it wraps all code that needs the context.

Do not clean up only in the success branch. If an exception bypasses cleanup, the worker can still retain the failed request's context.

### 3.3. Nested contexts need to restore the previous value

A method may temporarily swap the context while already inside a broader context. In that case, unconditionally calling `remove()` when the inner method finishes would erase the caller's context. Save and restore the previous value:

```java
private static final ThreadLocal<RequestContext> CURRENT = new ThreadLocal<>();

static void withContext(RequestContext next, Runnable action) {
    RequestContext previous = CURRENT.get();
    CURRENT.set(next);
    try {
        action.run();
    } finally {
        if (previous == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(previous);
        }
    }
}
```

This pattern assumes `null` means no context. If `null` is a valid domain value, use a sentinel or abstraction storing both bound/unbound state. Whenever contexts can nest, restoring the previous value is essential.

## 4. Memory risks in `ThreadLocalMap`

### 4.1. Weak keys do not mean values are immediately freed

In OpenJDK's implementation, a `ThreadLocalMap` entry holds the key via a weak reference to the `ThreadLocal` object, while holding the value via a strong reference. Simply put:

```text
Thread
  -> ThreadLocalMap
       -> Entry
            -> weak key: ThreadLocal
            -> strong value: RequestContext / Buffer / Object graph
```

If the `ThreadLocal` object has no strong references elsewhere, the weak key can be garbage-collected. However, the value does not automatically vanish at that moment; the stale entry can continue holding the value until the map cleans up entries during subsequent internal operations or the thread terminates.

This is an OpenJDK implementation detail, not a structure applications may access directly. The practical rule remains: when a task finishes, remove the `ThreadLocal` values it set.

### 4.2. Values can retain large object graphs

A small value can reference many objects:

```text
ThreadLocal value
   -> RequestContext
       -> AuthenticatedUser
       -> Request DTO
       -> Parsed payload
       -> Cache / buffer
```

If a worker thread lives a long time, even one `ThreadLocal` entry can retain this entire graph. Heap dumps can show reference paths from the thread to the `ThreadLocal` value; MAT can trace GC roots and retained heap.

### 4.3. ClassLoader leaks in container applications

In application servers, container thread pools can outlive deployed web applications. If a `ThreadLocal` value or key references a class loaded by an application class loader, worker threads holding those references can prevent the old class loader from being reclaimed after undeploy/redeploy.

When investigating Metaspace growth across redeployments, check:

- Library or application `ThreadLocal`s.
- Long-lived container worker threads.
- Context class loaders (TCCL) altered without restoration.
- Unclosed listeners, static registries, timers, or executors.
- Value objects holding classes, callbacks, or class loaders from an older deployment.

Not all Metaspace growth comes from `ThreadLocal`; inspect heap dumps, class loader statistics, and class unloading logs to confirm.

## 5. `InheritableThreadLocal` is not general-purpose context propagation

### 5.1. Inheritance when creating child threads

`InheritableThreadLocal` lets a child thread receive an inherited value from its parent thread at the time the child thread is created:

```java
private static final InheritableThreadLocal<String> TRACE_ID =
        new InheritableThreadLocal<>();

void parent() {
    TRACE_ID.set("trace-123");
    Thread child = new Thread(() -> {
        System.out.println(TRACE_ID.get()); // trace-123
    });
    child.start();
}
```

By default, `childValue(parentValue)` returns the exact value reference from the parent thread. It does not deep-copy objects automatically. If the value is mutable and both threads modify it, they may be sharing the same object.

### 5.2. Thread pools expose inheritance limitations

Pool worker threads are usually created before tasks are submitted. `InheritableThreadLocal` copies values at thread creation time, not every time a pool accepts a new task.

Consequently, a task submitted later does not automatically propagate the submitting thread's current context to an existing worker. Conversely, a worker created while its parent carried a context can retain that context across the worker's lifetime, even when running tasks for other requests.

This is why `InheritableThreadLocal` should not be used as a general context propagation mechanism for executors, schedulers, or async systems.

### 5.3. Understanding semantics with virtual threads

A virtual thread is created as a new Java thread and can inherit `InheritableThreadLocal` depending on builder configuration. Inheritance can be disabled when creating virtual threads:

```java
Thread thread = Thread.ofVirtual()
        .inheritInheritableThreadLocals(false)
        .start(() -> processTask());
```

Inheritance can be useful for certain small, immutable, intentional contexts. However, if each task carries a large object graph, copying or retaining references across many virtual threads can increase memory usage noticeably. Decide based on task semantics and actual thread-creation configuration.

## 6. `ThreadLocal` in applications using virtual threads

### 6.1. Virtual threads still support ThreadLocal

Virtual threads are full Java threads at the API level and can use `ThreadLocal`. Values are attached to the virtual thread, not to the carrier thread currently running it.

A virtual thread can unmount from a carrier when executing a suspendable blocking operation, then remount onto a different carrier upon resuming. `ThreadLocal` values stay with that virtual thread throughout its lifecycle.

Do not confuse these:

- A virtual thread's `ThreadLocal` does not become the carrier's `ThreadLocal`.
- Two virtual threads taking turns on the same carrier do not automatically share `ThreadLocal` values.
- Carrier threads are not where individual virtual task contexts are stored.

### 6.2. Cost when concurrent task counts are very large

With a 100-worker platform thread pool, a `ThreadLocal` creating a large buffer might allocate roughly 100 buffers retained per worker. With virtual threads, if one million virtual threads all call `ThreadLocal.withInitial()` and retain values, up to one million distinct values can exist during the same active period.

Example unsuitable at large scale:

```java
private static final ThreadLocal<byte[]> SCRATCH =
        ThreadLocal.withInitial(() -> new byte[256 * 1024]);

void handle() {
    byte[] buffer = SCRATCH.get();
    // Handle request...
}
```

If many virtual threads are active together and each initializes a 256 KiB buffer, total memory can grow rapidly. `ThreadLocal` does not create one shared buffer for all virtual threads.

### 6.3. Do not use ThreadLocal as a per-virtual-thread object pool

A common reason to use `ThreadLocal` on platform threads is retaining a formatter, parser, or buffer for reuse on a worker. That pattern relies on a relatively stable worker count.

Virtual threads are typically created per task and terminate afterward. If each virtual thread holds a large object, cross-task reuse is nearly nonexistent while creation cost and per-task memory retention remain. For virtual threads, consider:

- Creating small objects within task scope and letting GC reclaim them when unused.
- Using bounded buffers and independent pools if benchmarks prove reuse is needed.
- Using streaming APIs or chunked processing to avoid large buffers.
- Passing dependencies/context explicitly instead of attaching many objects to `ThreadLocal`.
- Bounding concurrency if each task must retain substantial memory.

There is no rule that every `ThreadLocal` is bad with virtual threads. `ThreadLocal` for small, cheap context with a clear lifecycle can still fit. Avoid assuming each `ThreadLocal` value exists only once across the application.

## 7. `ScopedValue`: immutable context in a dynamic scope

### 7.1. The idea behind ScopedValue

`ScopedValue` provides a way to pass an immutable value down a call stack within a dynamic scope. Rather than setting a mutable value on a thread and remembering to clear it, the caller establishes a binding for a scope; when the scope ends, the binding automatically expires.

`ScopedValue` was finalized in Java 25 (JEP 506). In earlier JDKs, this API appeared in preview form with syntax or semantics subject to change; consult documentation for your exact version.

### 7.2. Basic example on Java 25+

```java
import java.lang.ScopedValue;

final class RequestContextHolder {
    static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    static void handle(RequestContext context) {
        ScopedValue.where(CURRENT, context).run(() -> {
            serviceCall();
        });
    }

    static void serviceCall() {
        RequestContext context = CURRENT.get();
        audit(context.requestId());
    }
}
```

Inside the callback executed by `run()`, code can read the binding via `CURRENT.get()`. When the callback completes normally or via an exception, the binding is restored to the enclosing scope.

### 7.3. Characteristics and limitations

- Bindings have dynamic scope, automatically ending when the operation scope finishes.
- Bound values cannot be mutated by calling `set()` like `ThreadLocal`.
- Scopes can be nested to temporarily bind a different value; when the child scope ends, the prior binding is restored.
- `ScopedValue` suits immutable context such as request metadata, security identity, or trace context.
- It does not replace every `ThreadLocal` use case, especially when mutable per-thread state is needed.

### 7.4. Structured concurrency and binding inheritance

Structured concurrency APIs are designed to group child tasks within a lifecycle scope. When using an API and JDK version that support `ScopedValue` inheritance semantics, child tasks created inside a structured scope can read the parent scope's bindings.

Do not generalize this to assume every `Executor`, `CompletableFuture`, or arbitrary thread automatically inherits bindings. For executors outside a structured scope, check the specific contract and propagate context through supported mechanisms.

## 8. Choosing the right context-passing approach

| Approach | Best suited when | Limitations to remember |
|---|---|---|
| Explicit parameter passing | Context is a clear business dependency; easy testing and tracing needed | Can lengthen method signatures |
| `ThreadLocal` | Context must be accessed across the call stack on the same thread with clear cleanup lifecycle | Does not auto-propagate across async; prone to leaks in thread pools |
| `InheritableThreadLocal` | Inheritance at child thread creation fits specific semantics | Does not pass context per pool task; can share mutable values |
| `ScopedValue` | Immutable context tied to a dynamic scope; supported JDK | Not general mutable storage; propagation depends on task/scope APIs |
| Framework context propagation | Reactor, tracing, logging, or frameworks with dedicated abstractions | Requires understanding integration and capture/restore points |

### 8.1. Explicit context passing

For business logic, passing context via parameters makes dependencies visible:

```java
Response handle(Request request, RequestContext context) {
    return service.process(request, context);
}
```

It keeps unit tests independent of thread state and avoids hidden context. If context spans many layers, bundle it into a small immutable object.

### 8.2. Context propagation across executors

If context must be passed to tasks running on other workers, capture the context at submission time and restore/clean up on the worker:

```java
static Runnable wrapWithContext(RequestContext captured, Runnable task) {
    return () -> {
        RequestContext previous = CURRENT.get();
        if (captured == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(captured);
        }

        try {
            task.run();
        } finally {
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        }
    };
}
```

This is an illustrative example for a single context. In production, clearly define:

- Which contexts are captured and whether immutable objects can safely be shared?
- When a task has no context, how must the worker clear old context?
- How are nested contexts restored?
- Do exceptions, cancellations, and task rejections pass through cleanup?
- Does context contain sensitive data that must be masked from logs?

Do not write custom wrappers for every context type if your framework already provides supported propagation. For tracing, logging MDC, or reactive contexts, prefer standard library integrations.

## 9. Common context bugs in high-load systems

### 9.1. Previous request context leaking into the next request

Symptom: logs for request B carry the trace ID or tenant of request A. The usual cause is worker thread reuse where task A failed to call `remove()`, or task B did not set context before reading.

Investigation steps:

1. Find all `ThreadLocal.set()` and `remove()` sites.
2. Identify the framework's actual task/request boundaries.
3. Inspect exception, timeout, cancellation, and early-return branches.
4. Run multiple requests with distinct contexts on the same controlled worker.
5. Log thread names/IDs and properly masked context keys to verify reuse behavior.

### 9.2. Context lost after switching to async

Symptom: the request thread has the right trace ID, yet callbacks running in an executor lack it. Cause: `ThreadLocal` belongs to the calling thread, while callbacks run on different workers.

`CompletableFuture`, executors, schedulers, and reactive pipelines can switch execution across multiple threads. `ThreadLocal` does not follow tasks automatically. Capture context at submission and use appropriate context propagation integrations.

### 9.3. Memory growth from ThreadLocal values

Symptom: heap dumps show worker threads retaining many request contexts, buffers, or large object graphs. Check:

- Which `ThreadLocal` values remain attached to workers?
- How long do worker threads live, and are they reused?
- Is `remove()` called across all task completion paths?
- Does `withInitial()` allocate large objects per thread?
- Do values reference request payloads, class loaders, or caches?

### 9.4. Context propagation leaking data across tenants/users

Wrong context is not merely a logging issue. If `ThreadLocal` holds a principal, tenant, or permissions and is not replaced/removed at the right time, a later task may execute under the wrong identity.

Treat context as data with security boundaries:

- Never fall back to an old context when a new context is absent.
- Never implicitly propagate principals or tenants across executors without an explicit policy.
- Clear or restore context on every completion path.
- Never log tokens, credentials, or sensitive data.
- Write tests verifying isolation between two tasks sharing a worker.

## 10. Observability and diagnostic tools

### 10.1. Thread dumps

Capture a thread dump on HotSpot:

```bash
jcmd <pid> Thread.print -l
```

Thread dumps are useful for viewing thread pools, worker states, stack traces, and certain locks. However, they usually do not directly display full `ThreadLocal` values. You cannot look at a thread dump alone and conclude exactly which context object is retained.

### 10.2. Heap dumps and Eclipse MAT

Generate a heap dump:

```bash
jcmd <pid> GC.heap_dump heap.hprof
```

In MAT:

- Use the histogram to locate context/buffer classes with many instances.
- Use the dominator tree to locate threads or structures holding large retained heap.
- Use paths to GC roots to trace from threads to `ThreadLocalMap` entries and values if visible in the graph.
- Compare dumps before/after a workload or after tasks finish.

Heap dumps can pause the JVM or cause notable overhead depending on options and heap size. Choose timing and collection methods suited to the environment.

### 10.3. Java Flight Recorder

JFR helps observe thread lifecycles, allocations, CPU, parking, and contention. By default it does not record full contents of `ThreadLocal` values because values can contain sensitive data and arbitrary structures.

You can record a short session:

```bash
jcmd <pid> JFR.start name=context-diagnosis settings=profile duration=60s filename=context-diagnosis.jfr
```

Combine JFR with custom events or controlled logging if context lifecycle tracking is required. Log only masked IDs or non-sensitive tokens; avoid putting credentials into recordings.

### 10.4. Monitoring thread and virtual thread counts

When an application uses virtual threads, distinguish live virtual thread count from carrier platform thread count. Some JDKs provide virtual-thread-specific tools and events; `jcmd` syntax and support vary across releases. Use `jcmd <pid> help` and your running runtime's JFR metadata to confirm.

Do not infer `ThreadLocal` value count solely from carrier thread count. A virtual thread's `ThreadLocal` belongs to each virtual thread, so value counts can scale with active task counts.

## 11. Designing safe context for high load

### 11.1. Keep context small and immutable

Context typically needs only identifiers or small metadata. Avoid storing entire requests, payloads, entity graphs, or large buffers in `ThreadLocal` if only request ID, tenant ID, or locale is needed.

An immutable context helps prevent accidental sharing of mutable state:

```java
record RequestContext(String requestId, String tenantId, Locale locale) {}
```

If a context is shared across threads, the fields and objects it references must also have thread-safe semantics. A `record` only makes component references `final`; it does not make mutable objects inside immutable.

### 11.2. Set clear lifecycle boundaries

- Set context at the request/task entry point.
- Remove or restore in `finally`.
- When crossing executors, capture and install context on workers via wrappers or supported integrations.
- When a task finishes, never leave an old task's data on a worker.
- Upon shutdown or undeploy, clean up executors, listeners, and related `ThreadLocal`s.

### 11.3. Use ThreadLocal for data truly tied to a thread

`ThreadLocal` fits data like small buffers or non-thread-safe formatters used exclusively by individual platform workers, provided lifecycle and capacity are controlled. It is poorly suited when data actually belongs to a request/task and the task can switch threads.

With virtual threads, do not use `ThreadLocal` merely to simulate an object pool. If an expensive object must be shared, consider a resource pool or manager independent of threads with explicit limits and concurrency semantics.

### 11.4. Measure before changing

When suspecting `ThreadLocal` causes memory pressure, measure:

- Concurrent thread/virtual-thread counts.
- Size and count of `ThreadLocal` values.
- Allocation rate when creating values via `withInitial()`.
- Retained heap from threads to values.
- Whether context is cleaned up after tasks.
- Latency and throughput before/after switching to explicit context or `ScopedValue`.

Do not remove `ThreadLocal` across the board based solely on assumptions. Some libraries depend on `ThreadLocal` for correct semantics; identify ownership and lifecycle before making changes.

## 12. Example strategy selection by task type

| Scenario | Typically suitable choice | Reason |
|---|---|---|
| Synchronous request running entirely on one platform worker | Small `ThreadLocal`, cleaned up in request-end filter/interceptor | Context stays bound to the worker across the call stack with a clear cleanup boundary |
| Many async requests crossing executors | Explicit context or framework propagation | Tasks can run on different threads |
| Immutable context across call tree and structured child tasks | `ScopedValue` on supported JDKs | Binding has dynamic scope and avoids manual removal |
| Virtual thread per request | Explicit context or `ScopedValue`; small `ThreadLocal` if needed | Avoids creating large objects per virtual thread |
| Reusable buffer per platform worker thread | Bounded `ThreadLocal` with explicit reset | Worker-lifetime reuse can pay off if confirmed by benchmarks |
| Expensive resource needing bounded count | Resource pool independent of `ThreadLocal` | Resource lifetime should not depend on thread count |
| Security principal/tenant spanning multiple layers | Explicit context or `ScopedValue`; controlled propagation | Requires strict isolation and auditing |

## 13. Checklist for reviewing a ThreadLocal in production

1. **Identify purpose:** does the value represent thread state, request context, or a reusable resource?
2. **Locate set/get/remove sites:** map every call path and where context is initialized.
3. **Identify thread model:** platform thread pool, virtual threads, scheduler, or reactive execution?
4. **Identify lifecycle:** where do tasks start/finish, and which paths do exceptions and cancellations take?
5. **Check propagation:** do async tasks run on other threads; how is context captured and restored?
6. **Inspect values:** are they mutable, or do they retain request payloads, class loaders, or large buffers?
7. **Verify cleanup:** are `finally`, nested context restoration, and post-task removal present?
8. **Measure memory:** use heap dumps/MAT and JFR to detect abnormal retention or allocation.
9. **Test isolation:** run two tasks with different contexts on the same worker and verify zero cross-leakage.
10. **Choose a path:** keep `ThreadLocal`, migrate to explicit context, `ScopedValue`, or framework propagation based on semantics and measurements.

## 14. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| `ThreadLocal` stores a single shared static value | Each thread has its own value for the same `ThreadLocal` key |
| `ThreadLocal` values vanish automatically when a request ends | Values persist per entry/thread until replaced, removed, or the thread exits |
| A new worker thread is used for each request | Thread pools reuse workers across many tasks |
| Weak keys ensure values are immediately reclaimed | Stale entries can retain strong values until cleaned up |
| `InheritableThreadLocal` propagates context on every task submit | It inherits at thread creation time, not when executors accept tasks |
| Inherited values are always independent copies | By default, child threads can receive the same object reference |
| Virtual threads use the carrier's `ThreadLocal` | `ThreadLocal` values belong to the virtual thread, not the carrier |
| One `ThreadLocal` buffer is allocated only once app-wide | `withInitial()` creates a separate value for each thread calling `get()` the first time |
| `ScopedValue` is just `ThreadLocal` with a new name | `ScopedValue` has immutable dynamic-scope bindings and distinct semantics |
| Thread dumps always display `ThreadLocal` values | Thread dumps usually do not provide full contents of those values |
| Removing `ThreadLocal` is only needed on the success branch | Cleanup must run on exceptions, timeouts, and early returns too |

## 15. Self-check after the lesson

1. Does `ThreadLocal` store values per thread or per task? What happens when a worker processes multiple requests?
2. Why must `remove()` be called inside `finally` at request boundaries?
3. When contexts are nested, why restore the previous value instead of always calling `remove()`?
4. In OpenJDK, how do `ThreadLocalMap`'s weak keys and strong values create retention risks?
5. Why is `InheritableThreadLocal` not a reliable context-passing mechanism for thread pools?
6. When virtual threads call `ThreadLocal.withInitial()` to create a 256 KiB buffer, what happens at very high virtual thread concurrency?
7. Do `ThreadLocal` values stay with a virtual thread when it unmounts from a carrier?
8. How does `ScopedValue` differ from `ThreadLocal` in lifecycle and binding mutability?
9. Why shouldn't you assume every `CompletableFuture` or executor automatically receives `ScopedValue`/`ThreadLocal` context?
10. How do you use heap dumps and MAT to trace reference paths from a worker thread to a value retaining request objects?

## Takeaways

`ThreadLocal` binds values to a thread, not to a task. This is convenient for synchronous call stacks, yet prone to context leaks and long object retention when workers are reused. Set context at entry points, clean up or restore in `finally`, and do not treat `InheritableThreadLocal` as an executor propagation solution. Virtual threads also have their own `ThreadLocal`; if each task allocates large values, total memory scales with active virtual thread counts. For immutable, well-scoped context, `ScopedValue` on JDK 25+ is a strong option; for business logic or complex async flows, pass context explicitly or use framework propagation with clear contracts. When investigating, combine heap dumps/MAT, JFR, thread dumps, and isolation tests to verify the exact lifecycle of context.
