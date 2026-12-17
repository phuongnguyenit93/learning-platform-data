# Cleaner, Reference Queues, and the Limits of Fallback Cleanup

## 1. The Problem Cleaner Solves

Java has a garbage collector (GC) to reclaim heap objects that are no longer strongly referenced. However, many Java objects are merely wrappers for resources residing off-heap: native memory addresses, system library handles, direct memory regions, or resources requiring a specific release API. Reclaiming the wrapper does not mean the external resource is released on time.

For example, a Java class managing native memory might only hold a pointer as a `long`. When the wrapper is no longer used, GC can reclaim the Java object but cannot automatically know which native function to call to free that pointer. If the program forgets to call `close()`, the native memory can remain allocated and increase process memory usage.

`Cleaner` and `ReferenceQueue` provide a mechanism to detect that an object has become inaccessible according to JVM reachability rules, and then run or signal a fallback cleanup action. They are useful when you want a safety net for cases where callers forget to close a resource. They do not provide deterministic reclamation timing and do not replace explicit lifecycle management.

For finite resources such as file descriptors, sockets, connections, locks, or large native memory allocations, applications still need to close resources immediately when usage ends. The primary contract should be `AutoCloseable`/`Closeable` combined with `try-with-resources`; `Cleaner` is only a fallback when the explicit closing path is missed.

## 2. Reachability and Reference Processing

GC does not reclaim objects based solely on whether the application still wants to use them. The JVM determines whether an object is reachable from GC roots through reference types and reachability relationships.

Commonly referenced reachability levels:

- **Strong reference:** ordinary references. As long as an object is held by a strong reference path from a GC root, the object is not eligible for reclamation.
- **Soft reference:** may be processed when the JVM needs memory. Reclamation policy depends on the JVM and memory pressure, so it is not a reliable bounded-capacity caching mechanism.
- **Weak reference:** does not keep an object alive against GC. Commonly used in structures like weak maps or registries that do not want to keep a subject alive merely because the registry holds a reference.
- **Phantom reference:** used to detect when an object has reached phantom-reachable state and coordinate subsequent cleanup. `PhantomReference.get()` always returns `null`, so handler code cannot retrieve the referent from the queue.

Reference processing is the JVM's process of detecting and handling reference objects by reachability state. `ReferenceQueue` is a queue into which the JVM places reference objects when their corresponding enqueue conditions occur. The queue does not execute cleanup itself; the application must have a component that takes references out and processes associated state.

With `PhantomReference`, the referent cannot be retrieved for continued use. The reference object is enqueued when the referent becomes phantom reachable under JVM rules. This lets the application keep an independent piece of state alongside the reference object to perform resource release without keeping the referent itself alive.

### 2.1. ReferenceQueue Is Not a Timer

`ReferenceQueue` only notifies when the JVM processes a reference and enqueues it. It knows nothing about deadlines, does not guarantee a maximum interval from when an object loses reachability to when cleanup runs, and does not guarantee cleanup finishes before the process exits.

Commonly used methods:

| Method | Behavior |
|---|---|
| `poll()` | Retrieves an enqueued reference if available; returns `null` if the queue is empty |
| `remove()` | Waits until a reference is enqueued and returns it |
| `remove(timeout)` | Waits up to the specified duration; returns `null` if time expires with no reference |

If using `remove()` in a worker, establish a policy to stop the worker on application shutdown. Interrupts or a dedicated stop signal can be used, but `InterruptedException` must be handled properly. Do not leave a thread waiting on a queue indefinitely and holding other resources after the application has stopped.

## 3. Using PhantomReference and ReferenceQueue Manually

One implementation approach is subclassing `PhantomReference` to hold cleanup data independent of the tracked object. The example below illustrates managing a native handle:

```java
import java.lang.ref.PhantomReference;
import java.lang.ref.ReferenceQueue;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

final class NativeResourceRef extends PhantomReference<NativeResource> {
    private final long nativeHandle;

    NativeResourceRef(
            NativeResource referent,
            ReferenceQueue<? super NativeResource> queue,
            long nativeHandle) {
        super(referent, queue);
        this.nativeHandle = nativeHandle;
    }

    long nativeHandle() {
        return nativeHandle;
    }
}

final class NativeResourceReaper {
    private final ReferenceQueue<NativeResource> queue = new ReferenceQueue<>();
    private final Set<NativeResourceRef> references =
            ConcurrentHashMap.newKeySet();

    void track(NativeResource resource, long handle) {
        NativeResourceRef ref = new NativeResourceRef(resource, queue, handle);
        references.add(ref); // Keeps the reference object alive until processed.
    }

    void reapLoop() throws InterruptedException {
        while (!Thread.currentThread().isInterrupted()) {
            NativeResourceRef ref =
                    (NativeResourceRef) queue.remove();
            try {
                NativeApi.release(ref.nativeHandle());
            } catch (RuntimeException cleanupFailure) {
                reportCleanupFailure(ref.nativeHandle(), cleanupFailure);
            } finally {
                references.remove(ref);
                ref.clear();
            }
        }
    }
}
```

In this example, `NativeResourceRef` holds a `long` representing the handle to release. It holds no strong reference to `NativeResource`. The `references` set keeps phantom reference objects alive until they are pulled from the queue; without retaining the reference objects, the reference objects themselves could be garbage-collected before the application processes them.

This snippet illustrates structure only. A production implementation must add safe registration and deregistration when callers close explicitly, a reaper shutdown mechanism, handling for cleanup errors that may retry or require intervention, and guarantees that each handle is released only once. If cleanup fails and the reference is removed from the set as above, the application loses the chance to retry; therefore have a policy to store errors or place incomplete cleanups on a dedicated retry queue.

### 3.1. Do Not Retain the Referent in the Reference Object

The most serious mistake when writing phantom references manually is storing the referent or an object with a strong reference path back to the referent. For example, if `NativeResourceRef` holds `NativeResource owner`, or holds a callback lambda capturing `this`, then the reference object can keep the owner alive. In that case, the owner never becomes phantom reachable and cleanup never triggers.

Retain only the minimum data needed for cleanup, such as:

- Native handle or resource ID.
- An independent state holding the release right.
- Diagnostic details that do not point back to the wrapper.

Do not retain streams, clients, wrappers, or callbacks if those objects in turn keep the referent alive. Inspect the entire reference graph, not merely direct field types.

## 4. The Cleaner API Since Java 9

`java.lang.ref.Cleaner` was introduced in Java 9 to provide a fallback cleanup mechanism based on phantom reachability without forcing applications to manage an entire `ReferenceQueue` and reference-processing worker themselves.

Basic workflow:

1. Create or share a `Cleaner`.
2. Register an object with a cleanup `Runnable` via `cleaner.register(object, action)`.
3. Retain the returned `Cleanable` so the caller can trigger cleanup explicitly.
4. When the caller invokes `cleanable.clean()`, the action executes at most once and the registration is removed.
5. If the caller forgets to call `clean()`, Cleaner may run the action once the object becomes phantom reachable and is processed by the JVM.

Example of a wrapper managing a native handle:

```java
import java.lang.ref.Cleaner;
import java.util.concurrent.atomic.AtomicLong;

final class NativeBuffer implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    // State must be independent of NativeBuffer and hold no reference to owner.
    private static final class Releaser implements Runnable {
        private final AtomicLong handle;

        Releaser(long handle) {
            this.handle = new AtomicLong(handle);
        }

        long currentHandle() {
            return handle.get();
        }

        @Override
        public void run() {
            long value = handle.getAndSet(0L);
            if (value != 0L) {
                NativeApi.release(value);
            }
        }
    }

    private final Releaser releaser;
    private final Cleaner.Cleanable cleanable;

    NativeBuffer(long nativeHandle) {
        if (nativeHandle == 0L) {
            throw new IllegalArgumentException("Invalid native handle");
        }

        this.releaser = new Releaser(nativeHandle);
        this.cleanable = CLEANER.register(this, releaser);
    }

    @Override
    public void close() {
        // Explicit cleanup immediately on calling thread; also cancels fallback registration.
        cleanable.clean();
    }
}
```

`Releaser` is a `static` nested class holding only the `AtomicLong` containing the handle. It does not hold `NativeBuffer`, has no owner field, and does not invoke instance methods on the wrapper. `getAndSet(0L)` ensures competing cleanup call paths do not both release the same handle: only one gets a non-zero value.

The example assumes `NativeApi.release()` is an appropriate release operation that throws no errors. In real code, the action must handle errors per the library's contract, record outcomes, and avoid crashing the Cleaner thread. `AtomicLong` prevents duplicate release, but does not by itself protect a native operation running concurrently with `close()`; the wrapper must synchronize handle usage with closing, such as via locks or appropriate reference counting.

### 4.1. Why Must the Action Not Retain the Owner?

The following snippet is incorrect regarding reachability:

```java
final class BrokenResource {
    private static final Cleaner CLEANER = Cleaner.create();
    private final Cleaner.Cleanable cleanable;

    BrokenResource(long handle) {
        // Lambda references this, so the action keeps owner alive.
        this.cleanable = CLEANER.register(this, () -> release(handle, this));
    }
}
```

The action holds a reference to `this`, directly or indirectly. Cleaner retains the action awaiting cleanup, and the action retains the object needing reclamation; this strong reference cycle prevents phantom reachability from occurring.

Similar bugs can arise when using non-static inner classes, method references like `this::release`, callbacks capturing the owner, or a state object with a field pointing back to the wrapper. Use a static nested class or an independent state object containing only the handle and necessary data.

### 4.2. Sharing a Cleaner

Usually, create one shared `Cleaner` at the class or subsystem level rather than creating a Cleaner per object. Each Cleaner has its own processing mechanism; creating them repeatedly increases thread counts and unnecessary overhead.

`Cleaner.create()` creates a Cleaner with a dedicated cleanup service thread. The Cleaner thread is a daemon thread, so it does not keep the JVM alive solely waiting for cleanup. That also means the JVM can exit before a fallback action finishes executing. If thread control is needed, use the overload accepting a `ThreadFactory`, but the factory must obey Cleaner's contract and must not create threads that unintentionally keep the JVM alive.

The Cleaner must be kept reachable for as long as registrations need processing. A shared static final Cleaner usually fits the subsystem lifecycle. Do not create a local Cleaner and let it lose reachability while still expecting actions to always execute.

## 5. Combining Explicit Close with Cleaner

A sound design has two release paths sharing a single idempotent cleanup state:

- Primary path: the caller invokes `close()` inside `try-with-resources` when work finishes.
- Fallback path: Cleaner invokes the action if the wrapper is abandoned and later becomes phantom reachable.

Usage example:

```java
try (NativeBuffer buffer = new NativeBuffer(allocateNativeMemory())) {
    process(buffer);
}
```

When exiting the block, `close()` runs even if `process()` throws an exception. `close()` invokes `cleanable.clean()`, so the action runs on the calling thread and the Cleaner registration is removed. If the caller forgets to close the object, Cleaner can only clean up after the object becomes unreachable and the JVM processes references.

For a resource with multiple owners, determine who is responsible for closing and when ownership transfers. Do not let multiple independent wrappers register actions to release the same handle without coordination; otherwise, two actions might free the same resource.

### 5.1. Idempotency and Races Between Close and Cleaner

`close()` can be called multiple times, or can run concurrently right as Cleaner starts the action. The action must be safe under repeated invocation. An atomic state such as `AtomicLong.getAndSet(0)` or `AtomicBoolean.compareAndSet(false, true)` ensures only one path claims the right to release.

However, idempotency only solves duplicate release. It does not solve all races between operations using the resource and closing. For instance, thread A reads the native handle and prepares to call a native function; thread B closes the buffer and frees the handle before thread A enters the native call. Thread A can still use an already-freed handle.

If the API allows concurrent usage, the wrapper needs a clear synchronization rule: locking throughout the usage operation, reference counting for active borrows, or a state machine blocking close until no operations remain. Do not rely solely on `AtomicLong` to guarantee lifecycle safety.

### 5.2. Reference.reachabilityFence for Native Access

In some native wrappers, the JIT compiler may determine an object is no longer used after its last field read, even while the corresponding native call is still executing. Cleaner might then treat the wrapper as phantom reachable earlier than expected if no measure preserves reachability.

`Reference.reachabilityFence(object)` guarantees the object remains considered strongly reachable up to the fence call site. It can be used in `finally` after native operations:

```java
import java.lang.ref.Reference;

void readNativeData() {
    try {
        NativeApi.read(releaser.currentHandle());
    } finally {
        Reference.reachabilityFence(this);
    }
}
```

The fence must be placed after the last operation requiring the wrapper to remain alive. It protects against premature fallback cleanup caused by reachability optimizations; it does not prevent another thread from calling explicit `close()` concurrently. Synchronization between operations and close must still be designed separately.

## 6. Limits of Cleaner and ReferenceQueue

Cleaner is a fallback mechanism, not a release-time guarantee. Several limitations must be understood.

### 6.1. No Execution Timing Guarantee

An object becoming unreachable does not mean the action runs immediately. The JVM may not have run GC yet, may not have processed references yet, or may not have scheduled the Cleaner thread. Applications must not assume cleanup occurs within a few milliseconds or before the next allocation.

Calling `System.gc()` is only a request for the JVM to consider running GC; it does not guarantee GC occurs nor does it guarantee Cleaner actions finish before the next call executes. Therefore, do not use `System.gc()` as an API to close files, sockets, or release native memory on schedule.

### 6.2. No Guarantee of Running Before JVM Exit

The Cleaner thread is a daemon. When remaining non-daemon threads finish, the JVM may shut down without waiting for all Cleaner actions to complete. Custom `ReferenceQueue` workers may also fail to process if the process is killed, the container is OOM-killed, or the machine stops abruptly.

If resources must be reliably reclaimed when the application stops, close them explicitly during lifecycle shutdown. For remote resources, use leases, TTLs, or reconciliation mechanisms on the owning system to clean up remnants after a process disappears.

### 6.3. Actions Can Delay Other Cleanups

Cleaner processes actions on its cleanup thread. If an action blocks for a long time, waits on the network, waits on a lock, performs heavy I/O, or invokes complex callbacks, other actions can be delayed. Actions must be short, non-blocking, and perform only the minimum required release work.

Do not call back into the owner, do not wait on application threads in ways that could deadlock, and do not hold global locks for extended periods. If cleanup requires a complex workflow, design an explicit shutdown protocol for that resource; Cleaner is not a place to orchestrate asynchronous workflows.

### 6.4. Actions Must Not Depend on Lost Object State

When a Cleaner action runs, the wrapper is already unreachable per reference-processing rules. You cannot rely on reading wrapper fields to look up handles or configuration. All required information must be copied into an independent state object right at registration time.

Actions also must not attempt to resurrect the object, reinsert the referent into a live structure, or create a new strong reference path to the owner. The goal is releasing the resource tied to the wrapper, not reviving the wrapper.

### 6.5. Cleanup Can Fail

A native release function can return an error, a driver can fail, or an external system can stop responding. Reference queues do not automatically retry actions. With Cleaner, the action is designed as a one-shot cleanup attempt; the application must determine how to record errors and whether an independent reconciliation mechanism is needed.

If the resource can be safely re-released, error state can be handed off to a retry/reconciliation worker with its own lifecycle. If it is impossible to tell whether the release succeeded, avoid blind retries causing double free. For native memory, the release API contract must clarify idempotency and error handling.

## 7. Comparing Reclamation Mechanisms

| Mechanism | Timing | Suitable Purpose | Main Limitations |
|---|---|---|---|
| `try-with-resources` / `close()` | Controlled by program at scope exit | Files, streams, sockets, connections, locks, and bounded-lifecycle resources | Caller must honor closing contract |
| `Cleaner` | When object is phantom reachable and JVM runs cleanup; or on explicit `clean()` | Fallback cleanup for native resource wrappers | Non-deterministic timing, not guaranteed before JVM shutdown |
| `PhantomReference` + `ReferenceQueue` | When JVM enqueues an eligible reference | Tracking reachability and building custom cleanup mechanisms | Must manage reference objects, workers, errors, and shutdown manually |
| `WeakReference` | When object is no longer strongly held | Registries/caches that do not want to keep subjects alive | Not a controlled resource-release mechanism |
| `finalize()` | Per legacy JVM finalization mechanism | Should not be used in new designs | Non-deterministic, unpredictable, can retain objects long, and deprecated for removal |

Do not pick Cleaner just because it can run automatically. Choose based on the lifecycle contract: if the resource must be closed before a method returns or before a request ends, use `close()`; if only a safety net is needed when callers forget to close a wrapper, Cleaner can supplement it.

## 8. Finalization and Why You Should Not Rely on finalize()

Finalization previously allowed classes to override `finalize()` to perform cleanup when an object was about to be reclaimed. This mechanism had many issues:

- Invocation timing was non-deterministic and could delay memory reclamation.
- Finalizers could resurrect objects by recreating strong references to them.
- Finalization order across objects was unsuitable for managing dependencies.
- Errors inside finalizers were difficult to handle under normal contracts.
- Finalization added overhead and risk to GC.

Finalization has been deprecated for removal in modern Java versions. Do not build new APIs relying on `finalize()`. Use `AutoCloseable`, `try-with-resources`, and Cleaner as a fallback layer if truly needed.

## 9. Choosing the Right Tool by Resource Type

| Resource | Primary Management | Possible Role of Cleaner |
|---|---|---|
| Files and streams | `try-with-resources` | Only fallback in special wrappers; do not use to replace closing files |
| Sockets and connections | `close()` within request/task scope or client lifecycle | Do not rely on Cleaner to return connections to pools or close sockets promptly |
| Connection pools / HTTP clients | Application-level owner closes during shutdown | Cleaner does not replace shared pool lifecycles |
| Thread pools | `shutdown()`, bounded wait, then request termination | Do not use Cleaner to manage thread pools |
| Direct/native memory | Explicit close/release APIs, bounded pools | Can use Cleaner as a safety net for native wrappers |
| Locks and permits | `unlock()` / `release()` in `finally` or scope | Do not use Cleaner as the primary synchronization release mechanism |
| Remote resources | Close/unregister APIs, leases, TTLs, reconciliation | Cleaner can only emit secondary signals; does not guarantee remote operations finish |

For connections taken from a pool, `close()` typically returns the connection to the pool. A wrapper's Cleaner cannot automatically decide which pool that connection belongs to or whether a transaction is still using it if ownership design is unclear. Shared resources must be closed by the component owning their lifecycle.

## 10. Testing and Observing Fallback Cleanup

Do not test Cleaner simply by creating an object, calling `System.gc()`, and waiting a fixed duration. That approach depends on GC and thread scheduling, making it flaky. Separate cleanup logic into a state object that can be tested directly, then test Cleaner integration separately at an appropriate level.

Test cases to include:

1. Calling `close()` once: the resource is released strictly once.
2. Calling `close()` multiple times: no double free.
3. Explicit cleanup running concurrently with fallback cleanup: state allows only one release.
4. Action does not retain referent via fields, lambdas, inner classes, or callbacks.
5. In-flight native operations are protected against premature cleanup via appropriate synchronization or reachability fence.
6. Cleanup errors are recorded and do not lose error details.
7. ReferenceQueue worker stops properly on subsystem shutdown and does not keep the JVM alive unintentionally.
8. Cleaner is not treated as a condition for shutdown completion; the explicit shutdown path still closes all application-owned resources.

Metrics can track registered wrappers, explicit `close()` calls, fallback actions executed, duration from registration to cleanup, cleanup failures, and native resources currently allocated. Avoid using high-cardinality object IDs as metric labels; use resource type or subsystem instead.

Cleanup logs should include resource type, non-sensitive diagnostic codes, and release outcomes. Do not log raw native pointers if doing so could leak internal layout details or be misused as a security identifier.

## 11. Design Checklist

- Does the resource have an explicit `close()`/`release()` API?
- Can callers use `try-with-resources` to close immediately after use?
- Is Cleaner truly necessary as a fallback layer?
- Does the cleanup action retain the referent directly or indirectly?
- Does the state object contain sufficient independent information for cleanup?
- Is the cleanup action idempotent and safe when run concurrently?
- Is there synchronization between resource-using operations and `close()`?
- Do native accesses need `Reference.reachabilityFence()`?
- Is the action short, non-blocking, and handling errors per contract?
- Does the application keep the Cleaner alive as long as registrations exist?
- Does shutdown explicitly close all owned resources?
- Are metrics in place to detect resources cleaned up too late or cleanup failures?

## 12. Conclusion

`ReferenceQueue` lets applications detect when references have been enqueued by the JVM; `PhantomReference` supports tracking phantom reachability without retrieving the referent; `Cleaner` packages this mechanism into a more convenient API to run a fallback cleanup action. Both depend on GC and reference processing, so neither guarantees action timing or completion before JVM termination.

For runtime resources that must be reclaimed on schedule, use `AutoCloseable` and `try-with-resources` or explicit lifecycle shutdown. If adding Cleaner, actions must be independent of the referent, short, idempotent, and concurrency-safe. With those limits understood, Cleaner becomes a useful safety net for native wrappers without obscuring application resource ownership and lifecycles.
