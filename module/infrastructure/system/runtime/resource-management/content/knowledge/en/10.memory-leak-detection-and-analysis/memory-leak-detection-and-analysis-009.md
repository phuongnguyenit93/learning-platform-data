# Distinguishing Native Memory Growth from Heap Growth

When a JVM's memory rises steadily, operations teams typically notice one of two signals: heap used climbs, or process RSS/container memory climbs. These two signals are related but not identical. The heap is the JVM region used for Java objects; native memory also includes metaspace, code cache, thread stacks, direct buffers, allocations from JNI/FFM/native libraries, and other runtime regions. Memory-mapped files and kernel-managed resources can also influence process or container measurements.

If you look only at the heap dashboard, a native leak can be missed. If you look only at RSS, an increase from file mappings, page cache, or an allocator keeping pages for reuse can be misdiagnosed as a leak. Diagnosis requires correlating multiple perspectives: post-GC heap, JVM native memory, direct buffers, thread counts, RSS/PSS, container memory accounting, and allocation/reclamation activity over time.

This lesson falls under **RUNTIME_RESOURCE_MANAGEMENT**: managing CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; controlling allocation/reclamation lifecycles, timeouts, and load limits; and monitoring JVM/containers to resolve bottlenecks or leaks. The focus is distinguishing heap growth from native memory growth, pinpointing the growth source, and selecting the right tools to verify.

## 1. Heap, Native Memory, and Container Memory

A Java process uses more than just the Java heap. Main groups include:

| Group | Common Components | Where to Observe |
|---|---|---|
| Java heap | Objects, arrays, collections, DTOs, entities | Heap MXBeans, GC logs, heap dumps |
| JVM non-heap | Metaspace, code cache, and certain JVM memory pools | `MemoryPoolMXBean`, `MemoryMXBean` |
| JVM native memory | Thread stacks, GC/JIT structures, internal allocations | Native Memory Tracking (NMT), RSS |
| Direct/off-heap buffers | NIO direct buffers, networking framework buffer pools | `BufferPoolMXBean`, library metrics, RSS |
| Native libraries | JNI, FFM, compression, crypto, database/network drivers | NMT if tracked, native profilers, RSS |
| File-backed mappings | Mapped files, shared libraries, memory-mapped data | `smaps`, `pmap`, cgroup metrics |
| Kernel/resource memory | Socket buffers, certain kernel memory and page cache | cgroup memory statistics, OS metrics |

A heap dump primarily describes the object graph on the heap. It does not fully show native allocations or kernel memory. Conversely, RSS is the number of resident memory pages in the process, which can include heap, native, file mapping, and shared library pages; RSS does not reveal which objects retain memory.

In containers, memory usage can include memory accounted to the cgroup such as page cache or certain kernel memory items. Thus, container figures can exceed the JVM's standalone RSS. Exact accounting scope depends on the kernel, cgroup version, and configuration.

## 2. Distinguishing Commonly Confused Metrics

| Metric | Meaning | What Cannot Be Concluded from It Alone |
|---|---|---|
| Heap used | Heap bytes currently used by objects at sampling time | Does not represent total process memory |
| Heap committed | Heap capacity the JVM has committed for potential use | Does not mean all of it is resident in RAM |
| Heap max | Heap ceiling, usually set by `Xmx` or ergonomics | Not the container memory limit |
| Non-heap used | Non-heap memory pools reported by the JVM | Does not include every native allocation |
| Direct buffer memory | Capacity/usage of buffer pools exposed by the JVM | Does not include native regions self-managed by libraries |
| Virtual size (VSZ/VmSize) | Mapped/reserved virtual address space | Not actual physical RAM in use |
| RSS | Process resident pages | Does not identify ownership or cause of growth |
| PSS | Shared resident pages allocated proportionally across processes | Not a specific measure of heap or native allocations |
| cgroup `memory.current` | Memory currently accounted to the cgroup/container | Not necessarily equal to a single process's RSS |

For example, a JVM has a 2 GiB heap max, yet post-GC heap used is only 700 MiB. If RSS climbs from 1.2 GiB to 1.8 GiB while the heap live set is stable, investigate native memory, direct buffers, threads, mappings, or allocators. Do not raise `Xmx` simply because the container is consuming more memory.

Conversely, RSS rising alongside post-GC heap used and growing retained object counts points toward heap retention/leak. You still need a heap dump or allocation/retention profile to determine which objects retain memory.

## 3. Signs of Heap Growth vs. Native Memory Growth

### 3.1. Signs Pointing Toward a Heap Leak

- Heap used after comparable GC cycles climbs steadily over time under similar load.
- Old generation or post-GC live set increases continuously.
- Instance counts of certain classes rise with requests, tenants, sessions, or batches.
- Heap dumps show objects retained by static fields, caches, listeners, `ThreadLocal`s, queues, or long-lived collections.
- RSS climbs alongside heap used/committed trends.

An allocation burst can spike heap used sharply and then drop after GC. That is not a leak if the live set returns to a stable plateau and does not climb with each load cycle.

### 3.2. Signs Pointing Toward Native Memory Growth

- Post-GC heap used is relatively flat while RSS or cgroup memory grows.
- Direct buffer count, total capacity, or memory used climbs continuously.
- Platform thread count climbs, pulling up stack demand and native structures.
- Metaspace or code cache grows alongside class loading/JIT activity.
- NMT shows a native category growing on baseline diff.
- Native library or JNI/FFM handles/buffers are created without being freed.
- File mapping counts, mapped pages, or file-backed RSS grows.

These are directional indicators, not final proof. For example, RSS can stay high because an allocator retains pages for reuse even after the application frees allocations; cgroup memory can grow due to page cache or socket memory; direct buffers can grow temporarily during higher load.

### 3.3. When Both Heap and Native Grow Together

A single request can simultaneously create heap objects and allocate direct/native buffers. For instance, an upload pipeline may keep metadata/DTOs on the heap, byte buffers off-heap, file mappings, and socket buffers. If requests are retained too long or concurrency rises, both groups grow together.

In this case, break down each layer over time: heap live set, direct buffer pools, thread counts, NMT categories, RSS mappings, and cgroup memory. One aggregate number is insufficient to attribute the cause to a single component.

## 4. Using Post-GC Trends to Read the Heap

Heap used at any single moment depends on recently allocated objects and GC timing. To evaluate leaks, observe the live set after comparable GC cycles rather than comparing two arbitrary points inside a cycle.

Example:

| Time | Heap Used Before GC | Heap Used After GC |
|---|---:|---:|
| T0 | 1,400 MiB | 620 MiB |
| T1 | 1,520 MiB | 640 MiB |
| T2 | 1,610 MiB | 655 MiB |
| T3 | 1,700 MiB | 980 MiB |

From T0–T2, the live set ticks up slightly; check whether load and caches changed. T3 shows a large jump after GC, warranting closer investigation. Still, this could reflect a warming cache or a new workload holding valid data rather than a leak.

Correlate with:

- Request rate, payload size, session counts, and tenant counts.
- Cache size, eviction count, and TTL.
- Queue depth and oldest element age.
- Running or pending task counts.
- Class instance counts from heap histograms.
- Allocation rate and GC frequency.

Do not force a Full GC in production just to obtain a single live-set reading without evaluating impact. Full GC can cause major pauses and alter system behavior. Prefer GC logs, natural metrics, or a controlled reproduction environment.

## 5. Inspecting Heap via MXBeans, Histograms, and Heap Dumps

### 5.1. MemoryMXBean

`MemoryMXBean` reports heap and non-heap usage exposed by the JVM:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

MemoryUsage heap =
        ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
MemoryUsage nonHeap =
        ManagementFactory.getMemoryMXBean().getNonHeapMemoryUsage();

System.out.printf(
        "heap used=%d committed=%d max=%d%n",
        heap.getUsed(), heap.getCommitted(), heap.getMax());
System.out.printf(
        "nonHeap used=%d committed=%d max=%d%n",
        nonHeap.getUsed(), nonHeap.getCommitted(), nonHeap.getMax());
~~~

Non-heap usage here is not all native memory. It reflects non-heap memory pools managed and exposed by the JVM, such as metaspace/code cache depending on JDK. Do not take non-heap plus heap and treat the sum as total RSS.

### 5.2. Class Histogram

A histogram reveals instance counts and total shallow size by class. It can be captured with JVM tooling:

~~~bash
jcmd <PID> GC.class_histogram
~~~

Histograms help spot which classes grow in instance count or shallow size. They do not fully show retained size or reference paths keeping objects alive. A class with a small shallow size can still retain a huge object graph via fields or collections.

### 5.3. Heap Dumps and Retained References

When live-set trends show an anomaly, capture a heap dump to analyze the dominator tree, retained size, and path to GC roots. For example:

~~~bash
jcmd <PID> GC.heap_dump /path/to/heap.hprof
~~~

Heap dumps can cause pauses, consume significant disk space, and contain sensitive application data. Verify storage capacity, access permissions, data protection policies, and operational impact before running in production. When possible, reproduce in staging with sanitized data.

A heap dump does not directly explain direct/native memory. If the heap dump shows no growing object graph while RSS keeps rising, pivot to native and container investigations.

## 6. HotSpot Native Memory Tracking

Native Memory Tracking (NMT) helps categorize part of HotSpot-managed native memory. Categories can include Java Heap, Class, Thread, Code, GC, Compiler, Internal, and other groups depending on the JDK.

NMT must be enabled at JVM startup. Example:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Or detail mode when deeper information is needed:

~~~bash
-XX:NativeMemoryTracking=detail
~~~

Detail mode typically has higher overhead than summary. NMT does not track every allocation in third-party native libraries, every allocation from JDK class libraries, or kernel-managed memory. Thus, NMT is not a complete measure of total RSS.

### 6.1. Taking a Baseline and Comparing

After the JVM starts and reaches an appropriate baseline state:

~~~bash
jcmd <PID> VM.native_memory baseline
~~~

After some time or a load interval:

~~~bash
jcmd <PID> VM.native_memory summary
jcmd <PID> VM.native_memory summary.diff
~~~

The diff shows which categories grew relative to baseline. If Thread grows alongside thread count, inspect executors and thread leaks. If Class grows, check class loading/metaspace. If Internal or another category grows, inspect JDK-specific details and identify allocation paths.

Baselines must be taken in a comparable state. Comparing pre-warm-up against post-JIT/class-loading completion can merely show normal JVM growth.

### 6.2. Interpreting NMT

NMT typically shows reserved and committed amounts. Reserved is virtual address space set aside by the JVM; committed is space the JVM has committed for use. These values do not equate to RSS or cgroup memory.

If an NMT category grows alongside RSS, that is useful evidence narrowing the suspect area. If RSS climbs while NMT stays flat, you cannot rule out a native leak; allocations may lie outside NMT scope, such as third-party libraries, direct buffers, mappings, or kernel memory.

NMT also carries overhead and cannot be enabled retroactively on a running JVM if disabled at startup. Evaluate cost before enabling in production and keep configuration consistent across measurements.

## 7. Tracking Direct Buffers and Off-Heap Pools

NIO direct buffers and some networking frameworks use off-heap memory. The JVM exposes certain buffer pools via `BufferPoolMXBean`:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
            "%s count=%d capacity=%d memoryUsed=%d%n",
            pool.getName(),
            pool.getCount(),
            pool.getTotalCapacity(),
            pool.getMemoryUsed());
}
~~~

Track trends of:

- Count: number of buffers reported by the pool.
- Total capacity: total logical capacity of the buffers.
- Memory used: amount of memory the pool reports as used.

Not every native library uses pools exposed via `BufferPoolMXBean`. A framework may manage its own allocator and require framework-specific metrics.

If direct buffers grow:

1. Check concurrent requests/network connections.
2. Verify buffers are released according to lifecycle.
3. Check whether queues/backlogs retain buffers or payloads long-term.
4. Cross-check library allocation/release metrics.
5. Check direct memory limits and container headroom.

`DirectByteBuffer` may depend on cleaner mechanisms and GC timing if not explicitly freed via appropriate library/API calls. Do not rely on GC as a timely reclamation policy for large buffers, buffer pools, or resources with dedicated ownership.

## 8. Thread Stacks and Native Thread Growth

Each platform thread typically has a stack and associated native structures. If thread counts grow unchecked, native memory can climb even if the heap live set hardly changes.

Track:

- Current thread count and peak thread count.
- Thread counts by group: executors, schedulers, HTTP clients, database drivers, GC/JIT, and agents.
- Newly created threads over time and terminated threads.
- Configured stack size and platform thread count.
- NMT Thread category and RSS.

You can inspect a thread dump:

~~~bash
jcmd <PID> Thread.print
~~~

If thread count climbs steadily, find what spawns threads and why they do not terminate. Common causes include creating an executor per request without shutting it down, unbounded thread factories, repeatedly created schedulers, or libraries spawning background threads without closing their components.

Do not hastily shrink `Xss` to hide memory growth. Too small a stack can cause `StackOverflowError`. First bound thread counts, use bounded executors, reuse workers, and shut down executors per lifecycle.

Virtual threads do not allocate a fixed native stack per virtual thread like platform threads. However, they can still retain heap objects, request contexts, buffers, and resources while parked. Growing virtual thread counts can still drive up heap and native resource usage if work stalls or load is unbounded.

## 9. Metaspace, Classloaders, and Code Cache

Metaspace is native memory used for class metadata. If metaspace grows alongside loaded class counts, check:

- Dynamic proxies, bytecode generation, and class-generating frameworks.
- Classloaders created per request/deployment that are never collected.
- Threads, static fields, caches, or callbacks retaining old classloaders.
- Repeated redeploys/reloads inside the same JVM.

A classloader leak can push metaspace up while heap used hides the root cause. Heap dumps remain useful because classloader objects and the reference paths holding them live on the heap, even though class metadata resides off-heap.

Code cache stores JIT-compiled machine code and shifts with warm-up, hot method counts, and compiler activity. Code cache growing during warm-up and stabilizing is usually not a leak. Check code cache used/free and compiler state before concluding.

## 10. JNI, FFM, and Native Libraries

JNI, the Foreign Function and Memory API, compression/crypto libraries, database drivers, or networking libraries can allocate native memory outside the heap. Identify ownership and create/destroy API pairs for each library.

Signs to check:

- Native handle counts climb without dropping after requests finish.
- Buffers or segments are allocated while arenas/owners are never closed.
- A native library keeps a pointer after a call returns while Java closes the arena too early or lacks a release path.
- Callbacks are registered repeatedly without unregistration.
- An error path skips destroy/release calls.
- A native allocator retains pages after free for reuse.

With FFM, audit `Arena` lifetimes and `MemorySegment` ownership. With JNI or library-specific APIs, audit allocate/free, create/destroy, and open/close pairs. Never call free from a different allocator than the one that allocated the memory. Never assume NMT sees every third-party library allocation.

If heap is steady, NMT does not explain rising RSS, and direct buffer metrics are also steady, inspect native allocation profilers, allocator metrics, or appropriate OS tools. You may need to work with the library vendor to identify which API retains allocations.

## 11. Memory Mapping, Page Cache, and Allocator Fragmentation

### 11.1. File Mapping

Memory-mapped files place file pages into the process's address space. As the application accesses many pages, RSS or cgroup memory can grow. This is not necessarily a native leak; the data may be file-backed pages cached by the OS.

On Linux, inspect mapping details and RSS per region in:

~~~bash
cat /proc/<PID>/smaps_rollup
cat /proc/<PID>/smaps
~~~

`smaps` separates anonymous pages from file-backed/shared mappings and shows RSS/PSS per mapping. Understand file paths, shared libraries, mapped files, and corresponding permissions. Never delete mappings while segments remain in use.

### 11.2. Page Cache and Cgroups

With cgroup v2, files like `memory.current`, `memory.stat`, and `memory.events` expose memory accounted to the cgroup and certain breakdowns. `memory.current` can differ from RSS because accounting can include file cache and other items.

If container memory grows while JVM RSS is steady, inspect `memory.stat` for `file`, `anon`, and kernel categories reported by the kernel. Exact field names and accounting details vary by kernel. Cgroup v1 uses different paths and metrics.

### 11.3. Allocator Fragmentation and Retained Pages

A native allocator may retain pages after the application frees objects so future allocations run faster. Live allocations can drop while RSS does not decrease accordingly. Fragmentation can also prevent pages from returning to the OS despite significant free space inside the allocator.

This is the distinction between a leak and high-water/fragmentation:

- **Leak:** allocations or resources stay held and cannot be reused or freed per intended lifecycle.
- **Retained pages:** the allocator keeps free memory regions for reuse; RSS can stay high without climbing forever.
- **Fragmentation:** free space is split into small chunks, preventing the allocator from returning pages to the OS or satisfying large allocations.

To distinguish them, inspect allocator statistics/profilers if available, live allocation counts, RSS trends after load drops, and memory reuse during a subsequent load burst. Do not conclude a leak merely because RSS fails to return to exact baseline right after load ends.

## 12. RSS, PSS, and Container Figures

On Linux:

- RSS is total resident pages of the process, including anonymous, file-backed, and shared pages.
- PSS allocates shared pages proportionally across processes mapping those pages.
- VSZ is virtual address space; a large reserved region does not mean matching physical RAM is used.

You can inspect:

~~~bash
cat /proc/<PID>/status
cat /proc/<PID>/smaps_rollup
pmap -x <pid>
~~~

Available tools and fields vary by kernel/distribution. In containers, confirm the exact PID in the namespace and read the cgroup actually governing the container.

Correlate across three levels:

1. **JVM:** heap, non-heap, direct buffers, NMT, and thread count.
2. **Process:** RSS/PSS, mappings, anonymous/file-backed pages.
3. **Container:** `memory.current`/limit, `memory.stat`, OOM events.

If only process RSS rises, inspect mappings and native allocations. If container memory rises without a matching rise in process RSS, check page cache, kernel/socket memory, or other processes in the same cgroup. If heap used climbs alongside RSS, prioritize object retention analysis.

## 13. Quick Diagnostic Reference Table

| Observation | Suspected Source | Verification Step |
|---|---|---|
| Heap live set climbs, RSS climbs | Heap retention/leak | Heap histogram, heap dump, dominator tree |
| Heap steady, direct buffers climb | Direct buffers or network allocator | `BufferPoolMXBean` and library metrics |
| Heap steady, NMT Thread climbs, thread count climbs | Platform thread/stack growth | Thread dump, executor lifecycle, thread factory |
| Heap steady, NMT Class/Metaspace climbs | Class loading/classloader leak | Class count, classloader references, heap dump |
| Heap steady, NMT Code climbs in warm-up then stops | JIT/code cache growth | Code cache metrics, compiler state |
| Heap and NMT steady, RSS climbs | Third-party native, mappings, or allocator | `smaps`, native profiler, allocator stats |
| RSS steady, cgroup memory climbs | Page cache, kernel/socket memory, or other processes | `memory.stat`, `memory.events`, process list |
| RSS rises with load then plateaus when load drops | Working set or allocator retention | Repeat load, inspect live allocations and allocator metrics |
| RSS climbs forever under comparable load | Leak or unreleased resources | Baseline/diff, native profiler, lifecycle audit |
| `OOMKilled` while heap is not full | Native/cgroup memory pressure | cgroup metrics, NMT, RSS/PSS, `memory.stat` |

## 14. Time-Series Investigation Workflow

A single measurement cannot prove a leak. Build a timestamped data series under comparable loads:

1. **Record baseline:** JDK, JVM flags, `Xms`/`Xmx`, container limit, replica count, workload, and warm-up status.
2. **Collect heap metrics:** used/committed/max, GC logs, post-GC live set, and allocation rate.
3. **Collect native/JVM metrics:** NMT baseline, non-heap pools, direct/mapped buffers, thread count.
4. **Collect OS/container metrics:** RSS/PSS, `smaps`, cgroup `memory.current`/`stat`/`events`, OOM events.
5. **Apply repeatable load:** run workloads of similar size and concurrency; record during ramp-up, steady state, and ramp-down.
6. **Compare trends:** identify which groups rise together and whether they return to stable levels after load drops.
7. **Isolate the owner:** heap dumps for object graphs; NMT diffs for JVM categories; buffer metrics for direct memory; `smaps`/profilers for native/mappings.
8. **Audit lifecycles:** arenas, close/release, executor shutdown, classloaders, callbacks, file mappings, and connection/buffer pools.
9. **Test the hypothesis:** change one factor in a controlled environment, repeat the workload, and check whether the upward slope disappears.
10. **Add regression guards:** metrics, alerts, and repeated create/use/close tests to catch regressions.

When collecting data, synchronize timestamps across GC logs, NMT, process metrics, and cgroups. Misaligned sample times can produce spurious discrepancies.

## 15. Distinguishing Leaks from Valid Growth

Not every upward slope is a leak. An application may legitimately need more memory when:

- Caches warm up and reach bounded capacity.
- The JIT compiler compiles methods during warm-up.
- Class loading expands during framework initialization.
- Buffer pools expand to meet peak traffic.
- File mappings are accessed more heavily.
- Thread counts scale up to configured worker pool bounds.

Valid growth usually reaches a plateau once workload and configuration stabilize. Leaks typically continue climbing across comparable load cycles or fail to shrink/reuse as intended by lifecycle.

Evaluate:

- Is there an explicit capacity limit?
- After load drops, do live resource counts drop or stabilize?
- Does repeating the same workload produce a higher baseline each round?
- Is an object/native handle holding references or lacking an owner?
- Does growth scale with request count, deploy count, connection count, or file count?

Do not demand memory always return to the exact starting baseline. JVMs, GCs, and allocators may retain committed or resident regions for reuse. What matters is whether retained memory grows unboundedly or settles onto a plateau matching the workload.

## 16. Error Types and OOM Indicators

Error messages help point to the exhausted resource region:

| Symptom | Potentially Exhausted Region | Investigation Direction |
|---|---|---|
| `OutOfMemoryError: Java heap space` | Heap | Heap live set, histogram, heap dump |
| `GC overhead limit exceeded` | Heap/GC pressure | Allocation rate, live set, GC logs |
| `OutOfMemoryError: Metaspace` | Metaspace | Class count, classloader, metaspace usage |
| `OutOfMemoryError: Direct buffer memory` | Direct buffer limit/availability | `BufferPoolMXBean`, direct memory lifecycle |
| `unable to create native thread` | Native memory or OS/thread limit | Thread count, stack, process limits, cgroup |
| Native allocation failure or process crash | Native allocator/JVM/native library | NMT, RSS, native profiler, core dump if available |
| Container `OOMKilled` | Cgroup/container memory limit | `memory.events`, `memory.stat`, RSS/PSS, non-heap |

`OutOfMemoryError` does not always mean a full heap. Container `OOMKilled` can occur before the JVM has a chance to throw a Java exception. Inspect container status and kernel/cgroup events in those cases.

## 17. Recommended Metrics and Alerts

| Group | Metrics |
|---|---|
| Heap | Used, committed, max, post-GC live set, allocation rate |
| GC | Collection count/time, pause duration, promotion, concurrent cycles |
| Non-heap | Metaspace used, code cache used |
| Direct buffers | Count, total capacity, memory used per pool |
| Threads | Live/peak thread count, thread count per executor |
| Native/JVM | NMT category committed/reserved and baseline diff when enabled |
| Process | RSS, PSS, anonymous/file-backed mappings |
| Container | `memory.current`, memory limit, `memory.stat`, `memory.events` |
| Workload | Request size, concurrency, queue depth, connection count, file mappings |

Alert on trends and ratios relative to limits rather than a single raw threshold. For example, alert when RSS climbs continuously while the heap live set is steady, or when direct buffers/Thread categories climb across comparable load cycles.

Never put request IDs, arbitrary filenames, classloader identities, or user IDs into high-cardinality metric labels. Use routes, operations, pool names, or normalized categories; look up per-incident specifics via controlled logs/traces.

## 18. Common Mistakes

1. **Treating RSS as heap:** RSS includes many resident page types outside the heap.
2. **Treating heap committed as physical RAM used:** committed and RSS mean different things.
3. **Using heap dumps to hunt every native leak:** heap dumps do not fully describe native or kernel allocations.
4. **Treating NMT as total native memory:** NMT does not track every third-party library or kernel allocation.
5. **Concluding a leak from one snapshot:** you need time-series trends under comparable workloads.
6. **Forcing Full GC in production to inspect:** it can cause major pauses and alter the state under investigation.
7. **Increasing `Xmx` when RSS grows:** it can shrink native headroom and trigger container OOM earlier.
8. **Ignoring direct buffers and thread stacks:** both can grow native memory while heap stays flat.
9. **Mistaking file-backed pages for anonymous leaks:** inspect `smaps` and cgroup `memory.stat`.
10. **Mistaking allocator retained pages for live allocations:** inspect allocator statistics or native profilers.
11. **Failing to synchronize timestamps:** makes JVM, process, and container metrics hard to correlate.
12. **Skipping lifecycle audits:** arenas, callbacks, executors, mappings, or native handles may remain unclosed.

## 19. Investigation Completion Checklist

- Confirmed JDK, JVM flags, `Xms`/`Xmx`, memory limits, and cgroup version.
- Distinguished heap used/committed/max, non-heap, direct buffers, RSS/PSS, and container memory.
- Collected timestamped metric series across warm-up, peak load, and ramp-down phases.
- Compared post-GC live heap under comparable workloads.
- Checked histograms/heap dumps when evidence indicated heap retention.
- Enabled and read NMT if needed while respecting its coverage limits.
- Checked `BufferPoolMXBean`, thread counts, metaspace, and code cache.
- Analyzed `smaps`/cgroups when RSS and container memory diverged.
- Audited native libraries, FFM/JNI ownership, arena lifetimes, callbacks, and allocators.
- Distinguished leaks from cache warm-up, file page cache, and allocator fragmentation.
- Reproduced with repeated load and verified the hypothesis with a controlled change.
- Added metrics/alerts or lifecycle tests to prevent regressions.

Distinguishing heap growth from native memory growth requires correlating multiple measurement layers. Post-GC live sets and heap dumps uncover retained objects; NMT, direct buffer metrics, and thread counts categorize JVM native regions; RSS/PSS, `smaps`, and cgroup metrics reveal resident pages and OS accounting. Combining these signals over time lets operations teams locate the growth source, avoid confusing valid growth with leaks, and remediate the exact resource being retained.
