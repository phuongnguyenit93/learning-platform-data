# Setting Limits and Monitoring Direct Memory Pressure

## Objectives

The heap is not the entirety of memory used by a Java application. Direct buffers, native memory regions, memory-mapped files, thread stacks, metaspace, code cache, and native libraries can all increase process memory usage. Consequently, a JVM may have plenty of free heap while the process or container is near its memory limit.

Direct memory is often used when an application needs to exchange data with I/O or native libraries without keeping all data on the heap. This benefit comes with a responsibility: you must set limits, manage buffer lifetimes, and monitor off-heap memory as well.

Within the runtime resource management module, this lesson enables learners to:

- Distinguish Java heap, direct buffer memory, mapped memory, and native memory.
- Understand the effective scope of the -XX:MaxDirectMemorySize option.
- Monitor direct and mapped buffers using BufferPoolMXBean and JMX.
- Use Native Memory Tracking (NMT) to investigate parts of HotSpot native memory.
- Cross-reference heap, process RSS, and cgroup/container memory to establish appropriate budgets.
- Recognize direct-buffer exhaustion and distinguish it from heap OOM or container OOM kills.
- Bound buffers, pools, payloads, and concurrency to avoid uncontrolled memory growth.

## 1. Heap, direct memory, and native memory

**Java heap** is the memory region the JVM uses for objects and arrays managed by the garbage collector. The -Xmx option sets the JVM's maximum heap limit.

**Direct buffer memory** is memory allocated off-heap for direct buffers, typically created via ByteBuffer.allocateDirect() or related NIO APIs. The ByteBuffer object still exists on the heap, while the data region it represents resides off-heap.

**Mapped memory** is a process address range mapped from a file or storage region. MappedByteBuffer allows accessing mapped data like a buffer. Which file pages are actually resident in RAM depends on how the OS uses and manages the page cache; the size of the mapped file does not mean the entire size is always in RSS.

**Native memory** is a broader concept, encompassing regions allocated off-heap by the JVM, native libraries, or application code. Examples include:

- Thread stacks and thread-specific native data regions.
- Metaspace and class metadata.
- JIT code cache.
- Internal GC and JVM structures.
- Direct buffers and other native allocations.
- JNI or third-party native libraries.
- Memory mappings and certain shared OS regions.

These categories can be observed with different tools. Do not sum or compare them as completely independent regions if tools have overlapping accounting or use different reserved/committed concepts.

### Process memory diagram

~~~text
Process / Container memory
|
+-- Java heap                 <- -Xms / -Xmx, GC manages objects
|
+-- Direct buffer memory      <- NIO direct buffers
|
+-- Mapped files              <- file-backed mappings
|
+-- JVM native memory
|   +-- Metaspace
|   +-- Thread stacks
|   +-- Code cache
|   +-- GC / compiler / runtime structures
|
+-- Native libraries / JNI / allocator
|
+-- Runtime, OS and other process overhead
~~~

The diagram only illustrates the categories to consider when budgeting. Specific classifications depend on the JVM, operating system, container runtime, and measurement tool.

## 2. How does DirectByteBuffer work?

NIO provides ByteBuffer.allocateDirect() to create direct buffers:

~~~java
import java.nio.ByteBuffer;

ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);
~~~

In the example, the buffer has a 1 MiB capacity. The Java object used to manipulate the buffer resides on the heap; the backing data region is allocated off-heap.

Direct buffers can be useful when:

- Data is transferred directly to or received from I/O channels.
- Native libraries need access to off-heap memory.
- The application processes large data blocks and can reuse buffers.
- Avoiding copies between the heap and native regions yields a measured benefit.

Direct buffers are not faster than heap buffers in every situation by default. Allocating direct memory is usually more expensive than allocating ordinary objects, reclamation has its own lifecycle, and operating on buffers still carries cost. For small data or single-use buffers, heap buffers may be more appropriate.

### Capacity, limit, and position are not allocated size

ByteBuffer properties have distinct meanings:

- capacity() is the maximum number of bytes the buffer was created to hold.
- limit() is the current read/write boundary.
- position() is the current read/write index.
- remaining() is the number of bytes remaining to be read or written in the current state.

Changing position, limit, or calling clear() does not reduce allocated direct memory. clear() only resets the buffer's read/write state.

### Slice and duplicate share memory

slice() and duplicate() create new buffer views that typically share the same backing data region as the original buffer. They do not imply allocating a copy of the same size.

~~~java
ByteBuffer original = ByteBuffer.allocateDirect(4096);
ByteBuffer view = original.slice();
ByteBuffer duplicate = original.duplicate();
~~~

In the example, view and duplicate have their own wrapper objects on the heap while sharing original's backing data. If a view remains retained, the backing memory can continue to stay alive. Do not sum the capacity of all views as though each view were an independent direct allocation.

## 3. Setting limits with MaxDirectMemorySize

On the HotSpot JVM, the option:

~~~text
-XX:MaxDirectMemorySize=<size>
~~~

sets a limit on the total allocation capacity of NIO direct buffers managed by the JVM under this mechanism. Syntax example:

~~~bash
java -XX:MaxDirectMemorySize=512m -jar app.jar
~~~

512m is only an illustrative value. Do not copy this value into production without budgeting and measuring the workload.

### What does this limit apply to?

This is not a limit on the process's entire native memory. It does not replace limits on heap, metaspace, thread stacks, code cache, native libraries, or memory mappings. JNI code or native libraries performing their own allocations can consume memory outside this direct buffer limit.

Mapped buffers have their own pool and memory behavior; do not assume all file mapping regions are accounted against the same MaxDirectMemorySize budget. Monitor direct and mapped pools separately via BufferPoolMXBean.

If not explicitly set, the default value is chosen by the JVM. On HotSpot, a value of 0 means the JVM selects the maximum for direct-buffer allocations automatically; do not assume defaults are identical across all JVMs or configurations. Check the actual runtime and measure usage.

### How to choose a limit?

Setting the limit too low can cause the application to hit OutOfMemoryError when direct buffers are still needed. Setting it too high can allow direct memory to compete with the heap and other native regions, leading to container OOM kills.

Selection procedure:

1. Measure direct buffer memory during normal workloads and peak load.
2. Determine which portion consists of buffers actively in use versus buffers waiting in pools for reuse.
3. Calculate maximum buffer capacity by request, connection, and concurrency.
4. Reserve headroom for heap, metaspace, thread stacks, GC, code cache, native libraries, and page cache.
5. Set a direct memory limit consistent with container limits and operational goals.
6. Test peak load, bursts, and scenarios where buffers are not reclaimed quickly enough.

Do not treat MaxDirectMemorySize as a fix for a leak. If the application retains buffers after work finishes, raising the limit only postpones memory exhaustion.

## 4. Monitoring direct and mapped buffers with BufferPoolMXBean

Java provides BufferPoolMXBean in the java.lang.management package to observe buffer pools exposed by the JVM. On HotSpot, pools named direct and mapped are typically present; newer versions may include additional pools for mapped non-volatile memory.

Three key metrics:

- getCount(): number of buffers in the pool.
- getTotalCapacity(): total capacity of buffers in the pool.
- getMemoryUsed(): estimated memory used by the pool.

memoryUsed and totalCapacity are not necessarily equal. Alignment, allocator overhead, and implementation details can cause the two figures to differ. If the JVM cannot determine a value, the API may return -1; handle that case when exporting metrics.

### Reading metrics from Java

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.util.List;

public class BufferPoolMetrics {
    public static void main(String[] args) {
        List<BufferPoolMXBean> pools =
            ManagementFactory.getPlatformMXBeans(
                BufferPoolMXBean.class
            );

        for (BufferPoolMXBean pool : pools) {
            System.out.printf(
                "%s count=%d capacity=%d memoryUsed=%d%n",
                pool.getName(),
                pool.getCount(),
                pool.getTotalCapacity(),
                pool.getMemoryUsed()
            );
        }
    }
}
~~~

Values are returned in bytes. They can be converted to MiB for display:

~~~java
double usedMiB = pool.getMemoryUsed() / (1024.0 * 1024.0);
~~~

This snippet only reads values at the moment of invocation. To track trends, export metrics periodically through the application's metrics/JMX system.

### Reading via JMX

BufferPoolMXBeans are registered as MBeans in the platform MBean server. Object names typically take the form:

~~~text
java.nio:type=BufferPool,name=direct
java.nio:type=BufferPool,name=mapped
~~~

You can use JConsole, VisualVM, or a JMX monitoring system to read the Count, TotalCapacity, and MemoryUsed attributes. Pool names and MBeans should be verified on the running JVM; do not assume every distribution exposes the exact same set of pools.

Remote JMX must be properly configured and secured. Never expose an unauthenticated JMX management port to public networks. Prefer local management mechanisms with authentication, network restrictions, and least-privilege access.

### Metrics to observe over time

| Metric | Meaning | Signs Requiring Investigation |
| --- | --- | --- |
| Direct buffer count | Number of direct buffers currently recorded by the pool | Keeps rising after load stops |
| Direct total capacity | Total capacity of direct buffers | Approaching direct memory limit |
| Direct memory used | Estimated memory currently used by the direct pool | Rising rapidly or failing to drop across load cycles |
| Mapped count/capacity/used | Count and capacity of mapped buffers | Mappings persist longer than expected lifecycle |
| Heap used | Heap usage level | Heap is stable while process memory continues rising |
| Process RSS | Resident memory of the process | Exceeds known heap and buffer pools by a wide margin |
| Container memory | Memory charged to the cgroup/container | Approaching memory limit or OOM killed |

Do not conclude a leak from a single measurement. Observe as load rises, as load drops, and after requests/tasks have completed.

## 5. Tracking native memory with Native Memory Tracking

Native Memory Tracking (NMT) is HotSpot's mechanism for tracking several internal JVM memory categories. NMT is helpful when you need to see how metaspace, threads, code, GC, and other runtime categories change.

NMT must be enabled at JVM startup. Example:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

If call-site–level detail is needed and higher overhead is acceptable, you can use:

~~~bash
java -XX:NativeMemoryTracking=detail -jar app.jar
~~~

summary provides statistics by category; detail provides finer-grained information and usually consumes more resources. Choose the mode based on the investigation goal and measure overhead in an appropriate environment.

### Viewing the summary

~~~bash
jcmd <pid> VM.native_memory summary
~~~

You can specify display units:

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

NMT typically displays reserved and committed:

- **Reserved** is the reserved virtual address range.
- **Committed** is the portion of memory committed for JVM use according to its management model.

Committed does not completely equate to RSS; the operating system may not have backed all committed pages with resident RAM yet. Nor does reserved mean the entire region occupies physical RAM.

### Comparing over time with a baseline

Set a baseline after the application has started and stabilized:

~~~bash
jcmd <pid> VM.native_memory baseline
~~~

After a load interval or after reproducing the issue:

~~~bash
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

The diff reveals which native memory categories grew since the baseline. Details can be viewed if the JVM was started with NMT detail:

~~~bash
jcmd <pid> VM.native_memory detail
~~~

Depending on the JDK, syntax and supported options may differ; check jcmd <pid> help VM.native_memory on the actual JVM.

### Limitations of NMT

NMT tracks allocations within the scope HotSpot instruments. It is not a tool for measuring total process memory and does not cover every allocation from third-party native libraries or every OS-managed region. Do not use NMT alone to conclude that direct buffers, JNI, or memory-mapped files have no issues.

Cross-reference NMT with BufferPoolMXBean, process RSS, cgroup metrics, and appropriate native tools. If NMT does not explain the RSS difference, investigate allocators, JNI, native libraries, and mappings.

## 6. Memory budgeting for JVM and container

-Xmx only limits maximum Java heap. The container memory limit must encompass both the heap and off-heap regions that can become resident.

A conceptual budget model:

~~~text
Container memory budget
  >= Heap usage / headroom
   + Direct buffer budget
   + Metaspace
   + Thread stacks
   + Code cache
   + GC / JVM native structures
   + JNI / native libraries
   + Mapped pages and other process memory
   + Safety headroom
~~~

This is a component checklist, not an exact additive formula for RSS. Some regions are reserved without being resident; page cache and mapped memory follow cgroup accounting rules; metrics may overlap. Use actual operational measurements to select headroom.

### Illustrative budget example

Suppose a container has a 4 GiB memory limit. A trial configuration might allocate:

| Component | Hypothetical Budget |
| --- | ---: |
| Max Java heap (-Xmx) | 2.5 GiB |
| Direct buffers | 512 MiB |
| Metaspace, code cache, GC, and JVM native | 350 MiB |
| Thread stacks and native libraries | 250 MiB |
| Headroom for peaks, mappings, and measurement variance | 400 MiB |
| Planned total | 4 GiB |

The figures only illustrate how to partition a budget. Do not infer production suitability without measuring heap live set, direct pools, thread counts, native allocations, and RSS under peak load. -Xmx is a heap cap, not a guarantee that the heap always commits the full 2.5 GiB.

### Thread stacks also consume native memory

Each platform thread has its own stack. Stack size can be configured with -Xss, yet actual memory depends on thread count, committed stack portions, and OS management.

If an application creates too many threads, native memory can grow even if the heap does not grow correspondingly. Counting threads, bounding executors, and avoiding thread-per-request creation are part of native budgeting.

### Container metrics

With cgroup v2, commonly used files include:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
~~~

memory.current indicates the memory currently charged to the cgroup; memory.max indicates the limit; memory.stat provides a category breakdown; memory.events helps detect events such as high or OOM. Paths may differ when the process runs in a sub-cgroup or the runtime mounts filesystems differently.

With container runtimes, you can cross-reference using docker stats or orchestrator metrics. On Kubernetes, inspect memory usage, memory limits, OOMKilled status, and node/container metrics.

## 7. Recognizing direct memory exhaustion

When a direct buffer allocation cannot be satisfied within allowed limits, the application may encounter an error such as:

~~~text
java.lang.OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory
~~~

Exact message details depend on the JDK. Causes can include:

- Total retained direct buffers approaching MaxDirectMemorySize.
- Buffers no longer needed yet wrapper objects remain reachable.
- Buffers already unreachable yet cleanup/reclamation has not occurred in time.
- Pools retaining too many idle buffers or lacking bounds.
- Concurrency bursts allocating many buffers simultaneously.
- Each request creating multiple direct buffer copies or views that prolong backing buffer lifetimes.

### Distinguishing OOM types

| Symptom | Area to Inspect First |
| --- | --- |
| OutOfMemoryError: Java heap space | Heap, retained objects, -Xmx, GC, and object graph |
| OutOfMemoryError: Cannot reserve ... direct buffer memory | Direct buffer pool, direct memory limit, and buffer lifetime |
| OutOfMemoryError: Metaspace | Class metadata, classloader lifecycle, and metaspace limit |
| OutOfMemoryError: unable to create native thread | Thread count, stack size, process/thread limits, and native memory |
| Container OOMKilled without JVM logging Java OOME | Cgroup/container memory, RSS, native allocations, and kernel events |

Increasing -Xmx when the failure lies in direct memory can worsen the situation because the heap takes more of the container budget. Identify the exhausted region before adjusting limits.

### Why doesn't memory drop immediately once buffers are no longer used?

ByteBuffer.allocateDirect() returns a Java object representing a native memory region. In common HotSpot implementations, direct buffer memory is freed via a cleanup mechanism tied to object reachability. The public ByteBuffer API does not provide close() for deterministic immediate release like a file stream.

Therefore:

- Dropping a local variable does not guarantee all references to the buffer are gone.
- A live slice or duplicate can continue retaining the backing memory.
- Cleanup can occur later after the object becomes unreachable and the JVM processes the cleaner mechanism.
- Do not invoke internal APIs or use reflection on Cleaner to force release; they are not stable public contracts.

Do not use System.gc() as a routine direct memory management mechanism. GC may not run immediately on demand, and forcing GC can create pauses that degrade throughput.

## 8. Managing direct buffer lifetimes and pools

Direct buffers should have a clear owner and usage scope. If a buffer is used for a request, return it to the pool or drop references once the request finishes. If handed to an asynchronous task, the task must complete before the buffer is reused.

### Pools must be bounded

A direct buffer pool should define:

- Maximum total capacity retained in the pool.
- Supported buffer sizes and a policy for oversized buffers.
- Maximum leased buffer count or maximum leased bytes.
- Buffer retention duration and idle eviction policy.
- How to reset position/limit and clear sensitive data before reuse.
- Behavior when exhausted: wait with timeout, backpressure, or reject work.

Bounding by total bytes is generally more useful than bounding solely by buffer count, because one buffer can be hundreds of times larger than another.

### The lease pattern

The example below illustrates a buffer borrow/return contract. DirectBufferPool is a hypothetical application abstraction, not a built-in JDK class. BufferLease in the example must implement AutoCloseable so it can be used with try-with-resources.

~~~java
try (BufferLease lease = directBufferPool.acquire(64 * 1024)) {
    ByteBuffer buffer = lease.buffer();
    buffer.clear();
    readInto(buffer);
    process(buffer);
}
~~~

When the block exits, the lease is closed to return the buffer to the pool. If process() hands the buffer to an asynchronous task that continues using it after the block exits, this example returns the buffer too early. In that case, transfer the lease to the task and return it only after the task completes or is safely cancelled.

The pool must prevent using a buffer after its lease has been returned. Define who owns the lease, who is allowed to close it, and how double releases are handled.

### Avoid unbounded pools

An unbounded pool can keep direct memory permanently high even when no requests are running. A well-designed pool may retain a bounded amount of idle memory to reduce allocation cost, yet it must have a max capacity and a trim/eviction policy.

Evaluate pools via:

- In-use bytes and idle bytes.
- Active lease count.
- Acquire duration and lease hold duration.
- Pool exhaustion or acquire timeout count.
- Total pool capacity after load subsides.

If idle bytes fail to drop, determine whether that reflects an intentional retention policy or the pool holding too much.

## 9. Request-level and concurrency limits

A single request can use multiple direct buffers concurrently. As request count rises, total demand can exceed the budget even if individual requests are small.

For example, each request uses four 8 MiB buffers:

~~~text
Direct bytes per request = 4 x 8 MiB = 32 MiB
At 20 concurrent requests = 640 MiB
~~~

This calculation excludes idle pool buffers, alignment, other buffers, and native allocations. It demonstrates how concurrency can multiply direct memory usage rapidly.

Control measures:

- Cap total leased buffer bytes.
- Cap the number of requests concurrently processing large payloads.
- Set acquire timeouts and task deadlines.
- Use bounded queues and backpressure instead of accepting unboundedly.
- Enforce maximum request and chunk sizes.
- Avoid holding buffers in queues longer than necessary.
- Return buffers immediately after the final task finishes using them.

If requests vary in size, consider byte-denominated semaphores or weighted permits rather than simply capping request count. For instance, a 1 MiB request and a 200 MiB request should not count as equal load units when their direct memory consumption differs drastically.

## 10. Memory-mapped files and memory pressure

FileChannel.map() can create a MappedByteBuffer to access a file region. Mapping enables memory-style access to data, yet it does not mean the entire file is read into the heap.

A large mapping can:

- Increase the process's virtual address space.
- Cause file pages to be brought into RAM as the application accesses them.
- Increase page cache or file-backed memory charged to the cgroup.
- Keep files or mappings alive longer than expected if the buffer stays reachable.

Monitor the mapped buffer pool separately from the direct pool. BufferPoolMXBean can report count, total capacity, and memory used for the mapped pool if supported by the JVM.

Mapping lifecycle depends on the JDK and API. Some newer versions provide clearer mapping management APIs or mechanisms; do not assume every MappedByteBuffer has a public close method. If the application needs deterministic unmapping, choose an API matching your JDK baseline and read its contract carefully.

Do not delete or replace a mapped file without understanding OS and deployment platform behavior. On some operating systems, an active mapping can interfere with file operations or cause unexpected behavior.

## 11. Foreign Function & Memory API and Arena

From JDK 22 onward, the Foreign Function & Memory API is standardized and provides MemorySegment and Arena to manage off-heap memory regions with explicit lifetimes. This is an option for applications needing direct native memory interaction, though it does not automatically replace every direct ByteBuffer.

General example:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);
    // Access memory region within the arena's lifetime.
}
~~~

When the arena closes, segments bound to that arena are no longer permitted to be used. Arena.ofConfined() restricts access by thread; if cross-thread sharing is required, choose an appropriate arena and synchronization.

The Foreign Function & Memory API previously appeared in incubator/preview forms in earlier JDKs. Only use syntax and behavior matching the project's JDK baseline; do not assume JDK 22+ examples run on JDK 17 or 21 without adaptation.

Arena makes lifetime management clearer for certain native allocations, yet you still must limit total capacity, concurrency, and handle allocation failures.

## 12. Procedure for investigating abnormal direct memory growth

When direct memory or container memory rises, proceed in order:

1. **Identify symptoms**: direct buffer used rising, direct memory OOM, RSS rising, or container OOMKilled.
2. **Record baseline**: JDK, JVM flags, -Xmx, MaxDirectMemorySize, container memory limit, and thread count.
3. **Read BufferPoolMXBean**: compare direct/mapped count, total capacity, and memory used.
4. **Inspect the heap**: check wrapper objects, byte arrays, and collections holding buffers or leases.
5. **Inspect NMT**: check which native memory categories grew if NMT was enabled at JVM startup.
6. **Inspect process/container metrics**: cross-reference RSS, cgroup memory, and OOM events.
7. **Reproduce controlled load**: measure as load increases, decreases, and after requests/tasks finish.
8. **Audit ownership**: locate where buffers are acquired, held, handed off, and returned.
9. **Fix limits/lifetimes**: bounded pools, timeouts, backpressure, chunking, or timely cleanup.
10. **Re-measure**: verify direct usage returns to baseline and throughput/latency still meet requirements.

### Diagnostic questions

- Does direct memory grow with request count, or keep growing after load stops?
- Is count growing, or is individual buffer capacity growing?
- Is the direct pool growing or the mapped pool growing?
- Does the heap retain many DirectByteBuffers, views, or leases?
- Is the pool retaining many idle buffers?
- Are thread counts and native library allocations increasing?
- Is the RSS increase explained by the direct pool and NMT?
- Does cgroup memory include additional file cache or other regions?

If the direct pool is stable while RSS continues climbing, expand the investigation to JNI/native libraries, allocators, memory mappings, thread stacks, and categories not tracked by NMT.

## 13. Failures and remediation

| Phenomenon | Possible Cause | Remediation Approach |
| --- | --- | --- |
| Direct buffer memory OOM | Direct allocations exceed limit or buffers not reclaimed | Check BufferPoolMXBean, MaxDirectMemorySize, wrapper references, and pools |
| Direct memory grows after each batch | Buffers/leases not returned or views remain alive | Audit ownership, async tasks, and cleanup |
| Direct pool high after requests finish | Pool retains idle buffers or cleanup incomplete | Measure application pool in-use/idle and set max capacity/trimming |
| Low heap yet high RSS | Native, mapped, thread stacks, or direct memory | Cross-reference JMX, NMT, RSS, and cgroups |
| Container OOMKilled without Java OOME | Cgroup exceeded memory limit | Check memory.current/events, headroom, and native allocations |
| Raising MaxDirectMemorySize shifts error to OOMKilled | Direct budget too large relative to container | Re-budget whole process and reduce concurrency/buffers |
| Low buffer pool count yet large capacity | A few very large buffers | Monitor bytes and buffer sizes, not just count |
| Mapped memory grows | Long-lived mappings or many large files/regions mapped | Check mapped pool, mapping lifecycle, and page residency |

Do not call System.gc() periodically to force direct buffer reclamation. Do not use reflection or internal APIs to invoke Cleaner. Fix references, ownership, pools, and lifetimes using supported APIs.

## 14. Example setting limits for an I/O service

Suppose a service processes files in chunks and uses a direct buffer pool. Each worker borrows a 1 MiB buffer; the service allows up to 64 concurrent active workers. The designed maximum leased buffer budget is:

~~~text
1 MiB x 64 workers = 64 MiB
~~~

If the pool retains up to 32 MiB of idle buffers as well, the expected direct pool can reach around 96 MiB, excluding overhead and other framework buffers. This figure must be verified with BufferPoolMXBean and actual pool metrics.

Limits that should be configured and monitored:

- Maximum of 64 active leases or equivalent total byte limit.
- Maximum 32 MiB idle pool.
- Finite acquire timeout.
- Documented maximum file/request size.
- Fixed or bounded chunk size.
- Tasks have deadlines and return leases upon completion.
- Metrics for in-use, idle, acquire timeouts, and direct memory used.

If the workload needs to process larger files, processing time via chunking can increase without holding the entire file in direct memory. If throughput is insufficient, measure CPU, I/O, and worker counts before increasing concurrent buffer counts.

## 15. Checklist for limiting and monitoring direct memory

- [ ] Distinguished heap, direct buffers, mapped memory, and native memory.
- [ ] Identified the actual scope of MaxDirectMemorySize.
- [ ] Measured direct/mapped count, total capacity, and memory used via BufferPoolMXBean.
- [ ] Exported metrics over time and configured alerts near limits.
- [ ] Enabled NMT at startup when JVM native memory analysis is needed.
- [ ] Understood that reserved, committed, and RSS are distinct concepts.
- [ ] Established a budget covering heap, direct, metaspace, threads, code cache, native, and headroom.
- [ ] Cross-referenced process RSS against cgroup/container memory.
- [ ] Distinguished direct-buffer OOM, heap OOM, native-thread OOM, and container OOM kills.
- [ ] Buffer pool has a total byte limit and exhaustion handling policy.
- [ ] Every lease has an owner, timeout, and matching return action.
- [ ] Never reuses a buffer while another task still accesses it.
- [ ] Checked whether slice/duplicate retains backing memory longer than expected.
- [ ] Used streaming/chunking and payload limits where appropriate.
- [ ] Does not rely on System.gc() or internal Cleaner APIs for lifetime management.
- [ ] Tested peak load and verified memory returns to baseline after load stops.

Direct memory is part of the process memory budget, not a region independent of container limits. MaxDirectMemorySize helps bound a group of NIO direct-buffer allocations; BufferPoolMXBean shows trends for direct and mapped buffers; NMT adds visibility into several HotSpot native categories. Combining these measurements with RSS, cgroup metrics, and buffer ownership keeps off-heap pressure under control without sacrificing service stability.
