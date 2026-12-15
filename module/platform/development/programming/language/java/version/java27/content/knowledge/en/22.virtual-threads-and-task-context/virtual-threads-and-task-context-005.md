# ThreadLocal on Virtual Threads and Per-Thread Data Overhead in Java 27

In the chapter **Virtual Threads and Task Context**, a major shift when designing Java applications is moving from **a small pool of reused platform threads** to a model where **each task can run on its own virtual thread**. Virtual threads have been a finalized feature since Java 21 and continue to be supported in Java 27.

`ThreadLocal<T>` still works on virtual threads. However, a very common past pattern — **using ThreadLocal as a cache per worker thread** — can become memory-heavy when the system creates tens of thousands of virtual threads. To design properly, you need to understand which thread a `ThreadLocal` value actually belongs to, how long it lives, when it is created, and what overhead it incurs as task counts grow.

This lesson focuses on `ThreadLocal`, `InheritableThreadLocal`, `ScopedValue`, request/task lifecycles, memory estimation, and alternatives to per-thread caching in **Java 27**. Usage patterns that depend on reusing worker threads should not be assumed suitable by default for virtual threads.

## 1. Virtual threads and carrier threads are two distinct concepts

A virtual thread is a `java.lang.Thread` managed by the JVM with lower creation and waiting overhead than a platform thread across many I/O workloads. When it needs to run Java code, a virtual thread can be **mounted** onto an underlying platform thread (commonly called a *carrier*). When executing certain supported blocking operations, the JVM can **unmount** the virtual thread so the carrier can do other work; later the virtual thread is mounted again, potentially onto a different carrier.

```text
Virtual thread A (request A) ---- run ---- wait I/O ---- resume ---- finish
                                 |                       |
                              carrier #1             carrier #3

Virtual thread B (request B) ------------ run --------- wait -------- finish
                                           |
                                        carrier #2
```

The diagram illustrates the possibility of switching carriers, not a mandatory schedule. Application code **must not assume** that a virtual thread always runs on the same carrier.

Foundational points:

- Each virtual thread still has its **own Java thread identity** and can use `Thread.currentThread()`, interruption, `join()`, and `ThreadLocal`.
- The carrier thread is **not the logical owner** of `ThreadLocal` values inside a virtual thread.
- Virtual threads are most useful for large numbers of tasks that frequently wait on I/O. They do not make a CPU-bound algorithm run faster by themselves.
- Virtual threads **are not pooled for reuse across different requests**. A task can have its own virtual thread instead of repeatedly borrowing from a bounded worker pool.

### 1.1. What happens to `ThreadLocal` when switching carriers?

A `ThreadLocal` value is attached to the **virtual thread executing application code**, not to the carrier used at a particular instant. If a task handling request `R-42` calls:

```java
REQUEST_ID.set("R-42");
```

then after an I/O wait, code on **the same virtual thread** still sees `REQUEST_ID.get()` as `"R-42"` until the value is changed or removed. That remains true even if the JVM switches carriers during execution.

**Do not design custom logic to "copy ThreadLocals between carriers."** Java's model already preserves thread-local state by virtual thread identity.

## 2. How does `ThreadLocal<T>` work?

`ThreadLocal<T>` is a key that allows each thread to hold its own value. A `static final ThreadLocal<T>` field only means **the key is shared**, not that **the value is shared across threads**.

```java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();
```

Key operations:

| API | Meaning |
| --- | --- |
| `get()` | Retrieves the value attached to the current thread; if absent, may create an initial value |
| `set(value)` | Assigns a new value for the current thread |
| `remove()` | Removes the value for the current thread; a subsequent `get()` may reinitialize it |
| `ThreadLocal.withInitial(supplier)` | Declares how to create the value when a thread first calls `get()` while no value is stored |

Normally, `ThreadLocal.initialValue()` returns `null` if not overridden. `withInitial` is convenient when each thread needs an initialized value on demand.

```java
private static final ThreadLocal<Integer> COUNTER =
    ThreadLocal.withInitial(() -> 0);

static int increment() {
    int next = COUNTER.get() + 1;
    COUNTER.set(next);
    return next;
}
```

`COUNTER` above is **not** a global counter. Each thread has an independent counter, typically starting at `0`.

### 2.1. Why doesn't `withInitial` pre-create a value for every thread?

The value is initialized when that thread actually calls `get()` without a stored value, not when the `ThreadLocal` field is declared. This is **lazy initialization**.

```java
static final ThreadLocal<byte[]> BUFFER =
    ThreadLocal.withInitial(() -> new byte[64 * 1024]);
```

Declaring `BUFFER` does not immediately allocate 64 KiB for millions of threads. However, if **10,000 virtual threads all call `BUFFER.get()` and retain the value**, they can simultaneously hold a substantial payload (see section 5).

### 2.2. How does `remove()` differ from `set(null)`?

```java
REQUEST_ID.set("R-42");
REQUEST_ID.remove();
```

`remove()` deletes the entry attached to the current thread. If the `ThreadLocal` has `withInitial`, a subsequent `get()` call can run the supplier again.

```java
static final ThreadLocal<String> LABEL =
    ThreadLocal.withInitial(() -> "initial");

LABEL.set(null);
System.out.println(LABEL.get()); // null (entry still exists)

LABEL.remove();
System.out.println(LABEL.get()); // initial (reinitialized)
```

Do not use `set(null)` as a default substitute for `remove()`, especially when the thread-local value may hold references to large objects or resources with their own lifecycle.

## 3. Runnable example: each virtual thread has its own context

```java
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class VirtualThreadLocalDemo {
    private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

    private static String execute(String id) {
        REQUEST_ID.set(id);
        try {
            if (!Thread.currentThread().isVirtual()) {
                throw new IllegalStateException("Expected a virtual thread");
            }
            return "Processed " + REQUEST_ID.get();
        } finally {
            REQUEST_ID.remove();
        }
    }

    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<String> a = executor.submit(() -> execute("request-A"));
            Future<String> b = executor.submit(() -> execute("request-B"));

            System.out.println(a.get()); // Processed request-A
            System.out.println(b.get()); // Processed request-B
        }
    }
}
```

Explanation:

1. `newVirtualThreadPerTaskExecutor()` creates **a new virtual thread for each task**, without using a virtual thread pool.
2. Both tasks reference the same `REQUEST_ID` **key**.
3. The two virtual threads hold **independent values**: `"request-A"` and `"request-B"`.
4. `finally` calls `remove()` even if the body throws an exception.
5. `Future.get()` waits for the result and propagates task errors per the `Future` contract.
6. `ExecutorService.close()` closes the executor scope at the end of `try-with-resources`.

This example demonstrates **context isolation**. It does not prove the scheduler switched carriers — carrier switching is an implementation detail that applications do not need to depend on.

## 4. ThreadLocal attaches to a virtual thread, not to a request by definition

Names like `requestIdThreadLocal`, `userContext`, or `transactionContext` are common. Yet **ThreadLocal always attaches to a thread**; there is no business concept of a "request" inside this API.

If a request executes entirely on one virtual thread, the two lifecycles can align closely. However, if a request fans out into multiple different tasks/threads, `ThreadLocal` **does not automatically propagate context to new threads**.

```java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

REQUEST_ID.set("R-42");

Thread child = Thread.ofVirtual().start(() -> {
    System.out.println(REQUEST_ID.get());
    // null: ThreadLocal is normally not automatically inherited
});

child.join();
REQUEST_ID.remove();
```

`REQUEST_ID` in the child belongs to the **child thread**, not the caller. Having the child run on a virtual thread does not change this rule.

### 4.1. Asynchronous pipelines can silently drop context

Do not assume that `CompletableFuture` stages or library callbacks will run on the same virtual thread. A task can change threads at asynchronous API boundaries; ThreadLocal only reads data from the **thread actually executing the callback**.

When context must cross task boundaries, clearer options include:

- Passing `RequestContext` as a parameter.
- Creating a `ScopedValue` binding inside the **receiving task itself**, when appropriate.
- Using framework-supported context propagation abstractions with well-understood capture/restore rules.

Do not inspect or manipulate carrier ThreadLocals to "restore" request context.

## 5. Memory cost of ThreadLocal by virtual thread count

With a small platform-thread pool, a per-thread cache typically has an instance count close to the pool size. With virtual thread-per-task, the count can approach **the number of live tasks that accessed the cache**.

Let:

- `T` be the number of **currently live** virtual threads.
- `K` be the number of distinct `ThreadLocal`s each thread has accessed.
- `V` be the average size of the object graph retained by each entry.
- `M` be overhead for thread-local maps, entries, references, alignment, and related structures.

A rough estimate:

```text
ThreadLocal footprint ≈ T × K × V + M
```

This is **not an exact heap formula**: not every object is necessarily an independent copy, thread-local maps can be allocated on demand, and the JDK can optimize. The formula is useful for spotting the **multiplier by thread count**.

### 5.1. Numbers large enough to cause trouble

Suppose an application has a cache:

```java
private static final ThreadLocal<byte[]> CACHE =
    ThreadLocal.withInitial(() -> new byte[64 * 1024]);
```

If **10,000 virtual threads are alive** and all have called `CACHE.get()`, the 10,000 `byte[]` arrays of 64 KiB alone take around:

```text
10,000 × 64 KiB = 640,000 KiB ≈ 625 MiB
```

This figure **counts only array payloads**, excluding headers, padding, thread objects, stack chunks, other objects, map overhead, and heap/GC pressure. If additional ThreadLocal caches exist, retained memory can grow substantially.

A virtual thread waiting on I/O may not occupy a carrier, yet it still **retains its ThreadLocal values** because the virtual thread itself remains alive.

### 5.2. Do not confuse total requests with concurrent live threads

If 1 million requests are processed **sequentially, each finishing quickly**, having created 1 million virtual threads does not mean 1 million threads are alive at once. Concurrent retention depends on how many virtual threads are **reachable and still alive** along with the objects they retain.

Conversely, if 50,000 requests are waiting on a slow downstream service, 50,000 virtual threads can coexist and retain context/caches, even if only a few carriers are running Java code at any instant.

Measure:

- Number of live tasks/virtual threads.
- Size of object graphs retained in ThreadLocals.
- Number of ThreadLocals initialized per task.
- I/O wait durations, cancellation, and task completion times.
- Heap live set after GC, allocation rate, and GC pressure.

## 6. Why caching large objects in ThreadLocal rarely fits virtual threads

Previously, some applications used `ThreadLocal` to cache formatters, buffers, parsers, or connections because worker threads were expensive and reused across many tasks.

Example to **avoid using by default** with virtual threads:

```java
// ANTI-PATTERN ILLUSTRATION: each virtual thread can allocate a large buffer.
static final ThreadLocal<byte[]> PER_THREAD_BUFFER =
    ThreadLocal.withInitial(() -> new byte[128 * 1024]);

static int inspect(byte[] input) {
    byte[] buffer = PER_THREAD_BUFFER.get();
    // Hypothetical temporary processing...
    return Math.min(input.length, buffer.length);
}
```

If each task gets its own virtual thread, `PER_THREAD_BUFFER` creates a cache for **every task** with very little chance of reuse across tasks. Placing a buffer in ThreadLocal does not make the object cheaper; it can even extend memory retention until the end of the thread's life or until `remove()`.

### 6.1. Alternatives

| Actual need | Typically appropriate choice |
| --- | --- |
| An immutable, thread-safe object | Share one instance, such as `static final` |
| A small buffer needed only for one operation | Local variable, allocated at the needed size |
| A resource with an explicit lifecycle like a JDBC connection | Connection pool + `try-with-resources`, do not cache connections per virtual thread |
| Limiting concurrent requests to downstream | `Semaphore`, rate limiter, or corresponding resource pool |
| Heavy mutable object that must be reused in a controlled way | A bounded object pool with clear acquire/release policies |
| Read-only request context passed down a call chain | Explicit parameters or `ScopedValue` |
| Mutable context that truly must be thread-bound | `ThreadLocal` with clear lifecycle/cleanup, accounting for cost |

An object pool is not always better: it adds complexity, synchronization, and resource-leak risks. Prefer immutable APIs or simple local allocations if their cost is already low enough.

### 6.2. Example of a shared formatter

When you only need to format timestamps, `DateTimeFormatter` is immutable and thread-safe and can be shared:

```java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;

public final class Formatters {
    private static final DateTimeFormatter ISO_UTC =
        DateTimeFormatter.ISO_OFFSET_DATE_TIME.withZone(ZoneOffset.UTC);

    public static String format(Instant instant) {
        return ISO_UTC.format(instant);
    }
}
```

There is no need for `ThreadLocal<DateTimeFormatter>` just to avoid recreating a formatter per task. Sharing immutable objects reduces instance counts as virtual thread counts scale up.

## 7. Proper ThreadLocal lifecycle: `try/finally` and `remove()`

If you still need ThreadLocal for mutable per-thread context, place **set – use – remove** within one clear scope:

```java
import java.util.Objects;

final class RequestScope {
    private static final ThreadLocal<String> ID = new ThreadLocal<>();

    static void run(String requestId, Runnable action) {
        Objects.requireNonNull(requestId);
        Objects.requireNonNull(action);

        ID.set(requestId);
        try {
            action.run();
        } finally {
            ID.remove();
        }
    }

    static String currentId() {
        return ID.get();
    }
}
```

Example:

```java
RequestScope.run("R-42", () ->
    System.out.println(RequestScope.currentId())
);
```

Strength: if `action.run()` throws an exception, `remove()` still executes. On a **reused platform-thread pool**, cleanup is especially vital to prevent a subsequent request from seeing the previous request's context. On virtual thread-per-task, not reusing threads removes some cross-request leakage risk, yet **does not make retained values vanish while the task is still running**.

### 7.1. Watch out for nested scopes

`RequestScope.run` above fits when each task has **a single scope**. If called nested:

```java
RequestScope.run("outer", () -> {
    RequestScope.run("inner", () -> {
        // "inner"
    });
    // After inner finishes, ID.get() is null, NOT restored to "outer".
});
```

`ThreadLocal.remove()` does not automatically restore the previous value. If nested ThreadLocal scopes must be supported, design logic to save and **correctly restore both "had a value" and "was unset" states**. A simple `previous = get()` variable cannot reliably distinguish "no entry existed" from "an entry held null."

When the requirement is nested bindings with **automatic restoration** and read-only data, `ScopedValue` is a cleaner choice.

### 7.2. `remove()` does not release resources held by an object

If the stored value is a `Connection`, `InputStream`, or an `AutoCloseable` object, removing the ThreadLocal entry **does not replace** `close()`.

```java
// Suppose connection is acquired explicitly:
try (var connection = dataSource.getConnection()) {
    // Work with connection within the owner's scope.
}
// close() returns the connection to the pool per pool contract.
```

Resource ownership, closing semantics, and usage duration must be controlled independently of the `ThreadLocal` API.

## 8. `InheritableThreadLocal` and the cost of copying to child threads

`InheritableThreadLocal<T>` differs from ordinary `ThreadLocal<T>`: when creating a child thread, the child can receive **initial values** from its creating thread.

```java
private static final InheritableThreadLocal<String> TRACE =
    new InheritableThreadLocal<>();

TRACE.set("trace-7");

try {
    Thread child = Thread.ofVirtual().start(() ->
        System.out.println(TRACE.get()) // trace-7
    );
    child.join();
} finally {
    TRACE.remove();
}
```

Values are inherited when **the child thread is created**, not as a live state-synchronization mechanism between parent and child. If the parent later changes `TRACE`, the child does not automatically see the update for an immutable `String`.

### 8.1. Initial value does not mean deep copy

By default, `InheritableThreadLocal.childValue(parentValue)` returns the exact same reference from the parent. If that reference points to a mutable object, parent and child can both observe or mutate the same object.

```java
static final InheritableThreadLocal<java.util.List<String>> TAGS =
    new InheritableThreadLocal<>();

TAGS.set(new java.util.ArrayList<>());
Thread child = Thread.ofVirtual().start(() -> {
    // TAGS.get() by default can be the SAME List object as the parent's.
});
```

This is a **reference-sharing** issue, and `InheritableThreadLocal` does not guarantee thread safety. If isolation is needed, perform a meaningful copy or choose immutable context.

### 8.2. Inheritance can be disabled for virtual threads

Java 27 supports:

```java
Thread child = Thread.ofVirtual()
    .inheritInheritableThreadLocals(false)
    .start(() -> {
        // Does not inherit parent's TRACE value.
        System.out.println(TRACE.get()); // null unless explicitly set
    });

child.join();
```

Per `Thread.Builder`, `InheritableThreadLocal` values may be inherited by default at thread creation, yet **you can opt out** using `inheritInheritableThreadLocals(false)`.

Do not use `allowSetThreadLocals(false)` from **very old preview** examples: this method does not exist in Java 27's official `Thread.Builder.OfVirtual`. Always cross-check online tutorials against the target version's Javadoc.

### 8.3. Overhead and security boundaries

Inheritance may require copying ThreadLocal map structures to the child thread; with very many tasks, this overhead becomes noticeable. More importantly, automatically inheriting auth context or tenant info can leak credentials/data to tasks that should not be granted access.

A codebase using `InheritableThreadLocal` should have a clear policy:

- Which data genuinely needs to be inherited?
- Can immutable context be used instead?
- Does the new task belong to the same trust boundary and request scope?
- Should inheritance be turned off where threads are created?
- When the task finishes, who cleans up context and related resources?

## 9. `ScopedValue`: expressing read-only context with an explicit scope

**`java.lang.ScopedValue` has been a finalized API since Java 25**, so it can be used directly in Java 27 without relying on old preview descriptions.

Unlike ThreadLocal based on `set()`/`remove()`, ScopedValue attaches a **binding** to the execution duration of a block of code. When exiting that block, the previous binding is automatically restored, even if an exception occurs.

```java
import java.lang.ScopedValue;

public class ScopedValueDemo {
    record RequestContext(String requestId, String tenantId) { }

    private static final ScopedValue<RequestContext> CONTEXT =
        ScopedValue.newInstance();

    static void service() {
        RequestContext ctx = CONTEXT.get();
        System.out.println(ctx.requestId() + " / " + ctx.tenantId());
    }

    static void handle(String requestId, String tenantId) {
        RequestContext ctx = new RequestContext(requestId, tenantId);

        ScopedValue.where(CONTEXT, ctx).run(() -> service());
        // Outside run: the newly created binding is no longer active.
    }

    public static void main(String[] args) {
        handle("R-42", "tenant-a");
    }
}
```

`RequestContext` is modeled as a record of immutable `String`s. **ScopedValue protects the binding against arbitrary reassignment by callees**, but it does not automatically make a bound mutable object immutable. If you bind an `ArrayList`, code given the reference can still mutate the list contents. It is best to pass read-only, immutable context data.

### 9.1. Direct comparison

| Criterion | `ThreadLocal` | `ScopedValue` |
| --- | --- | --- |
| Putting a value into context | `set(value)` | `ScopedValue.where(key,value).run/call(...)` |
| Reading within the same scope | `get()` | `get()` |
| Changing binding from callee | Can call `set()` again | No `set()` on ScopedValue |
| Ending the scope | Caller must explicitly `remove()` or restore | Binding leaves scope automatically when `run/call` ends |
| Nested scopes | Must manually save and restore with ThreadLocal | Supports nested rebinding, automatically reverts to outer binding |
| Data retention | Can hold value for the thread's lifetime | Binding is bounded to the dynamic scope |
| Inheritance across tasks/threads | `InheritableThreadLocal` has separate rules | Has inheritance support **within compatible structured task scopes** |
| Typical use case | Mutable per-thread state when genuinely needed | Passing read-only context across many call layers |

ScopedValue fits **one-way transmission**: the caller supplies context, and callees only read and use it. When callees genuinely need to mutate state on the same thread over time, ThreadLocal or an explicitly passed mutable object may fit the model better.

### 9.2. Nested rebinding restores automatically

```java
private static final ScopedValue<String> REGION =
    ScopedValue.newInstance();

static void nested() {
    ScopedValue.where(REGION, "global").run(() -> {
        System.out.println(REGION.get()); // global

        ScopedValue.where(REGION, "asia").run(() -> {
            System.out.println(REGION.get()); // asia
        });

        System.out.println(REGION.get()); // global
    });
}
```

No `previous` variable or `finally { remove(); }` is needed. The binding boundary is the boundary of the `run` call.

### 9.3. Reading when unbound

When unbound, `get()` does not return an arbitrary default value; it can throw `NoSuchElementException`. APIs like `isBound()`, `orElse(other)`, and `orElseThrow(...)` help write clear logic.

```java
static String currentRegion() {
    return REGION.orElse("unknown");
}
```

If a service strictly requires context, treat "not bound" as a contract error instead of silently turning it into some fallback identity.

## 10. Passing ScopedValue across new virtual threads: not automatic in all cases

ScopedValue is **not** an invisible global variable automatically inherited by every child thread. Bindings are shared across threads in **structured cases** supported by the API.

In Java 27, `StructuredTaskScope` is still marked **preview**; that mechanism supports capturing/inheriting ScopedValue bindings per contract when forking child tasks inside a scope. If your project does not use preview features, **do not assume** calling `Thread.ofVirtual().start(...)` or `ExecutorService.submit(...)` automatically carries the parent's binding to the child.

Preview-free approach: **pass context explicitly to the task** and rebind it where the task executes:

```java
import java.util.concurrent.Executors;

record RequestContext(String requestId) { }

static final ScopedValue<RequestContext> CTX = ScopedValue.newInstance();

static void childTask() {
    System.out.println(CTX.get().requestId());
}

static void submitTask(RequestContext context) throws Exception {
    try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
        var future = executor.submit(() -> {
            ScopedValue.where(CTX, context).run(() -> childTask());
        });
        future.get();
    }
}
```

The new task receives `context` via a captured lambda reference, then **creates a binding itself inside the task's own virtual thread**. This is a clean strategy for Java 27 code without needing preview features.

**Caution:** if a context object is shared across multiple concurrent tasks, it must be immutable or properly synchronized. `ScopedValue` holds a reference and does not deep-copy the context.

## 11. When to pass context explicitly instead of using ambient context?

Although ThreadLocal and ScopedValue reduce parameter passing through many layers, not every value belongs in ambient context.

For instance, core business parameters:

```java
Order calculatePrice(Order order, PriceRules rules);
```

should usually be passed **explicitly** so the API stays easy to understand and test. By contrast, a request ID for tracing or a validated tenant context can be a candidate for ScopedValue if many intermediate layers only read it and changing every method signature is undesirable.

| Data | Preferred approach |
| --- | --- |
| Quantities and order IDs for business logic | Method parameters |
| Immutable logger or formatter | Appropriate shared singleton/`static final` |
| Request correlation ID across many layers | ScopedValue or framework-supported context propagation |
| Authentication/tenant context | Explicit context API and permission checks; ScopedValue can carry it but **does not replace authorization** |
| Temporary mutable accumulator in one operation | Local variable or explicitly passed object |
| JDBC connection/transaction | Resource lifecycle/transaction scope; avoid caching per virtual thread |
| Large buffers | Lifecycle-scoped allocation or bounded pool with a clear contract |
| State spanning threads and async boundaries | Explicit context passing/declared ownership; do not rely on ordinary ThreadLocal |

### 11.1. Do not hide access requirements

If a method secretly reads `TenantContext.get()` from ThreadLocal/ScopedValue without showing it in its signature, callers may not realize it depends on that context. Document preconditions, establish context-binding points at boundaries, and write tests for missing-context cases.

ThreadLocal and ScopedValue are both **data-passing mechanisms**, not user authorization models. Code being able to read a tenant ID does not mean it automatically has permission to access all of that tenant's data.

## 12. Resource throttling: do not limit virtual threads with a thread pool

When migrating from platform threads to virtual threads, the goal is not to create a small pool of 20 virtual threads to handle all tasks. Virtual threads are lightweight enough to model **tasks**; scarce resources must be controlled directly.

Suppose at most 16 concurrent queries are allowed to call a downstream service:

```java
import java.util.concurrent.Semaphore;

final class RateLimitedClient {
    private final Semaphore permits = new Semaphore(16);

    String fetch(String key) throws InterruptedException {
        permits.acquire();
        try {
            return callDownstream(key);
        } finally {
            permits.release();
        }
    }

    private String callDownstream(String key) {
        return "value:" + key; // Replace with real I/O request in an application.
    }
}
```

Many virtual threads can wait on the semaphore without tying up platform threads in the traditional worker-pool blocking manner.

If the actual resource is already managed by a bounded JDBC connection pool, that pool **already enforces concurrency limits for that resource**; stacking an identical semaphore on top is usually unnecessary unless another business requirement demands it.

Crucially: `ThreadLocal<Connection>` does not replace connection pooling. Connections also have ownership, transaction scopes, and reuse conditions; `close()` must be called according to the pool's contract.

## 13. Cost is not just `byte[]`: references, maps, and retained object graphs

Some memory-footprint risks are hard to spot from a ThreadLocal's type alone:

```java
static final ThreadLocal<RequestState> STATE = new ThreadLocal<>();

record RequestState(
    String requestId,
    java.util.List<Object> cachedResults,
    byte[] payload
) { }
```

`STATE` is just one `ThreadLocal<RequestState>`, yet `RequestState` can reference an entire **object graph**: lists, result objects, payload arrays, and more. When accounting for memory, count everything **kept reachable** through that reference chain, not merely the shallow size of `RequestState`.

Even a small context can accidentally retain large objects:

```java
// Avoid placing an entire HTTP request/session in ambient context
// if code only needs a small requestId or tenantId.
```

Whenever possible, pass only **values detached from large resources**, such as `String requestId`, `UUID`, `Instant`, or a small immutable record.

### 13.1. Object retention time and GC pressure

Long I/O waits keep virtual threads alive. If a thread holds ThreadLocal values, those values can remain reachable until the entry is removed or the thread becomes unreachable and GC reclaims it.

This can lead to:

- A larger heap live set when many tasks wait simultaneously.
- A higher allocation rate if every task initializes its own cache.
- More objects for GC to scan.
- Lower throughput or higher latency as application memory is tied up by unnecessary context.

However, **a virtual thread without any ThreadLocal does not automatically incur all of those costs**. Never multiply thread count by a cache's size without checking whether that cache is actually accessed or initialized.

### 13.2. Static ThreadLocals and value retention

The `ThreadLocal` Javadoc notes that each thread holds an implicit reference to its copy of a value while the thread is alive and the ThreadLocal is accessible. For long-lived platform threads, this is why `remove()` and cache retention matter so much. For a virtual thread that normally terminates after one task, its values can become GC-eligible once the thread finishes and no related references remain.

Do not assume that merely because a `ThreadLocal` is a `static final` field, values from finished threads will live forever. Actual retention depends on thread reachability, the object graph, and any other references.

## 14. ThreadLocal in third-party libraries and frameworks

A library may use ThreadLocal **under the hood** to hold formatters, buffers, tracing context, transaction state, or parser state. Switching to virtual threads does not automatically fix those usages.

Integration checklist:

1. Are any ThreadLocals used to **cache large objects**?
2. Does every request/virtual thread trigger initializing that cache?
3. Does the library call `remove()`/close/clear context inside `finally`?
4. Does it assume a task always stays on the same platform worker?
5. How is context propagated across async APIs and callbacks?
6. Does it use `InheritableThreadLocal` to automatically pass sensitive data?
7. Can an immutable singleton, bounded object pool, or explicit context replace it?

Using virtual threads with an async library designed for a small worker count can expose ThreadLocal caches that previously had only a handful of instances. When evaluating performance, inspect **actual instance counts and allocations**, not just API names.

Do not conclude that every use of ThreadLocal in a framework is wrong. A small, properly lifecycle-managed context used only when needed can be completely reasonable.

## 15. Investigating memory and virtual thread health

Java 27 provides monitoring tools to determine whether an issue stems from too many live virtual threads, heavy per-thread context, or another cause.

### 15.1. Key metrics

| Metric | Answers |
| --- | --- |
| Running or waiting requests/tasks | How much work is alive simultaneously? |
| Virtual threads created/finished over time | Are tasks failing to terminate as expected? |
| Heap used after GC | Does the live set grow with concurrency? |
| Allocation rate | How many new objects are allocated per request? |
| Heap histogram / heap dump | Which `byte[]`, `RequestState`, or wrappers retain the most memory? |
| Connection pool active/pending | Are tasks stuck on downstream resources? |
| I/O latency, timeouts, cancellations | Why are virtual threads staying alive longer than expected? |

A large heap dump can contain request data, tokens, or PII. Collect it only in authorized environments and protect the artifacts.

### 15.2. Modern thread dumps

The JDK provides a command to export thread dumps suited for virtual threads:

```text
jcmd -l
jcmd <pid> Thread.dump_to_file -format=json threads.json
```

You can analyze whether many virtual threads are waiting at the same point—such as a semaphore, JDBC connection pool, or network operation. A thread dump **does not directly measure total `byte[]` held in ThreadLocals**; to measure heap retention, use heap profiling or a heap dump.

### 15.3. Flight Recorder and heap profiling

JDK Flight Recorder (JFR) can observe allocations, execution, blocking, and certain virtual-thread events depending on recording settings:

```text
jcmd <pid> JFR.start name=TaskContext settings=profile duration=60s filename=task-context.jfr
```

Analyze recordings with Java Mission Control or supported tools. If you suspect ThreadLocals retain large payloads, inspect allocations by class/call path and object retention using suitable heap tools.

**Do not assume JFR automatically lists every ThreadLocal key/value across every virtual thread.** Correlate thread counts, object allocations, heap retention, task lifetimes, and specific call paths.

### 15.4. Measure before and after changes

A sound process:

1. Run a defined workload; record concurrency, throughput, p95/p99 latency, heap used, allocation rate, and GC pauses.
2. Identify `ThreadLocal.withInitial`/`set` calls on hot paths; pinpoint which ones allocate large objects.
3. Replace caches with immutable singletons, local allocations, or bounded pools where needed.
4. Keep the exact same workload and re-measure.
5. Verify business results and context isolation, not only memory.
6. Evaluate behavior when downstream is slow or many tasks hang.

Numbers like "a virtual thread costs only X bytes" are not a fixed Java contract. Memory footprint depends on stack depth, JDK, GC, object graphs, context, and workload.

## 16. Testing context isolation and cleanup

A good integration test should catch **cross-request value leaks**, missing context in child tasks, and incomplete cleanup.

### 16.1. Example testing isolation across multiple virtual threads

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class VirtualThreadContextTest {
    private static final ThreadLocal<Integer> ID = new ThreadLocal<>();

    static int task(int id) {
        ID.set(id);
        try {
            int observed = ID.get();
            if (observed != id) {
                throw new AssertionError("Context leak: " + observed);
            }
            return observed;
        } finally {
            ID.remove();
        }
    }

    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<Integer>> results = new ArrayList<>();

            for (int i = 0; i < 100; i++) {
                final int id = i;
                results.add(executor.submit(() -> task(id)));
            }

            for (int i = 0; i < results.size(); i++) {
                if (results.get(i).get() != i) {
                    throw new AssertionError("Wrong task identity");
                }
            }
        }

        System.out.println("Context isolation passed");
    }
}
```

The test verifies that tasks read the exact value assigned within their own virtual thread. This test **does not measure heap footprint** and does not prove the absence of memory leaks; add resource/benchmark tests if you need to verify those two goals.

### 16.2. Verifying ThreadLocal is not automatically inherited

```java
ThreadLocal<String> local = new ThreadLocal<>();
local.set("parent");

try {
    Thread child = Thread.ofVirtual().start(() -> {
        if (local.get() != null) {
            throw new AssertionError("Unexpected ThreadLocal inheritance");
        }
    });
    child.join();
} finally {
    local.remove();
}
```

**Note:** an exception thrown on a separate thread **is not automatically propagated** across `Thread.join()` to the caller. To turn this snippet into a reliable assertion, use `Future.get()`/`ExecutorService` or an `AtomicReference<Throwable>` to capture child errors. The snippet above only illustrates what to check and should not be treated as a reliable unit test as-is.

### 16.3. Testing nested ScopedValue

```java
private static final ScopedValue<String> TEST_ID =
    ScopedValue.newInstance();

static void verifyNestedBinding() {
    ScopedValue.where(TEST_ID, "outer").run(() -> {
        if (!"outer".equals(TEST_ID.get())) {
            throw new AssertionError();
        }

        ScopedValue.where(TEST_ID, "inner").run(() -> {
            if (!"inner".equals(TEST_ID.get())) {
                throw new AssertionError();
            }
        });

        if (!"outer".equals(TEST_ID.get())) {
            throw new AssertionError("Binding was not restored");
        }
    });

    if (TEST_ID.isBound()) {
        throw new AssertionError("Binding leaked outside scope");
    }
}
```

This example verifies the exact scoping guarantee that ordinary ThreadLocal does not provide automatically.

## 17. Common mistakes and fixes

| Mistake | Why it is wrong | Remediation |
| --- | --- | --- |
| "A virtual thread's ThreadLocal lives on the carrier" | Values attach to the virtual `Thread`, not the worker/carrier | Rely on `Thread.currentThread()` per task logic |
| Using ThreadLocal to hold large buffers for every virtual thread | Caches multiply by concurrent task count, with little cross-task reuse | Use shared immutable objects, local buffers, or bounded pools |
| Thinking a finished virtual thread's objects are immediately GC'd | Reachability and GC have no fixed deadline | Manage task lifecycles, avoid retaining unneeded threads/results |
| Forgetting `remove()` in a platform-thread pool | Later requests may observe stale context | Use `try/finally` and clear ownership |
| Using `remove()` to close a JDBC connection | Removing the entry does not call `close()` on the connection | Use `try-with-resources` and pool contracts |
| Thinking `InheritableThreadLocal` deep-copies objects | By default it may share the same mutable reference | Use immutable context or genuine copies |
| Using plain `ThreadLocal` expecting child threads to have the value | Plain ThreadLocal does not inherit | Pass context explicitly or use an appropriate propagation API |
| Assuming ScopedValue is automatically inherited by every executor thread | Inheritance is limited to structured propagation | Bind context inside the task or use an appropriate structured scope |
| Binding a mutable object in `ScopedValue` and treating it as immutable | Only the binding is unchangeable; object contents can still be mutated | Use records/immutable context or synchronize |
| Using `ThreadLocal` as a global counter | Each thread has its own copy | Use `AtomicLong`, `LongAdder`, or appropriate metrics |
| Stacking another thread pool to cap virtual threads | Does not directly cap scarce resources | Use semaphores/rate limiting/resource pools |
| Thinking many virtual threads make CPU processing faster | Virtual threads scale blocking workloads | Profile CPU bottlenecks and pick suitable concurrency |
| Confusing historical request count with concurrent live threads | Finished threads no longer retain per-thread values once GC-eligible | Measure actual concurrency and retention |
| Calling `allowSetThreadLocals` from an old preview | Does not exist in the official Java 27 API | Use `inheritInheritableThreadLocals(false)` to opt out of inheritance |
| Reading a single heap snapshot and declaring a leak | Might simply be observing a valid workload peak | Measure baseline after tasks finish and compare across samples |

## 18. Context selection checklist for Java 27

When building a service with virtual threads, answer:

1. Is the data to be passed a **business parameter**, or just tracing/request context?
2. Is mutable per-thread state truly needed? If not, can parameters or `ScopedValue` be used?
3. Are **task boundaries** defined, especially with `ExecutorService`, callbacks, or async stages?
4. Do any libraries use ThreadLocal to cache large buffers, formatters, or parsers?
5. If every task calls `ThreadLocal.get()`, how many objects are created simultaneously?
6. Do ThreadLocal values hold references to payloads, sessions, connections, or large object graphs?
7. Is `set()` paired with `try/finally` and valid cleanup?
8. For nested context, is `ScopedValue`'s automatic rebinding/restoration needed?
9. If using `InheritableThreadLocal`, have mutable-reference sharing and sensitive-context propagation risks been assessed?
10. Are tasks held open long by I/O or connection pools? Are timeouts, cancellation, and metrics in place?
11. Are virtual threads being pooled merely to limit concurrency instead of limiting the real resource?
12. Have heap, allocations, and throughput been measured with a representative workload before and after design changes?

**Guiding rule:** `ThreadLocal` on virtual threads remains semantically intact, yet the cost of retained values **multiplies by the number of virtual threads actively using it**. Use `ThreadLocal` for small, mutable per-thread state when genuinely needed; avoid using it to cache expensive objects out of worker-pool habit. For read-only contextual data needing clear scoping, **`ScopedValue` is the modern choice in Java 27**.

## Official references

- [Java SE 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): virtual thread characteristics, thread-per-task, carrier scheduling, and guidance to avoid caching expensive data in ThreadLocals.
- [Java SE 27 API — `ThreadLocal<T>`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ThreadLocal.html): per-thread values, `get`, `set`, `remove`, `withInitial`.
- [Java SE 27 API — `InheritableThreadLocal<T>`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/InheritableThreadLocal.html): inheriting initial values and `childValue`.
- [Java SE 27 API — `Thread.Builder.OfVirtual`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.Builder.OfVirtual.html): creating virtual threads, `inheritInheritableThreadLocals(false)`.
- [Java SE 27 API — `ScopedValue<T>`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): dynamic scope, rebinding, binding access, and structured inheritance.
- [Java SE 27 API — `Executors`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html): `newVirtualThreadPerTaskExecutor`.
- [Java SE 27 API — `Semaphore`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Semaphore.html): per-resource concurrency limiting.
- [Java SE 27 — `jcmd` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): thread dumps and Flight Recorder.
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): rationale for virtual threads, ThreadLocal, and design recommendations.
- [OpenJDK JEP 506 — Scoped Values](https://openjdk.org/jeps/506): finalization of ScopedValue.
