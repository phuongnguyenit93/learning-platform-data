# Thread Memory Access Permissions and Safe Scope Closing

Off-heap memory and native resources are commonly used when an application needs to exchange data with the operating system, native libraries, devices, or process large buffers. Unlike objects on the Java heap, native memory regions are not reclaimed simply by waiting for GC to collect Java objects. Applications must explicitly manage who owns the memory, which threads are permitted to access it, and when the memory is freed.

In the Java Foreign Function & Memory API (FFM API), `MemorySegment` represents a memory region and `Arena` manages the lifecycle of segments allocated from it. An arena can be confined to a single thread (*confined*) or permit multi-thread access (*shared*). Choosing the right arena type helps catch wrong-thread accesses, avoid using memory after closing, and structure safe shutdown.

The core point is that **multi-thread access permission and data safety are two separate issues**. A shared arena lets multiple threads access a segment, yet does not automatically synchronize read/write operations. Meanwhile, closing an arena terminates the lifecycle of segments belonging to that arena; all workers using the memory must be stopped or finished before the owner closes the scope.

## 1. Off-heap memory has its own lifecycle

The Java heap holds objects managed by the JVM and GC. Off-heap refers to memory outside the heap, typically allocated by the JVM or native libraries. Common examples:

- Direct `ByteBuffer` used for I/O or exchanging data with native code.
- Native memory allocated via the FFM API.
- Memory managed by JNI libraries or system libraries.
- Memory regions mapped from files or devices.
- Native buffers and structures created by clients, drivers, or frameworks.

Off-heap helps avoid certain copies between the heap and native code, or meets native API requirements. However, this memory still consumes process/container RAM. If allocated unboundedly, the application can be OOM killed even when the Java heap still has ample capacity.

For native memory, at least four factors must be managed:

1. **Ownership:** which component is responsible for freeing the memory?
2. **Lifetime:** in which scope does the memory start and end?
3. **Thread access:** which threads have permission to read/write or close the memory?
4. **Synchronization:** if multiple threads access the same memory, what mechanism protects data from race conditions?

## 2. MemorySegment and Arena in the FFM API

The FFM API provides a controlled way to work with native memory. The API resides in the `java.lang.foreign` package and was finalized in JDK 22. Earlier JDK versions provided this API as preview/incubator releases with names and signatures subject to change; consult documentation matching the runtime version.

Two main components:

- `MemorySegment`: describes a memory region of defined size. Segments support accesses checked for bounds, alignment, and lifecycle.
- `Arena`: manages allocation and deallocation of segments. Closing an arena invalidates segments belonging to the arena and frees memory managed by the arena.

Example of allocating and using native memory:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024, 8);

    segment.set(ValueLayout.JAVA_INT, 0, 42);
    int value = segment.get(ValueLayout.JAVA_INT, 0);

    System.out.println(value);
}
```

`arena.allocate(1024, 8)` allocates a 1,024-byte memory region with 8-byte alignment. Upon exiting `try`, the arena is closed; the segment is no longer valid to access. `try-with-resources` guarantees cleanup still runs if the `try` block body throws an exception.

Do not return a `MemorySegment` from a function if the arena owning the segment will be closed before the caller finishes using it. If memory must be returned outward, design clearly who holds and closes the arena, or copy the data to memory with a suitable lifetime.

## 3. Confined Arena: restricting access to a single thread

### 3.1. Thread confinement semantics

`Arena.ofConfined()` creates an arena bound to the thread invoking the method. Segments allocated from the arena can only be accessed by the thread owning the arena. A confined arena must also be closed by the owning thread.

If another thread attempts to access a segment belonging to a confined arena, the FFM API rejects the operation with an exception rather than allowing unprotected access. This rule helps detect accidental sharing of memory across executors, callbacks, or background threads early.

### 3.2. When is it appropriate?

A confined arena fits when the entire memory lifecycle stays within one thread:

- A request processed sequentially within the same worker.
- A native computation running synchronously and completing before the method returns.
- A parse/encode operation using a temporary buffer within a short scope.
- A batch task running on one thread and freeing memory before moving to the next record.

Example:

```java
void processRecord(byte[] input) {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment nativeCopy = arena.allocate(input.length, 8);
        MemorySegment.copy(
                MemorySegment.ofArray(input), 0,
                nativeCopy, 0,
                input.length);

        callNativeProcessor(nativeCopy);
    }
    // Native memory is freed when the scope ends.
}
```

In this example, the memory exists only while `processRecord` runs on the current thread. `callNativeProcessor` must finish using the segment before returning; if native code retains the address for asynchronous use later, this scope is no longer safe.

### 3.3. Never pass a confined segment to another worker

The following example contains a design flaw:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(4096);
    executor.submit(() -> consume(segment));
}
```

The task runs on an executor thread, different from the thread owning the arena. When `consume` accesses the segment, the operation is rejected due to a thread confinement violation. Furthermore, the arena scope may end before the task even begins running.

If a worker needs the data, there are two approaches:

- Copy the needed data to a heap object or buffer with a worker-owned lifecycle.
- Use a shared arena when native memory sharing is genuinely needed, while managing worker synchronization and lifetime.

Never pass a confined segment to another thread merely because the task was submitted before closing the arena. Submission order does not change the arena's thread ownership.

## 4. Shared Arena: permitting multi-thread access

### 4.1. Semantics

`Arena.ofShared()` creates an arena permitting access from multiple threads. Unlike a confined arena, a shared arena does not tie segment access permission to a single thread; the arena may be closed from any thread per the API contract.

A shared arena is suitable when multiple workers need to read or process a common native memory region over a controlled duration. Arena lifetime typically belongs to a service or a management component higher than the workers.

Example reading a segment from a worker:

```java
try (Arena arena = Arena.ofShared()) {
    MemorySegment segment = arena.allocate(1024, 8);
    segment.set(ValueLayout.JAVA_INT, 0, 123);

    Future<Integer> result = executor.submit(
            () -> segment.get(ValueLayout.JAVA_INT, 0));

    int value = result.get();
    System.out.println(value);
}
```

The task reads the segment while the arena remains open. `Future.get()` waits for the task to complete before the scope closes the arena. Submitting the task beforehand and retrieving the result via `Future` also establishes a synchronization relationship per the executor/future contract, ensuring the worker observes data written before submission.

### 4.2. Shared does not mean thread-safe

A shared arena lets multiple threads access memory; it does not automatically protect data from concurrent writes. If two workers write to the same region or one worker reads while another updates, the application needs a synchronization mechanism.

For example, using a lock to protect a native value:

```java
final Object lock = new Object();

void update(MemorySegment segment, int nextValue) {
    synchronized (lock) {
        segment.set(ValueLayout.JAVA_INT, 0, nextValue);
    }
}

int read(MemorySegment segment) {
    synchronized (lock) {
        return segment.get(ValueLayout.JAVA_INT, 0);
    }
}
```

Every thread accessing this data region must use the same lock. If any thread accesses directly while bypassing the lock, the protection above is incomplete.

For complex data structures, identify which regions can be read in parallel, which require exclusive writes, and how new data is published. You can use locks, read/write locks, message passing, or `VarHandle` with suitable memory ordering. Do not rely on native memory "residing off-heap" to assume it is inherently safe under concurrent access.

### 4.3. Partitioning memory by worker

If each worker can process its own region, allocate non-overlapping slices instead of letting multiple threads write to the same offsets:

```java
try (Arena arena = Arena.ofShared()) {
    long bytesPerWorker = 4096;
    MemorySegment memory = arena.allocate(bytesPerWorker * workerCount, 8);

    List<Future<?>> tasks = new ArrayList<>();
    for (int i = 0; i < workerCount; i++) {
        long offset = i * bytesPerWorker;
        MemorySegment slice = memory.asSlice(offset, bytesPerWorker);
        tasks.add(executor.submit(() -> processPartition(slice)));
    }

    for (Future<?> task : tasks) {
        task.get();
    }
}
```

The slices share the same arena and lifetime, yet their byte ranges do not overlap. This reduces the risk of overwriting each other. If workers exchange data across partitions, a synchronization protocol or post-task merge step is still required.

This example assumes `workerCount` and allocation size have been checked against multiplication overflow, the executor remains active, and all tasks finish before the arena closes. In production code, handle exceptions, cancellation, and interruption for each future.

## 5. Segment lifetime and arena close timing

### 5.1. Closing the arena invalidates segments

A segment allocated from an arena is valid only within the arena's lifetime. Once the arena closes, segments and slices depending on that arena can no longer be accessed. Any access attempt after closing will be rejected by the FFM API's lifetime checks.

This prevents certain *use-after-free* errors at the Java level. However, if native code holds a raw address and continues using it after the arena closes, Java-side checks cannot protect that native code. The native contract must guarantee it does not retain or use the address after ownership ends.

### 5.2. Close in dependency order

If workers use a segment, the workers depend on the arena. Therefore, workers must finish before the arena is closed:

```mermaid
flowchart TD
    A[Stop accepting new work] --> B[Wait for workers using segment]
    B --> C[Confirm tasks finished or stopped]
    C --> D[Close Arena]
    D --> E[Native memory is freed]
```

Never close the arena first and hope tasks will stop on their own. After closing, subsequent accesses can fail; if native code holds the address, consequences can be more severe.

### 5.3. Confined and shared on close

| Arena Type | Who May Access Segment? | Who May Close? | How to Organize Lifecycle |
|---|---|---|---|
| Confined | Thread owning the arena | Thread owning the arena | Create, use, and close within the same thread/scope |
| Shared | Multiple threads | Any thread per API | One lifecycle owner closes after all consumers finish |

A shared arena resolves thread access restrictions, not shutdown coordination responsibility. Closing a shared arena while workers can still access it produces lifetime errors and can fail in-flight work. Drain or stop workers before closing.

When closing a shared arena, the API may wait for in-progress segment accesses to complete before freeing memory. That wait does not replace draining the executor: tasks still queued or starting accesses after the arena has closed will still fail. Thus, stop submitting and wait for all tasks using the segment to finish before calling `close()`.

### 5.4. Slices and derived segments

`asSlice()` creates a sub-segment pointing to part of the original region. A slice has no independent lifecycle; it depends on the original arena and segment. Once the arena closes, all associated slices become invalid as well.

Do not store slices in caches or collections with lifetimes longer than the arena. If data must live longer, copy it into an arena with a longer scope or move it to an appropriately managed heap structure.

## 6. Safe shutdown pattern with an executor

A service may own a shared arena and use an executor to run workers processing segments. Shutdown should follow this order:

1. Stop accepting new requests or tasks.
2. Prevent producers from creating additional tasks using the memory region.
3. Wait for running tasks to complete within a defined deadline.
4. If the deadline expires, request cancellation and wait for workers to respond to interruption/cancellation.
5. Close the arena only when no tasks are permitted to access segments anymore.
6. Close other native dependencies in lifecycle order.

Illustrative example:

```java
final class NativeWorkerService implements AutoCloseable {
    private final Arena arena = Arena.ofShared();
    private final ExecutorService executor = Executors.newFixedThreadPool(4);
    private final MemorySegment workspace = arena.allocate(1 << 20, 8);
    private volatile boolean accepting = true;

    Future<?> submit(Job job) {
        if (!accepting) {
            throw new RejectedExecutionException("Service is stopping");
        }
        return executor.submit(() -> process(job, workspace));
    }

    @Override
    public void close() throws InterruptedException {
        accepting = false;
        executor.shutdown();

        if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Workers still use native memory; arena remains open");
            }
        }

        arena.close();
    }
}
```

This is an illustrative skeleton that needs completion per actual framework lifecycles and submission mechanisms. In production, checking `accepting` and submitting must be synchronized to avoid races between new requests and shutdown. If `close()` cannot confirm workers have stopped, for instance keep the arena open and report an error; never close memory while tasks might still access it.

`shutdownNow()` only sends interrupt requests to running tasks and returns unstarted tasks; it does not guarantee every task stops immediately. Workers must respond to interruption, enforce timeouts on I/O/native calls, and never ignore cancellation. If a native call cannot be safely cancelled, design deadlines and separate isolation rather than closing an arena actively used by native code.

### 6.1. Avoiding submit-vs-shutdown races

The skeleton above needs a synchronization gate to ensure no new tasks are submitted after shutdown begins. A simple approach is using a lock around state checks and submission:

```java
private final Object lifecycleLock = new Object();

Future<?> submit(Job job) {
    synchronized (lifecycleLock) {
        if (!accepting) {
            throw new RejectedExecutionException("Service is stopping");
        }
        return executor.submit(() -> process(job, workspace));
    }
}

void stopAccepting() {
    synchronized (lifecycleLock) {
        accepting = false;
    }
}
```

Shutdown calls `stopAccepting()` before `executor.shutdown()`. Submission and state transitions are serialized on the same lock. Avoid holding the lock while waiting for tasks to complete so workers are not blocked by the lifecycle lock.

## 7. Direct ByteBuffer and thread/lifetime limits

`ByteBuffer.allocateDirect()` allocates buffers off-heap and is often useful for I/O. Direct buffers can be shared across threads, yet `ByteBuffer` provides no built-in synchronization for data operations. State fields such as `position`, `limit`, and `mark` are also mutable state; multiple threads sharing one buffer object can alter each other's cursors.

Key points to remember:

- `ByteBuffer` is not a thread-safe structure for concurrent access.
- `duplicate()` and `slice()` create views with separate position/limit state, yet still share the underlying data region.
- If two views write to the same byte region, a data race still occurs.
- Direct buffers do not implement `AutoCloseable` for callers to free deterministically via `try-with-resources`.
- Direct buffer memory reclamation is managed by the JVM when the buffer is no longer retained and the cleanup mechanism runs; reclamation timing is not an application deadline you can rely on.

Example creating separate views per worker:

```java
ByteBuffer source = ByteBuffer.allocateDirect(8192);
ByteBuffer workerView = source.duplicate();
workerView.position(0);
workerView.limit(4096);
```

`workerView` has its own cursor without copying data. If another worker also writes to the corresponding bytes, non-overlapping region partitioning or synchronization is still required.

When deterministic native memory lifecycles and thread/lifetime checks are needed, FFM `Arena`/`MemorySegment` is a clearer choice for suitable use cases. Never use internal APIs such as `Unsafe.invokeCleaner` as a general release mechanism; internal APIs are not portable contracts and can change across JDKs.

## 8. MemorySegment and access safety

The FFM API provides several layers of protection on the Java side:

- **Spatial bounds:** access operations must remain within segment limits.
- **Alignment:** layout-based operations must satisfy the corresponding alignment requirement.
- **Temporal bounds:** segments may only be accessed within the arena's lifetime.
- **Thread access policy:** confined segments may only be accessed by the owning thread; shared segments permit multi-thread access.
- **Explicit layout:** `ValueLayout` describes data type, size, alignment, and byte order.

These checks reduce the risk of accessing the wrong memory region from Java. They do not replace size/offset checks in native APIs, do not guarantee race-free algorithms, and cannot stop native libraries from misusing raw pointers after ownership ends.

Example using slices to bound write regions:

```java
MemorySegment header = memory.asSlice(0, 64);
MemorySegment payload = memory.asSlice(64, payloadLength);

header.set(ValueLayout.JAVA_INT, 0, payloadLength);
nativeEncode(header, payload);
```

Before creating slices, verify `64 + payloadLength` does not exceed `memory`'s size, guard against integer overflow when computing offsets, and ensure appropriate layout/alignment. Child segments must never extend beyond the parent segment's bounds.

## 9. Off-heap budgeting and monitoring

Off-heap still counts toward process/container memory usage. Budgets should be set by allocation source and lifetime:

| Source | Metrics to Monitor | Controls |
|---|---|---|
| FFM Arena/MemorySegment | Total bytes allocated per arena, open arena count, lifetime | Cap sizes, scopes, and concurrent arenas |
| Direct ByteBuffer | Direct buffer count/capacity via `BufferPoolMXBean` | Cap direct memory, buffer counts, and pool sizes |
| Mapped buffer/file | Mapped region count, mapped size, and file handles | Close channels, manage mapping lifecycles per API/JDK |
| JNI/native library | RSS, library-specific metrics, native allocations/frees | Ownership contracts, release APIs, and native limits |
| Thread stacks | Platform thread count and stack configuration | Cap thread pools and concurrency |

`BufferPoolMXBean` provides metrics for buffer pools exposed by the JVM, usually direct and mapped. It is not a universal counter for all FFM or JNI library native allocations. For other sources, add instrumentation at the allocation layer, use library-specific metrics, and monitor RSS/container working sets.

Do not set `-Xmx` to the entire memory limit. The container budget must account for heap, direct/off-heap, native libraries, metaspace, code cache, thread stacks, and headroom. If the heap is stable while RSS grows, investigate native allocations, direct buffers, mappings, and threads before raising the heap.

## 10. Common mistakes

- **Using a confined arena for tasks running on an executor.** Workers run on different threads from the owner and cannot access the segment.
- **Assuming a shared arena protects data automatically.** Multiple threads can write simultaneously and create race conditions.
- **Closing an arena while workers still run.** Segments become invalid while tasks are still using them.
- **Returning a segment outside a closed arena scope.** The caller receives an invalid memory region.
- **Retaining a slice longer than the original segment/arena.** Slices depend on the arena's lifetime.
- **Treating `shutdownNow()` as a guarantee that tasks have stopped.** Interrupt is only a request; tasks/native calls may still be running.
- **Ignoring submit-vs-shutdown races.** New tasks can be accepted after draining has already started.
- **Treating `duplicate()`/`slice()` of ByteBuffer as data copies.** Views still share the underlying memory region.
- **Relying on GC to free native memory by a deadline.** GC provides no deterministic cleanup timing for applications.
- **Monitoring only the heap.** Native memory can OOM the container even when the heap has not reached `-Xmx`.
- **Using raw addresses past segment lifetime.** Java checks do not protect native code once ownership has ended.

## 11. Checklist for designing thread access and safe close

- [ ] Identified whether memory belongs to heap, direct buffer, FFM, or native libraries.
- [ ] Each memory region has a clear owner and lifecycle scope.
- [ ] Selected confined arena when created, used, and closed on the same thread.
- [ ] Selected shared arena only when multi-thread access is required.
- [ ] Did not confuse shared access permission with data synchronization.
- [ ] All shared write regions have locks, atomics/VarHandle, or clear partitioning protocols.
- [ ] Workers finish before the arena closes.
- [ ] Submission and shutdown are synchronized so no new consumers arise during drain.
- [ ] Cancellation, interruption, and timeouts are handled inside workers.
- [ ] Never returns segments/slices beyond the arena's lifetime.
- [ ] Native code does not retain raw addresses after the arena closes.
- [ ] Monitors total off-heap/RSS alongside heap, threads, and container memory limits.

Confined arenas suit memory regions with single-thread lifecycles; shared arenas suit cases where multiple workers must access the same memory within a managed lifetime. Shared only opens access permission—it provides no data synchronization. To close safely, stop accepting work, drain or stop all workers, confirm no Java/native operations are still using the memory, and only then close the arena. Combining clear ownership, bounded concurrency, timeouts, and off-heap metrics prevents wrong-thread accesses, use-after-close, and native memory leaks.
