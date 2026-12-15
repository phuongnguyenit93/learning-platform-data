# Memory Overhead When Each Virtual Thread Keeps a Copy of Data

Virtual threads allow creating many concurrent tasks with lower thread overhead than platform threads, but they do not make each task free in terms of memory. Each virtual thread still needs a thread object, execution state, stack chunks on the heap, and any data retained by the task. If each virtual thread also stores a large copy of a request context, buffer, or business data in `ThreadLocal`, heap usage can grow roughly with the number of virtual threads retaining that data.

Within the scope of `JAVA_VERSION_JAVA21` (Java 21), it is important to distinguish a separate `ThreadLocal` slot from an independent copy of the object stored in that slot. Each thread has its own ThreadLocal mapping region, but multiple threads can hold references to the same shared object. Memory rises sharply when the application actually creates copies or builds a new object graph per virtual thread.

## Virtual Threads Are Lighter Than Platform Threads but Still Use Memory

A platform thread is typically backed by an OS thread and has a corresponding native stack. A virtual thread is managed by the JVM, has its stack stored as heap stack chunks, and can be mounted onto a carrier when running and unmounted when waiting. Because a dedicated OS thread is not needed for every virtual thread, an application can manage a larger number of concurrent tasks.

However, each virtual thread still requires memory for:

- The `Thread` object and its scheduling state, interruption state, name, and ID.
- Stack chunks holding execution state while the virtual thread is running or suspended.
- References and data held by the task in local variables, closures, or context.
- The `ThreadLocal`/`InheritableThreadLocal` structures used by that thread.
- Objects retained indirectly through ThreadLocal values, such as maps, buffers, request metadata, or large object graphs.

Therefore, reducing the number of OS threads does not mean heap usage stops growing as the number of virtual threads increases. If each task retains substantial data throughout I/O wait time, those objects remain live objects and cannot yet be reclaimed by the garbage collector.

## ThreadLocal Creates a Separate Value Slot per Thread

`ThreadLocal<T>` lets each thread hold its own value associated with the same `ThreadLocal` instance. When a thread calls `set()`, or calls `get()` for the first time with `withInitial()`, the value is stored in that thread's ThreadLocal storage.

```java
private static final ThreadLocal<byte[]> BUFFER =
        ThreadLocal.withInitial(() -> new byte[1024 * 1024]);

static void process() {
    byte[] buffer = BUFFER.get();
    useBuffer(buffer);
}
```

Each thread calling `BUFFER.get()` for the first time receives its own 1 MiB array created by the initializer. If 10,000 virtual threads all call `process()` and retain this value simultaneously, the arrays alone can take roughly 10,000 MiB—nearly 9.77 GiB—not counting thread objects, stack chunks, ThreadLocal tables, and other data.

`ThreadLocal.withInitial()` initializes the value when a thread first calls `get()`, not immediately upon thread creation. Consequently, virtual threads that never access `BUFFER` do not allocate this array. Actual overhead depends on how many threads access it, how many ThreadLocals are used per thread, the size of the object graph, and how long values are retained.

A rough estimate for the per-thread private data portion is:

\[
M_{values} \approx N_{threads} \times S_{per\ thread}
\]

Where `S_per thread` consists of the ThreadLocal values and the object graph owned exclusively by that thread. This is not an exact heap formula: there are also object headers, alignment, map tables, stack chunks, shared data, and GC overhead.

## A Separate ThreadLocal Does Not Mean an Object Copy

The most important point when evaluating memory is distinguishing the reference from the referenced object.

```java
private static final RequestPolicy POLICY = loadImmutablePolicy();
private static final ThreadLocal<RequestPolicy> CURRENT_POLICY =
        ThreadLocal.withInitial(() -> POLICY);
```

Each thread has its own entry in the ThreadLocal map, but the initializer returns the same `POLICY` reference. If that object is truly immutable and safely shareable, the large policy payload is not duplicated per thread. There is still entry and reference overhead per thread, but the entire object graph is not copied.

Conversely, if the initializer creates a new object or code calls `new RequestContext(...)`, `new HashMap<>(...)`, `clone()`, or deep copy per virtual thread, each thread can hold its own copy. In that case, memory grows with the number of live copies.

| How Data Is Stored | Typical Memory Behavior |
| --- | --- |
| Each thread holds a reference to the same immutable object | Per-thread entry exists; object payload can be shared |
| Each thread creates a small private object | Dedicated object per thread |
| Each thread deep-copies a large object graph | Payload can grow nearly linearly with thread count |
| Many ThreadLocals accessed per thread | Entries and retained values grow with the number of thread/ThreadLocal pairs |

Do not share mutable objects just to save heap if multiple threads can modify them concurrently. Data sharing requires immutability or an appropriate synchronization mechanism. Saving memory must not come at the expense of data correctness.

## InheritableThreadLocal Can Pass References Without Deep-Copying

By default, a virtual thread inherits `InheritableThreadLocal` values from the thread that creates it. Note that the default behavior of `InheritableThreadLocal.childValue(parentValue)` returns `parentValue` itself. That means the child thread receives a reference to the same object rather than automatically creating an independent copy.

```java
import java.util.HashMap;
import java.util.Map;

private static final InheritableThreadLocal<Map<String, String>> CONTEXT =
        new InheritableThreadLocal<>();

static void startChild() throws InterruptedException {
    Map<String, String> parentContext = new HashMap<>();
    parentContext.put("tenant", "tenant-a");
    CONTEXT.set(parentContext);

    Thread child = Thread.ofVirtual().start(() -> {
        Map<String, String> inherited = CONTEXT.get();
        System.out.println(inherited.get("tenant"));
    });

    child.join();
    CONTEXT.remove();
}
```

In the example, the map value is inherited by reference. If the parent and child threads both modify the map, they can observe each other's changes and introduce a race condition. If you override `childValue()` to copy the map or object graph, each child thread creation can trigger allocations and increase memory with thread count.

The thread builder lets you disable inheritance when context propagation is not needed:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

ThreadFactory factory = Thread.ofVirtual()
        .inheritInheritableThreadLocals(false)
        .factory();

try (var executor = Executors.newThreadPerTaskExecutor(factory)) {
    executor.submit(() -> processWithoutInheritedContext());
}
```

The builder's default is to inherit inheritable thread locals. Disable it only when the application already passes required context via parameters or another mechanism; disabling it indiscriminately may leave information such as security context or trace context unavailable in child tasks.

## ThreadLocal Value Lifetime Affects Peak Heap

A ThreadLocal value is retained as long as the thread holds that entry. If a virtual thread waits on network I/O for several seconds while holding a 20 MiB buffer, that buffer stays a live object for the entire wait. When thousands of tasks wait simultaneously, buffers can cause a massive heap peak even when the CPU is idle.

With virtual threads using one thread per task, the thread typically terminates when the task finishes. Once the thread terminates and no other references retain it or its data, values attached to the thread can become eligible for garbage collection. However, do not rely on immediate reclamation: GC runs in cycles and data may still be retained by other references.

`ThreadLocal.remove()` removes the current thread's value from that ThreadLocal. Use `remove()` when the context or buffer is no longer needed, especially in long-running tasks or when the same thread continues processing multiple units of work. With a virtual thread dedicated to a single task, thread termination also ends the map's lifetime, yet `remove()` remains useful for releasing large data early before the task completely finishes.

```java
private static final ThreadLocal<RequestContext> CURRENT = new ThreadLocal<>();

static void handle(RequestContext context) {
    CURRENT.set(context);
    try {
        callBusinessLogic();
    } finally {
        CURRENT.remove();
    }
}
```

Do not confuse this behavior with a platform thread pool. In a pool, a platform thread is reused for many tasks; failing to call `remove()` can leave the previous task's context visible when the thread runs the next task. Virtual threads are generally not reused for subsequent tasks, yet large data still occupies heap throughout the virtual thread's lifetime.

## Do Not Use ThreadLocal to Create a Resource Pool per Virtual Thread

An anti-pattern is initializing a heavy resource inside ThreadLocal on the assumption that each thread will be reused long-term:

```java
private static final ThreadLocal<DatabaseConnection> CONNECTION =
        ThreadLocal.withInitial(Database::openConnection);
```

If each request runs on a virtual thread, each thread can open its own connection on first access. A large volume of concurrent requests can open too many connections, exceeding database limits. Virtual threads are not a connection pool.

For bounded resources such as database connections, HTTP connections, or client sessions, use a pool or semaphore designed to manage resource count. Each task acquires a resource for the required scope and returns it using `try-with-resources` or the corresponding API. Do not keep connections in ThreadLocal merely to avoid passing parameters.

Similarly, avoid allocating a large buffer for every virtual thread if the buffer is only needed briefly. You can use a smaller buffer, reuse buffers from a bounded pool, or process data in chunks to reduce peak heap. Any pool needs bounds and a back-pressure policy; otherwise, it merely shifts where memory accumulates.

## Prefer Passing Context Explicitly When Possible

If a method needs a request context to do its work, passing the context as a parameter makes dependencies and data lifetime clear:

```java
record RequestContext(String requestId, String tenantId) {}

static void handle(RequestContext context) {
    validateTenant(context.tenantId());
    processRequest(context.requestId());
}
```

When submitting a task, you can pass the same immutable context to the task if it is safely shareable:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

static void submit(String requestId, String tenantId) throws Exception {
    RequestContext context = new RequestContext(requestId, tenantId);

    try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
        Future<?> task = executor.submit(() -> handle(context));
        task.get();
    }
}
```

Passing parameters does not automatically copy objects. If the context is immutable, many tasks can share the same reference and avoid unnecessary copies. If each task needs independent mutable data, create a copy deliberately and account for its cost upfront.

ThreadLocal still has a role when integrating with existing synchronous APIs or frameworks built around thread context. Still, store only small data needed within the task scope and enforce clear cleanup rules.

## Measure Memory Instead of Guessing from Virtual Thread Counts

To determine whether ThreadLocal is creating heap pressure, measure under representative load:

1. Record the number of concurrent virtual threads and how many tasks actually access each ThreadLocal.
2. Use Java Flight Recorder with allocation profiling to find where large buffers, contexts, or object graphs are created.
3. Capture a heap dump when heap usage is high and inspect the dominator tree/retained size to identify which objects hold the data.
4. Trace reference paths from threads, ThreadLocal values, or closures to large objects.
5. Compare peak heap, allocation rate, GC frequency, and latency before and after eliminating copies or shortening retention lifetimes.
6. Test across multiple concurrency levels; a small per-task value can become a major issue when multiplied by thousands of tasks.

Do not use OS thread count as a proxy for virtual thread count or data copy count. Also do not conclude ThreadLocal is the cause solely because heap rises; inspect object allocations and retained sizes to pinpoint the true source of memory retention.

## Distinguishing from ScopedValue in Java 21

Java 21 includes Scoped Values in preview (JEP 446). This API targets passing immutable data within an execution scope and can fit certain read-only context scenarios. However, within the scope of Java 21, it remains a preview feature requiring `--enable-preview` and should not be presented as a default stable API for production.

For Java 21 code without preview enabled, pass context explicitly via parameters or use `ThreadLocal` with small values, clear scope, and proper cleanup. If actively experimenting with Scoped Values, evaluate its preview status, JDK compatibility, and a dedicated upgrade plan.

## Memory Control Process for Virtual Threads

1. **Estimate realistic concurrency.** Determine how many virtual threads may be alive simultaneously and how long each task holds data.
2. **Inventory ThreadLocals.** List values created via `withInitial()`, `set()`, and `InheritableThreadLocal`; determine their sizes and lifetimes.
3. **Distinguish references from copies.** Check whether initializers or `childValue()` allocate new objects/deep copies or return shared references.
4. **Shrink per-thread data.** Store only a request ID or minimal context; pass shared immutable objects when safe.
5. **Clean up at the right time.** Call `remove()` after the usage scope if data does not need to live until the end of the thread.
6. **Bound heavy resources.** Use a connection pool, semaphore, or bounded pool instead of one resource per ThreadLocal.
7. **Control inheritance.** Propagate `InheritableThreadLocal` only when needed; consider `inheritInheritableThreadLocals(false)` if context is passed differently.
8. **Re-measure under load.** Use JFR, heap dumps, and load tests to verify improvements in peak heap, allocation rate, and latency.

Virtual threads reduce OS thread management overhead, but the data retained by each task still consumes heap. If every virtual thread creates a copy of a large context or buffer, total memory can grow with the number of concurrent tasks. Distinguish ThreadLocal entries from referenced objects, avoid unnecessary deep copies, limit data lifetimes, and measure retained heap under realistic load.
