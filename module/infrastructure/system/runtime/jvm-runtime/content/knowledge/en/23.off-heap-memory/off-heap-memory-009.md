# Impact of Thread Count, Native Libraries, and Memory Fragmentation

## Lesson Objectives

A Java process can consume significantly more memory than the Java heap configured with `-Xmx`. As thread counts rise, the JVM and operating system require additional native stacks and thread-management structures. Native libraries can allocate memory with `malloc`, `mmap`, or custom allocators not directly managed by the garbage collector. Allocators can also retain freed regions for reuse or cause fragmentation, keeping RSS elevated even when live application data is low.

This lesson explains the relationship among thread count, native libraries, allocators, and process memory. The focus is on distinguishing heap from native memory, understanding why memory footprint grows with concurrency, recognizing fragmentation, and building a diagnostic workflow using JVM metrics, Native Memory Tracking (NMT), thread dumps, and OS tools.

After this lesson, you will be able to:

- Explain why `-Xmx` is not the total memory limit of a Java process.
- Estimate the impact of platform threads and stack size on native memory.
- Distinguish virtual thread memory from platform thread native stacks.
- Identify allocation sources from JNI, direct buffers, FFM, and native libraries.
- Manage native allocation lifecycles through explicit ownership and cleanup.
- Distinguish internal fragmentation, external fragmentation, and allocator-retained memory.
- Explain why RSS can remain high even when heap used is low.
- Use NMT, `jcmd`, thread dumps, JFR, and OS metrics to locate growing memory regions.
- Design measurements to separate thread growth, native allocations, and fragmentation.

## 1. What Makes Up a Java Process's Memory?

The Java heap is only one portion of process memory. A JVM also uses native memory for thread stacks, class metadata, JIT Code Cache, GC structures, direct buffers, native libraries, runtime bookkeeping, and other mappings.

~~~mermaid
flowchart TD
    P["Process memory"] --> H["Java heap"]
    P --> T["Thread stacks and thread metadata"]
    P --> M["Metaspace / class metadata"]
    P --> C["JIT Code Cache"]
    P --> G["GC and JVM native structures"]
    P --> D["Direct buffers / FFM segments"]
    P --> N["JNI and native libraries"]
    P --> A["Allocator arenas, caches, mappings"]
~~~

These groups have different lifecycles and measurement methods. GC manages objects on the heap; it is not automatically aware of every block allocated directly by a C/C++ library.

### 1.1. Heap and Native Memory

| Region | Example | Primary management mechanism |
|---|---|---|
| Java heap | Objects, arrays, wrappers | Garbage collector |
| Thread stack | Java frames, platform thread native frames | JVM and OS per thread lifecycle |
| Metaspace | HotSpot class metadata | Class loader lifecycle and JVM |
| Code Cache | JIT machine code, runtime stubs | JVM compiler/code cache management |
| Direct buffer | `ByteBuffer.allocateDirect` payload | Native allocation and cleaner/lifecycle |
| JNI memory | Blocks from `malloc` in C/C++ | Native library and JNI contract |
| FFM memory | Off-heap `MemorySegment` | `Arena` or FFM-managed scope |
| Native allocator cache | Arenas, `tcache`, slabs | Allocator and its policies |

A Java object may be only a small wrapper on the heap while retaining a large native region. Therefore, a heap dump may show the wrapper alive without fully reflecting the native bytes being held.

### 1.2. Why Does -Xmx Not Limit RSS?

`-Xmx` sets the Java heap limit. It does not place a total cap on:

- Native thread stacks.
- Metaspace.
- Code Cache.
- Direct/mapped buffers.
- JNI/native allocations.
- Native library allocator arenas.
- JVM internal native structures.
- Memory mappings and certain page types charged by the OS to the process/container.

A configuration with `-Xmx=2g` can still consume more than 2 GB of RSS. In containers, the kernel can terminate the process when total memory accounting exceeds the limit even if the heap has not hit `Xmx`.

### 1.3. Reserved, Committed, and Resident

- **Reserved:** virtual address space set aside. Reserving does not mean the entire range occupies physical RAM.
- **Committed:** memory committed/usable by the JVM or allocator per its management model. Exact meaning varies by region and OS.
- **Resident/RSS:** pages currently resident and attributed by the OS to the process.
- **Live/allocated bytes:** data the application or allocator currently considers in use. This metric does not necessarily equal RSS.

These quantities cannot be added or substituted for one another mechanically. Verify the source and definition of each metric before comparing.

## 2. How Does Platform Thread Count Affect Memory?

Each Java platform thread typically maps to a native thread scheduled by the operating system. When creating a thread, the JVM and OS require resources to store the stack, thread state, scheduling info, and related runtime data.

### 2.1. Native Stack

A platform thread needs a stack to store call frames, local variables, return addresses, native call frames, and other execution data. Stack size is governed by `-Xss` and JVM/OS defaults.

Example:

~~~bash
java -Xss1m -Xmx2g -jar app.jar
~~~

`-Xss1m` requests roughly a 1 MiB stack size per Java thread as supported by the JVM on that platform. With 500 platform threads, simple multiplication yields around 500 MiB of stack reservation. This is only a reservation estimate, not an assertion that 500 MiB of RSS has been touched or committed.

Stack pages can be committed/made resident gradually as threads use them. Some operating systems and JVMs have guard pages, alignment, and separate overhead. Therefore, do not use `threadCount × Xss` as an actual RSS measurement.

### 2.2. Overly Large Stack Size

A large stack size can:

- Increase virtual address space reserved per thread.
- Increase native memory footprint when many stacks are touched.
- Lower the maximum number of threads creatable in address-space or memory-constrained environments.
- Mask a design issue of creating too many threads.

Do not reduce `-Xss` arbitrarily. Too small a stack can cause `StackOverflowError` in deep call chains, recursion, or native code requiring large stacks. Measure stack usage and test deep code paths before changing it.

### 2.3. Thread Metadata and OS Resources

Beyond the stack, each native thread also requires:

- Kernel thread/task structures.
- Thread-local storage (TLS).
- JVM thread object and runtime bookkeeping.
- Native synchronization structures.
- Signal, scheduling, and library-specific state.
- Possibly allocator caches or arenas bound to the thread.

Cost depends on the OS, `libc`, JVM build, native libraries, and thread count. As thread count increases, total native footprint can grow faster than stacks alone.

### 2.4. Thread Count Limits

Creating too many platform threads can fail even when the heap has plenty of space. Common error:

~~~text
java.lang.OutOfMemoryError: unable to create native thread
~~~

Possible causes include:

- Insufficient memory for stacks and native thread structures.
- OS process/thread limits.
- User process limits or cgroup PID limits.
- Container memory limits.
- Native memory held by other libraries.
- Thread leaks or pools creating unbounded threads.

When encountering this error, inspect thread count, OS limits, cgroup PID events, RSS, and native memory; do not merely increase `Xmx`.

## 3. Platform Threads vs. Virtual Threads

Virtual threads reduce the cost of creating many concurrent tasks by not requiring a dedicated native OS thread for the entire lifetime of each Java thread. Many virtual threads are scheduled across a smaller set of carrier platform threads.

### 3.1. Memory Differences

| Characteristic | Platform thread | Virtual thread |
|---|---|---|
| OS thread | Typically one native thread per Java thread | Many virtual threads share carrier threads |
| Stack | Native stack bound to the platform thread | Stack/continuation state stored and grown via runtime mechanisms, primarily on the heap |
| Per-thread scaling cost | Native stack and OS thread resources scale with thread count | Avoids a fixed native stack per virtual thread, though still has heap/runtime state |
| Best suited for | CPU-bound workers, traditional thread pools, native interactions | High-concurrency blocking/I/O-bound tasks |
| Limits | OS thread/PID limits, stack memory, scheduling | Heap, scheduler/carrier capacity, resource pools, and native pinning/interactions |

Virtual threads are not free. Millions of virtual threads still require objects, continuation/stack chunks, context, and resources held by tasks. If each virtual thread holds a 1 MB request body or a large object graph, the heap will still grow sharply.

### 3.2. Carrier Threads and Native Stacks

A carrier is a platform thread executing a virtual thread for a span of time. The number of carriers is usually much smaller than the number of virtual threads. Native stacks are still needed for carriers and other platform threads, but do not multiply by total virtual thread count.

If a workload uses native methods or code regions with pinning constraints, virtual threads may hold carriers longer than desired. Pinning behavior depends on the JDK. Starting in JDK 24, JEP 491 eliminates most pinning cases caused by synchronized monitors; native calls and certain special situations still need version-specific review.

### 3.3. Do Not Use Virtual Threads to Mask Resource Bottlenecks

If a database pool has only 20 connections, creating 100,000 virtual threads will not make the database serve 100,000 concurrent queries. Tasks will simply queue waiting for connections while holding contexts/objects.

Bound concurrency at genuinely scarce resources using semaphores, bounded queues, or appropriate pools. Virtual threads reduce thread overhead; they do not eliminate CPU, DB, socket, or memory limits.

## 4. How Do Native Libraries Create Memory Footprint?

Native libraries are invoked via JNI, JNA, the Panama Foreign Function & Memory API, or other runtimes/frameworks. Libraries can allocate memory via system allocators, use mappings, or manage their own pools.

### 4.1. Common Native Allocation Sources

- JNI code calling `malloc`, `calloc`, `realloc`, or `mmap`.
- Codec, compression, cryptography, and image-processing libraries.
- Database drivers or client libraries.
- Network frameworks using native sockets/buffers.
- `DirectByteBuffer` and mapped buffers.
- FFM `MemorySegment` or native arenas.
- Native caches, object pools, and thread-local buffers.
- GPU, media, or machine-learning runtimes with their own native memory.

These allocations do not necessarily appear as large objects in a heap dump. A heap dump may show only a Java wrapper, handle, or cleaner object.

### 4.2. JNI Allocations Need Clear Ownership

Illustrative Java example declaring native methods:

~~~java
public final class NativeBuffer {
    static {
        System.loadLibrary("nativebuffer");
    }

    private long handle;

    public native void allocate(int bytes);
    public native void release();

    public void close() {
        if (handle != 0) {
            release();
            handle = 0;
        }
    }
}
~~~

The C/C++ side must manage the corresponding block:

~~~c
#include <stdlib.h>
#include <jni.h>

JNIEXPORT void JNICALL
Java_NativeBuffer_allocate(JNIEnv *env, jobject self, jint bytes) {
    void *memory = malloc((size_t) bytes);
    if (memory == NULL) {
        // Report an appropriate Java error or return error status.
        return;
    }

    // Store the handle using a safe ownership mechanism.
}

JNIEXPORT void JNICALL
Java_NativeBuffer_release(JNIEnv *env, jobject self) {
    // Retrieve the exact allocated pointer.
    // free(pointer) exactly once and clear the handle.
}
~~~

This is an illustrative skeleton, not a complete implementation. Production code must store handles safely, validate negative/overflowing sizes, synchronize across concurrent thread accesses, handle allocation failures, and guarantee no double-free or use-after-free.

Important rules:

- Every allocation has an owner responsible for releasing it.
- Never free the same pointer twice.
- Never access a pointer after release.
- Never let the Java object lose references while native code still needs the block.
- Synchronize lifecycle if multiple threads share a handle.
- Handle exceptions and early returns while still cleaning up.

### 4.3. JNI References Are Not Native Allocations

JNI local/global references keep Java objects reachable, but they are a JVM reference mechanism rather than payload blocks `malloc`'d by a library. An undeleted global reference can retain a Java object graph long-term.

For native threads created externally and attached to the JVM, manage attach/detach across the lifecycle properly. Local references inside a native method are typically reclaimed when the native call finishes; long native loops may need to delete local references explicitly to avoid retaining too many objects during a single call.

### 4.4. DirectByteBuffer

`ByteBuffer.allocateDirect(size)` creates a buffer whose payload resides off-heap. The Java object holds metadata and a handle to the native memory region.

~~~java
import java.nio.ByteBuffer;

ByteBuffer buffer = ByteBuffer.allocateDirect(64 * 1024 * 1024);
buffer.putInt(0, 42);
~~~

A heap dump may only show the `ByteBuffer` object without fully reflecting the 64 MiB payload as a heap object. Direct buffer memory has limits and is monitored via `BufferPoolMXBean` on supported JVMs.

Do not rely on GC to close native resources on time. If an API/framework provides a close mechanism or pool lifecycle, follow that contract.

### 4.5. Foreign Function & Memory API

The FFM API offers clearer native memory management than manual JNI pointers. In JDK 22 and later, the API was finalized under JEP 454.

Example:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);
    segment.set(ValueLayout.JAVA_INT, 0, 123);
    int value = segment.get(ValueLayout.JAVA_INT, 0);
}
~~~

When closing the arena, segments belonging to it are freed per its lifecycle. Never access a segment after its arena has closed. Choose confined/shared arenas according to thread-access and ownership rules; do not share confined segments arbitrarily across threads.

## 5. Native Libraries and Per-Thread Costs

A native library can create per-thread data or resources. When thread counts grow, memory grows not only from stacks, but also from TLS, per-thread contexts, native buffers/caches, allocator arenas, native handles, codec state, thread-local object pools, and JNI global references.

If each worker keeps a 4 MiB native buffer and the application has 300 workers, that buffer alone can take roughly 1.2 GiB. This is a hypothetical multiplication; real numbers must be measured.

### 5.1. Thread-Local Caches

A pool may keep workers alive long-term. If a library stores buffers in TLS, those buffers can remain after requests finish for reuse. While intentional as an optimization, memory footprint scales with worker count if the cache is unbounded.

Check whether caches have size caps, idle trimming, cleanup on thread exit, and whether the native library exposes an API to release thread context.

### 5.2. Thread Leaks and Native Resource Leaks

A thread leak occurs when thread count rises steadily because an executor, scheduler, or native component fails to stop old threads. A native resource leak can occur when a thread exits yet the library fails to release its context or global state.

Distinguish legitimately live threads, unneeded threads not shut down, native allocations held by global registries, and Java wrappers reclaimed while native pointers lose ownership. Each requires different evidence from thread dumps, native library diagnostics, NMT, and heap dumps.

## 6. What Is Memory Fragmentation?

Fragmentation occurs when free memory exists but cannot be used effectively for required allocations or cannot be returned to the OS as desired.

### 6.1. Internal Fragmentation

Internal fragmentation is leftover space inside an allocated block. Allocators commonly round allocations up to a matching size class or alignment. For example, an application requests 33 bytes and the allocator returns a 48-byte block; the remaining 15 bytes inside the block are internal waste.

### 6.2. External Fragmentation

External fragmentation happens when total free space is large enough, yet split into scattered non-contiguous blocks. A large allocation may fail to find a large enough contiguous region in the current arena, forcing the allocator to request more pages or mappings.

~~~text
Arena memory:
[used 8 MB][free 2 MB][used 5 MB][free 3 MB][used 7 MB]

Total free = 5 MB
Largest contiguous free block = 3 MB
Request = 4 MB
~~~

Total free bytes exceed the request, yet no contiguous block in the examined region is large enough. Depending on implementation, the allocator may try another arena, coalesce blocks, request more memory from the OS, or use `mmap`.

### 6.3. Fragmentation Does Not Equal a Memory Leak

A memory leak is memory no longer needed that remains retained by references/ownership or is never freed. Fragmentation is managed memory laid out inefficiently. A process can have zero leaks yet high RSS because the allocator retains pages; conversely, a leak can raise live allocations without significant fragmentation.

### 6.4. Fragmentation in Native Allocators

Allocators can organize memory into arenas, bins, slabs, or size classes. This speeds up allocations and lowers contention, but can keep pages inside each arena even after most blocks are freed.

- `glibc malloc` uses arenas and per-thread caches in certain configurations.
- `jemalloc` uses arenas, bins, and extent management.
- `tcmalloc` uses thread/per-CPU caches and central structures depending on version.
- Custom library allocators may keep pools until process exit.

Do not apply tuning flags from one allocator to another. Before changing settings, verify which library actually uses which allocator and measure on the real workload.

## 7. Why Does Freeing Native Bytes Not Lower RSS?

When a library calls `free`, the block may return to the allocator for reuse. The allocator is not required to return pages immediately to the OS.

Common reasons:

- Freed blocks sit between live blocks, preventing an entire page from being returned.
- The allocator retains arenas/caches so future allocations are faster.
- Pages do not meet release thresholds by size, alignment, or coalescing policy.
- Some pages hold allocator metadata.
- Thread-local caches or per-thread arenas still hold regions.
- Native libraries have private pools that release only when trimmed/destroyed.
- The OS may keep pages in the working set or update RSS per sampling intervals.

Thus, bytes in use by the application, bytes retained by the allocator, and RSS are three different quantities.

### 7.1. Example

Suppose a native library allocates 1 GiB across many blocks. After processing, the application frees 800 MiB. The allocator may record 800 MiB internally free yet retain most pages for reuse. Live native payload may drop to 200 MiB, while allocator-retained/resident pages stay near 1 GiB and RSS does not drop proportionally.

If free blocks are fragmented among in-use blocks, the allocator may be unable to return some pages to the OS despite large total free bytes.

### 7.2. Virtual Address Space and Physical Pages

An `mmap` region can be reserved without touching all pages. When the application writes to a page, the OS allocates a physical page and RSS rises. When pages are unmapped or reclaimed, RSS can drop while other virtual address regions still exist.

On Linux, distinguish virtual size (`VSZ`), RSS, PSS, and private dirty/clean in `smaps`. On Windows, Working Set and Private Bytes answer different questions.

## 8. Interaction Between Thread Count, Allocators, and Fragmentation

These factors can amplify one another:

1. Many threads issue many concurrent allocations.
2. The allocator opens additional arenas/caches to reduce lock contention.
3. Each arena maintains separate free lists and pages.
4. Differing allocation/free patterns across threads hinder memory coalescing.
5. Thread-local caches retain free blocks after tasks end.
6. Total native reserved/retained memory and RSS rise even when live payload does not grow proportionally.

~~~mermaid
flowchart TD
    T["Thread count rises"] --> A["More concurrent allocations"]
    T --> C["TLS / per-thread caches grow"]
    A --> R["Allocator expands arenas/pools"]
    R --> F["Free blocks scatter"]
    C --> H["Memory held for reuse"]
    F --> M["Harder to release pages"]
    H --> M
    M --> P["RSS / container memory may stay high"]
~~~

This is a common pattern, not mandatory behavior for every allocator. Some allocators use per-CPU caches rather than per-thread caches; some include purge/decay mechanisms; some libraries manage pools themselves.

### 8.1. Concurrency Does Not Always Scale Native Memory Linearly

If an allocator shares arenas or reuses pools effectively, growth may be sublinear. If every thread retains a large cache, memory can scale nearly linearly with thread count. If workloads mix many allocation sizes and lifetimes, fragmentation can push RSS up faster than expected. Measure on real workloads rather than assuming a fixed factor across all OSes/JDKs.

## 9. Observability Tools Inside the JVM

### 9.1. Thread Count

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();

System.out.println("live=" + bean.getThreadCount());
System.out.println("peak=" + bean.getPeakThreadCount());
System.out.println("daemon=" + bean.getDaemonThreadCount());
~~~

These figures include JVM and application threads tracked by the MXBean. They do not always match every task/virtual thread metric or OS thread count depending on the JDK.

A thread dump can be captured via:

~~~bash
jcmd <pid> Thread.print -l
~~~

On JDKs supporting virtual threads, use appropriate tools and APIs to observe virtual thread and carrier thread counts; do not infer OS thread count from Java `Thread` object counts.

### 9.2. Native Memory Tracking

NMT tracks part of HotSpot-managed native memory. Enable at startup:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Then:

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

To inspect changes over time:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Use `detail` mode if finer stack/call-site visibility is needed:

~~~bash
java -XX:NativeMemoryTracking=detail -jar app.jar
~~~

NMT has overhead and does not track every third-party native library allocation. If a library calls `malloc` directly, that allocation may not be fully classified in NMT. NMT is also not an RSS measurement; it reports reserved/committed categories as tracked by the JVM.

### 9.3. MemoryMXBean and BufferPoolMXBean

Heap metrics:

~~~java
var heap = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
System.out.println("heap used=" + heap.getUsed());
System.out.println("heap committed=" + heap.getCommitted());
~~~

Direct/mapped buffer pools:

~~~java
import java.lang.management.BufferPoolMXBean;

for (BufferPoolMXBean pool
        : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
            "%s count=%d used=%d capacity=%d%n",
            pool.getName(),
            pool.getCount(),
            pool.getMemoryUsed(),
            pool.getTotalCapacity());
}
~~~

`BufferPoolMXBean` helps observe buffer pools exposed by the JVM. It does not cover all native allocations.

## 10. Operating System and Container Tools

### 10.1. Linux Process Metrics

Useful sources:

~~~bash
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
pmap -x <pid>
ps -o pid,nlwp,rss,vsz,comm -p <pid>
~~~

Metrics:

- `Threads` in `/proc/<pid>/status`: process task/thread count per the kernel.
- `VmSize`: virtual memory size.
- `VmRSS`: total resident memory.
- `smaps_rollup`: aggregated RSS/PSS and private/shared clean/dirty by mapping.
- `pmap -x`: mapping breakdown and per-mapping sizes.
- `nlwp`: number of lightweight processes/threads.

Use `smaps` when identifying specific mappings holding memory. RSS summed across mappings can differ from PSS because shared pages follow different accounting rules.

### 10.2. Container cgroup v2

In cgroup v2, common files:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

- `memory.current`: memory currently charged to the cgroup.
- `memory.max`: memory limit.
- `memory.stat`: breakdown of memory accounting categories.
- `memory.events`: event counts such as `high`/`max`/`oom`/`oom_kill`.
- `pids.current` and `pids.max`: accounted process/thread count and limit.

Container memory can include anonymous memory, file cache, and other charges. Do not compare `memory.current` directly with heap used.

### 10.3. Windows

On Windows, use Performance Monitor, Process Explorer, or Task Manager to track:

- Private Bytes / Commit Size.
- Working Set / Working Set - Private.
- Thread count.
- Virtual Size.
- Handle count.

Private Bytes and Working Set do not mean the same thing. A page may be committed without being resident, or shared pages may be accounted differently. When investigating, record exact counter names and sampling times.

## 11. JFR and Native Memory Diagnostics

JFR supports analyzing threads, heap allocations, GC, native method sampling, and various runtime events. The available event set varies by JDK/profile.

Start a recording:

~~~bash
jcmd <pid> JFR.start name=offheap-study settings=profile duration=120s filename=offheap-study.jfr
~~~

View summary:

~~~bash
jfr summary offheap-study.jfr
jfr metadata offheap-study.jfr
~~~

JFR helps answer:

- When do thread counts and thread activity change?
- Which native methods are consuming CPU?
- How do heap allocations scale across tasks/threads?
- Does GC correlate with memory pressure?
- Is blocking or lock contention causing threads to retain resources longer?

JFR is not a complete log of every `malloc`/`free` across all native libraries. If you need to know exactly which library allocates native memory, you may need allocator profiling, native profilers, library-specific metrics, or instrumented native code.

## 12. Symptoms and Classification

| Observation | Hypothesis to check |
|---|---|
| Thread count and RSS rise together | Native stacks, TLS, per-thread caches, or thread leak |
| Heap used stable while RSS rises | Native allocations, direct buffers, allocator retention, or mappings |
| NMT `Thread` rises with thread count | Thread stack reserved/committed or JVM thread structures |
| `BufferPoolMXBean` direct memory rises | Direct `ByteBuffer`/mapped buffer growth |
| NMT stable while RSS rises | Native libraries outside NMT scope, allocators, or file mappings |
| Native live bytes drop while RSS stays flat | Allocator retains arenas/caches or fragmentation |
| `unable to create native thread` | OS PID/thread limit or native memory/stack exhaustion |
| Cgroup memory rises while process RSS changes little | Page cache or other accounting within the cgroup |
| Many threads waiting on the same resource | Excessive concurrency, pool saturation, or resource leak |

These are prioritized hypotheses, not automatic conclusions. Cross-check multiple data sources.

## 13. Investigation Workflow When RSS Grows While Heap Is Stable

1. **Record baseline:** heap used/committed, RSS, container memory, thread count, direct buffers, and NMT.
2. **Reproduce the same workload:** keep request mix, concurrency, and duration similar.
3. **Track thread growth:** compare live/peak thread counts against OS thread counts.
4. **Measure stack impact:** record `-Xss`, platform thread count, and NMT `Thread` category.
5. **Check virtual threads:** distinguish virtual thread count from carrier/native thread count.
6. **Check direct/mapped buffers:** inspect `BufferPoolMXBean` and framework pool metrics.
7. **Check native libraries:** locate `malloc`/`mmap`, per-thread contexts, caches, and release APIs.
8. **Capture NMT baseline/diff:** identify which HotSpot category grows.
9. **Correlate OS mappings:** use `smaps_rollup`/`pmap` or Windows counters to pinpoint growing RSS/private bytes regions.
10. **Check fragmentation/allocator retention:** compare live allocations, allocator stats, and RSS after workload drops.
11. **Check cgroup limits:** `memory.current`, `memory.events`, `pids.current`, and container limits.
12. **Test a single change:** reduce worker count, bound native pools, or close resources explicitly.
13. **Re-measure:** check RSS slope, p99 latency, throughput, and live native allocations.

Do not change `Xmx`, `Xss`, thread pools, allocators, and GC flags all in the same test run; if results change, you will struggle to identify which factor caused the difference.

## 14. Lab: Simulating Footprint by Platform Thread Count

Example creating a bounded number of threads and keeping them alive until the user finishes:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;

public class ThreadFootprintDemo {
    public static void main(String[] args) throws Exception {
        int count = Integer.parseInt(args[0]);
        CountDownLatch ready = new CountDownLatch(count);
        CountDownLatch release = new CountDownLatch(1);
        List<Thread> threads = new ArrayList<>();

        for (int i = 0; i < count; i++) {
            Thread thread = new Thread(() -> {
                ready.countDown();
                try {
                    release.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }, "worker-" + i);

            threads.add(thread);
            thread.start();
        }

        ready.await();
        System.out.println("Started " + count + " platform threads.");
        System.out.println("Press Enter to release them.");
        System.in.read();
        release.countDown();

        for (Thread thread : threads) {
            thread.join();
        }
    }
}
~~~

Run in a test JVM with increasing thread counts, such as 50, 100, 200. Each time record:

- Thread counts in JVM and OS.
- RSS/working set.
- NMT `Thread` category.
- Virtual size/committed memory.
- Thread creation duration and any errors.

Retry with two different `-Xss` values while keeping other variables unchanged. The results show how stack reservation/commit can affect footprint. Do not spawn thousands of threads on shared machines or production.

## 15. Lab: Simulating Native Allocation and Release

Create a test program using direct buffers:

~~~java
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;

public class DirectBufferDemo {
    public static void main(String[] args) throws Exception {
        List<ByteBuffer> buffers = new ArrayList<>();

        for (int i = 0; i < 32; i++) {
            buffers.add(ByteBuffer.allocateDirect(8 * 1024 * 1024));
        }

        System.out.println("Allocated 256 MiB of direct buffers.");
        System.out.println("Inspect BufferPoolMXBean and process memory.");
        System.in.read();

        buffers.clear();
        System.gc(); // Request/hint only; does not guarantee immediate cleanup.

        System.out.println("References cleared; observe memory over time.");
        Thread.sleep(30_000);
    }
}
~~~

Monitor:

1. Heap used and committed.
2. Direct buffer pool count, used, and capacity.
3. RSS/working set.
4. NMT summary.
5. Metrics immediately after clearing references and after an idle period.

Clearing the list is not a synchronous native-memory release API. `Cleaner`/GC and the implementation decide reclamation timing. The lab simply illustrates the difference between heap wrappers and native payloads.

## 16. Lab: Recognizing Allocator Retention and Fragmentation

In a staging environment or native demo program:

1. Allocate many native blocks of varying sizes.
2. Keep a few blocks long-lived and free the rest.
3. Repeat the pattern multiple times.
4. Record live allocated bytes reported by the allocator if an API exists.
5. Record RSS and mapping sizes from the OS.
6. Compare total free bytes against RSS after freeing.
7. Check allocator stats or profiling tools if supported by the library.
8. Test a uniform-size workload to compare against a mixed-size/lifetime workload.

If the allocator reports many free blocks while RSS stays flat, the allocator may be retaining arenas or pages that cannot be released. Do not conclude fragmentation from RSS alone; require allocator stats or evidence of layout/free extents.

## 17. Measures to Reduce Footprint

### 17.1. Thread Management

- Use bounded thread pools for platform threads.
- Avoid creating a new thread per request.
- Set concurrency limits based on CPU and resource pools.
- Shut down executors and native workers properly across their lifecycle.
- Measure stack usage before tuning `Xss`.
- Use virtual threads for suitable workloads while still bounding external resources.

### 17.2. Native Resource Management

- Define an owner and lifecycle for every native allocation.
- Use try-with-resources or closeable APIs whenever possible.
- Use scope-appropriate FFM `Arena` instead of keeping unmanaged pointers.
- Release JNI global references promptly.
- Detach natively created threads from the JVM upon thread exit per the JNI contract.
- Cap direct buffers and native pools.
- Do not rely on `Cleaner`/GC for resources requiring timely release.

### 17.3. Allocator and Fragmentation Management

- Prefer bounded, instrumented pools.
- Reuse buffers in appropriate size classes, avoiding unnecessary proliferation of size classes.
- Bound per-thread caches or switch to per-CPU/shared pools if supported by the allocator and proven by benchmarks.
- Release pools when components stop.
- Attempt allocator tuning only after identifying the actual allocator in use.
- Do not invoke non-portable or unsupported purge/trim calls from application code.

### 17.4. Setting a Memory Budget

Example container with a 4 GiB limit. An illustrative budget could be:

| Component | Expected budget |
|---|---:|
| Java heap max | 2.4 GiB |
| Thread stacks and thread metadata | 400 MiB |
| Metaspace and Code Cache | 300 MiB |
| Direct/native buffers | 400 MiB |
| Native libraries and allocator overhead | 250 MiB |
| Headroom for variance and OS accounting | 250 MiB |

This is only a planning allocation example, not a standard ratio. Measure the real workload and keep headroom for peaks, page cache, memory mappings, and items not tracked by NMT.

## 18. Misconceptions to Avoid

| Misconception | Correct understanding |
|---|---|
| `Xmx` is the RSS limit | `Xmx` only limits the Java heap |
| Each thread only costs `Xss` bytes | OS structures, TLS, JVM metadata, and library state also exist; `Xss` does not equal RSS either |
| Virtual threads use no memory | Virtual thread stacks/continuations and contexts still consume heap |
| GC frees all native memory | GC manages the heap; native resources need dedicated lifecycles/allocators |
| A heap dump shows all process memory | Heap dumps mainly depict the object heap and reference graph |
| `free()` reduces RSS immediately | Allocators may retain arenas/caches for reuse |
| High RSS definitely means a leak | It may be allocator retention, fragmentation, or working set |
| NMT covers all library `malloc`s | NMT primarily tracks HotSpot native memory, not all third-party allocations |
| Adding threads always increases throughput | It can increase stacks, native caches, contention, and memory pressure |
| Lowering `Xss` is always safe | Too small a stack can cause `StackOverflowError` or native errors |
| Raising `Xmx` fixes `unable to create native thread` | The error may stem from OS thread/PID limits or native memory |
| One snapshot suffices to conclude fragmentation | Allocator stats, live allocations, and mapping data over time are needed |

## 19. Off-Heap Investigation Checklist

- Are heap used/committed stable while RSS rises?
- Are platform thread and OS thread counts rising over time?
- Are virtual threads being confused with carrier/native threads?
- What is the current `-Xss` and how much stack has actually been touched?
- Which NMT category (`Thread`, `Class`, `Code`, `GC`, `Internal`, or `Other`) is growing?
- Are direct buffer pool used/capacity rising?
- Do JNI/native libraries have explicit release APIs and clear owners?
- Are native threads attaching/detaching from the JVM properly across their lifecycle?
- Which allocator is in use and does it keep per-thread caches/arenas?
- Do live native allocations drop after the workload finishes?
- Do RSS/PSS/private bytes and container memory follow the same trend?
- Are cgroup memory or PID limits nearing thresholds?
- Is there evidence of allocator fragmentation or merely memory retained for reuse?
- Do changes improve footprint while maintaining throughput and p99?

## Takeaways

Java process memory consists of the heap and many native regions. Platform thread counts affect native stacks, OS thread structures, TLS, and per-thread caches; virtual threads reduce the number of native threads needed while still retaining stacks/context on the heap and without removing resource limits. JNI, direct buffers, FFM, and native libraries can hold off-heap payloads, so heap dumps and GC logs do not fully describe process memory. Allocators can retain arenas/caches after `free`, while fragmentation prevents free bytes from being returned to the OS as pages. Correlate thread count, NMT, `BufferPoolMXBean`, RSS/PSS, cgroup metrics, and allocator-specific statistics before concluding a memory leak or modifying `Xmx`/`Xss`.
