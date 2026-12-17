# Heap Buffers, Direct Buffers, and Selection Criteria

Java NIO provides two common ways to create a ByteBuffer: allocate() creates a heap buffer, whereas allocateDirect() creates a direct buffer. Both provide the same position, limit, capacity, flip(), clear(), and get()/put() APIs, but they place the data region in different memory areas and have different lifecycle costs.

A heap buffer stores data in a byte array on the Java heap. A direct buffer stores the data region in off-heap native memory, while the ByteBuffer object used to access that region still resides on the heap. Direct buffers can reduce some intermediate copies when performing native I/O, but allocation and reclamation are typically more expensive, are subject to separate memory limits, and do not automatically guarantee zero-copy.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, buffer selection needs to balance throughput, latency, heap pressure, native memory, buffer retention duration, and cleanup complexity. There is no single best buffer type for every workload.

## 1. How Does ByteBuffer Manage Data?

ByteBuffer is a stateful view for reading and writing bytes. It manages four key values:

- **capacity:** the maximum number of bytes the buffer can hold.
- **position:** the index of the next byte to read or write.
- **limit:** the current boundary of the region permitted for reading or writing.
- **mark:** a marked position that can be returned to via reset().

These values determine which part of the buffer currently holds valid data and which part still has free space. Capacity does not change after buffer creation; position and limit change during read/write operations.

Example of creating a buffer:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(1024);

System.out.println(buffer.capacity()); // 1024
System.out.println(buffer.position()); // 0
System.out.println(buffer.limit());    // 1024
~~~

Immediately after creation, the buffer is ready for writing: position is 0 and limit equals capacity.

## 2. What Is a Heap Buffer?

A heap buffer is created with ByteBuffer.allocate(size). The data is stored in a byte array on the Java heap, and the buffer provides access to that array.

~~~java
ByteBuffer buffer = ByteBuffer.allocate(16);

buffer.put((byte) 10);
buffer.put((byte) 20);

byte[] backingArray = buffer.array();
~~~

Heap buffers have the following characteristics:

- Data resides on the heap and is managed by the garbage collector.
- The backing array can be accessed when the API permits.
- Easy integration with Java code that operates directly on byte[].
- Allocation is typically lighter than for a direct buffer.
- Both the buffer object and backing array can be reclaimed once no longer reachable.

For pure Java data processing, protocol parsing, small payload transformations, or short-lived buffers, a heap buffer is usually a sensible starting point.

## 3. What Is a Direct Buffer?

A direct buffer is created with ByteBuffer.allocateDirect(size). The data region is allocated outside the Java heap, typically using native memory managed by the JVM.

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(16);

buffer.put((byte) 10);
buffer.put((byte) 20);

System.out.println(buffer.isDirect()); // true
System.out.println(buffer.hasArray()); // false
~~~

Direct buffers have the following characteristics:

- The data region resides outside the Java heap.
- The ByteBuffer object and its metadata still reside on the Java heap.
- There is no public backing byte[] for the application to access.
- Useful for native I/O because some providers can operate directly on that memory region.
- Allocation and reclamation costs are typically higher than for heap buffers.
- Native memory still consumes RSS and container memory.

The name direct does not mean data is transferred straight from the application to the network or disk without any copies. It describes how the buffer is stored in memory; the extent of copying depends on the API, JVM, operating system, and I/O provider.

## 4. Comparing Heap Buffers and Direct Buffers

| Criterion | Heap buffer | Direct buffer |
|---|---|---|
| Data region | Java heap | Off-heap native memory |
| Backing array | Usually available for buffers created with allocate() | No public backing array |
| Allocation | Usually cheaper | Usually more expensive |
| Reclamation | Governed by heap GC | Governed by runtime cleanup when the buffer is no longer reachable |
| Primary pressure | Heap usage and GC | Native/direct memory and RSS |
| Native I/O | May require an intermediate copy depending on the provider | May avoid some intermediate copies |
| Array code compatibility | Convenient | No direct array access |
| Common fit | Short-lived buffers, in-Java processing | Large, sufficiently long-lived, reused I/O buffers |

These are general trends, not performance guarantees across every JVM or device. Benchmark using the actual client, filesystem, network stack, and production payloads.

## 5. Heap Buffers Are Not Always Slower

Heap buffers have an advantage when data is processed primarily within Java. Code can access the backing array, use libraries that accept byte[], and let GC manage objects according to their normal lifecycle.

If a workload creates small, single-use buffers and discards them, a direct buffer may incur more native allocation and cleanup cost than the copying cost it saves.

For data that is parsed, validated, compressed, encrypted, or transformed multiple times in Java, a heap buffer can be a good choice. Direct buffers do not automatically speed up byte computations; the CPU still has to read and write the data.

## 6. Direct Buffers Can Help with Native I/O

Some NIO APIs and providers can transfer data from a direct buffer to native I/O without copying through a temporary direct buffer. With a heap buffer, the implementation may need a staging buffer to place the data into memory accessible to native code.

The benefit depends on:

- Channel type and provider implementation.
- Buffer size and number of I/O calls.
- Ratio of data read/written versus processed in Java.
- Number of buffer allocations.
- Copying behavior of the JVM and operating system.
- CPU load, memory bandwidth, and filesystem/network characteristics.

Therefore, direct buffers are often worth testing for large, repeated I/O with a lifecycle long enough for reuse. They are not the default choice for every read and write operation.

## 7. Direct Does Not Mean Zero-Copy

Zero-copy is a family of techniques that reduce or eliminate copying data between memory regions along a specific transfer path. A direct ByteBuffer is simply a buffer type whose data region is off-heap.

A pipeline using direct buffers can still perform multiple copies:

1. The network interface transfers data into a kernel buffer.
2. The kernel transfers data into the socket receive buffer.
3. The JVM or provider copies data into the direct buffer region.
4. The application copies data into another buffer for parsing.
5. The decoder creates new Strings or objects.

APIs such as FileChannel.transferTo(), transferFrom(), or OS sendfile mechanisms can take a different path. They are separate APIs/mechanisms and are not guaranteed merely by calling allocateDirect().

When optimizing copies, map out the entire data path and measure bytes copied, CPU, and throughput. Do not infer zero-copy solely from isDirect().

## 8. Position, Limit, and Capacity Operations

These three values are foundational for using ByteBuffer correctly:

- position is the index of the next element to be read or written.
- limit is the upper bound of the current read/write region.
- capacity is the fixed total capacity of the buffer.

In write mode, position advances after each put(). Limit is usually equal to capacity. In read mode, flip() sets limit to the old position and resets position to 0.

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);

buffer.put((byte) 1);
buffer.put((byte) 2);
buffer.put((byte) 3);

buffer.flip();

while (buffer.hasRemaining()) {
    byte value = buffer.get();
    process(value);
}
~~~

After flip(), only the three written bytes are treated as data to read. If you forget flip(), the code may read an unwritten region or read zero bytes depending on the limit state.

## 9. clear(), flip(), and compact()

Three commonly used operations to transition buffer state:

| Method | Effect | Use case |
|---|---|---|
| clear() | position = 0, limit = capacity | Prepare to write new data, discarding old logical contents |
| flip() | limit = position, position = 0 | Switch from writing to reading |
| compact() | Moves unread portion to the start, position after remaining data, limit = capacity | Keep unprocessed data and continue writing more |

clear() does not erase bytes in memory. It only resets position and limit; old data may remain in the memory region until overwritten. If the buffer contains secrets, clear the data according to security policy before reuse.

Example of compact():

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);

buffer.put(new byte[] {1, 2, 3, 4});
buffer.flip();

buffer.get();
buffer.get();

buffer.compact();
~~~

After two get() calls, two unread bytes remain. compact() moves them to the beginning of the buffer and sets position right after those two bytes so more data can be written.

## 10. Example: Reading Data via FileChannel

Heap buffers and direct buffers share the same ByteBuffer API, so both can be used with FileChannel:

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.READ)) {

    ByteBuffer buffer = ByteBuffer.allocate(16 * 1024);

    while (true) {
        int count = channel.read(buffer);
        if (count < 0) {
            break;
        }
        if (count == 0) {
            continue;
        }

        buffer.flip();
        while (buffer.hasRemaining()) {
            process(buffer.get());
        }
        buffer.clear();
    }
}
~~~

The example omits imports and the process function. The buffer is reused across each loop iteration, avoiding allocating a new byte array for every read. With a blocking FileChannel, the loop continues reading until EOF; when using a non-blocking channel, integrate with a selector/event loop to avoid busy-looping when read() returns 0.

To test a direct buffer, simply replace allocate() with allocateDirect() and measure the same workload. Keep the size, data, channel, and processing logic unchanged so the comparison is meaningful.

## 11. Example: Writing Data via FileChannel

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.WRITE,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING)) {

    ByteBuffer buffer = ByteBuffer.allocateDirect(8 * 1024);
    fillBuffer(buffer);

    buffer.flip();
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
}
~~~

FileChannel.write() may write fewer bytes than remaining. Therefore, code needs to loop while the buffer still has remaining data instead of assuming a single write() writes everything.

The example uses a direct buffer to illustrate I/O; it does not imply a direct buffer is necessarily faster than a heap buffer. Measure with realistic payload sizes, filesystems, and concurrency.

## 12. When to Choose a Heap Buffer?

Heap buffers are usually suitable when:

- The buffer is small or medium-sized.
- The buffer is created and discarded within a short timeframe.
- Most operations are parsing or transforming in Java.
- Libraries accept byte[] or require access to a backing array.
- Throughput is not bottlenecked by intermediate copying.
- You want a simple memory lifecycle that is easy to observe via heap metrics.

Heap buffers are also a good choice as a benchmark baseline. Only switch to direct when profiling shows copy overhead or I/O buffering is a significant bottleneck.

## 13. When to Choose a Direct Buffer?

Direct buffers are worth considering when:

- Data is frequently transferred through native I/O.
- The buffer is relatively large.
- The buffer is reused many times.
- The client/channel/library supports direct buffers efficiently.
- The workload is bottlenecked by copying or staging buffers.
- The native memory budget is accounted for and monitored.

Direct buffers must be managed under a dedicated budget. A large direct buffer pool can cause RSS and container memory to grow even when the heap remains stable.

## 14. Do Not Allocate Direct Buffers per Request

allocateDirect() can incur significant cost because the JVM must allocate native memory and set up metadata/cleanup. If the request rate is high and each request creates a new direct buffer, the application may suffer:

- Native allocation overhead.
- Pressure on cleaner/GC cleanup.
- Native memory fragmentation or allocator overhead.
- Direct memory exhaustion when cleanup cannot keep up.
- Rising and unpredictable RSS.

A common approach is to create a bounded number of buffers and reuse them. However, pooling also has costs: idle buffers continue to hold native memory and require careful lease management. Only use a pool when the benefit has been measured.

## 15. Direct Buffers Have No Public close()

ByteBuffer does not implement AutoCloseable. Traditional direct ByteBuffers have no public close() or free() method for the application to proactively release native memory.

In common JVM implementations, the direct memory region is cleaned up when the buffer and its associated views are no longer reachable, through an internal runtime mechanism. The exact timing of GC/cleanup is not guaranteed by a specific deadline.

As a result:

- Dropping references to a buffer does not mean native memory is immediately returned.
- Closing a FileChannel does not free direct buffers created by the application.
- A view, slice, or duplicate that remains reachable can keep the underlying memory region alive.
- Do not rely on reflection or Unsafe as a portable unmap/free API.

If deterministic closeable native memory lifetimes are required, consider the Foreign Function & Memory API with MemorySegment/Arena on JDK 22 or later, after checking compatibility and library contracts.

## 16. Views, Slices, and Duplicates Share the Data Region

duplicate(), slice(), and asReadOnlyBuffer() create new views. They maintain their own position, limit, and mark, but share the underlying data content with the original buffer.

~~~java
ByteBuffer direct = ByteBuffer.allocateDirect(1024);
ByteBuffer view = direct.duplicate();
ByteBuffer slice = direct.slice();
ByteBuffer readOnly = direct.asReadOnlyBuffer();
~~~

Retaining a view can keep the original direct memory region alive. Dropping the direct variable while still holding a slice does not guarantee native memory will be reclaimed.

When designing a cache or queue, account for all views and references that can retain a buffer. Do not store a small slice in a cache if it inadvertently keeps a much larger direct buffer region alive.

## 17. Distinguishing Direct Memory from Mapped Memory

Direct buffers and memory-mapped buffers are both related to off-heap memory, but they represent different types of resources:

| Type | Data source | Lifetime/characteristics |
|---|---|---|
| Heap ByteBuffer | Byte array on the Java heap | Reclaimed by GC |
| Direct ByteBuffer | Native memory allocated for the buffer | Cleanup depends on runtime reachability in the traditional API |
| MappedByteBuffer | File region mapped into address space | Tied to the file mapping; lifetime differs from FileChannel |
| MemorySegment | Memory region managed by the FFM API | Lifetime can be bound to an Arena |

Do not sum all capacities into heap usage. Mapped memory may reflect page cache and virtual address space; direct buffers use native allocations; heap buffers reside on the heap. Measure each according to its actual source.

## 18. Direct Memory Budget and MaxDirectMemorySize

In HotSpot, the `-XX:MaxDirectMemorySize` option sets the limit on total direct buffer memory managed by the NIO direct-buffer allocator. Units can use suffixes such as k, m, or g.

Configuration example:

~~~text
-XX:MaxDirectMemorySize=512m
~~~

This is an example configuration, not a universal recommendation. Calculate based on concurrent buffer count, buffer sizes, libraries using direct memory, and headroom for other native memory.

The direct memory limit is not the process's total native memory limit. Thread stacks, metaspace, code cache, JNI/native libraries, TLS/native allocators, and memory mappings can consume additional off-heap resources.

When direct memory exceeds the limit and the runtime cannot reclaim enough old regions, the application may encounter OutOfMemoryError with a message related to direct buffer memory.

## 19. Calculating Buffer Budget by Concurrency

A basic estimate for a buffer pool:

~~~text
direct buffer budget
    = buffer count in use
      x average buffer capacity
      + idle pooled buffer capacity
      + allocation headroom
~~~

For example, 80 concurrent operations, each holding one 256 KiB buffer:

~~~text
80 x 256 KiB = 20 MiB
~~~

This covers only the buffers currently in use assuming one buffer per operation. If each operation holds multiple buffers, or if the pool retains additional idle buffers, the total budget will be larger.

Replica count must also be accounted for. Each container has its own memory limit; 20 MiB of direct buffers per replica can add up substantially when multiplied across many instances and combined with heap, thread stacks, metaspace, and native libraries.

## 20. Monitoring Direct Buffers with BufferPoolMXBean

The JVM can expose buffer pool information through BufferPoolMXBean. Pools named direct and mapped are typically present:

~~~java
for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {

    logger.info(
            "name={}, count={}, capacity={}, memoryUsed={}",
            pool.getName(),
            pool.getCount(),
            pool.getTotalCapacity(),
            pool.getMemoryUsed()
    );
}
~~~

Key metrics:

- getCount(): number of buffers recorded by the JVM in the pool.
- getTotalCapacity(): total capacity of the buffers.
- getMemoryUsed(): estimated memory used by the pool; may return -1 if undetermined.

These figures are useful for observing direct buffer trends, though they are not an exact measurement of RSS. Combine them with process RSS, container memory, heap usage, and OS metrics.

Pool names and level of detail depend on the JVM implementation. Do not assume every runtime exposes identical metrics.

## 21. Heap Metrics and Direct Memory Metrics Must Be Viewed Together

Common symptom patterns:

| Heap | Direct pool | RSS/container | Likely area to investigate |
|---|---|---|---|
| Increasing | Stable | Increasing | Object retention or heap allocation |
| Stable | Continuously increasing | Increasing | Direct buffer retention or unbounded pool |
| Stable | Stable | Increasing | Thread stacks, native libraries, mapped memory, or other memory |
| Near limit | Increasing | Near limit | Both heap and native memory are creating pressure |
| Stable | Decreasing | Still high | RSS may still reflect page cache or other native allocations; inspect OS metrics |

Do not diagnose native memory leaks using a heap dump alone. A heap dump can show DirectByteBuffer wrappers and reference chains, but it does not fully describe all native allocations.

## 22. Direct Buffer Pools Need Bounds and Clear Ownership

If an application uses a direct buffer pool, define:

- Maximum number of buffers.
- Maximum total capacity retained in the pool.
- Buffer size or size classes.
- Acquire timeout or fail-fast behavior when the pool is exhausted.
- Idle eviction policy.
- Owner of each lease.
- Cleanup on operation success, error, timeout, or cancellation.
- Rules for resetting position/limit and clearing sensitive data.

Do not create an unbounded queue holding direct buffers. When load drops, idle buffers may continue holding native memory indefinitely. A pool must have bounds and a shrinking policy when capacity is no longer needed.

## 23. Example of a Buffer Lease with Cleanup

A pool abstraction can return an AutoCloseable lease so callers always return the buffer:

~~~java
try (BufferLease lease = directBufferPool.acquire()) {
    ByteBuffer buffer = lease.buffer();

    buffer.clear();
    fill(buffer);
    buffer.flip();

    writeToChannel(buffer);
}
~~~

BufferLease is an application- or library-provided abstraction, not a standard JDK class. Calling close() on the lease returns the buffer to the pool; it does not necessarily free native memory. The pool is responsible for resetting state, validating the buffer, and deciding whether to retain or discard it.

Do not allow callers to keep a ByteBuffer reference after closing the lease. If an asynchronous task continues using the buffer after the lease has been returned, the next borrower may overwrite the data while the old task is still reading it.

## 24. A Buffer Pool Is Not Always Better Than Allocation

A pool can reduce allocation churn, but it also introduces costs:

- Locking or contention during acquire/release.
- Holding idle memory.
- Managing size classes and fragmentation.
- Resetting buffers and preventing data leakage.
- Risk of use-after-release.
- Difficulty coordinating cancellation and async ownership.

If heap buffers are small and allocation is cheap, GC may handle them better than a custom pool. If direct buffers are large and allocation is expensive, pooling can be beneficial. Measure throughput, tail latency, GC pauses, native memory, and contention before deciding.

## 25. ByteBuffer Is Not a Thread-Safe Data Structure

ByteBuffer is mutable and is not designed for multiple threads to concurrently modify position/limit or contents without synchronization.

You can create duplicates or slices so each thread has its own position/limit, but the memory contents remain shared. Two views writing to the same offset still constitute a data race.

Principles:

- One owner writes to a buffer at a time, unless write regions are explicitly partitioned.
- Publish the buffer to another thread using a synchronization mechanism with happens-before semantics.
- Do not reuse a buffer before consumers have finished.
- Do not close/return a lease while another thread still holds a view.
- Use read-only views when consumers should only read, remembering that read-only does not prevent another owner from mutating the backing memory.

A read-only buffer protects through the view API; it does not create an immutable snapshot.

## 26. Streaming and Buffer Size

In a streaming pipeline, buffer size affects the number of I/O calls, memory footprint, and latency.

Small buffers:

- Reduce memory held per operation.
- Increase the number of read/write calls or callbacks.
- Can increase overhead when syscalls or scheduling are frequent.

Large buffers:

- Can reduce the number of I/O calls.
- Increase memory per operation.
- Can increase latency if the pipeline waits to accumulate enough data.
- Increase memory pressure under high concurrency.

Select buffer sizes through benchmarking. Measure across multiple sizes and concurrency levels, not just a single-request benchmark.

## 27. Backpressure and In-Flight Buffer Count

If producers create buffers faster than consumers process them, the number of in-flight buffers grows. Even if each buffer is only 64 KiB, thousands of buffers can create a large memory backlog.

A pipeline needs:

- A bounded queue or bounded number of in-flight buffers.
- Admission control before allocating buffers.
- Backpressure to slow down the producer.
- Timeouts/cancellation for stalled operations.
- Buffer release along every completion path.
- Metrics on buffers in use, idle, pending, and bytes retained.

Do not limit only the size of individual buffers. Bound the total number of buffers or total bytes held concurrently.

## 28. Reference Counting Differs from GC Reachability

Standard JDK ByteBuffer does not provide retain()/release() and does not use public reference counting. Traditional heap and direct buffers rely on reachability and runtime cleanup mechanisms.

Some libraries like Netty provide ByteBuf with reference counting. In that model:

- retain() increments the reference count when ownership is shared or transferred per contract.
- release() decrements the reference count.
- When the reference count reaches 0, the buffer is freed or returned to the allocator/pool.
- Accessing after release can cause use-after-release errors.
- Forgetting to release can cause leaks even when the Java object is no longer used in business logic.

Do not apply retain/release to standard ByteBuffer. Conversely, do not rely on GC to replace mandatory release on a reference-counted buffer.

## 29. Transferring Buffer Ownership Across Callbacks and Async Tasks

A common bug occurs when a callback receives a buffer, enqueues it to another task, and releases the buffer immediately when the callback finishes. The consumer may then read memory that has already been returned to the pool and overwritten.

When transferring ownership, choose one clear contract:

1. Copy the data into a buffer owned by the consumer.
2. Retain the reference-counted buffer per contract and release it after the consumer finishes.
3. Transfer an exclusive lease and make the consumer the new owner.
4. Use an immutable representation with an independent lifetime.

Do not retain a ByteBuffer view if the original owner has already returned the buffer to the pool. Do not release a reference-counted buffer before all consumers have finished.

## 30. Clearing Sensitive Data Before Reuse

A buffer pool can retain old data. clear() only resets position and limit; it does not zero out bytes.

If a buffer holds tokens, credentials, personal data, or sensitive payloads, establish a policy to clear it before returning it to the pool or before reusing it for another tenant/request.

~~~java
static void zeroBuffer(ByteBuffer buffer) {
    ByteBuffer view = buffer.duplicate();
    view.clear();

    while (view.hasRemaining()) {
        view.put((byte) 0);
    }

    buffer.clear();
}
~~~

The example writes zeros through a view so it does not depend on the original buffer's current position/limit. Actual security effectiveness also depends on the compiler/JVM and how data may already have been copied elsewhere; this does not guarantee every copy in the process is erased.

Do not erase a buffer while another consumer is still using it. Sensitive-data cleanup must follow ownership and synchronization rules.

## 31. Handling Direct Memory Exhaustion

Common signs:

- OutOfMemoryError stating that direct buffer memory cannot be reserved.
- Plenty of heap remains, yet direct buffer creation fails.
- Direct buffer pool capacity or memoryUsed increases without dropping.
- RSS/container memory increases despite stable heap usage.
- Latency or GC cleanup rises while the workload continuously creates direct buffers.

Investigation workflow:

1. Inspect the exception and when it occurred.
2. Read BufferPoolMXBean direct count, capacity, and memoryUsed.
3. Compare heap usage against process RSS and container memory.
4. Check the number of in-use and idle pooled buffers.
5. Trace reference chains retaining DirectByteBuffer or views.
6. Inspect code creating per-request buffers and cancellation/error paths.
7. Check MaxDirectMemorySize and other native allocations.
8. Reduce concurrency or load to restore headroom.
9. Fix ownership, pooling, and buffer budgets before raising limits.

Raising MaxDirectMemorySize without accounting for container memory can push the process past cgroup limits and cause it to be OOMKilled. Heap and direct memory share the process/container memory budget.

## 32. Benchmark Criteria for Heap and Direct Buffers

A useful benchmark keeps comparison conditions equivalent:

- Same payload sizes and iteration counts.
- Same channel, protocol, and filesystem/network.
- Same concurrency and number of concurrent buffers.
- Separate allocation cost from I/O cost when possible.
- Measure warm-up and JIT compilation.
- Measure throughput and p50/p95/p99 latency.
- Measure heap allocation rate, GC pauses, and direct memory.
- Measure process RSS and CPU.
- Test both steady state and bursts.

Do not benchmark solely with an in-RAM put/get loop and conclude that direct buffers will speed up socket/file I/O. The real path involves providers, syscalls, kernel buffers, and data-processing workloads.

## 33. Selection Decision Table

| Condition | Initial choice | Rationale |
|---|---|---|
| Small, short-lived buffer | Heap | Simple allocation, managed by GC |
| Parsing/transforming in Java | Heap | Convenient array access |
| Library requires byte[] | Heap | Avoids unnecessary copying/conversion |
| Large, repeated native I/O | Direct, requires benchmarking | May reduce staging copies |
| Long-lived reused buffer | Direct may fit | Amortizes native cost across many uses |
| Many short requests, high concurrency | Heap first, measure then decide | Avoids native allocation churn |
| Tight container memory limit | Heap/direct within total budget | Direct still counts toward RSS/container |
| Deterministic native lifetime needed | MemorySegment/Arena if suitable | Clearer closing scope than traditional direct ByteBuffer |

This table is a starting point. Make the final choice based on measured bottlenecks and actual resource limits.

## 34. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming direct buffers are always faster | Increases native memory without improving throughput | Benchmark the actual workload |
| Allocating direct buffers per request | Native allocation churn and direct memory pressure | Reuse buffers or use heap buffers |
| Thinking clear() erases data | Old secrets remain in memory | Zero per policy before reuse |
| Dropping references and assuming native memory is freed immediately | Direct memory can persist until cleanup | Bound allocations and manage lifetimes |
| Caching a slice | View keeps the underlying buffer alive | Manage all views and references |
| Sharing a mutable buffer across threads unsynchronized | Races on position and contents | Ownership, synchronization, or partitioning |
| Unbounded pool | Native memory retained indefinitely | Cap count, bytes, and apply idle eviction |
| Returning buffer to pool before consumer finishes | Use-after-release and overwritten data | Transfer ownership or retain lease |
| Confusing direct memory with mapped memory | Misdiagnosing the native memory source | Monitor each buffer pool and mapping separately |
| Monitoring only heap | Missing direct/native memory | Combine BufferPoolMXBean, RSS, and container metrics |

## 35. Buffer Selection and Operations Workflow

1. **Map the data path:** through which layers is data created, copied, parsed, encrypted, and sent?
2. **Identify APIs:** does the code require byte[], ByteBuffer, direct buffers, or reference-counted buffers?
3. **Measure baseline:** heap buffer, current size, and concurrency.
4. **Try direct:** only when profiling shows native I/O or copying is a bottleneck.
5. **Calculate memory budget:** in-use buffers, idle pool, concurrency, and replica count.
6. **Define ownership:** who acquires, who uses, and who releases/closes the lease?
7. **Bound backlog:** bounded queues, in-flight bytes, and backpressure.
8. **Set timeouts/cancellation:** every operation must have a termination path.
9. **Monitor:** heap, direct pool, RSS, container memory, and allocation rate.
10. **Load test:** steady state, burst, slow consumer, cancellation, and shutdown.

## 36. Review Checklist

- [ ] Understand the differences between heap buffers and direct buffers.
- [ ] Do not treat direct as zero-copy or always faster.
- [ ] Buffer size chosen based on benchmarks and concurrency.
- [ ] Do not allocate new direct buffers per request without justification.
- [ ] Direct memory has a dedicated budget and is accounted for in container memory.
- [ ] MaxDirectMemorySize reviewed on deployment JVMs.
- [ ] Buffer pools have limits on count and total capacity.
- [ ] Every lease is returned across success, exception, timeout, and cancellation paths.
- [ ] No views/slices retained after the original buffer is returned to the pool.
- [ ] No sharing mutable ByteBuffers across threads without synchronization.
- [ ] Distinguished ByteBuffer GC lifecycle from reference-counted ByteBuf.
- [ ] Sensitive data handled according to policy before reuse.
- [ ] Metrics exist for direct pool, heap, RSS, and container memory.
- [ ] Load tested with production-like payloads and concurrency.

Heap buffers are usually the straightforward choice for short-lived data and in-Java processing. Direct buffers can be helpful for large, repeated, reused native I/O, but they consume native memory and have a less predictable cleanup lifecycle than regular heap APIs. Choose based on the data path and benchmarks, bound total bytes retained, manage ownership of all views/leases, and track both heap and direct memory within the process/container budget.
