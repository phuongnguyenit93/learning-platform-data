# Strong, Soft, Weak, Phantom References, and ReferenceQueue

The Garbage Collector (GC) does not only care whether an object is directly used by application code. The JVM also provides a reachability model to describe how strongly an object is kept alive through different kinds of references. The four common levels are strong, soft, weak, and phantom reachability. Each level carries a different meaning for when GC is allowed to reclaim the object and how the application is notified that a reference has been processed.

Strong references are the standard way references work in Java. `SoftReference` can keep objects alive longer while memory is sufficient, but GC is allowed to clear them when memory is needed. `WeakReference` does not keep an object alive once it is only weakly reachable. `PhantomReference` is used to receive notifications once an object has become phantom reachable, typically for cleaning up native or off-heap resources. `ReferenceQueue` allows an application to receive reference objects that have been processed by GC or explicitly enqueued.

These mechanisms are useful for caches, registries, object lifecycle tracking, and releasing off-heap resources. However, they do not replace explicit lifecycle management. In particular, do not use `SoftReference` as a strictly bounded cache or rely on GC timing to close files, sockets, or connections.

## Objectives

After this lesson, you will be able to:

- Distinguish strong, soft, weak, and phantom reachability.
- Explain when GC can clear each type of reference.
- Use `SoftReference`, `WeakReference`, and `PhantomReference` appropriately.
- Register references with a `ReferenceQueue` and process the queue using `poll`/`remove`.
- Understand the difference between `clear()`, `enqueue()`, and automatic GC reference processing.
- Identify common pitfalls with `WeakHashMap`, caches, and reference wrappers.
- Explain the role of `Cleaner` and `Reference.reachabilityFence`.
- Investigate reference processing using heap dumps, GC logs, and runtime tools.

## 1. Reachability and GC roots

GC needs to determine which objects can still be used by the program. An object is considered reachable if there is a reference path from a GC root under the JVM's reachability rules.

Common sources acting as GC roots include:

- References from active thread stack frames.
- Static references held by live classes.
- JNI global references or internal handles held by the VM.
- Certain internal JVM and runtime references.

The exact list and representation of GC roots depend on the JVM. What matters is that GC starts from the root set and examines the reference paths capable of keeping objects alive.

Example:

~~~java
Customer customer = new Customer();
customer.setName("An");
~~~

While the `customer` variable in an active stack frame still holds a strong reference to the object, that object is strongly reachable. When the last strong reference disappears and no other strong reachability path remains, the object may transition to a weaker reachability level depending on any remaining reference objects.

### 1.1. Reachability levels

Java defines the main reachability concepts:

| Level | General Meaning |
|---|---|
| Strongly reachable | Can reach the object through normal reference paths from a GC root without passing through a special `Reference` |
| Softly reachable | Not strongly reachable, yet reachable through one or more `SoftReference` instances |
| Weakly reachable | Not strongly or softly reachable, yet reachable through one or more `WeakReference` instances |
| Phantom reachable | Not strongly, softly, or weakly reachable; the object has undergone finalization if applicable and is still tracked by a `PhantomReference` |
| Unreachable | No remaining reachability path considered by GC to keep the object alive |

An object's reachability level is not a fixed property. It can change as the program creates or drops references, as GC processes references, and as objects are retained via new reference paths.

### 1.2. Strong reference is the default

Every normal reference assignment creates a strong reference:

~~~java
Customer first = new Customer();
Customer second = first;
~~~

Both `first` and `second` hold the object via strong references. Clearing one variable does not make the object eligible for reclamation if the other variable or another strong reference path still exists.

Strong reference is not a subclass of `java.lang.ref.Reference`. It is the standard reference behavior in local variables, fields, array elements, and static fields.

## 2. SoftReference

`SoftReference` is a special reference that allows GC to keep an object around longer while memory is not under pressure. When the VM needs memory, GC can clear soft references so the object can be reclaimed if no strong reachability path remains.

`SoftReference` is often mentioned in the context of caches whose data can be reconstructed. However, the decision to clear soft references depends on VM policy and memory pressure; an application cannot mandate a precise clearing time.

### 2.1. Creating and reading a SoftReference

~~~java
import java.lang.ref.SoftReference;

byte[] imageData = loadImageBytes();
SoftReference<byte[]> cachedImage =
        new SoftReference<>(imageData);

imageData = null;

byte[] data = cachedImage.get();
if (data == null) {
    data = loadImageBytes();
}
~~~

`get()` returns the referent if the reference has not been cleared; if cleared, it returns `null`. Because GC may clear the soft reference between uses, application code must always handle `get()` returning `null`.

### 2.2. When does GC clear soft references?

GC is permitted to clear soft references to softly reachable objects when it needs memory. The specification requires the VM to clear all soft references to softly reachable objects before throwing `OutOfMemoryError` due to heap exhaustion. However:

- There is no fixed minimum lifetime controlled by the application.
- There is no guarantee an object will be kept until a specific timestamp.
- Two JVMs or two runs can clear soft references at different times.
- Clearing and enqueuing references do not necessarily happen the moment application code observes memory pressure.

Some JVMs use age- or recency-based policies to decide which soft references to keep. That is an implementation detail, not a portable contract applications should depend on.

### 2.3. Is SoftReference suitable for caches?

`SoftReference` can be useful when the object represents reconstructible data and the application tolerates its disappearance at any time. However, it is not a strictly bounded caching mechanism:

- You cannot control the remaining entry count.
- You cannot control the maximum cache capacity.
- GC may clear many entries simultaneously when memory pressure rises.
- Cache hit rates can fluctuate widely depending on collector and workload.
- Keeping objects until close to OOME can cause the application to suffer heavy GC pressure before data is cleared.

For production caches, it is usually better to use a cache with explicit eviction policies and capacity limits, such as limits by entry count or weight, with TTL/TTI if needed. `SoftReference` cannot replace such policies.

### 2.4. ReferenceQueue with SoftReference

A `SoftReference` can be registered with a `ReferenceQueue` to receive notification when the reference is cleared and enqueued:

~~~java
ReferenceQueue<byte[]> queue = new ReferenceQueue<>();
SoftReference<byte[]> reference =
        new SoftReference<>(loadImageBytes(), queue);
~~~

When the queue receives the reference, the application can remove the corresponding metadata from the cache. The queue receives only the `Reference` object; it does not return the reclaimed referent.

## 3. WeakReference

`WeakReference` does not keep an object alive if the object is only weakly reachable. When GC determines an object is weakly reachable, the associated weak references are cleared under Java's rules, allowing the object to proceed to finalization or reclamation if no other retention path exists.

`WeakReference` is suitable for metadata or registries where the application wants entries to drop automatically once the object is no longer used elsewhere. It is not suitable for retaining data the application needs to be reliably present.

### 3.1. Creating and reading a WeakReference

~~~java
import java.lang.ref.WeakReference;

Session session = new Session();
WeakReference<Session> weakSession =
        new WeakReference<>(session);

Session current = weakSession.get();
if (current != null) {
    current.refresh();
}
~~~

`get()` returns the object if the reference has not been cleared. If GC has cleared the reference or the application explicitly called `clear()`, `get()` returns `null`.

If `get()` returns a non-null object, hold that result in a local strong reference for the duration of use. Do not call `get()` multiple times assuming every call returns the same object:

~~~java
Session current = weakSession.get();
if (current != null) {
    current.refresh();
    current.save();
}
~~~

The code above creates a local strong reference in `current`, preventing the object from disappearing between `refresh()` and `save()`.

### 3.2. WeakReference and WeakHashMap

`WeakHashMap` is a `Map` whose keys are held via weak references. When a key is no longer strongly reachable elsewhere, the corresponding entry can disappear automatically during reference processing.

~~~java
Map<Class<?>, Metadata> metadataByClass =
        new WeakHashMap<>();

metadataByClass.put(pluginClass, metadata);
~~~

This pattern can be useful when storing metadata keyed by `Class` so the map does not keep a class loader or plugin class alive indefinitely.

However, beware: values in `WeakHashMap` are held by strong references. If the value directly or indirectly references the key, the key remains reachable and the entry may not disappear:

~~~java
Map<Object, Object> map = new WeakHashMap<>();
Object key = new Object();
map.put(key, new ValueThatReferences(key));
key = null;
~~~

In this example, the value holds a strong reference to `key`. The reference path `map -> value -> key` keeps `key` alive, so the weak key does not allow the entry to be freed as expected.

### 3.3. Do not use WeakReference for critical data

If an object is held only by a `WeakReference`, GC can clear it as soon as it determines the object is weakly reachable. There is no guarantee the object will survive until the end of the request or the next `get()` call.

Do not use `WeakReference` to:

- Hold business sessions that need to persist.
- Store cache data whose disappearance causes logic errors.
- Replace object lifecycle management or dependency injection.
- Synchronize singleton object creation.

If you need a cache, use a clearly bounded cache. If you need lifecycle management, use strong references and explicit close/destroy APIs.

## 4. PhantomReference

`PhantomReference` is the weakest of the standard reference classes. When the referent becomes phantom reachable, GC can enqueue the `PhantomReference` into its registered `ReferenceQueue`.

Unlike `WeakReference` and `SoftReference`, calling `get()` on a `PhantomReference` always returns `null`. The application cannot retrieve the referent via a phantom reference. Its purpose is to receive notifications about reachability state to perform off-heap cleanup or update related resources.

### 4.1. When does an object become phantom reachable?

An object becomes phantom reachable when it is no longer strongly, softly, or weakly reachable and has completed finalization if applicable. The object has not necessarily been physically reclaimed at that exact moment; a phantom reference lets the runtime signal that the object has reached the appropriate stage for cleanup handling.

Do not rely on finalizers to build new cleanup logic. Finalization is deprecated for removal and suffers from latency, non-determinism, and safety issues. `PhantomReference` or `Cleaner` are alternatives for certain cleanup needs, while explicit `close()` remains the primary choice for resources with well-defined lifecycles.

### 4.2. `get()` always returns `null`

~~~java
ReferenceQueue<NativeResource> queue =
        new ReferenceQueue<>();

NativeResource resource = new NativeResource();
PhantomReference<NativeResource> phantom =
        new PhantomReference<>(resource, queue);

System.out.println(phantom.get()); // always null
~~~

Do not use `get()` to check whether an object has been reclaimed. The queue is the primary notification channel for `PhantomReference`.

### 4.3. Using PhantomReference for native resource cleanup

Some Java objects are merely wrappers around resources located outside the heap, such as native handles, off-heap memory, or operating system resources. When the wrapper becomes unreachable, the application may need to release the native resource.

Simple pattern:

1. Create the Java wrapper and native handle.
2. Create a `PhantomReference` pointing to the wrapper and register it with a `ReferenceQueue`.
3. Hold the `PhantomReference` in a strong-reference collection so the reference wrapper is not lost before processing.
4. Have a cleanup thread wait on the `ReferenceQueue`.
5. When the phantom reference is enqueued, the cleanup thread retrieves metadata independent of the referent to release the native handle.
6. Remove the phantom reference from the tracking set.

Illustrative skeleton example:

~~~java
import java.lang.ref.PhantomReference;
import java.lang.ref.ReferenceQueue;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

final class NativeResourceRef
        extends PhantomReference<NativeResource> {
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

final class NativeResourceTracker {
    private final ReferenceQueue<NativeResource> queue =
            new ReferenceQueue<>();
    private final Set<NativeResourceRef> references =
            ConcurrentHashMap.newKeySet();

    void track(NativeResource resource, long handle) {
        NativeResourceRef reference =
                new NativeResourceRef(resource, queue, handle);
        references.add(reference);
    }

    void processOne() throws InterruptedException {
        NativeResourceRef reference =
                (NativeResourceRef) queue.remove();
        try {
            releaseNativeHandle(reference.nativeHandle());
        } finally {
            references.remove(reference);
            reference.clear();
        }
    }

    private void releaseNativeHandle(long handle) {
        // Call native API to release the handle.
    }
}
~~~

This is an illustrative skeleton, not a complete production resource manager. A real implementation must handle idempotent cleanup, release errors, cleanup thread shutdown, races with explicit `close()`, and ensuring each handle is released only once.

### 4.4. Why must the PhantomReference object itself be retained?

The `PhantomReference` object is what gets enqueued into the queue. The application needs to maintain a strong reference to the reference object itself so it can look up metadata and process it when the queue receives a notification.

In the example, the `references` set keeps `NativeResourceRef` instances alive. If the reference object is not kept anywhere, the application may lose the ability to process notifications as designed.

Cleanup metadata such as the native handle must be stored inside the reference object or an independent structure. You cannot call `phantom.get()` to obtain the wrapper, because that method always returns `null`.

## 5. ReferenceQueue — receiving notifications of processed references

`ReferenceQueue` is a queue into which GC can enqueue `Reference` objects after clearing their referents according to the reference type's rules. An application can also call `enqueue()` explicitly to place a reference into the queue.

`ReferenceQueue` does not keep the referent alive. It holds `Reference` objects, not the objects those references once pointed to.

### 5.1. Registering a ReferenceQueue

A `Reference` object is registered with a queue only if the queue is passed at construction time:

~~~java
ReferenceQueue<Session> queue =
        new ReferenceQueue<>();

WeakReference<Session> reference =
        new WeakReference<>(session, queue);
~~~

If no queue is passed, the application can still call `get()` and `clear()`, but will not receive notifications via that queue.

### 5.2. `poll()` and `remove()`

`ReferenceQueue` provides retrieval operations:

| API | Behavior |
|---|---|
| `poll()` | Returns the head reference if available; if empty, returns `null` immediately |
| `remove()` | Waits indefinitely until a reference is enqueued |
| `remove(timeout)` | Waits up to `timeout` milliseconds; a timeout of 0 means wait indefinitely |

Polling example:

~~~java
Reference<? extends Session> reference;
while ((reference = queue.poll()) != null) {
    removeMetadataFor(reference);
}
~~~

Worker waiting on queue example:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    Reference<? extends Session> reference = queue.remove();
    removeMetadataFor(reference);
}
~~~

`remove()` throws `InterruptedException` when the waiting thread is interrupted. Cleanup workers need appropriate shutdown and interrupt handling policies.

### 5.3. Queues do not guarantee enqueue timing

GC may clear a reference first and then enqueue it into the queue during reference processing. However, processing timing depends on the collector and runtime activity. Applications must not assume:

- A reference will be enqueued immediately after the last strong reference disappears.
- All references will be processed in the same GC cycle.
- `ReferenceQueue` reflects the exact moment an object is physically freed.
- Calling `System.gc()` will immediately populate the queue.

The queue is an asynchronous notification mechanism, not an object lifecycle clock.

### 5.4. ReferenceQueue does not spawn its own cleanup thread

Creating a `ReferenceQueue` does not automatically start a worker to process elements. The application must actively call `poll` or `remove`, or use an abstraction like `Cleaner` that manages processing.

If the queue is not drained:

- Enqueued `Reference` objects can continue accumulating in the queue.
- Metadata attached to reference objects can be retained longer than expected.
- Queue-driven native resource cleanup can be delayed.

Therefore, if using a queue for cleanup, manage worker lifecycle and associated metadata size.

## 6. `clear()`, `enqueue()`, and automatic GC processing

These methods serve distinct roles:

| Operation | Effect |
|---|---|
| `get()` | Reads the referent if the reference has not been cleared |
| `clear()` | Clears the referent from the `Reference` object; does not automatically enqueue |
| `enqueue()` | Places the `Reference` object into its registered queue if possible; returns `boolean` |
| GC reference processing | GC can clear the referent and enqueue the `Reference` object according to reference type and reachability state |

Example:

~~~java
ReferenceQueue<Object> queue = new ReferenceQueue<>();
Object value = new Object();
WeakReference<Object> reference =
        new WeakReference<>(value, queue);

reference.clear();
// From here on, get() returns null.
// clear() does not automatically enqueue the reference.

boolean added = reference.enqueue();
// Explicit enqueue(); result depends on whether the reference was already enqueued.
~~~

`enqueue()` is an explicit programmatic operation. When GC processes a reference, the VM may enqueue it under the corresponding rules. A `Reference` object cannot be enqueued repeatedly without bound; if it has already been enqueued or is no longer in an eligible state, `enqueue()` returns `false`.

Do not use `clear()` as a way to release native resources. `clear()` only drops the referent from the reference object; it does not close files, release native handles, or invoke cleanup actions.

## 7. Processing order of Soft, Weak, and Phantom References

GC must process reachability levels according to Java rules. Conceptually, the order can be envisioned as follows:

1. Strongly reachable objects are kept alive along strong reference paths.
2. Objects that are only softly reachable may be retained or have their soft references cleared per VM policy.
3. Once an object is no longer strongly/softly reachable and is only weakly reachable, the relevant weak references are cleared per weak reachability rules.
4. The object may undergo finalization if finalization still applies and the object has an unrun finalizer.
5. After an object has no strong, soft, or weak reachability and has passed finalization if applicable, it can become phantom reachable.
6. Phantom references can be enqueued so the application can run cleanup or handle metadata.
7. Once no tracked references or retention paths remain, the object's memory can be reclaimed.

This is a conceptual model. Clearing, enqueuing, finalization, and physical reclamation do not necessarily happen at the same instant or within a single GC cycle.

### 7.1. Why are SoftReference and WeakReference processed differently?

`SoftReference` is designed to give the VM authority to keep objects while memory is sufficient, whereas `WeakReference` allows objects to be reclaimed as soon as only weak reachability remains. Therefore:

- `SoftReference` is generally suited to reconstructible data that remains useful when memory is plentiful.
- `WeakReference` is suited to auxiliary relationships that should not keep objects alive.
- `PhantomReference` does not allow retrieving the referent; it serves post-final-reachability notifications.

Do not swap `SoftReference` for `WeakReference` or vice versa merely hoping to "make GC run faster." Choose the reference type based on the semantics the application requires.

## 8. Cleaner and resource management

`Cleaner` is a standard API for registering cleanup actions that run when an object becomes phantom reachable. `Cleaner` uses an internal phantom reference mechanism and a cleanup thread.

Example:

~~~java
import java.lang.ref.Cleaner;

public final class NativeBuffer implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    private static final class State implements Runnable {
        private long address;

        State(long address) {
            this.address = address;
        }

        @Override
        public synchronized void run() {
            if (address != 0) {
                long value = address;
                address = 0;
                freeNativeMemory(value);
            }
        }
    }

    private final State state;
    private final Cleaner.Cleanable cleanable;

    public NativeBuffer(long address) {
        this.state = new State(address);
        this.cleanable = CLEANER.register(this, state);
    }

    @Override
    public void close() {
        cleanable.clean();
    }

    private static void freeNativeMemory(long address) {
        // Call native API to free memory region.
    }
}
~~~

`State` holds no back-reference to `NativeBuffer`. If the cleanup action or `State` holds a strong reference to the referent itself, the object will never become phantom reachable and cleanup will not run.

`close()` calls `clean()` to perform early, explicit cleanup. If the caller forgets to call `close()`, `Cleaner` can execute cleanup when the object becomes phantom reachable, though that timing is non-deterministic.

### 8.1. Prefer explicit `close()`

`Cleaner` is a fallback mechanism, not the primary resource management strategy. For files, sockets, streams, database connections, or locks, use try-with-resources or the corresponding `close()` API:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    process(input);
}
~~~

Do not wait for GC to close resources that need timely release. GC only manages heap memory; it does not guarantee cleanup timing for off-heap resources.

### 8.2. Cleanup actions must be independent of the referent

A `Cleaner` cleanup action must not hold a strong reference to the registered object. If the action is a non-static inner class holding an implicit reference to the outer instance, it can inadvertently keep the referent alive.

Use a `static` nested class or an independent state object holding only the data needed for release. Cleanup should be idempotent so explicit `close()` and automatic cleanup do not release the same handle twice.

## 9. `Reference.reachabilityFence`

An object can become unreachable earlier than a developer expects if the JIT determines that the last use of a reference has already occurred. This matters when an object manages native resources and has a `Cleaner` or `PhantomReference`.

`Reference.reachabilityFence(obj)` ensures `obj` is treated as strongly reachable at least up to the point where the fence is called. It does not lock the object and does not replace synchronization; it only extends the end of strong reachability as semantically required.

Conceptual example:

~~~java
public void useNativeResource() {
    nativeOperation(handle);
    Reference.reachabilityFence(this);
}
~~~

If `nativeOperation` depends on the resource attached to `this`, `reachabilityFence(this)` helps prevent automatic cleanup from running before `nativeOperation` finishes, even if the JIT sees no further field reads on `this`.

### 9.1. When is `reachabilityFence` needed?

A fence is typically needed in wrappers managing native resources when:

- `Cleaner` or `PhantomReference` is used as fallback cleanup.
- A native operation depends on resources attached to the Java object.
- The JIT could consider the object no longer used before the native operation finishes.

There is no need to call `reachabilityFence` on every object or method. Use it only when premature reachability loss affects cleanup correctness.

## 10. Common design mistakes

### 10.1. Unbounded SoftReference cache

An application stores millions of `SoftReference` objects expecting GC to balance cache capacity automatically. Under heap pressure, GC can clear many references at once, causing cache misses to spike and triggering a large wave of data recomputation.

Solution: use a cache with explicit capacity bounds, eviction policies, and clear hit/miss metrics. Only use `SoftReference` if the data's semantics genuinely suit arbitrary clearing.

### 10.2. WeakHashMap value retaining the key

The value can reference back to the key and defeat the purpose of weak keys. When designing the map, check the entire reference path, not just the key's type.

### 10.3. Failing to retain the Reference object

An application creates a `WeakReference` or `PhantomReference` without holding the `Reference` object itself anywhere. When `ReferenceQueue` processing is required, retain the wrapper/reference object in a tracking structure until processed.

### 10.4. Cleanup thread not running or stopped

`ReferenceQueue` has items, but no consumer drains it. Metadata or native resources are not cleaned up in time. Check worker lifecycle, interrupts, shutdown handling, and errors in cleanup actions.

### 10.5. Cleanup action retaining the referent

A `Cleaner` action or metadata associated with a `PhantomReference` holds a strong reference to the object to be reclaimed. The object never becomes phantom reachable. Separate cleanup state from the referent.

### 10.6. Relying on `System.gc()`

`System.gc()` is only a request for the JVM to consider running GC; it does not guarantee the collector runs immediately, processes all references, or enqueues all items. Do not use it as a synchronization mechanism or deterministic test trigger for `ReferenceQueue`.

## 11. Observing and testing ReferenceQueue

Reference processing is asynchronous, so tests should avoid assuming exact GC timing. Principles:

- Do not use `System.gc()` as proof that an object must be reclaimed.
- Test queue-processing logic using explicit `enqueue()` in consumer unit tests.
- Test cleanup action idempotency and error handling separately from GC timing.
- Use integration tests with timeouts and eventual conditions rather than requiring enqueuing within a narrow fixed window.
- Keep reference objects in a tracking structure and verify they are removed after processing.

Example testing a consumer via explicit `enqueue`:

~~~java
ReferenceQueue<Object> queue = new ReferenceQueue<>();
Object referent = new Object();
WeakReference<Object> reference =
        new WeakReference<>(referent, queue);

boolean enqueued = reference.enqueue();
Reference<?> received = queue.poll();

if (enqueued && received == reference) {
    System.out.println("consumer received the exact reference");
}
~~~

This snippet tests the application's queue handling path; it does not test whether GC automatically detects weakly reachable objects.

## 12. Diagnosing reference processing in the JVM

When suspecting that reference objects are retaining memory or cleanup is delayed, combine multiple sources of evidence.

### 12.1. Heap dump

A heap dump can help reveal:

- Counts of `SoftReference`, `WeakReference`, and `PhantomReference`.
- Which reference objects are alive and what retains those reference objects.
- Reference paths from GC roots to referents.
- Metadata or cleanup state retained unexpectedly.
- Collections or registries whose values back-reference weak keys.

In Eclipse Memory Analyzer, use the histogram, dominator tree, and Paths to GC Roots to identify which objects keep reference wrappers or referents alive.

### 12.2. GC log

HotSpot GC logs can provide timing and workload details for reference processing, depending on collector and JDK version. On modern JDKs, unified GC logging is commonly enabled with:

~~~bash
java -Xlog:gc*,ref=debug -jar application.jar
~~~

Tags and log levels can vary across versions. Verify supported tags on the target runtime if an option is invalid. Detailed logging can generate high output volume and overhead, so enable only the necessary level during investigation windows.

### 12.3. JFR

JFR can correlate GC activity, allocations, and threads on a single timeline. Depending on version and configuration, GC/reference-processing events can offer additional detail. Do not assume every reference type has a dedicated event or that every recording profile enables detailed events.

If a cleanup thread consumes excessive CPU or the queue backs up, inspect thread activity, allocations, and GC events together to distinguish a slow consumer from delayed reference processing.

## 13. Choosing the right reference type

| Need | Typically Suitable Choice | Notes |
|---|---|---|
| Application needs the object reliably alive while in use | Strong reference | Java default |
| Cache data that can be lost anytime and reconstructed | `SoftReference` in narrow cases | Does not replace bounded caches |
| Auxiliary metadata that must not keep primary object alive | `WeakReference` or `WeakHashMap` | Check whether values back-reference keys |
| Notification when object reaches phantom reachability for off-heap cleanup | `PhantomReference` + `ReferenceQueue` | Cannot retrieve referent via `get()` |
| Fallback cleanup for resource wrappers | `Cleaner` | Explicit `close()` remains primary |
| Ensuring object stays reachable through end of native operation | `Reference.reachabilityFence` | Use only for specific reachability needs |

Start from the semantics you need rather than choosing a reference type hoping GC will run faster or slower.

## 14. Design and investigation workflow

When building caches, registries, or native resource cleanup, follow these steps:

1. **Define ownership:** who needs to keep the object alive and until when?
2. **Define the goal:** bounded eviction cache, non-retaining metadata, or post-use wrapper cleanup?
3. **Select the reference type:** strong, soft, weak, or phantom based on reachability semantics.
4. **Decide on queue usage:** if metadata or native handles must be cleaned up after reference processing, register a `ReferenceQueue`.
5. **Retain the Reference object:** store reference wrappers in a set or map with a clear lifecycle.
6. **Design the consumer:** choose `poll` or `remove`, handle interrupts, shutdown, and cleanup errors.
7. **Ensure idempotency:** explicit `close` and automatic cleanup must not free the same resource twice.
8. **Verify reference paths:** ensure values or cleanup actions do not inadvertently keep the referent alive.
9. **Measure and observe:** use heap dumps, GC logs, JFR, and queue metrics to catch backlogs or retention.
10. **Test the right semantics:** test consumers with explicit `enqueue`; do not rely on `System.gc()` for reclamation timing.

## 15. Common misconceptions

1. **"SoftReference guarantees keeping objects until the heap is nearly full."** There is no such exact threshold; the decision belongs to the VM.
2. **"SoftReference is a self-managing bounded cache."** False. It provides no deterministic size limit, weight limit, or eviction policy.
3. **"WeakReference keeps an object alive for a little while longer."** No guarantee exists. Once only weak reachability remains, GC may clear the reference.
4. **"WeakHashMap always removes keys as soon as the local variable is null."** False. GC and reference processing are asynchronous, and values can back-reference keys.
5. **"PhantomReference.get() returns the object after finalization."** False. `get()` always returns `null`.
6. **"ReferenceQueue contains the reclaimed objects."** False. The queue contains `Reference` objects, not the referents.
7. **"clear() automatically puts the reference into the queue."** False. `clear()` only drops the referent; `enqueue()` is a separate operation.
8. **"ReferenceQueue runs cleanup automatically."** False. The application needs a consumer or an abstraction like `Cleaner`.
9. **"Calling System.gc() guarantees the queue receives references."** False. It is only a hint to the VM and does not guarantee processing timing.
10. **"Cleaner replaces close()."** False. `Cleaner` is an asynchronous fallback; resources requiring timely release must be closed explicitly.
11. **"PhantomReference does not require keeping the reference wrapper."** False. The application must retain the wrapper to handle notifications and metadata.
12. **"reachabilityFence locks the object."** False. It only ensures the object remains strongly reachable up to the fence point.

## Conclusion

Strong, soft, weak, and phantom references represent different levels of reachability. Strong references keep objects alive in the standard way. `SoftReference` grants the VM discretion to retain or clear softly reachable objects under memory pressure. `WeakReference` does not keep an object alive once it is only weakly reachable. `PhantomReference` forbids retrieving the referent and instead provides notification via a `ReferenceQueue` after the object reaches phantom reachability.

`ReferenceQueue` lets an application process `Reference` objects that have been cleared or enqueued, but does not execute cleanup automatically and does not guarantee notification timing. When managing off-heap resources, prefer explicit `close()`, use `Cleaner` as a fallback, and decouple cleanup state from the referent. `Reference.reachabilityFence` helps avoid premature unreachability in certain native wrappers. Combining an understanding of reachability with heap dumps, GC logs, JFR, and queue testing leads to safer caches, registries, and cleanup logic.
