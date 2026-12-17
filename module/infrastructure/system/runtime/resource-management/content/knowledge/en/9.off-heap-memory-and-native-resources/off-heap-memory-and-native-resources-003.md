# Direct Buffer Lifecycle and When Native Memory Is Reclaimed

Direct buffers in Java allow data manipulation through memory regions located outside the Java heap. They are useful for certain I/O paths, especially when libraries or the operating system can work directly with native memory. However, this memory is not managed like ordinary heap objects. A ByteBuffer object may no longer be used by the application while the underlying native memory is not necessarily reclaimed immediately.

This is a critical point when managing runtime resources. The heap may remain stable while direct memory, mapped memory, or native allocations steadily grow. If you only monitor heap usage, the application may fail to notice the container approaching its memory limit. Conversely, calling GC frequently or attempting to free buffers via internal APIs can make the system less stable.

This lesson explains the lifecycle of direct buffers, ownership between buffers and views such as slice/duplicate, how pools manage leases, when Cleaner/GC reclaims memory, the difference between direct memory and native memory in general, along with monitoring tools and how to design controllable lifecycles.

## Learning Objectives

After this lesson, learners can:

- Distinguish heap buffers, direct buffers, mapped buffers, and other native memory regions.
- Describe the lifecycle of ByteBuffer.allocateDirect and why reclamation timing is non-deterministic.
- Explain why slice, duplicate, and attachments can keep the original memory region alive longer.
- Distinguish the memory region owner, the buffer borrower, and a pool-issued lease.
- Design a bounded buffer pool that returns buffers exactly once and prevents use-after-return.
- Use BufferPoolMXBean, Native Memory Tracking, process RSS, and container metrics for monitoring.
- Recognize the limits of MaxDirectMemorySize and the relationship between direct memory and container memory limits.
- Choose APIs with explicit lifecycles such as Foreign Function & Memory API/Arena when deterministic native allocation management is needed.

## 1. Heap buffers and direct buffers

ByteBuffer is an NIO API for reading, writing, and manipulating byte data. There are two common allocation methods:

~~~java
ByteBuffer heapBuffer = ByteBuffer.allocate(1024);
ByteBuffer directBuffer = ByteBuffer.allocateDirect(1024);
~~~

A heap buffer uses a byte array located in the Java heap. A direct buffer typically stores data in an off-heap memory region and keeps a Java object representing that region. The ByteBuffer object still resides on the heap; the data portion it manages resides off-heap.

| Characteristic | Heap buffer | Direct buffer |
|---|---|---|
| Data location | Java heap, typically a byte array | Off-heap region managed by the runtime/native allocator |
| Reclamation | By object/array reachability and GC | Native region freed via the direct buffer management mechanism, usually tied to Cleaner and GC |
| Allocation | Usually lighter | Can incur native allocation and metadata setup costs |
| Suitability | In-Java data processing, small or short-lived buffers | Certain I/O paths and libraries that can leverage native memory |
| Monitoring | Heap metrics and GC | Direct BufferPoolMXBean, native memory, and process/container metrics |
| Explicit release | No close needed for byte arrays | ByteBuffer.allocateDirect does not provide a direct public close/free |

Direct buffers are not faster than heap buffers in every situation by default. Using them depends on data size, I/O patterns, copy counts, allocation costs, retention duration, and reusability. For small, short-lived buffers or workloads mostly operating within Java, native allocation and lifecycle management costs can outweigh the benefits.

Benchmark on realistic workloads before switching heap buffers to direct buffers.

Direct buffers also do not automatically mean zero-copy. An I/O API or library may still have to copy data due to format requirements, alignment, buffering, or provider implementation details. Benefits only appear when the processing path genuinely leverages direct memory to reduce copies or interact more efficiently with native I/O.

## 2. Lifecycle of ByteBuffer.allocateDirect

When calling allocateDirect, the JVM creates a ByteBuffer object and allocates a native memory region to hold the data. The buffer object holds information about capacity, position, limit, mark, and memory management state.

General lifecycle:

1. **Allocate:** the application calls ByteBuffer.allocateDirect; the JVM allocates native memory and creates the wrapper object.
2. **Use:** the application reads/writes data through the buffer.
3. **Reference retention:** variables, collections, tasks, views, or callbacks may continue holding the buffer object.
4. **Unreachable:** when no strong reference paths remain from GC roots to the buffer and objects retaining it, the buffer becomes eligible for reclamation.
5. **Cleanup processing:** the runtime's Cleaner/cleanup mechanism is processed when GC detects the associated object is no longer reachable.
6. **Native memory release:** the native region is freed by the cleanup action afterward.

~~~mermaid
flowchart TD
    A[allocateDirect] --> B[ByteBuffer object and native memory region]
    B --> C[Read or write data]
    C --> D{Strong reference remains?}
    D -- Yes --> C
    D -- No --> E[Eligible for GC]
    E --> F[GC detects object is no longer reachable]
    F --> G[Cleaner/cleanup is processed]
    G --> H[Native memory region released]
~~~

The diagram illustrates the general principle. When GC runs and when cleanup completes are not precisely controlled by the application.

### Wrapper object and native allocation

A direct buffer is not a native memory region completely independent of the Java object. The wrapper object holds metadata and links to the native region. As long as the wrapper remains reachable, the runtime must keep the memory region it represents alive.

Conversely, a local variable leaving scope does not guarantee the wrapper becomes unreachable immediately. References may remain in fields, collections, task queues, lambdas, thread stacks, or views created from the buffer.

Therefore, managing direct buffer lifecycles requires examining both the Java object graph and the allocated native regions.

## 3. When is direct memory actually reclaimed?

For a ByteBuffer created with ByteBuffer.allocateDirect, Java SE does not provide a public close/free method for applications to release native memory immediately at an arbitrary point.

In HotSpot implementations, direct buffers are typically tied to a Cleaner mechanism. When the object managing the memory region is no longer reachable, GC can detect this and the cleanup action runs to release the native memory.

Three points in time must be distinguished:

- **No longer needed by business logic:** code no longer needs the buffer.
- **No longer reachable:** no strong references exist from GC roots to the buffer-managing object or objects holding it.
- **Native memory freed:** the cleanup action has actually executed and returned the region to the allocator/operating system per the corresponding mechanism.

These three points do not necessarily coincide.

A buffer may have outlived its business purpose yet remain reachable because it is held in a collection or callback. An unreachable buffer may still be waiting for GC to detect it. After Cleaner is triggered, cleanup may still execute asynchronously relative to when the application dropped the reference.

Therefore:

- Do not assume native memory is freed as soon as a buffer variable leaves scope.
- Do not rely on System.gc() to free buffers on time; it is only a GC request/hint and the JVM may not execute as desired.
- Do not use finalization as a direct memory management mechanism; finalization has non-deterministic execution timing and has been deprecated.
- Do not use reflection or internal APIs to invoke Cleaner/Unsafe to free buffers in ordinary application code. These APIs are not stable Java SE contracts, may be restricted by module encapsulation, and can cause use-after-free if views or threads are still accessing the buffer.
- If deterministic native memory reclamation is needed, choose an API with an explicit lifecycle or an application-controlled pool/lease abstraction.

Even after cleanup returns the allocation to the native allocator, process RSS does not necessarily drop immediately. The allocator may retain pages for reuse, and the OS may continue counting certain pages in the working set until memory pressure or an appropriate reclaim mechanism occurs. Thus, distinguish allocations freed at the application layer from RSS reported by the OS.

### Direct memory can cause OutOfMemoryError even when heap is free

An application may have low heap usage and still fail to allocate a direct buffer, such as errors commonly reported with a Direct buffer memory message. The reason is that the direct memory or native memory limit has been reached while the heap still has capacity.

Heap Xmx is not the total process memory budget. Direct buffers, mapped memory, metaspace, code cache, thread stacks, JNI/native allocations, and native libraries can all consume off-heap memory.

## 4. Views like slice and duplicate can retain the original buffer

ByteBuffer supports view-creation methods such as:

- slice(): creates a view starting at the buffer's current position.
- duplicate(): creates a view with independent position/limit/mark while sharing data.
- asReadOnlyBuffer(): creates a read-only view that still shares the underlying data.

Views do not necessarily allocate a new data region. They can share the underlying memory with the original buffer. In JVM direct buffer implementations, views typically hold an attachment or reference related to the original buffer to ensure the underlying region stays alive.

Example:

~~~java
ByteBuffer root = ByteBuffer.allocateDirect(1024);
ByteBuffer view = root.slice();

// view can still access the same underlying data region.
view.put(0, (byte) 42);

root = null;
// Cannot conclude native memory has been reclaimed:
// view still holds a link to the original memory region.
~~~

Assigning root = null does not release the memory if view remains reachable. This is why a large buffer can live longer than expected when only a small slice is kept.

### Keeping a small view can retain an entire large allocation

Suppose an application allocates a 64 MiB direct buffer, then creates a 4 KiB slice and stores the slice in a cache. If the slice retains the original memory region, the entire 64 MiB allocation must stay alive even though the application accesses only a small portion.

If small data needs to be kept long-term, copy the needed portion into a heap buffer or a separate small allocation, then drop all references to the large buffer. The copy cost must be weighed, but it can reduce retained native memory significantly.

Never return the original buffer to a pool while a view/slice is still used by a consumer. When the pool reuses the memory region, the old view can read the new borrower's data or overwrite their data.

## 5. Ownership: who owns a direct buffer?

Ownership determines who is responsible for lifecycle management. For direct buffers, distinguish:

- **Allocator/owner:** the component creating the allocation or managing the pool containing allocations.
- **Borrower:** the component granted permission to use the buffer within a scope.
- **View holder:** a component holding a slice/duplicate/read-only view; the view can still keep the underlying memory alive.
- **Pool:** manages allocation count, available/leased state, capacity limits, and when allocations are discarded.

For buffers created directly with allocateDirect, the Java object has no public close. Applications usually manage lifecycle by limiting reference scope and letting the runtime reclaim after the object becomes unreachable.

With a buffer pool, the pool owns the allocations; consumers only borrow a lease. Consumers must return the lease exactly once and not use the buffer after returning it. The pool may only reuse or free the allocation when no valid borrowers remain.

A lease contract can be expressed as follows:

~~~java
public interface BufferLease extends AutoCloseable {
    ByteBuffer buffer();

    @Override
    void close();
}
~~~

Consumer uses the lease within a scope:

~~~java
try (BufferLease lease = bufferPool.acquire()) {
    ByteBuffer buffer = lease.buffer();
    buffer.clear();

    readData(buffer);
    buffer.flip();

    process(buffer);
}
// close returns the buffer to the pool per contract.
~~~

The example assumes bufferPool has an acquire API and lease close returns the allocation to the pool. The buffer must not be used after the lease closes. If process retains a slice or duplicate, the lease should not be returned until all views have finished being used.

### Pool rules

A safe pool requires:

- Limits on buffer count and total native memory capacity.
- Clear states: AVAILABLE, LEASED, RETURNED, DESTROYED.
- Exactly-once release enforcement.
- A policy when a borrower holds a buffer too long.
- Handling for exceptions, cancellation, and timeouts.
- A rejection or bounded-wait mechanism when the pool is exhausted.
- Shutdown only after active leases have been returned or reclaimed per contract.
- Metrics on available, leased, pending, allocation bytes, and lease duration.

Do not allow a pool to grow unboundedly when load rises. When the pool is exhausted, decide whether to wait within bounds, fail fast, or create a new allocation within a defined budget.

## 6. Buffer pooling and trade-offs

Allocating direct buffers can be more expensive than allocating heap buffers because native memory must be allocated and metadata managed. For workloads with many similarly sized buffers used repeatedly, pooling can reduce allocation/reclamation frequency and stabilize latency.

However, pools also carry costs:

- Retaining idle buffers still consumes native memory.
- An unbounded buffer pool can retain memory long-term.
- Complex pools require managing concurrency, ownership, and shutdown.
- Oversized buffers or mismatched request sizes increase internal fragmentation.
- Borrowers forgetting to return buffers cause pool starvation.
- Returning buffers prematurely while views remain alive causes data corruption.

Measure both allocation rate and retained pool capacity. A pool with few new allocations that holds hundreds of MiB idle can still put pressure on a container.

### Choosing buffer size and count

If each buffer has capacity B and the pool retains at most N buffers, the approximate payload budget is:

**Pool payload budget = B × N**

For example, a pool with 128 buffers of 256 KiB each:

**128 × 256 KiB = 32 MiB**

This figure excludes metadata, alignment, allocator overhead, and other native allocations. Include those in the process/container memory budget.

For variable-sized buffers, consider size-classed pools or bounding by total bytes rather than object count alone.

## 7. Direct memory, mapped memory, and native memory are not the same

These terms are often used interchangeably, yet they have different scopes.

| Type | Meaning | Tracking / Reclamation |
|---|---|---|
| Direct buffer memory | Off-heap memory associated with NIO direct buffers | BufferPoolMXBean direct pool; cleanup per direct buffer/Cleaner lifecycle or pool |
| Mapped buffer memory | File region mapped into the process address space | BufferPoolMXBean mapped pool; mapping lifecycle depends on buffer/API and OS |
| JNI/native allocation | Memory allocated from native libraries or JNI, e.g., malloc/free | Tracked via native tools, NMT if instrumented, process RSS; must follow owner API |
| Thread stack | Stack memory of platform threads | Depends on thread count and stack config; freed when thread terminates |
| Metaspace | JVM class metadata | Monitor MemoryPoolMXBean/NMT; classloaders must be reclaimed |
| Code cache | Memory holding JIT machine code | Monitor via JVM metrics/NMT |
| Native library buffers | Library-specific buffers such as compression, TLS, or networking | Monitor per library tools and documentation |

Direct memory is only one part of native memory. A process can consume far more native memory than the direct buffer pool.

Mapped buffers also differ from ordinary direct buffers. File mapping maps file contents into the process address space and typically relies on the OS page cache. It is not simply a malloc'd direct buffer region. Mapping size, resident pages, and memory accounting depend on the OS/container.

With legacy FileChannel.map returning MappedByteBuffer, applications lack a standard public unmap method in Java SE to release the mapping immediately. Mappings are usually reclaimed per object lifecycle and runtime/OS mechanisms. On JDK 22 and later, FileChannel.map has an overload accepting an Arena and returning a MemorySegment, allowing the mapping to be tied to an explicitly closable scope.

## 8. Controlled native memory release with the Foreign Function & Memory API

If an application manages native allocations itself and needs deterministic release timing, the Foreign Function & Memory API (FFM) provides MemorySegment and Arena. This API was finalized in JDK 22.

Arena manages the lifetime of MemorySegments allocated within that arena. When the arena closes, segments in that scope can no longer be validly accessed and the native memory managed by the arena is freed per contract.

Example:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);

    segment.set(ValueLayout.JAVA_BYTE, 0, (byte) 7);
    byte value = segment.get(ValueLayout.JAVA_BYTE, 0);

    System.out.println(value);
}
// Arena closes and the memory managed by the arena is released.
~~~

The example uses a confined arena: only the thread owning the arena may access segments in that scope. This is a good choice when one thread manages all native operations within a short scope.

If multiple threads need to access the segment, Arena.ofShared() can be considered, but concurrency and close timing must be managed. Never close the arena while another thread is still using the segment.

### Arena does not automatically make all native allocations safe

FFM manages the lifetime of allocations created within an arena. It does not automatically manage memory that another native library mallocs itself unless the library provides an integration contract. When calling native functions, ensure:

- The segment stays alive for the entire duration native code accesses it.
- The arena is not closed before the native call finishes.
- Native code does not retain pointers after the scope ends unless permitted by the API.
- It is clear who owns the pointer and who frees it.
- Data is copied or a shared arena is used when lifetime must extend beyond the current thread.

With C/native APIs, a pointer may be retained inside the library after the Java function returns. In that case, a simple try-with-resources around the call is insufficient if native code continues using the pointer asynchronously.

### Mapped files with Arena on JDK 22+

FileChannel provides a map overload accepting an Arena in JDKs with the finalized FFM API. The mapping returns a MemorySegment whose lifetime is bound to the arena:

~~~java
try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ);
     Arena arena = Arena.ofConfined()) {

    MemorySegment mapped = channel.map(
        FileChannel.MapMode.READ_ONLY,
        0,
        channel.size(),
        arena
    );

    process(mapped);
}
// Arena closes; the mapping tied to the segment is terminated per scope.
~~~

This is an example for JDK 22 and later. Check file size, access permissions, segment limits, and ensure the segment does not escape the scope. Do not use the segment after the arena has closed.

## 9. BufferPoolMXBean for monitoring direct and mapped buffers

The JVM provides BufferPoolMXBean in java.lang.management to observe buffer pools exposed by the JVM, typically including direct and mapped.

Key values:

- getCount(): number of buffers in the pool.
- getTotalCapacity(): total buffer capacity.
- getMemoryUsed(): amount of memory reported as in use by the pool; may return -1 if undetermined.

Example:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
        "%s: count=%d, capacity=%d, memoryUsed=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getTotalCapacity(),
        pool.getMemoryUsed()
    );
}
~~~

Pool names typically include direct and mapped in HotSpot, but do not hardcode that every JVM must expose those exact two pools. Read the actual names and values from the runtime.

### Interpreting the metrics

- Continuously rising count can indicate the application is creating many buffers or keeping many buffers alive.
- Rising memoryUsed with a stable heap can indicate direct/mapped memory growth.
- TotalCapacity indicates total logical buffer capacity, not necessarily equal to resident memory on the OS.
- MemoryUsed and RSS do not necessarily match due to allocators, page mappings, committed/resident pages, and other native sources.

BufferPoolMXBean only tracks pools exposed by the JVM. It is not a tool for measuring all native memory in the process.

## 10. Native Memory Tracking and container memory

HotSpot's Native Memory Tracking (NMT) helps categorize part of the native memory managed by the JVM, such as Java heap, class metadata, threads, code, GC, and compiler. NMT must be enabled at JVM startup.

Example enabling summary mode:

~~~bash
java -XX:NativeMemoryTracking=summary -jar application.jar
~~~

Once the JVM is running, you can view the report:

~~~bash
jcmd <PID> VM.native_memory summary
~~~

If more detail is needed, detail mode can be enabled, though tracking overhead and data volume will be higher. NMT does not necessarily cover every allocation made by third-party native libraries if they are not tracked by the JVM.

To understand total process memory, combine:

- Heap used/committed/max.
- BufferPoolMXBean direct and mapped.
- NMT categories.
- Process RSS or working set.
- Container memory current/limit.
- Thread count and stacks.
- Specific metrics from native libraries or buffer pools.

### Why can a container OOM even when the heap is still low?

Suppose a container has a 1 GiB memory limit. The JVM uses 400 MiB heap, 120 MiB direct buffers, 80 MiB metaspace/code cache, 100 MiB thread stacks, and 200 MiB native/library/mapped resident memory. The total is already near 900 MiB, excluding other overhead and load fluctuations.

Looking only at 400 MiB heap and 600 MiB Xmx might suggest plenty of headroom. Yet the container accounts for total charged memory per cgroup mechanisms; upon hitting the limit, the process can be OOM killed even though heap has not reached Xmx.

Therefore, heap sizing and direct memory sizing must fit within an overall memory budget.

## 11. MaxDirectMemorySize and allocation limits

HotSpot provides the option:

~~~bash
-XX:MaxDirectMemorySize=256m
~~~

This option sets a limit on the amount of memory managed by the JVM's NIO direct buffer mechanism. When the limit is exceeded, direct buffer allocation can fail after the runtime performs appropriate reclamation/retry steps.

Keep in mind:

- This is not the limit on total process native memory.
- It does not include all JNI/native allocations or all third-party libraries.
- It does not replace the container memory limit.
- It should not be set to the entire remaining RAM.
- Pools holding idle direct buffers still consume part of this budget.
- Some libraries have their own native allocators/pools and may have separate limit configurations.

For example, a container with a 1 GiB memory limit should not set MaxDirectMemorySize=1g by default. Space must be reserved for heap, metaspace, code cache, thread stacks, GC/native runtime, libraries, and headroom.

## 12. Error handling and lifecycle scenarios

### Direct buffer allocated without clear remaining references

If a buffer becomes unreachable, the runtime can reclaim it after GC and cleanup. There is no deterministic timing for an application to rely on. If strict capacity management is required, use a bounded pool or an API with explicit lifetime.

### Buffer retained in a collection or callback

Find the reference path from GC roots. Static fields, listeners, task queues, ThreadLocal, or caches can retain buffers. Clear references per lifecycle and check views/slices.

### Buffer pool exhausted

Measure leased count, pending acquires, and lease duration. Identify which borrowers hold buffers too long. Set acquisition timeouts, limit concurrency, and reject/backpressure when the pool is full. Do not expand the pool unboundedly to hide borrowers failing to return buffers.

### Buffer returned twice

Use a stateful lease handle to guarantee single release. Double release can allow the same memory region to be handed to multiple concurrent borrowers, causing data overwrites or hard-to-reproduce bugs.

### Buffer returned while views are still in use

Never return a buffer to the pool while a slice/duplicate is still used by consumers. Establish view ownership and ensure all asynchronous tasks complete before release.

### Native memory grows while the direct pool stays stable

Investigate JNI, compression/TLS/networking libraries, mapped files, thread stacks, metaspace, code cache, and native allocators. BufferPoolMXBean is only one piece of the picture.

## 13. Procedure for diagnosing direct memory growth

1. Record heap used/committed/max, direct/mapped pool count, capacity, and memoryUsed.
2. Record process RSS and container memory current/limit at the same timestamps.
3. Inspect the number of live direct buffers and buffers in pools.
4. Check MaxDirectMemorySize configuration and library-specific limits.
5. Enable NMT when JVM native memory analysis is needed; compare baseline and diff after a load interval.
6. Capture a heap dump if Java wrappers or object graphs are suspected of retaining direct buffers.
7. Use paths to GC roots to locate collections, callbacks, threads, caches, or views holding buffers.
8. Inspect pool lease duration, pending acquires, release counts, and long-held buffers.
9. Correlate allocation growth timestamps with request rate, concurrency, task queues, and dependency latency.
10. After fixing, rerun the same workload and confirm direct memory/RSS stabilize once load subsides.

Do not conclude there is a direct buffer leak from a single increase in memoryUsed. A pool may retain buffers for reuse; an allocator may retain freed memory for reuse; mapped pages may remain resident or be reclaimed by the OS on demand. Observe trends and ownership.

## 14. End-to-end example: buffer pool for network processing

Suppose a service receives data over sockets, uses direct buffers to read payloads, and hands data off to workers for processing.

A design requires:

1. The pool owns direct buffers up to a maximum total capacity.
2. The handler acquires a lease with a timeout.
3. The handler reads data into the buffer and flips the buffer for reading.
4. If the worker processes synchronously, the handler holds the lease until processing finishes, then returns it.
5. If handed off to an asynchronous worker, lease ownership transfers to the task; the handler must not return the buffer immediately after submission.
6. If submission is rejected, the handler retains ownership and must release the lease.
7. The worker releases the lease in finally after all operations and views have finished.
8. Shutdown stops accepting new requests, waits for active leases, and then closes the pool.
9. Metrics track pool capacity, leased count, pending acquires, lease duration, and native memory.

~~~mermaid
flowchart TD
    A[Socket handler] --> B[Acquire buffer lease]
    B --> C{Lease available?}
    C -- No --> D[Timeout or reject]
    C -- Yes --> E[Read data into direct buffer]
    E --> F[Submit worker]
    F --> G{Submit succeeded?}
    G -- No --> H[Handler releases lease]
    G -- Yes --> I[Worker owns lease]
    I --> J[Process payload]
    J --> K[All views/tasks complete]
    K --> L[Worker releases lease]
    L --> M[Pool reuses or discards]
~~~

If the handler returns the buffer right after submission, the worker may read data already overwritten by another request. If the worker fails to release on exception, the pool will starve. If the pool is unbounded, native memory can climb with load bursts.

## 15. Design and operations checklist

- [ ] Identified whether buffers are heap, direct, mapped, or library native allocations.
- [ ] Benchmarked direct buffer benefits on the actual workload.
- [ ] Identified the owner of every allocation or pool.
- [ ] Consumers use buffers only while holding a lease.
- [ ] Neither buffers nor views are used after returning the lease.
- [ ] Slices/duplicates/read-only views do not unintentionally prolong allocation lifetime.
- [ ] Pool has limits on count and/or total bytes.
- [ ] Pool has an acquisition timeout and exhaustion policy.
- [ ] Released exactly once across success, exception, cancellation, and submit rejection.
- [ ] Shutdown waits for borrowers to finish before discarding allocations.
- [ ] Does not rely on System.gc() for timely native memory deallocation.
- [ ] Does not use internal Cleaner/Unsafe APIs as a regular cleanup contract.
- [ ] MaxDirectMemorySize is accounted for within the memory budget, not treated as a whole-process limit.
- [ ] BufferPoolMXBean is monitored alongside RSS, NMT, and container memory.
- [ ] Heap dump/path-to-GC-roots procedure exists when wrapper object retention is suspected.
- [ ] FFM Arena is closed only after all native accesses have finished.
- [ ] Tested peak load, pool exhaustion, timeouts, cancellation, and shutdown.

## Conclusion

Direct buffers store payloads off-heap yet still have managing Java objects linked to native memory regions. For ByteBuffer.allocateDirect, Java SE does not provide a direct public close/free; native regions are typically reclaimed after the object becomes unreachable, GC detects it, and Cleaner cleanup runs. Consequently, release timing is non-deterministic and can lag behind when the application stops using the buffer.

Slices, duplicates, and callbacks can keep original memory regions alive longer. Pools enable allocation reuse but must manage leases, bound capacity, and enforce single release. When deterministic native lifetimes are required, FFM Arena from JDK 22 onward provides explicitly closable scopes for arena-managed allocations.

For stable operations, monitor BufferPoolMXBean, native memory, process RSS, and container limits together. A stable heap does not guarantee the process has enough memory left. Clear ownership, bounded pools, scoped cleanup, and native memory measurement help prevent direct buffer leaks, pool starvation, and container OOMs.
