# Cleaner, PhantomReference, and the Limits of Fallback Cleanup

The Garbage Collector (GC) manages the lifecycle of objects on the Java heap, but it does not automatically release every resource an object represents. An object may hold a file descriptor, socket, native memory, C/C++ library handle, or another operating system resource. When the object is no longer used, GC can reclaim its heap portion, but off-heap resources must be closed or released under a separate contract.

The right way to manage resources is **deterministic cleanup**, typically via `AutoCloseable` and `try-with-resources`. `Cleaner` and `PhantomReference` provide a fallback cleanup mechanism when an owner forgets to close a resource. They do not replace `close()`, do not guarantee cleanup runs right when the object is no longer used, and establish no deadline for releasing resources.

This lesson explains phantom reachability, `ReferenceQueue`, how to use `Cleaner`, how to avoid unintentionally keeping the referent alive, the role of `Reference.reachabilityFence()`, and common limitations and design mistakes when using fallback cleanup.

## 1. Why Is GC Not Enough to Manage Every Resource?

GC determines which objects remain reachable from GC roots and reclaims the heap space of unreachable objects. However, a Java object can own a resource whose lifecycle is not managed by the Java heap:

- A file descriptor of an open file.
- A socket or native handle from a network library.
- Native memory allocated via JNI.
- A handle to a device, driver, or native library.
- Operating system resources that are bounded in count or require explicit closing.

Example:

~~~java
FileInputStream input = new FileInputStream("data.bin");
// Read data...
input = null;
~~~

Setting `input = null` only removes a reference at that spot. It does not close the file descriptor immediately. GC may reclaim the object later, at a non-deterministic time. If the application continuously opens files without closing them, the process can exhaust file descriptors before GC processes those objects.

With native memory, the risk can be even greater: the Java heap still has plenty of room, yet the process has exhausted native memory or hit the container's RAM limit.

## 2. Deterministic Cleanup Is the Primary Mechanism

Resource owners should provide a `close()` method via `AutoCloseable` or `Closeable`. Callers proactively determine when resource usage ends.

~~~java
try (InputStream input = Files.newInputStream(path)) {
    byte[] buffer = new byte[8192];
    int read;
    while ((read = input.read(buffer)) >= 0) {
        process(buffer, read);
    }
}
~~~

Upon exiting the `try` block, whether normally or via an exception, Java automatically invokes `close()` on the resource. With multiple resources, they are closed in the reverse order of declaration.

A class managing a native resource should be able to implement `AutoCloseable`:

~~~java
public final class NativeSession implements AutoCloseable {
    private long handle;

    public NativeSession() {
        handle = openNativeSession();
    }

    @Override
    public synchronized void close() {
        if (handle != 0) {
            closeNativeSession(handle);
            handle = 0;
        }
    }

    private static native long openNativeSession();
    private static native void closeNativeSession(long handle);
}
~~~

This example illustrates simple ownership. Production code also needs to handle native close failures, concurrent usage rules, and closed state. The key point is that callers can close the resource at the right time:

~~~java
try (NativeSession session = new NativeSession()) {
    performWork(session);
}
~~~

### 2.1. Why Is Fallback Cleanup Needed?

In large codebases, callers may forget to call `close()`, exception paths may skip cleanup, or legacy APIs may not be used according to contract. `Cleaner`/phantom references can provide a final layer of defense to reduce the risk of leaking native resources.

Fallback cleanup is only a safety net:

- It depends on GC and reference processing.
- Execution timing is non-deterministic.
- It might not run before the process terminates.
- It cannot replace an explicit resource-closing contract.

## 3. Reachability and Phantom Reachability

Java distinguishes object reachability levels. At a high level:

- **Strongly reachable:** reachable from GC roots via strong references.
- **Softly reachable:** no longer strongly reachable, but still held by a soft reference.
- **Weakly reachable:** no longer strongly/softly reachable, but held by a weak reference.
- **Phantom reachable:** has reached the phantom-reachable state and is tracked by a phantom reference.
- **Unreachable:** no reference path keeps the object alive under the relevant reachability levels.

`PhantomReference` is designed to notify about an object's lifecycle after the referent is no longer used according to reachability rules. Unlike `WeakReference`, a phantom reference does not expose the referent for the application to retrieve. `get()` returns `null`; the goal is to receive notifications via a `ReferenceQueue` and process separately stored cleanup metadata.

~~~mermaid
flowchart TD
    A["Object is strongly reachable"] --> B["No strong references remain"]
    B --> C["Soft / weak reference processing"]
    C --> D["Phantom-reachable state"]
    D --> E["PhantomReference may be enqueued"]
    E --> F["Consumer polls/removes from ReferenceQueue"]
    F --> G["Clean up off-heap resource"]
~~~

This diagram shows the conceptual flow. When a reference is processed and enqueued depends on the collector and reference processing; do not interpret it as a schedule with deadlines.

### 3.1. PhantomReference Does Not Allow Recovering the Referent

Example:

~~~java
ReferenceQueue<MyResource> queue = new ReferenceQueue<>();
PhantomReference<MyResource> reference =
    new PhantomReference<>(resource, queue);

MyResource value = reference.get(); // null
~~~

Applications do not use a phantom reference to retrieve the object. Instead, they retain the reference object and wait for it to be enqueued. Once notified, the application uses separate metadata associated with the reference to release off-heap resources.

### 3.2. The Reference Object Itself Must Also Be Kept Alive

If implementing cleanup manually with `PhantomReference`, you must keep a strong reference to the `PhantomReference` object itself until processing completes. If the reference wrapper is GC'd first, the application loses the object to dequeue and any cleanup metadata attached to it.

A registry such as `Set<CleanupReference>` is commonly used to retain the wrappers. The registry should hold only the wrappers and cleanup metadata; it must never accidentally retain the referent.

## 4. How Does ReferenceQueue Work?

`ReferenceQueue` is a queue into which the JVM can enqueue a reference object when its referent reaches the corresponding reference-processing state. The application can:

- Call `poll()` for a non-blocking check of the queue.
- Call `remove()` to block waiting for a reference to be enqueued.
- Call `remove(timeout)` to wait up to a specified duration.

A dedicated thread typically pulls references from the queue and performs cleanup:

~~~java
Reference<? extends ResourceOwner> reference = queue.remove();
// Look up cleanup metadata associated with the reference.
// Release native handle or off-heap resource.
~~~

`ReferenceQueue` does not itself free file descriptors or native memory. It only delivers reference-processing notifications to the application. Application code must store cleanup metadata somewhere that does not keep the referent alive.

### 4.1. Manual Processing Flow

~~~mermaid
sequenceDiagram
    participant GC as JVM reference processing
    participant Q as ReferenceQueue
    participant C as Cleanup thread
    participant N as Native resource
    GC->>Q: Enqueue PhantomReference
    C->>Q: remove()
    Q-->>C: Return reference wrapper
    C->>N: Release handle from separate metadata
    C->>C: Remove wrapper from registry and clear()
~~~

The cleanup thread must handle exceptions, interruption, and shutdown according to application design. An error in the consumer must not disable processing of remaining references.

## 5. Implementing Cleanup Manually with PhantomReference

A conceptual implementation has three components:

1. An owner object representing the resource.
2. A phantom reference holding cleanup metadata without retaining the owner.
3. A registry and worker thread holding wrappers, awaiting the queue, and invoking cleanup.

Abbreviated example:

~~~java
final class CleanupReference extends PhantomReference<ResourceOwner> {
    private final AtomicLong handle;

    CleanupReference(
            ResourceOwner referent,
            ReferenceQueue<? super ResourceOwner> queue,
            long handle) {
        super(referent, queue);
        this.handle = new AtomicLong(handle);
    }

    void release() {
        long value = handle.getAndSet(0);
        if (value != 0) {
            NativeApi.free(value);
        }
    }
}
~~~

`CleanupReference` holds only the handle, not `ResourceOwner`. `AtomicLong.getAndSet(0)` helps ensure multiple concurrent cleanup paths do not free the same handle twice.

The registry can use a concurrent set:

~~~java
Set<CleanupReference> references =
    ConcurrentHashMap.newKeySet();
ReferenceQueue<ResourceOwner> queue = new ReferenceQueue<>();
~~~

When creating an owner, create the wrapper and add it to the registry:

~~~java
ResourceOwner owner = new ResourceOwner(handle);
CleanupReference reference =
    new CleanupReference(owner, queue, handle);
references.add(reference);
~~~

The worker dequeues references and cleans up:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    try {
        CleanupReference reference =
            (CleanupReference) queue.remove();
        try {
            reference.release();
        } finally {
            references.remove(reference);
            reference.clear();
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
    }
}
~~~

This is a skeleton to explain the protocol, not a complete production library. Real code must manage worker lifecycle, native free failures, registration failures, explicit close, shutdown, and safely removing wrappers from the registry.

### 5.1. Explicit Close and Queue Cleanup Must Share State

If the owner closes the resource before the phantom reference is enqueued, the registry should remove the wrapper or allow the worker to receive it later without freeing it again. An atomic state such as `AtomicLong` can make `release` idempotent:

~~~java
void release() {
    long value = handle.getAndSet(0);
    if (value != 0) {
        NativeApi.free(value);
    }
}
~~~

The owner calls the same `release()` on close; the worker also calls it upon dequeuing the reference. Only one side obtains a non-zero handle. However, preventing use-after-free still requires synchronization between operations using the handle and closing; atomic get-and-set only prevents double-free and does not by itself protect an in-flight native call.

## 6. Cleaner Is a Higher-Level API

Since Java 9, `java.lang.ref.Cleaner` provides an API to manage fallback cleanup without manually building a `ReferenceQueue`, registry, and worker thread.

Components:

- `Cleaner`: manages cleaning actions.
- `Cleaner.Cleanable`: handle representing a registered cleanup.
- Cleaning action: a `Runnable` invoked when cleanup is triggered.

Basic example:

~~~java
private static final Cleaner CLEANER = Cleaner.create();

private static final class CleanupState implements Runnable {
    private final AtomicLong handle;

    CleanupState(long handle) {
        this.handle = new AtomicLong(handle);
    }

    @Override
    public void run() {
        long value = handle.getAndSet(0);
        if (value != 0) {
            NativeApi.free(value);
        }
    }
}
~~~

The owner registers the action:

~~~java
public final class NativeResource implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    private final CleanupState state;
    private final Cleaner.Cleanable cleanable;

    public NativeResource(long handle) {
        state = new CleanupState(handle);
        cleanable = CLEANER.register(this, state);
    }

    @Override
    public void close() {
        cleanable.clean();
    }

}
~~~

In this illustrative code, `CleanupState` is a static nested class and holds no reference to `NativeResource`. The goal is for the cleaning action to hold only the data necessary to release the resource.

### 6.1. clean() Can Be Called Explicitly

`Cleanable.clean()` runs the cleaning action if it has not yet run. If the action has already executed, subsequent calls do not run it again. Therefore, the owner can call `cleanable.clean()` from `close()` for immediate cleanup, while `Cleaner` remains a fallback if callers forget to close.

Combined usage:

~~~java
try (NativeResource resource = new NativeResource(handle)) {
    resource.performOperation();
}
~~~

When the try block ends, `close()` calls `clean()`; the action runs immediately on the explicit close path. If the caller forgets to close, `Cleaner` can run the action after the owner reaches phantom reachability and the runtime processes the reference.

### 6.2. Cleaner Is Not a Deadline-Guaranteed Resource Manager

`Cleaner` relies on reference processing and GC. If the object remains reachable, the action does not run. If GC does not run or the process exits before the action is processed, fallback cleanup may never happen.

Do not rely on `Cleaner` to:

- Close files immediately when variables go out of scope.
- Release sockets before a deadline.
- Guarantee native memory is returned within a specific time window.
- Perform transactions or flush data requiring reliability.
- Replace `try-with-resources`.

## 7. The Cleaning Action Must Never Retain the Referent

This is the most common mistake when using `Cleaner`:

~~~java
class BadResource {
    private final Cleaner.Cleanable cleanable;

    BadResource() {
        cleanable = CLEANER.register(this, () -> closeNativeResource());
    }

    private void closeNativeResource() {
        // Releases the resource via this.
    }
}
~~~

A lambda or method reference can capture `this`. When `Cleaner` holds the cleaning action, the action retains the owner; the owner therefore stays reachable and never reaches the state where `Cleaner` triggers the action. The result is that the resource is kept alive by the very action registered to release it.

Separate cleanup state from the owner:

~~~java
private static final class CleanupState implements Runnable {
    private final AtomicLong handle;

    CleanupState(long handle) {
        this.handle = new AtomicLong(handle);
    }

    @Override
    public void run() {
        long value = handle.getAndSet(0);
        if (value != 0) {
            NativeApi.free(value);
        }
    }
}
~~~

Registration:

~~~java
CleanupState state = new CleanupState(handle);
Cleaner.Cleanable cleanable = CLEANER.register(this, state);
~~~

A static nested class has no implicit reference to the outer instance. Inspect the entire object graph of the cleaning action: the state must not retain the owner directly or indirectly through callbacks, listeners, lambdas, inner classes, or other registries.

### 7.1. Non-Static Inner Classes Can Also Capture the Owner

~~~java
class Resource {
    class Cleanup implements Runnable {
        @Override
        public void run() {
            releaseNativeHandle();
        }
    }
}
~~~

A non-static inner class holds an implicit reference to the `Resource` instance. Using `new Cleanup()` as the cleaning action can unintentionally retain the owner via `Cleaner`. Use a static nested class or standalone class and pass in only the required cleanup data.

## 8. Cleaner Actions Should Be Short, Safe, and Idempotent

Cleaning actions typically run on a thread managed by `Cleaner` or on the thread calling `Cleanable.clean()`. Never assume the action runs on the owner's thread or has the same thread-local/context.

A good action should be:

- **Idempotent:** calling it multiple times never frees twice.
- **Short:** completes quickly so it does not stall the cleanup queue.
- **Non-blocking for long periods:** avoid waiting on networks, long locks, or unbounded retries.
- **Independent of the owner:** uses only standalone state.
- **Exception-safe:** handles native cleanup errors according to a clear policy.
- **Free of business work:** do not emit events, commit transactions, or write data requiring guarantees.

`Cleaner` is not the right place to run a complex workflow. If cleanup can fail and needs retries, auditing, or completion confirmation, use an explicit lifecycle manager instead of relying on GC.

### 8.1. Avoid Lock Ordering Issues and Deadlocks

Cleaning actions can run concurrently with application threads. If an action acquires a lock that the application holds while waiting on another operation, it can cause a deadlock or stall the `Cleaner` thread. A blocked `Cleaner` thread can delay cleanup for many other resources.

Design actions to be self-contained, minimally synchronized, and never call back into the owner. If a lock must protect native state, define strict lock ordering and ensure the action never depends on locks held by the owner while waiting on cleanup.

### 8.2. Exceptions in Actions

`Cleaner` handles exceptions thrown by cleaning actions according to its API contract; do not expect exceptions to propagate back to the thread that created the owner when the action runs asynchronously. If close errors must be reported to callers, perform explicit cleanup in `close()` and propagate exceptions per the `AutoCloseable` contract.

## 9. ReachabilityFence and Premature Cleanup

The JIT compiler may determine an object is no longer needed before the method finishes according to source lexical scope. This can allow the object to become eligible for cleanup while a native operation is still using the handle associated with that object.

`Reference.reachabilityFence(obj)` guarantees the object remains strongly reachable at least up to the point of the fence call. This API is useful when an object manages a native resource and an in-progress native operation requires the handle.

Example:

~~~java
final class NativeBuffer implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    private final State state;
    private final Cleaner.Cleanable cleanable;

    NativeBuffer(long size) {
        state = new State(NativeApi.allocate(size));
        cleanable = CLEANER.register(this, state);
    }

    void use() {
        long handle = state.handle();
        if (handle == 0) {
            throw new IllegalStateException("Buffer is closed");
        }
        try {
            NativeApi.use(handle);
        } finally {
            Reference.reachabilityFence(this);
        }
    }

    @Override
    public void close() {
        cleanable.clean();
    }

    private static final class State implements Runnable {
        private final AtomicLong handle;

        State(long handle) {
            this.handle = new AtomicLong(handle);
        }

        long handle() {
            return handle.get();
        }

        @Override
        public void run() {
            long value = handle.getAndSet(0);
            if (value != 0) {
                NativeApi.free(value);
            }
        }
    }
}
~~~

In the example, the fence keeps the owner alive until after the native call finishes, preventing `Cleaner` from running the action prematurely just because the JIT considers the owner unused. Production code must still define rules when `close()` is called concurrently with `use()`; `reachabilityFence` does not by itself resolve races between explicit close and native operations.

### 9.1. A Fence Is Not a Lock

`Reference.reachabilityFence(this)` only controls reachability up to an execution point. It does not:

- Provide mutual exclusion.
- Make fields volatile.
- Make native handles atomic.
- Prevent another thread from calling `close()` concurrently.
- Guarantee native operations will not hit use-after-free if the lifecycle protocol is broken.

If the API allows concurrent close and use, you need locks, reference counting, a state machine, or an appropriate native handle ownership mechanism.

## 10. Designing a Safer Owner with Cleaner

A more complete pattern separates the owner, cleanup state, and concurrency policy:

~~~java
public final class NativeBuffer implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    private final Object lifecycleLock = new Object();
    private final State state;
    private final Cleaner.Cleanable cleanable;

    public NativeBuffer(long size) {
        long handle = NativeApi.allocate(size);
        if (handle == 0) {
            throw new OutOfMemoryError("Native allocation failed");
        }
        state = new State(handle);
        cleanable = CLEANER.register(this, state);
    }

    public void use() {
        synchronized (lifecycleLock) {
            long handle = state.handle();
            if (handle == 0) {
                throw new IllegalStateException("Buffer is closed");
            }
            try {
                NativeApi.use(handle);
            } finally {
                Reference.reachabilityFence(this);
            }
        }
    }

    @Override
    public void close() {
        synchronized (lifecycleLock) {
            cleanable.clean();
        }
    }

    private static final class State implements Runnable {
        private final AtomicLong handle;

        State(long handle) {
            this.handle = new AtomicLong(handle);
        }

        long handle() {
            return handle.get();
        }

        @Override
        public void run() {
            long value = handle.getAndSet(0);
            if (value != 0) {
                NativeApi.free(value);
            }
        }
    }
}
~~~

Here:

- `State` is a static nested class and does not retain the owner.
- `AtomicLong` prevents freeing the native handle twice.
- `close()` and `use()` share a lock so explicit close cannot free the handle while a native `use` is running.
- `reachabilityFence(this)` keeps the owner alive through the end of the native operation.
- `Cleanable.clean()` allows explicit cleanup and also serves as a fallback if the owner is forgotten.

This remains an illustrative pattern. A real native API must specify allocation/free errors, handle thread safety, repeated-close behavior, and whether native calls can re-enter Java. Do not copy the pattern verbatim if your resource has different semantics.

## 11. Comparing Cleaner and PhantomReference

| Characteristic | Cleaner | Manual PhantomReference |
|---|---|---|
| API | Available since Java 9 | Available since early Java versions |
| Queue/worker | Managed internally by the API | Built manually by the application |
| Cleanup action | `Runnable` registered with `Cleaner` | Metadata attached to reference wrapper |
| Wrapper registry | Managed by `Cleaner` | Application must retain wrappers |
| Thread lifecycle | `Cleaner` manages cleanup thread | Application manages consumer thread |
| Complexity | Lower | Higher |
| Protocol control | Less customizable | More customizable, easier to get wrong |
| Cleanup timing | Non-deterministic, GC-dependent | Non-deterministic, depends on GC/reference processing |

If you only need a fallback cleanup action for a native resource, `Cleaner` is usually easier to use. Manual `PhantomReference` fits libraries or runtime components needing custom reference-processing control, at the cost of managing wrappers, queues, workers, shutdown, and concurrency.

## 12. Cleaner Does Not Replace Finalization by Becoming Deterministic

Finalization via `finalize()` was historically used for cleanup when objects were GC'd, but it suffered from major problems:

- Non-deterministic execution timing.
- Finalizers could run on a dedicated thread and stall.
- Objects could be resurrected by exposing `this` back to a root.
- Finalization order across objects was unreliable.
- Exceptions and blocking in finalizers made behavior hard to control.
- Finalization complicated GC and added runtime overhead.

Finalization was deprecated for removal in Java 18. Do not design new APIs around `finalize()`.

`Cleaner` was designed as a more structured fallback cleanup mechanism, which does not make it deterministic. It avoids several finalizer pitfalls, yet still depends on GC/reference processing and requires an action independent of the referent.

## 13. Do Not Use SoftReference or WeakReference Instead of Cleanup

`WeakReference` and `SoftReference` serve weak-referencing use cases, not resource-closing APIs:

- Weak references are commonly used in caches/metadata when you do not want the reference to keep the object alive.
- Soft references were historically used for caches reclaimable under memory pressure, though behavior depends on the collector and creates no deadlines.
- Phantom references help observe phantom reachability and clean up off-heap metadata.

Do not use `WeakReference` to wait to close a socket or `SoftReference` to manage native memory. When resource cleanup is required, use explicit close and `Cleaner`/`PhantomReference` as a fallback.

## 14. Timing Limitations of Cleaner

There is no guarantee that `Cleaner` will run right after the owner has no remaining strong references:

1. The JVM may not have run GC yet.
2. The object may still be reachable via a field, static cache, thread-local, or callback.
3. Reference processing may not have reached that phantom reference yet.
4. The `Cleaner` thread may be busy processing another action.
5. A cleanup action may be delayed by locks, native calls, or I/O.
6. The process may exit before the action runs.

Therefore, `Cleaner` is unsuitable for resources that must be released within a strict deadline. If a file descriptor or native memory must be freed right when work finishes, the caller must call `close()`.

### 14.1. The Cleaner Thread Is Not an Application Business Thread

Do not assume a cleaning action has:

- The owner's thread-local context.
- Request context, transaction, or security principal.
- The same thread context class loader as the thread that created the resource.
- Valid access to already-shut-down services.
- Any guaranteed execution order across resources.

Cleaning actions must be independent of application context. If cleanup requires a transaction, network call, or live service container, perform it beforehand in `close()`.

### 14.2. Shutdown and Process Exit

Do not rely on the JVM running every cleaning action during shutdown or process exit. `Cleaner` threads are typically daemon threads; the JVM can exit once all non-daemon threads finish. Resources that must reliably be released should be closed in explicit shutdown lifecycles.

## 15. Cleaner and Native Memory Pressure

An application can have low heap occupancy while RSS or native memory climbs due to:

- Direct/native buffers.
- JNI allocations.
- Native library caches.
- Thread stacks.
- Memory-mapped files.
- Native handles and resource metadata.

If native memory release relies solely on `Cleaner`, GC may not run soon enough while the Java heap lacks pressure. This creates a situation where native memory grows even with plenty of heap headroom.

Resource owner design should include:

- Explicit `close()`.
- Try-with-resources or a lifecycle manager.
- `Cleaner` as fallback.
- Metrics for open resources and native bytes in use.
- Limits/capacity or backpressure for finite resources.

Do not call `System.gc()` to force `Cleaner` to run. GC requests create no cleanup timing guarantees and can cause unexpected pauses and overhead.

## 16. Observation and Diagnostics

`Cleaner`/`PhantomReference` do not always have easy-to-read dedicated metrics in GC logs. Investigation should focus on resource lifecycles and memory usage:

### 16.1. Track Open Resource Counts

Record:

- Open file descriptors or sockets.
- Native handles currently managed by owners.
- Total native bytes allocated and freed.
- Explicit close count.
- Fallback cleanup execution count.
- Native cleanup failure count.

Metrics should be updated inside the cleanup state, avoiding retaining the owner merely to log or emit metrics.

### 16.2. JFR and GC Logs

JFR can help inspect GC cycles, allocations, thread activity, and various runtime events. GC logs indicate whether GC ran and at what frequency. If native resources are only released by `Cleaner` after GC, resource counts may drop long after owners stopped being used.

Capture JFR:

~~~bash
jcmd <pid> JFR.start name=resource-lifecycle settings=profile duration=120s filename=resource-lifecycle.jfr
~~~

GC logging:

~~~bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Not every JDK recording includes specialized events for individual `Cleaner` actions. Add application metrics and cleanup logging when precise visibility is needed.

### 16.3. Native Memory Tracking

With HotSpot, Native Memory Tracking (NMT) can help analyze certain JVM-managed native memory categories:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
jcmd <pid> VM.native_memory summary
~~~

NMT does not necessarily cover every allocation made by external native libraries outside the JVM. To measure native memory managed by custom libraries, use appropriate instrumentation or OS tools.

## 17. Common Implementation Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Cleaning action captures `this` | Owner never becomes phantom reachable | Use independent static state |
| Non-static inner cleanup class | Retains owner via implicit reference | Use a static nested class |
| Not retaining `PhantomReference` wrappers | Metadata/reference lost before queue processing | Keep wrappers in a registry |
| Non-idempotent cleanup | Double-free or multiple closes | Atomic state/closed flag |
| Long-blocking cleanup action | Delays other actions | Keep actions short, avoid unnecessary I/O |
| Cleanup action calls back into owner | Retention cycle or lifecycle bugs | Use only independent cleanup state |
| Assuming `Cleaner` runs immediately | Exhausts FDs/native memory before GC handles it | Close explicitly |
| Using `Cleaner` for transaction cleanup | No commit/rollback or flush guarantees | Use lifecycle/transaction APIs |
| Not synchronizing `use` with `close` | Native use-after-free | Lock/state machine/reference counting |
| Calling `System.gc()` to force cleanup | Pauses/overhead, still no deadline | Design deterministic close |
| Not handling shutdown | Leftover resources on process exit | Close within application lifecycle |

## 18. Resource Owner Design Process

When building a class that manages native or OS resources:

1. Identify the exact off-heap resources that require closing.
2. Define the owner and handle ownership rules.
3. Implement `AutoCloseable.close()` and repeated-close rules.
4. Use try-with-resources in callers.
5. If needed, register `Cleaner` as a fallback.
6. Separate cleanup state from the owner so the action does not retain the referent.
7. Keep the action idempotent and short.
8. Handle concurrency between `use` and `close`.
9. Use `Reference.reachabilityFence()` when needed to keep the owner alive through the end of native operations.
10. Monitor resource counts, native memory, and cleanup failures.
11. Test explicit close, exception paths, forgotten close, concurrent close/use, and shutdown.

## 19. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| When GC reclaims an object, the file/socket closes immediately | Off-heap resources require `close`; `Cleaner` is only a fallback with non-deterministic timing |
| `Cleaner` guarantees the action runs right when the object leaves scope | Exiting scope does not mean the object is unreachable; GC/reference processing has no deadline |
| `PhantomReference` lets you recover the referent | Phantom references do not expose the referent; use the queue and separate metadata |
| `ReferenceQueue` automatically releases resources | The queue only delivers reference wrappers to a consumer |
| A `Cleaner` action can call instance methods on the owner | An action capturing the owner keeps it alive and prevents cleanup |
| `AtomicBoolean`/`AtomicLong` alone solves every race | Preventing double cleanup does not protect native `use` concurrent with `close` |
| `Cleaner` always runs during JVM shutdown | There is no guarantee all actions finish before process exit |
| `System.gc()` forces `Cleaner` to run on time | A GC request creates no deadline and is not a cleanup API |
| `PhantomReference` and `Cleaner` have deterministic cleanup timing | Both depend on GC and reference processing |
| Finalizers are the best fallback option | Finalization is deprecated for removal; use explicit close and `Cleaner` fallback |
| `reachabilityFence` is a lock | A fence only keeps an object reachable to a point; it provides no mutual exclusion |
| A small heap means native memory cannot be exhausted | Native resources can run out even when Java heap has plenty of space |

## Key Takeaways

Close resources deterministically using `AutoCloseable`, `close()`, and `try-with-resources`. `Cleaner` and `PhantomReference` are only fallback mechanisms for when callers forget cleanup; they depend on GC and reference processing, so they offer no guarantee on execution timing or completion before process exit.

With `Cleaner`, the cleaning action must be independent of the referent, short, idempotent, and must not retain the owner via lambdas, callbacks, or inner classes. With manual `PhantomReference`, you must retain wrappers in a registry, process the `ReferenceQueue`, and manage the worker and its lifecycle. Use `Reference.reachabilityFence()` when needed to keep the owner alive until a native operation completes, remembering that a fence does not replace locks and does not prevent concurrent explicit close. Resources that must be released on time must be closed explicitly; fallback cleanup is not a primary lifecycle contract.
