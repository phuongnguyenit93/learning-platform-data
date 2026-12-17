# DirectByteBuffer, File Mapping, and Off-Heap Memory Lifecycles

The Java heap is not the only memory region a JVM application uses. NIO direct buffers, memory-mapped files, native libraries, and the Foreign Function & Memory API can use memory outside the heap managed directly by the garbage collector. Off-heap memory is useful when exchanging data with native code, performing I/O, or accessing large files, yet its lifecycle differs from ordinary Java objects.

A `DirectByteBuffer` has a wrapper object residing on the Java heap, while its backing byte region can reside in native memory. When the wrapper is no longer reachable, the runtime can reclaim the native region via the implementation's cleanup mechanism; the exact timing of reclamation is not guaranteed to be immediate. A memory mapping is tied to a virtual address range mapped to a file and is affected by page cache, page faults, the operating system, and mapping lifecycle.

To manage it properly, distinguish:

1. **Direct buffer:** an off-heap byte region accessed through `ByteBuffer`.
2. **Mapped file:** a virtual address range of the process mapped to a portion of a file.
3. **Native memory:** memory allocated outside the Java heap by the JVM, native libraries, or the application.
4. **Wrapper/reference:** the Java object holding metadata and access to off-heap memory.
5. **Lifetime:** the point when the memory is freed or the mapping is closed, which may differ from when the wrapper object is no longer used.

This lesson belongs to the **Off-Heap Memory** chapter of the RUNTIME_JVM_RUNTIME module. It focuses on `DirectByteBuffer`, file mapping, memory lifecycles, memory limits, diagnosing native memory pressure, and choosing the appropriate API.

## 1. How Do Heap and Off-Heap Differ?

### 1.1 Java Heap

The Java heap holds objects created through ordinary Java allocation. The garbage collector tracks object reachability and can reclaim memory when objects are no longer reachable according to GC rules.

Example:

~~~java
byte[] payload = new byte[1024 * 1024];
~~~

This byte array is an object on the heap. It is managed along with the lifecycle of the Java object graph holding references to it.

### 1.2 Off-Heap / Native Memory

Off-heap is a practical term for memory residing outside the Java heap. Allocation sources can include:

- `DirectByteBuffer`.
- `MappedByteBuffer` or memory-mapped segments.
- Foreign Function & Memory API.
- JNI/native libraries.
- Direct/native buffers managed by frameworks or drivers.
- Runtime structures such as thread stacks, code cache, and certain metadata.

Not all off-heap memory is managed the same way. Direct buffers, mapped files, and native allocations can have different limits, observability tools, and release mechanisms.

### 1.3 Wrapper on Heap, Payload Off-Heap

A `DirectByteBuffer` is still a Java object. The wrapper object stores information such as capacity, position, limit, mark, and a reference to backing memory. The byte data can reside outside the heap.

~~~text
Java heap
  DirectByteBuffer wrapper
       |  position / limit / capacity
       |  reference / attachment / cleanup state
       v
Native memory
  [ byte ][ byte ][ byte ][ ... ]
~~~

This has two consequences:

- The garbage collector sees the wrapper and related Java references, but does not scan the entire backing byte region like a byte array on the heap.
- Releasing the wrapper and releasing the backing memory are two related steps that do not necessarily occur at the same time.

## 2. What Is a DirectByteBuffer?

### 2.1 Creating a Direct Buffer

NIO provides `ByteBuffer.allocateDirect()` to create a direct buffer:

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);
System.out.println(buffer.isDirect()); // true
~~~

`ByteBuffer.allocate()` creates a heap buffer; `allocateDirect()` creates a direct buffer. Both use the `ByteBuffer` API and share operations like `position`, `limit`, `mark`, `get`, `put`, `flip`, `clear`, and `compact`.

### 2.2 When Are Direct Buffers Useful?

Direct buffers can be useful when:

- Data is passed directly to a native I/O operation.
- A channel or native API can operate on off-heap memory.
- Intermediate copies between heap buffers and native buffers should be avoided.
- Buffers are reused frequently enough to offset native memory allocation and management costs.

Direct buffers are not automatically faster than heap buffers. Allocating a direct buffer is often more expensive than allocating small objects/arrays on the heap. For small, single-use data, native allocation and cleanup costs can outweigh copy-reduction benefits. Actual gains depend on the API, provider, operating system, buffer size, and workload usage pattern.

### 2.3 Direct Does Not Mean Zero-Copy

Direct buffers can help some I/O paths avoid copying between the heap and native memory, but they do not guarantee the entire path is zero-copy. Data can still be copied inside libraries, the kernel, the network stack, the filesystem, or devices.

Measure using JFR, profilers, allocation metrics, and real benchmarks. Do not assume that merely switching `byte[]` to `DirectByteBuffer` will increase throughput.

## 3. Using ByteBuffer Correctly

### 3.1 Position, Limit, and Capacity

Three key properties:

| Property | Meaning |
|---|---|
| Capacity | Maximum number of bytes in the buffer's backing view. |
| Position | Next read/write index. |
| Limit | Current boundary of readable/writable data. |

Example writing data and preparing to read:

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(4096);
buffer.putInt(42);
buffer.put((byte) 7);

buffer.flip(); // limit = position, position = 0

int value = buffer.getInt();
byte marker = buffer.get();
~~~

`flip()` switches the buffer from write mode to read mode. `clear()` sets `position` to 0 and `limit` to `capacity` for writing again; `clear()` does not erase bytes and does not free backing memory.

### 3.2 Writing Through a Channel May Be Partial

A single call to `WritableByteChannel.write()` does not guarantee writing the entire buffer contents. Loop until the buffer has no remaining bytes:

~~~java
buffer.flip();
while (buffer.hasRemaining()) {
    channel.write(buffer);
}
buffer.clear();
~~~

With non-blocking channels, `write()` can return `0` when no more data can be written yet. Do not spin endlessly; return to the selector/event loop per the channel's protocol.

### 3.3 Byte Order

`ByteBuffer` has a byte order. When exchanging data with native code or binary formats, set the byte order according to the protocol:

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(1024)
        .order(ByteOrder.LITTLE_ENDIAN);
~~~

Do not assume the native platform's byte order matches file/network formats. The protocol should explicitly specify endianness.

### 3.4 Direct Buffers Are Not Inherently Thread-Safe

`ByteBuffer` is not a thread-safe data structure. `position`, `limit`, and `mark` are mutable state on each buffer object. Multiple threads reading/writing the same buffer concurrently can race and corrupt cursors or contents.

`duplicate()` and `slice()` create views with independent cursors while sharing the backing byte region. Read-only views block writes through that view, but do not prevent another view from modifying the contents. Ownership, synchronization, or data partitioning must be clearly defined.

## 4. DirectByteBuffer Lifecycle

### 4.1 From Allocation to Cleanup

A direct buffer typically goes through these steps:

1. Java creates the wrapper object.
2. The JVM/JDK allocates backing memory outside the heap.
3. The application reads/writes the buffer via the `ByteBuffer` API.
4. The buffer may be passed to channels or native code.
5. When the application no longer holds references to the wrapper and related views, the buffer becomes eligible for cleanup.
6. The runtime/implementation cleans up backing memory using its internal mechanism.

On HotSpot, direct buffers typically use a `Cleaner`/cleanup mechanism to release native memory once the buffer is no longer reachable. This is an implementation detail, not a guarantee that native memory is freed as soon as a local variable goes out of scope.

### 4.2 Garbage Collection Is Not a close() API for DirectByteBuffer

`ByteBuffer` does not implement `AutoCloseable`, and its public API provides no `close()` method to release backing memory deterministically. Once the wrapper becomes unreachable, GC/cleanup can reclaim the memory afterward.

This means:

- Storing a buffer in a field or cache keeps backing memory alive.
- A reachable `slice`/`duplicate` view can continue keeping backing memory alive.
- Calling `clear()` or `compact()` does not free native memory.
- Assigning a local variable to `null` does not guarantee immediate memory return.
- `System.gc()` is only a request/hint, not a deterministic cleanup mechanism.

Do not use internal APIs or reflective access to `Unsafe`/`Cleaner` to force deallocation in ordinary application code. Those approaches are implementation-dependent, can be blocked by module access restrictions, and easily cause use-after-free if a view or native operation is still using the memory.

### 4.3 Slice and Duplicate Can Extend Lifetime

~~~java
ByteBuffer parent = ByteBuffer.allocateDirect(1024 * 1024);
ByteBuffer slice = parent.slice();
ByteBuffer duplicate = parent.duplicate();
~~~

`slice` and `duplicate` have separate cursors but share contents with the original buffer. Implementations maintain an attachment/backing relationship to ensure memory is not freed while a view is still in use.

If a pool clears references to `parent` while the application still retains `slice`, backing memory must still be kept alive. When investigating growing direct memory, inspect views, wrappers, and the object graphs holding them.

### 4.4 Pooling Direct Buffers

Because direct memory allocation and cleanup carry cost, applications can reuse buffers via pools. A pool needs to:

- Limit total capacity and buffer count.
- Limit maximum buffer size.
- Return buffers promptly once I/O or native operations complete.
- Prevent two tasks from using the same memory concurrently without an explicit protocol.
- Handle exceptions/cancellations/timeouts so buffers are always returned or discarded.
- Enforce an eviction policy for oversized or long-idle buffers.

An unbounded pool can turn garbage churn into memory retention. A pool holding thousands of large buffers after peak traffic can keep direct memory elevated even after workload drops.

~~~java
final class DirectBufferPool {
    private final ArrayBlockingQueue<ByteBuffer> buffers;

    DirectBufferPool(int count, int bufferSize) {
        buffers = new ArrayBlockingQueue<>(count);
        for (int i = 0; i < count; i++) {
            buffers.add(ByteBuffer.allocateDirect(bufferSize));
        }
    }

    ByteBuffer acquire() throws InterruptedException {
        ByteBuffer buffer = buffers.take();
        buffer.clear();
        return buffer;
    }

    void release(ByteBuffer buffer) {
        buffer.clear();
        if (!buffers.offer(buffer)) {
            // Pool is full: buffer is not retained in the pool.
            // Wrapper will become eligible for cleanup once unreferenced.
        }
    }
}
~~~

This is a minimal ownership example; production code must ensure releasing exactly once, never returning a buffer while I/O is still using it, and implementing timeout/backpressure policies. Never call `release()` twice for the same buffer, as that could allow two consumers to receive the same memory region.

## 5. Direct Memory Limits and Allocation Errors

### 5.1 MaxDirectMemorySize

HotSpot supports the flag:

~~~bash
java -XX:MaxDirectMemorySize=512m -jar service.jar
~~~

This flag sets a limit for NIO-managed direct-buffer allocations per the implementation. It is not a total limit for all native allocations in the process. Native libraries, thread stacks, Metaspace, code cache, memory mappings, and many other runtime regions may have their own mechanisms.

Defaults and how the JVM selects the maximum depend on version/vendor. Inspect actual flags via:

~~~bash
java -XX:+PrintFlagsFinal -version
jcmd <pid> VM.flags
~~~

### 5.2 Direct Buffer Memory Exhaustion

When no additional direct-buffer memory can be reserved within the limit, the application may fail with an error such as:

~~~text
java.lang.OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory
~~~

This does not necessarily mean the Java heap is full. The heap may still have plenty of room while the direct memory limit has been reached or the OS cannot allocate the needed memory.

Common causes:

- Direct buffers remain referenced for too long.
- Slices/duplicates or caches keep backing memory alive.
- Unbounded pools.
- Direct buffer allocation rate is too high and cleanup cannot keep up.
- `MaxDirectMemorySize` is too low for the workload.
- The process lacks native memory or address space.

### 5.3 Raising the Limit Does Not Replace Lifetime Management

Increasing `MaxDirectMemorySize` can help an application handle larger workloads if the container budget permits. However, if buffers are leaked or pools grow unboundedly, raising the limit only delays the error and worsens RSS/container pressure.

Before raising it, measure direct pool usage, allocation rate, lifetimes, and retained buffer counts. Correlate with heap dumps to find wrapper references and JFR to find allocation sites.

## 6. Observing Direct and Mapped Buffers with BufferPoolMXBean

The JDK provides `BufferPoolMXBean` to observe NIO-managed buffer pools. Pools such as `direct` and `mapped` can be retrieved:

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
            pool.getMemoryUsed());
}
~~~

Fields and their meanings:

| Metric | Meaning |
|---|---|
| `getCount()` | Number of buffers tracked in the pool. |
| `getTotalCapacity()` | Total capacity of buffers in the pool. |
| `getMemoryUsed()` | Estimated memory used by the pool; may differ from total capacity. |

Pool names are typically `direct` and `mapped` in HotSpot, though you should check the actual runtime. Numbers may include overhead/alignment and do not represent total process native memory.

### 6.1 Correlating with Heap and Process Memory

For a complete investigation, track simultaneously:

- Heap used/committed/max.
- Direct buffer pool count/capacity/memoryUsed.
- Mapped buffer pool metrics.
- Process RSS and container memory.
- Thread count and stack footprint.
- Metaspace and code cache.
- Native Memory Tracking if enabled.

If the heap is stable while the direct pool grows, look for `DirectByteBuffer` wrappers and pool retention. If direct/mapped pools are stable while RSS grows, investigate native libraries, mappings, thread stacks, and other NMT regions.

## 7. What Is a Memory-Mapped File?

### 7.1 Mapping a File into the Process Address Space

Memory mapping associates a process virtual address region with a portion of a file. The application reads/writes the mapped region like accessing memory; the operating system manages paging file pages into RAM as needed.

Mapped files can be useful when:

- Accessing large files by region.
- Reading structured data at specific offsets.
- Sharing file data across processes according to OS semantics.
- Avoiding certain explicit read/write copy operations.

Mapping does not mean the entire file is loaded into RAM immediately. Pages may be faulted in on access; page faults and page cache still carry costs. A random-access workload over a large file can cause heavy page faults and I/O.

### 7.2 MapMode

`FileChannel` provides three main modes:

| Mode | Behavior |
|---|---|
| `READ_ONLY` | Read-only mapping; cannot write through the buffer/segment. |
| `READ_WRITE` | Changes to the mapped region can be written back to the file. |
| `PRIVATE` | Copy-on-write; changes are not published as updates to the original file. |

Choose the mode based on intent. Do not use `PRIVATE` if updates are expected to be shared with other processes.

### 7.3 MappedByteBuffer

Traditional API:

~~~java
try (FileChannel channel = FileChannel.open(
        path, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
    MappedByteBuffer mapped = channel.map(
            FileChannel.MapMode.READ_WRITE, 0, channel.size());

    byte first = mapped.get(0);
    mapped.put(0, (byte) (first + 1));
    mapped.force();
}
~~~

`MappedByteBuffer` is a type of `ByteBuffer`. It can be read/written using buffer operations, while its backing memory represents the file mapping region rather than an ordinary heap byte array.

### 7.4 Closing FileChannel Does Not Unmap the Mapping

After creating a mapping, closing the `FileChannel` does not necessarily release the mapping. The mapping has its own lifetime and can remain accessible after the channel has closed.

Traditional `MappedByteBuffer` provides no public `close()` method to unmap at a deterministic time. Mapping reclamation typically depends on cleanup when the buffer becomes unreachable and on the implementation/runtime. This can cause issues when:

- The application needs to map/unmap files repeatedly.
- Files need to be deleted or replaced immediately.
- The process runs on Windows, where a live mapping can block file deletion/renaming.
- A large mapping is retained by a cache or view.

Do not assume `channel.close()` means the mapping is gone.

## 8. force(), Persistence, and File Consistency

### 8.1 Flushing Mapping Changes

With a `READ_WRITE` mapping, `MappedByteBuffer.force()` requests writing modifications made through the mapping out to storage per the API contract. There is also a `force(index, length)` overload on supported JDKs to restrict the forced range.

`force()` can incur significant I/O and latency. Do not call it after every byte update if the workload does not require that synchronization level.

### 8.2 force() Does Not Replace a Storage Protocol

`force()` does not automatically create a transaction across multiple fields or records. If an application updates a data structure spanning multiple byte regions, a crash between writes can still leave an inconsistent state.

File format design should consider:

- Headers/versions and checksums.
- Writing data before updating a commit marker.
- Journaling or copy-on-write.
- Metadata synchronization and update ordering.
- Crash recovery strategies.

Final durability guarantees also depend on the filesystem, storage device, and operating system. If file content/metadata guarantees are required by a specific protocol, consult `FileChannel.force()` documentation and platform rules.

### 8.3 PRIVATE Mapping

Modifications via a `PRIVATE` mapping are copy-on-write and should not be used as a way to write the underlying file. Do not expect `force()` to turn `PRIVATE` changes into updates to a shared file.

## 9. Mapped Memory Lifecycle and MemorySegment

### 9.1 The Problem with Traditional MappedByteBuffer

`MappedByteBuffer` has no public `close`/`unmap` API. Mappings can outlive the channel and be cleaned up only after the buffer becomes unreachable. When deterministic lifetimes are needed, this is difficult to manage, especially when repeatedly mapping many files or large regions.

### 9.2 Foreign Function & Memory API

Since JDK 22, the Foreign Function & Memory API has been finalized. This API provides `MemorySegment` and `Arena` to manage off-heap memory with clearer lifetimes.

`Arena` defines the lifetime scope of native memory or mapped segments. When closing an `Arena`, segments within that scope can no longer be validly accessed and resources tied to the arena are freed per the API contract.

### 9.3 Mapping a File into a MemorySegment on JDK 22+

`FileChannel` has a `map` overload accepting an `Arena` and returning a `MemorySegment`:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (Arena arena = Arena.ofConfined();
     FileChannel channel = FileChannel.open(
             Path.of("records.bin"),
             StandardOpenOption.READ,
             StandardOpenOption.WRITE)) {

    MemorySegment mapped = channel.map(
            FileChannel.MapMode.READ_WRITE,
            0,
            channel.size(),
            arena);

    byte first = mapped.get(ValueLayout.JAVA_BYTE, 0);
    mapped.set(ValueLayout.JAVA_BYTE, 0, (byte) (first + 1));
    mapped.force();
}
~~~

This example assumes the file has at least one byte; production code should check size before accessing offset 0. When the `try` block exits, the `Arena` is closed and the mapping tied to the arena ends its lifetime. The channel is also closed via try-with-resources.

JDK 21 provides the FFM API as a preview; from JDK 22 onward it is finalized. Verify the exact JDK baseline and available modules/APIs before use.

### 9.4 Confined and Shared Arena

- `Arena.ofConfined()` creates an arena bound to the owning thread; only that thread may access segments under scope rules.
- `Arena.ofShared()` allows multiple threads to access segments, though the application must still synchronize mutable data and coordinate closing the arena.

Closing an arena while another thread is still accessing a segment is a lifetime violation. Before closing, ensure all consumers have finished or stopped accessing it.

### 9.5 MemorySegment and Bounds/Lifetime Checks

`MemorySegment` provides offset-based access, bounds checking, and liveness checks. It supports `long` sizes, making it suitable for regions larger than `ByteBuffer`'s `int` capacity limit.

Operations such as `asSlice()` create views of the same memory region. Views remain subject to the original scope/arena lifetime. Closing the arena invalidates views belonging to that scope.

`MemorySegment` does not make data thread-safe by itself. Bounds/lifetime checks help avoid certain access bugs, but do not replace synchronization or ownership protocols.

## 10. DirectByteBuffer vs. MemorySegment: Which API to Choose?

| Need | Appropriate choice |
|---|---|
| NIO/channel API requiring `ByteBuffer` | `DirectByteBuffer` or heap `ByteBuffer` based on measured performance. |
| Reusable direct buffers needed | `DirectByteBuffer` with a bounded pool and clear ownership. |
| Traditional file mapping compatible with older JDKs | `FileChannel.map()` returning `MappedByteBuffer`, with careful lifetime management. |
| File mapping with deterministic lifetime on JDK 22+ | `FileChannel.map(..., Arena)` returning `MemorySegment`. |
| Scoped native memory allocation | `Arena.allocate()` and `MemorySegment`. |
| Calling native functions with explicit layout/ownership | FFM API or JNI depending on compatibility requirements. |
| Small, single-use buffers | Heap `ByteBuffer`/`byte[]` is usually simpler; benchmark before switching to direct. |

No API is universally fastest. Choose based on lifetime, integration APIs, compatibility requirements, native resource control, and measured numbers.

## 11. Common Lifecycle Mistakes

### 11.1 Keeping Buffers in Unbounded Caches

A cache keeping `DirectByteBuffer` wrappers alive also keeps their backing memory alive. A cache capped by entry count without accounting for total capacity can still retain excessive native memory if individual buffers are large.

Solutions:

- Cap by total bytes, not just entry count.
- Set a maximum buffer size.
- Evict idle or over-budget buffers.
- Monitor direct pool capacity and `memoryUsed`.
- Consider reusing buffers by size class.

### 11.2 Allocating a Direct Buffer for Every Request

~~~java
Response handle(Request request) {
    ByteBuffer buffer = ByteBuffer.allocateDirect(request.size());
    // Encode, send, wait, parse...
    return response;
}
~~~

At high request rates, allocating direct memory per request can create allocation pressure, cleanup delays, and native memory spikes. Consider heap buffers, bounded pools, or shared buffers with clear ownership protocols.

### 11.3 Returning a Buffer to a Pool Before I/O Completes

With asynchronous I/O, the native layer may still be reading the buffer after the submit method returns. If the pool hands that buffer to another request too early, data gets overwritten while the old operation is still using it.

Only release when the completion/cancellation protocol confirms the operation no longer accesses the memory region. If cancellation does not guarantee the native operation has stopped, keep the buffer until actual completion occurs.

### 11.4 Slicing and Forgetting References

A small slice can keep the backing memory of a very large buffer alive. For instance, taking a 1 KiB slice from a 64 MiB buffer and caching that slice can keep the entire backing allocation alive via attachment.

If you need to retain a small portion long-term, consider copying that portion into an appropriately sized small buffer rather than keeping a view of a large region.

### 11.5 Repeatedly Mapping Files Without Managing Lifetimes

If an application continuously creates mappings and retains `MappedByteBuffer` instances in collections or views, mapped memory can grow. Closing `FileChannel` is not enough to unmap.

On JDK 22+, consider `MemorySegment` tied to an `Arena` to close mappings intentionally. On older APIs, manage references and open mapping counts; design concurrent mapping limits and verify behavior on the target OS.

## 12. Diagnosing Off-Heap Memory Pressure

### 12.1 Symptoms

- Heap used is stable while process RSS rises.
- Direct buffer pool `memoryUsed` grows continuously.
- Mapped buffer count/capacity increases.
- Error `Cannot reserve direct buffer memory`.
- Container `OOMKilled` even without a Java heap `OutOfMemoryError`.
- Native allocations fail or the process cannot map additional address ranges.
- Files cannot be deleted/replaced on Windows due to active mappings.

### 12.2 Reading BufferPoolMXBean

Periodically record `count`, `totalCapacity`, and `memoryUsed` of direct/mapped pools. Observe trends before, during, and after peak:

- If count and capacity rise and then drop, cleanup/pooling may be tracking the workload.
- If count rises continuously, wrappers or mappings may be retained.
- If capacity stays high and does not drop after traffic subsides, a pool may be retaining buffers for reuse or references have not been released.
- If a heap dump shows many `DirectByteBuffer` wrappers, inspect dominators/paths to GC roots.

### 12.3 Native Memory Tracking

On HotSpot, Native Memory Tracking can be enabled at startup:

~~~bash
java -XX:NativeMemoryTracking=summary -jar service.jar
~~~

Then:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
~~~

NMT helps categorize certain native memory groups tracked by HotSpot. It is not a complete counter for every external native library allocation or every OS mapping. Use it alongside RSS, `BufferPoolMXBean`, and application metrics.

### 12.4 JFR

JFR supports analyzing allocations, GC, threads, I/O, and certain buffer/runtime events depending on the JDK. Recording:

~~~bash
java -XX:StartFlightRecording=filename=offheap.jfr,settings=profile,duration=120s -jar service.jar
~~~

Or attach:

~~~bash
jcmd <pid> JFR.start name=offheap settings=profile duration=120s filename=offheap.jfr
~~~

Correlate allocation stacks, GC, thread activity, and timestamps when RSS/direct pools rise. JFR sampling does not necessarily record every allocation; use it to locate sources and patterns.

### 12.5 Heap Dumps Find Wrappers, Not the Full Payload

A heap dump can show `DirectByteBuffer` objects, views, attachments, and the object graph retaining them. It does not display the full byte content of native backing memory like an ordinary heap `byte[]`.

Use the dominator tree and path to GC roots to identify:

- Which cache/pool holds buffers.
- Which `ThreadLocal` or task holds references.
- Which slices/duplicates remain alive.
- Which mapping wrappers remain referenced.
- Which lifecycle paths fail to release references upon completion.

## 13. Design and Operational Workflow

1. **Identify the memory type:** `DirectByteBuffer`, mapped file, FFM segment, or native library allocation.
2. **Choose the API by need:** NIO `ByteBuffer`, `FileChannel` mapping, or `MemorySegment`/`Arena`.
3. **Define the owner:** which component is responsible for allocating, using, returning to a pool, or closing the arena?
4. **Define the lifetime:** when does the operation start using the memory and what event proves no consumer remains?
5. **Set limits:** total direct bytes, mapping count, buffer size, pool size, and concurrency.
6. **Avoid retaining longer than needed:** do not keep small views of large backing regions unnecessarily.
7. **Protect concurrent access:** cursor state, buffer contents, and close/unmap must follow a clear protocol.
8. **Measure metrics:** `BufferPoolMXBean`, RSS, NMT, JFR, and container memory.
9. **Test failure modes:** direct memory exhaustion, map failures, native allocation failures, and `OOMKilled`.
10. **Test lifecycle paths:** success, exceptions, timeouts, cancellations, retries, and shutdown must all release properly.
11. **Test on target OS:** especially file mapping, unmapping, deletion/replacement, and paging behavior.
12. **Benchmark:** compare heap buffers, direct buffers, mappings, and streaming under realistic payloads and concurrency.

## 14. Example: Choosing Direct Buffers for a Network Pipeline

A pipeline reads data from sockets, parses headers, and forwards payloads to a native library. There are three options:

| Option | Pros | Cost/risk |
|---|---|---|
| Heap `ByteBuffer` | Simple allocation, GC-managed; suitable for small data. | Some native I/O paths may require staging/copying. |
| Per-request `DirectByteBuffer` | Can fit native I/O well. | Expensive allocation/cleanup; easily creates direct memory pressure. |
| Pooled direct buffers | Reuses backing memory and reduces allocation churn. | Requires bounded pool, strict ownership, and accurate completion lifecycle. |

If choosing a pool:

1. Select a few size classes matching payload distribution.
2. Set a maximum total byte cap across all pools.
3. Acquire a buffer before reading.
4. Read/write respecting `position`/`limit`.
5. Release only after native/I/O completion confirms it is no longer in use.
6. Clear cursors when returning to the pool; do not confuse `clear()` with zeroing.
7. Emit metrics for leased buffers, idle buffers, and retained bytes.

If the native library retains pointers asynchronously, use a completion handle/reference count so the buffer is not reused prematurely. A Java call returning does not necessarily mean native code has finished.

## 15. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| `DirectByteBuffer` has no object on the heap. | The wrapper is still a Java object; backing bytes reside off-heap. |
| Direct buffers are always faster than heap buffers. | Benefits depend on the I/O path, size, reuse, and allocation cost. |
| Direct buffers are zero-copy. | They may avoid some copies; the end-to-end I/O path may still copy. |
| Calling `clear()` frees direct memory. | `clear()` only resets position/limit; backing memory remains. |
| Setting a buffer variable to `null` immediately frees native memory. | The wrapper becomes eligible for GC; cleanup timing is non-deterministic. |
| Closing `FileChannel` unmaps `MappedByteBuffer`. | The mapping has its own lifetime and can persist after channel close. |
| `MaxDirectMemorySize` limits all off-heap memory. | This flag is not a global cap for all native/mapped memory. |
| Free heap guarantees direct allocation succeeds. | Direct memory, native address space, or container budgets can be exhausted separately. |
| Mapped files are always completely in RAM. | Mappings use virtual addresses; pages load on access and incur page faults. |
| `force()` creates a file transaction. | `force()` requests flushing mapping changes; transactions/recovery need their own protocol. |
| `slice()` creates an independent memory region. | Slices share backing memory and can extend the original region's lifetime. |
| JDK 24 or FFM automatically prevents all leaks. | Explicit-lifetime APIs help management; applications must still close promptly and avoid extra references. |

## 16. Pre-Production Checklist for Off-Heap Memory

- Proven via representative benchmarks that direct/mapped memory provides a benefit.
- Identified which APIs require direct buffers and which accept heap buffers.
- Distinguished wrapper objects from backing memory.
- Defined an owner/lifetime for every buffer or mapping.
- Capped total bytes in pools and concurrent mapping counts.
- Confirmed asynchronous/native operations complete before release/reuse.
- Accounted for `slice`/`duplicate`/read-only views in lifetimes.
- Measured direct and mapped pools via `BufferPoolMXBean`.
- Set an appropriate `MaxDirectMemorySize` if using HotSpot NIO direct buffers.
- Accounted for native/mapped memory within the container RSS budget.
- Enabled NMT/JFR when needed and understood coverage limits.
- Handled exceptions, cancellations, timeouts, and shutdown to avoid memory leaks.
- Verified mapping/unmapping behavior on the target OS.
- Designed persistence/recovery protocols if mappings update files.
- Evaluated FFM `MemorySegment`/`Arena` if deterministic lifetimes are needed on JDK 22+.

## 17. Key Takeaways

- `DirectByteBuffer` is an on-heap wrapper pointing to off-heap backing memory; wrapper and backing memory have linked lifecycles, though cleanup does not necessarily happen immediately.
- Direct buffers can reduce certain copies in native I/O, but do not guarantee zero-copy or faster performance than heap buffers.
- `clear()`, `flip()`, `compact()`, `slice()`, and `duplicate()` do not themselves free backing memory; views can keep the original region alive.
- `DirectByteBuffer` has no public `close()`; avoid using internal `Unsafe`/`Cleaner` to force cleanup.
- Direct buffer pools must cap total bytes, sizes, and concurrency, and define clear ownership/completion protocols.
- `MaxDirectMemorySize` applies to NIO-managed direct-buffer allocations per implementation, not total native memory.
- `BufferPoolMXBean` reports `count`, `totalCapacity`, and `memoryUsed` for runtime-exposed pools; correlate with RSS/NMT.
- `MappedByteBuffer` maps a file into virtual address space; closing `FileChannel` does not mean the mapping has been unmapped.
- `force()` requests flushing mapping changes per the API, but does not provide transactions or crash recovery protocols.
- FFM `MemorySegment`/`Arena` since JDK 22 enables clearer native/mapped memory lifetime management; coordinate thread access and closing.
- Off-heap pressure can occur even when the Java heap has free space; monitor direct/mapped pools, native allocations, and container memory.
- Only use off-heap memory when the workload proves a benefit and the application can fully manage lifetime, limits, cleanup, and diagnostics.
