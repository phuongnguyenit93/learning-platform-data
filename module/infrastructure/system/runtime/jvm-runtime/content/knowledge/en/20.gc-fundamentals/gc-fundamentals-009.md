# Distinguishing Reclaimed Memory from Memory Returned to the OS

## Lesson objectives

After a garbage collection (GC) cycle, a Java application may see heap used drop sharply while process memory in Task Manager, Activity Monitor, or container RSS remains nearly unchanged. This is usually not a contradiction: **reclaiming objects**, **creating free space within the heap**, **reducing committed JVM heap**, and **returning memory pages to the operating system** are distinct events.

GC identifies objects that are no longer reachable and reclaims their regions so the JVM can reuse them. The JVM may keep the committed heap to serve future allocations quickly. Only when heap sizing policies and the collector decide to shrink the heap does the JVM uncommit part of the memory; the operating system can then reduce the physical pages mapped to the process. Even when pages are returned, the JVM may keep the reserved virtual address range for reuse.

This lesson helps you interpret heap and process memory metrics accurately, understand why GC does not automatically reduce RSS, and select the right tools to verify memory pressure or memory leaks.

After this lesson, you will be able to:

- Distinguish reclaimed objects from heap capacity returned to the operating system.
- Explain used, committed, max, reserved, and resident memory.
- Distinguish the Java heap from Metaspace, Code Cache, thread stacks, and native memory.
- Read metrics from `MemoryMXBean`, `Runtime`, GC logs, and OS tools.
- Understand how G1 and ZGC can uncommit heap memory under certain conditions.
- Identify the effects of `-Xms`, `-Xmx`, and heap sizing policies.
- Distinguish memory leaks, legitimate heap caches, and committed heap kept for reuse.
- Investigate discrepancies between heap metrics, RSS, and container memory.
- Design measurements before/after GC and after idle periods to verify behavior.

## 1. Four memory events to distinguish

When an object is no longer referenced by the program under reachability rules, it becomes eligible for GC reclamation. However, that does not mean the JVM immediately returns the corresponding RAM to the operating system.

Distinguish four steps:

1. **Object becomes unreachable:** no strong reference paths remain from GC roots under the collector's rules.
2. **GC reclaims the object's space:** that region is marked free or reused for other heap allocations.
3. **Heap shrinks / uncommits:** the JVM decides to reduce committed heap space that is no longer needed.
4. **OS reflects page return:** physical backing pages can be reclaimed or cease to be resident in the process's working set/RSS.

~~~mermaid
flowchart TD
    A["Object becomes unreachable"] --> B["GC identifies and reclaims"]
    B --> C["Heap gains free space for reuse"]
    C --> D{"Does the JVM decide to shrink the heap?"}
    D -->|"No"| E["Committed heap is retained"]
    D -->|"Yes"| F["Uncommit part of heap region"]
    F --> G["OS can reclaim backing pages"]
    E --> H["Process retains committed heap area"]
    G --> I["RSS / working set may drop"]
~~~

GC can stop at step 2. The application still benefits because subsequent allocations reuse the freed space without requesting more memory from the OS. This is normal behavior and usually improves performance.

### 1.1. Intuitive example

Suppose the JVM heap currently has:

- 1.2 GB of objects in use or not yet reclaimed by GC.
- 3.0 GB of committed heap.
- 6.0 GB maximum heap.

After a GC, used drops to 700 MB. The JVM may keep the full 3.0 GB committed anticipating the application will keep allocating. In that case:

- 500 MB of dead objects were reclaimed.
- 2.3 GB of committed capacity is free or ready to serve allocations.
- There is no requirement forcing the JVM to return that 2.3 GB to the OS.
- RSS may stay close to pre-GC levels if heap pages remain resident.

If the application continues experiencing allocation bursts, keeping the heap committed avoids re-committing memory and reduces latency jitter.

### 1.2. Reclamation is not immediately zeroing bytes

GC manages memory according to the collector's mechanics. Reclaiming an object does not necessarily zero out its bytes right away. The memory only needs to be marked/organized so later allocations can reuse it safely.

Do not inspect leftover bytes in reclaimed memory to infer an object still exists. Once references are invalid under Java semantics, the program must no longer access that object.

## 2. Used, committed, max, and reserved

JVM tools display several distinct sizes. Misreading them is a common cause of false conclusions about memory leaks.

### 2.1. Used

**Used** is the amount of memory currently recorded by the JVM as occupied in the measured pool or memory area. For the heap, this reflects space occupied by objects and related structures at sampling time.

Used can include objects that are already unreachable yet not yet reclaimed by GC. Thus, pre-GC used does not equal the live set.

After an appropriate GC, heap used typically drops closer to the live data volume, though exact figures depend on the collector, sampling point, reserves, and internal structures.

### 2.2. Committed

**Committed** is the amount of memory the JVM has committed for use in that memory area. For the heap, committed represents capacity the JVM has made ready to serve allocations.

When GC reclaims objects, committed does not necessarily shrink. Free space can be kept to serve fast allocations on subsequent requests.

Committed is also not identical to resident physical RAM. The OS may back pages lazily or manage the working set independently; therefore, also check RSS/working set and native memory.

### 2.3. Max

**Max** is the maximum limit the JVM reports for a memory pool or area. For the Java heap, this value usually corresponds to `-Xmx`. In some pools, max may be undefined and the API returns `-1`.

Max is not already-allocated capacity. A JVM can have an 8 GB max heap while committing only 2 GB at the current moment.

### 2.4. Reserved

**Reserved address space** is the virtual address range the JVM reserves ahead of time for a given purpose. Reserving address space does not mean the entire range is committed or occupying an equivalent amount of physical RAM.

Some collectors reserve a large address range to support heap layout, pointer encoding, or object relocation. The JVM can uncommit backing memory while keeping the reserved virtual address range intact.

### 2.5. Resident memory and RSS

**Resident Set Size (RSS)** is the amount of memory pages currently resident in RAM and accounted to the process as reported by the operating system. On Windows, roughly corresponding metrics include Working Set and Private Working Set; on macOS, there are resident/physical footprint concepts.

RSS can include:

- Resident Java heap pages.
- Metaspace and class metadata.
- JIT Code Cache.
- Native thread stacks.
- Direct buffers and native allocations.
- Shared libraries and other mappings (shared-page accounting varies by OS).
- Other runtime structures.

RSS is not solely Java heap used or heap committed.

### 2.6. Comparison table

| Metric | Question Answered | Can it drop after GC? |
|---|---|---|
| Heap used | How much heap does the JVM record as used? | Usually yes, if GC reclaims objects |
| Heap committed | How much heap capacity has the JVM committed? | Possibly, if the collector/heap policy uncommits |
| Heap max | How high can the heap grow at most? | Does not change merely due to GC |
| Reserved address space | Which virtual address range has the JVM reserved? | Usually remains even when uncommitted |
| RSS / working set | How many pages of the process are resident? | Can drop, though not guaranteed |
| Container memory usage | How much memory is charged to the container? | Can change with RSS, page cache, and cgroup accounting |

## 3. Why does GC reclaim objects without reducing RSS?

This is a common situation and does not by itself prove a memory leak.

### 3.1. The JVM retains committed heap for reuse

GC created free space inside the heap. The JVM retains that space because:

- Workloads may continue allocating at high rates.
- Continuous committing/uncommitting adds overhead.
- Keeping committed heap reduces OS interactions on the allocation path.
- The collector's policy maintains headroom to handle allocation bursts.
- Heap sizing policy sees no reason to shrink the heap.

Here, heap used drops while committed stays flat. RSS can remain high because heap pages stay resident.

### 3.2. Memory pages remain resident

Reclaiming an object does not mean the physical OS page holding it is returned. If the page still contains other live objects or belongs to a heap region retained by the JVM, the OS cannot simply discard the entire page.

Even after a heap region is uncommitted, OS updates to RSS/working set may not align synchronously with the moment GC finishes. Observe over time with OS tools.

### 3.3. Off-heap memory has not decreased

GC may have reduced Java heap used, yet the process still holds substantial native memory:

- Metaspace growing due to many loaded classes.
- Code Cache holding JIT-compiled machine code.
- Thread stacks growing due to high thread counts.
- Direct `ByteBuffer`s or native libraries holding buffers.
- Unreleased JNI/native allocations.
- Shared libraries, mapped files, or native allocators retaining arenas.

Looking only at the heap misses all of these areas.

### 3.4. Native code allocators can retain arenas

A native library may free a block back to its allocator, while the allocator retains the arena for reuse instead of returning pages immediately to the OS. Thus, native allocations drop without RSS dropping proportionally.

This depends on the allocator, OS, and how libraries manage memory. Distinguish native memory managed by the JVM from native memory managed independently by third-party libraries.

## 4. Java heap and other native areas

To understand process memory, do not treat the Java heap as all of JVM memory.

~~~mermaid
flowchart TD
    P["JVM process memory"] --> H["Java heap"]
    P --> M["Metaspace / class metadata"]
    P --> C["JIT Code Cache"]
    P --> S["Thread stacks"]
    P --> D["Direct buffers"]
    P --> N["Native libraries / JNI / allocator"]
    P --> O["Other runtime areas and mappings"]
~~~

### 4.1. Java heap

The heap stores Java objects and arrays. GC manages reachability and this space according to the collector. The heap may be organized into young/old generations or regions depending on the collector.

Heap used can drop after GC. Heap committed drops only if the JVM decides to uncommit or shrink the heap.

### 4.2. Metaspace

HotSpot's Metaspace stores class metadata and normally uses native memory. Loading many classes or class loaders can grow Metaspace.

GC can unload classes when class loaders become eligible and the runtime performs class unloading. However, a class loader leak can retain metadata long-term. This differs from heap objects being reclaimed and also differs from committed heap.

### 4.3. Code Cache

Code Cache holds JIT-compiled machine code and certain runtime stubs/adapters. It resides in native memory. Reclaiming heap objects does not automatically shrink Code Cache.

Nmethods have their own lifecycle: they can be invalidated/deoptimized and reclaimed by the sweeper when safe. Measure Code Cache using compiler tools rather than inferring from heap used.

### 4.4. Thread stacks

Each platform thread normally has its own native stack. Increasing thread counts can raise process memory even if the Java heap does not change.

Virtual threads do not require a large fixed native stack per thread for their entire lifetime; however, they still maintain object/continuation state on the heap and can consume substantial memory if spawned in large numbers or holding heavy contexts.

### 4.5. Direct buffers and native allocations

A `DirectByteBuffer` stores its payload in native memory while the wrapper object and bookkeeping sit on the heap. Reclaiming the wrapper via GC can let a cleaner release the native memory, though timing depends on cleanup mechanics and the runtime. Do not use GC as a timely resource-closing API.

If the application owns direct buffers or native resources, prefer APIs with clear lifecycles and deterministic cleanup. Monitor `BufferPoolMXBean` to check direct/mapped buffer counts and capacities when supported by the runtime.

## 5. Observing the heap via Java APIs

### 5.1. MemoryMXBean

The Java Management API provides heap usage:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

public final class HeapMetrics {
    public static void printHeap() {
        MemoryMXBean bean = ManagementFactory.getMemoryMXBean();
        MemoryUsage usage = bean.getHeapMemoryUsage();

        System.out.println("used=" + usage.getUsed());
        System.out.println("committed=" + usage.getCommitted());
        System.out.println("max=" + usage.getMax());
    }
}
~~~

Meaning:

- `getUsed()`: amount of heap in use as reported by the JVM.
- `getCommitted()`: committed heap capacity.
- `getMax()`: maximum limit; may be `-1` if undefined.

You can approximate committed-but-unused space:

~~~java
long availableInCommittedHeap =
        usage.getCommitted() - usage.getUsed();
~~~

This is the free headroom inside the committed heap at that snapshot. It is not a number of bytes guaranteed to be returned to the OS.

### 5.2. Runtime

The `Runtime` class offers a simpler view:

~~~java
Runtime runtime = Runtime.getRuntime();

long total = runtime.totalMemory();
long free = runtime.freeMemory();
long max = runtime.maxMemory();

long used = total - free;

System.out.println("used=" + used);
System.out.println("committed-like total=" + total);
System.out.println("free in current heap=" + free);
System.out.println("max=" + max);
~~~

`totalMemory()` is the JVM's current heap size, not RSS. `freeMemory()` is the free portion within the current heap as reported by the API. `maxMemory()` is the maximum heap the JVM will attempt to use.

Do not add `freeMemory()` to RSS or treat `totalMemory()` as total process memory.

### 5.3. MemoryPoolMXBean

You can inspect individual memory pools:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    MemoryUsage usage = pool.getUsage();
    System.out.println(
            pool.getName()
            + " used=" + (usage == null ? -1 : usage.getUsed())
            + " committed=" + (usage == null ? -1 : usage.getCommitted())
            + " max=" + (usage == null ? -1 : usage.getMax()));
}
~~~

Pool names vary by collector and JDK. For instance, you may see Eden, Survivor, Old Gen, G1 Eden Space, or other pools. Do not hard-code pool names as a portable contract.

### 5.4. BufferPoolMXBean

To inspect direct/mapped buffers:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.BufferPoolMXBean;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.println(
            pool.getName()
            + " count=" + pool.getCount()
            + " used=" + pool.getMemoryUsed()
            + " capacity=" + pool.getTotalCapacity());
}
~~~

This is useful data when the heap is stable yet process memory keeps climbing. However, not all native allocations appear in buffer pool metrics.

## 6. Heap sizing: `-Xms` and `-Xmx`

Two common parameters:

- `-Xms`: initial heap size and the minimum heap size HotSpot uses for heap sizing.
- `-Xmx`: maximum heap size.

Example:

~~~bash
java -Xms512m -Xmx4g -jar app.jar
~~~

The JVM starts with an initial heap around 512 MB and can grow up to 4 GB as needed. The collector can adjust committed heap within the permitted range per its policy.

### 6.1. When Xms equals Xmx

~~~bash
java -Xms4g -Xmx4g -jar app.jar
~~~

This sets min/initial and max heap equal. The JVM cannot shrink committed heap below that minimum. Consequently, after GC, heap used can drop while heap committed stays near 4 GB.

This setup can avoid heap resizing and yield steadier memory behavior for some workloads, yet it also holds a large heap throughout the process's lifetime. In containers with tight memory limits, account for native memory alongside the heap.

### 6.2. When Xms is lower than Xmx

~~~bash
java -Xms512m -Xmx4g -jar app.jar
~~~

The JVM has flexibility to grow the heap when needed and can shrink the heap if supported by the collector/policy and conditions allow. However, there is no guarantee the heap shrinks immediately after every GC.

### 6.3. Heap sizing is a balancing decision

A heap that is too small can trigger frequent GCs and increase pauses/CPU. A heap that is too large can increase memory footprint, processing time of some GC phases, or container cost. A high `-Xms` reduces resizing, yet keeps committed memory longer.

Choose heap size based on:

- Post-GC live set under representative load.
- Allocation rate and burst patterns.
- Collector and JDK version.
- Latency/throughput targets.
- Native memory, thread counts, and direct buffers.
- Container/VM memory limits.
- Headroom needed to prevent OOMKill.

## 7. When does the JVM return heap memory to the OS?

Uncommit capability depends on collector, JDK version, flags, and workload. The JVM can reclaim objects while retaining committed heap. To return memory, the collector must support heap shrinking or uncommitting and determine that memory is no longer needed per policy.

### 7.1. G1: periodic GC and returning unused heap regions

G1 can return a portion of unused committed heap to the operating system under suitable conditions. JEP 346 (JDK 12) improved G1's ability to return memory during application idle periods via periodic GC.

Points to understand:

- G1 can run periodic collections when configured and conditions fit.
- After determining heap regions do not need to be retained, G1 can uncommit some regions.
- The heap cannot shrink below the minimum set by heap sizing.
- If the workload resumes allocating, the heap may re-commit memory.
- Periodic GC can perform GC work and affect latency; do not enable it solely to lower RSS without measuring.

On HotSpot builds supporting it, `-XX:G1PeriodicGCInterval` configures the periodic GC interval. Defaults and related options depend on version. Check via:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

or on a running process:

~~~bash
jcmd <pid> VM.flags -all
~~~

Do not assume every JDK build shares the exact same flags or behavior.

### 7.2. ZGC: uncommitting unused heap regions

ZGC is designed to uncommit memory no longer needed. JEP 351 introduced returning unused heap memory to the OS in ZGC starting in JDK 13.

On HotSpot versions supporting it, relevant options include:

- `-XX:+ZUncommit` / `-XX:-ZUncommit`: enable or disable uncommit.
- `-XX:ZUncommitDelay=<seconds>`: idle delay before uncommitting unused heap, depending on version and defaults.

When the heap stays idle long enough, ZGC can uncommit unneeded memory. When allocations resume, the JVM can commit memory again.

Uncommitting remains bounded by minimum heap size and collector policy. Setting `-Xms` high can limit how far the heap can shrink.

### 7.3. Other collectors

Serial, Parallel, G1, ZGC, Shenandoah, and other collectors have different heap sizing and uncommit policies across versions. Some collectors mainly keep committed heap for reuse; others have mechanisms to shrink or return memory under specific conditions.

Do not assume a G1 or ZGC flag applies to another collector. Read the documentation for the JDK/vendor you run and verify actual flags.

## 8. Why can committed heap drop without RSS dropping proportionally?

Uncommitting is the JVM step of reducing committed heap, whereas RSS is an OS measurement across the entire process. Several reasons can prevent both numbers from falling together:

- Heap pages remain resident due to how the OS manages working sets.
- Other native memory still occupies RAM.
- Shared mappings or native allocators make RSS accounting diverge from committed heap.
- The process has large thread stacks, Metaspace, or Code Cache.
- The OS has not updated or the tool sampled at a different point.
- Container memory accounting can include page cache or cgroup-charged memory.

Conversely, RSS can drop when the OS reclaims pages even while the JVM's committed heap stays unchanged. The JVM may still view that space as committed while physical backing pages were reclaimed and may page-fault back in upon access.

Thus, committed and RSS are two distinct metrics—related, yet not identical.

## 9. Container memory and process limits

In containers, distinguish max heap from the container memory limit. Example:

~~~text
Container memory limit: 2 GiB
-Xmx: 1500 MiB
~~~

The remainder must suffice for Metaspace, Code Cache, thread stacks, direct buffers, native libraries, JVM runtime, and process overhead. If the heap approaches `-Xmx` while native memory rises, the container can be OOMKilled even before the Java heap throws `OutOfMemoryError`.

Modern HotSpot can detect container limits via container support. However, detection mechanics and relevant flags depend on the JDK. You can verify via:

~~~bash
jcmd <pid> VM.flags -all
~~~

Do not set `-Xmx` to the entire memory limit. Leave headroom for native memory and workload fluctuations.

### 9.1. Container usage is not just the heap

On Linux cgroup v2, `memory.current` shows total memory currently charged to the cgroup. It can include anonymous memory, file cache, and other accounting items. Therefore, it does not equal a single JVM's RSS or committed heap.

To investigate, cross-reference:

- Heap used/committed/max from the JVM.
- RSS and process memory from the OS.
- `memory.current`, `memory.stat`, and `memory.events` from the cgroup.
- Native Memory Tracking if enabled.
- Direct buffer and thread metrics.

### 9.2. OOMError and OOMKilled are different

`OutOfMemoryError: Java heap space` is a JVM error thrown when an object cannot be allocated on the heap under current conditions.

`OutOfMemoryError: Metaspace` relates to class metadata.

Container OOMKill is an action by the kernel/container runtime when memory usage breaches the limit. The JVM can be terminated abruptly without time to write a heap dump or throw a catchable `OutOfMemoryError`.

Inspect container events and kernel logs when a process vanishes unexpectedly.

## 10. Diagnosing with GC logs

### 10.1. JDK 9 and later

Enable unified GC logging:

~~~bash
java -Xlog:gc*,gc+heap=info:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Logs can show:

- Heap occupancy before and after GC.
- Heap capacity at log time.
- GC type and trigger cause.
- GC phases and pause durations.
- Heap region/capacity changes depending on collector and log level.

Illustrative example:

~~~text
[12.345s][info][gc] GC(17) Pause Young ... 1800M->420M(4096M) 12.4ms
~~~

Interpretation:

- Pre-GC heap used was ~1800 MB.
- Post-GC heap used was ~420 MB.
- Reported heap capacity/committed in parentheses was ~4096 MB in this illustrative format.
- Pause was ~12.4 ms.

Key takeaway: used dropped sharply yet capacity remained 4096 MB. This is a textbook example of memory reclaimed inside the heap while committed heap is retained.

Real format depends on collector and JDK. Do not treat the parenthesized capacity number as RSS or total process memory.

### 10.2. JDK 8

HotSpot JDK 8 commonly uses:

~~~bash
java -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log -jar app.jar
~~~

Flags and format can differ by vendor/build. Use `java -XX:+PrintFlagsFinal -version` to check flags on the actual runtime.

### 10.3. Comparing across multiple timestamps

Sample at milestones:

1. After JVM startup.
2. As workload ramps up.
3. Immediately after a major GC.
4. After load subsides.
5. After an idle period.
6. When workload ramps up again.

Record used, committed, max, RSS, and container memory at each point. A single snapshot cannot tell whether the heap shrinks.

## 11. Diagnosing with jcmd and Native Memory Tracking

### 11.1. Inspecting the heap

With HotSpot:

~~~bash
jcmd <pid> GC.heap_info
~~~

The command prints heap info according to collector and version. You can see heap capacity, used, or region summaries. Not every JVM version has identical output.

View available commands:

~~~bash
jcmd <pid> help
~~~

### 11.2. Inspecting JVM flags

~~~bash
jcmd <pid> VM.flags -all
~~~

Look for:

- `InitialHeapSize`
- `MaxHeapSize`
- `MinHeapSize` if displayed by the runtime
- Collector-related flags
- Periodic GC/uncommit flags
- Container support and memory percentage flags

### 11.3. Native Memory Tracking

Native Memory Tracking (NMT) helps categorize parts of HotSpot's native memory. NMT must be enabled at startup:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Then:

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

To compare over time, take a baseline and inspect diffs:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

NMT incurs overhead and does not cover every allocation by third-party native libraries. Do not treat the NMT total as an exact measurement of RSS or container memory. Enable only the necessary detail level in appropriate environments.

## 12. Monitoring with JFR and metrics

JFR can record GC events, heap summaries, allocations, threads, and certain runtime memory data depending on JDK/profile.

Start a recording:

~~~bash
jcmd <pid> JFR.start name=memory-return settings=profile duration=120s filename=memory-return.jfr
~~~

Inspect overview:

~~~bash
jfr summary memory-return.jfr
jfr metadata memory-return.jfr
~~~

Find GC/heap summary events present in the recording, for example:

~~~bash
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary memory-return.jfr
~~~

Event names and fields depend on the JDK. Check metadata before relying on fixed queries.

JFR helps correlate heap usage, GC cycles, allocations, and latency on a timeline. To assess OS memory, OS or container metrics are still required.

### 12.1. Metrics to collect

| Metric | Purpose |
|---|---|
| Post-GC heap used | Estimate live set at specific points |
| Heap committed | Know how much heap capacity the JVM retains |
| Heap max | Heap ceiling |
| RSS/working set | Process resident memory |
| Container memory current | Memory charged to the cgroup |
| Metaspace used/committed | Monitor class metadata |
| Code Cache used | Monitor native code cache |
| Direct buffer used/capacity | Monitor off-heap buffers |
| Thread count/stack footprint | Detect growing native stacks |
| GC pause/frequency | Evaluate collector and allocation pressure |

Do not record averages alone. For memory pressure, track peaks, upward slopes over time, and readings before/after load subsides.

## 13. Distinguishing memory leaks, heap retention, and memory kept for reuse

### 13.1. Legitimate heap retention

After GC, heap used stays at 1 GB and remains stable across many cycles. This can be a valid live set for caches, active sessions, or application data that must be retained.

Not all long-lived objects are leaks. Cross-check with business logic, ownership, and expected lifetimes.

### 13.2. Memory kept for reuse

Heap used drops from 2 GB to 500 MB while committed stays at 4 GB. If committed is steady and not climbing across cycles, the JVM may simply be keeping capacity ready for the next burst.

This is normal in many server workloads.

### 13.3. Heap leak

Common signs:

- Post-GC heap used climbs steadily across multiple cycles under similar workload.
- Live object counts or dominator retained size grow.
- Caches/collections/static registries hold unneeded objects.
- Heap dumps reveal reference paths from GC roots to objects past their lifecycle.

Use heap dumps and Path to GC Roots to pinpoint which objects retain memory.

### 13.4. Native memory leak

Signs:

- Post-GC heap used is relatively flat.
- RSS or container memory climbs steadily.
- NMT categories, direct buffers, thread counts, or native allocators grow.
- Process may be OOMKilled even though the heap has not hit `-Xmx`.

Investigate native libraries, direct buffers, JNI, thread stacks, Metaspace, and Code Cache.

### 13.5. Unchanged committed heap does not prove a leak

Committed staying flat after GC can simply reflect heap sizing policy. Only uncontrolled growth in used/live set or abnormal native memory growth indicates a suspected leak. Do not conclude a leak from a single committed snapshot.

## 14. Hands-on: measuring memory before and after GC

Create a test program to observe heap used and committed:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.util.ArrayList;
import java.util.List;

public class HeapReturnDemo {
    private static final MemoryMXBean MEMORY =
            ManagementFactory.getMemoryMXBean();

    private static void report(String label) {
        MemoryUsage usage = MEMORY.getHeapMemoryUsage();
        Runtime runtime = Runtime.getRuntime();

        System.out.printf(
                "%s used=%d MB committed=%d MB max=%d MB total=%d MB free=%d MB%n",
                label,
                toMb(usage.getUsed()),
                toMb(usage.getCommitted()),
                toMb(usage.getMax()),
                toMb(runtime.totalMemory()),
                toMb(runtime.freeMemory()));
    }

    private static long toMb(long bytes) {
        return bytes / (1024 * 1024);
    }

    public static void main(String[] args) throws Exception {
        report("startup");

        List<byte[]> allocations = new ArrayList<>();
        for (int i = 0; i < 100; i++) {
            allocations.add(new byte[4 * 1024 * 1024]);
        }

        report("after allocation");

        allocations.clear();
        report("after clear");

        // Used only in a test program for observation.
        System.gc();
        Thread.sleep(2_000);

        report("after gc request");
        Thread.sleep(30_000);

        report("after idle");
    }
}
~~~

The program retains byte arrays in a list and then clears it to drop strong references. `System.gc()` is only a request/hint; the JVM can ignore it or handle it per policy. Therefore, interpret results alongside GC logs and the actual runtime.

Run with a resizable heap range:

~~~bash
java -Xms128m -Xmx1g -Xlog:gc*,gc+heap=info HeapReturnDemo
~~~

Retry with Xms equal to Xmx:

~~~bash
java -Xms1g -Xmx1g -Xlog:gc*,gc+heap=info HeapReturnDemo
~~~

Compare:

- Used before and after GC.
- Committed heap.
- Process RSS/working set.
- Readings after idle duration.
- Differences between the two Xms/Xmx settings.

Results differ across collectors and JDKs. This exercise illustrates relationships between metrics, not a fixed output.

## 15. Hands-on with G1 periodic GC and ZGC uncommit

### 15.1. G1

On JDKs supporting G1 periodic GC, test an appropriate interval in a test environment:

~~~bash
java -XX:+UseG1GC -XX:G1PeriodicGCInterval=5000 -Xms256m -Xmx2g -Xlog:gc*,gc+heap=info -jar app.jar
~~~

This example requests periodic GC at a 5-second interval on runtimes supporting the flag. Verify the flag and activation conditions on your exact JDK; periodic GC does not mean memory is guaranteed to uncommit every 5 seconds.

Observe when the application is idle:

- Whether periodic GC runs.
- How heap used and committed change.
- Whether RSS/container memory drops.
- Whether latency/CPU is impacted.

Do not enable periodic GC in production solely to make RSS charts look prettier. Extra GC can consume CPU or cause pauses when the system needs steady latency.

### 15.2. ZGC

On HotSpot with ZGC supporting uncommit, check relevant flags:

~~~bash
java -XX:+UseZGC -XX:+PrintFlagsFinal -version
~~~

If the runtime includes `ZUncommit` and `ZUncommitDelay`, test a burst-then-idle workload and observe committed heap and process memory. Do not assume all ZGC builds or vendors share the same defaults.

### 15.3. Conditions for fair comparison

When comparing collectors:

- Use the same JDK build if possible.
- Keep the same `-Xms`/`-Xmx` and workload.
- Document collector flags clearly.
- Wait the same idle duration.
- Measure heap used, committed, RSS, and container usage.
- Repeat runs multiple times.
- Measure throughput and latency concurrently.

Do not compare final RSS alone. A collector may hold more memory yet achieve better latency/throughput for the workload; decisions must reflect system requirements.

## 16. Investigation workflow when RSS does not drop after GC

1. **Confirm GC ran:** check GC logs or JFR, rather than relying solely on calling `System.gc()`.
2. **Compare heap used:** inspect pre/post-GC used and live set across multiple cycles.
3. **Compare committed:** check whether the JVM kept heap capacity or uncommitted.
4. **Check Xms/Xmx:** high `-Xms` can prevent the heap from shrinking low.
5. **Identify collector/JDK:** check uncommit and periodic GC support in the specific runtime.
6. **Measure RSS/working set:** use OS tools with timestamps matching JVM metrics.
7. **Measure native memory:** check Metaspace, Code Cache, thread stacks, direct buffers, and NMT.
8. **Check container state:** read `memory.current`, `memory.stat`, and OOM events if running in a cgroup.
9. **Find retention paths if heap used grows:** capture a heap dump and use dominator tree/Path to GC Roots.
10. **Find native growth if heap is stable:** investigate JNI, allocators, direct buffers, and thread count.
11. **Test changes in staging:** tune `-Xms`, periodic GC, or collector flags when supported by evidence.
12. **Re-verify:** measure across multiple load-idle cycles, evaluating both RSS and latency.

## 17. Pitfalls to avoid

| Pitfall | Accurate Understanding |
|---|---|
| RSS must drop once GC finishes | GC reclaims heap objects; uncommitting and OS page reclamation are separate steps |
| Heap used equals heap committed | Used is occupied space; committed is capacity committed by the JVM |
| Heap committed equals physical RAM | Committed is a JVM metric; RSS is measured by the OS and includes other areas |
| `-Xmx` is the RAM the JVM currently uses | `-Xmx` is the maximum heap limit |
| Reserved means all that RAM is already occupied | Reserved primarily refers to virtual address space |
| High RSS means a Java heap leak | RSS can come from Metaspace, stacks, direct buffers, or native allocators |
| Heap used drops while committed stays flat means a leak | The JVM may simply keep heap committed for reuse |
| `System.gc()` guarantees reclamation and RAM return | It is only a request; collector/policy decides behavior |
| All collectors return memory the same way | Uncommit capability and timing depend on collector, JDK, and flags |
| `-Xms` does not affect heap shrinking | `-Xms` sets minimum/initial heap and can cap how low the heap shrinks |
| Container memory equals heap usage | Container accounting includes multiple off-heap memory types |
| Direct buffers live inside the Java heap | Direct buffer payloads sit in native memory; wrappers sit on the heap |

## 18. Checklist when reading JVM memory metrics

- Did GC actually run during the period under investigation?
- How much did heap used drop after GC?
- Did heap committed decrease?
- What are current heap max and `-Xms`/`-Xmx`?
- Does the collector support uncommit/periodic memory return on this JDK?
- Which tool measured RSS/working set, and at matching timestamps?
- Are Metaspace, Code Cache, thread stacks, and direct buffers growing?
- Are container memory limits and `memory.current` exerting pressure?
- Does post-GC heap used trend upward across multiple cycles?
- Does a heap dump show abnormal retention paths?
- Is Native Memory Tracking enabled, and which category is growing?
- Do configuration changes preserve target latency and throughput?

## Takeaways

GC reclaims objects to create reusable space inside the heap. The JVM may keep committed heap to serve future allocations, so a drop in heap used does not imply committed or RSS will drop. Committed is capacity committed by the JVM; reserved is virtual address space; RSS/working set is resident pages across the entire process and includes native memory. G1 supports periodic GC/uncommit on supporting JDKs; ZGC can uncommit unused heap regions, though exact behavior depends on version, flags, `-Xms`, and workload. When RSS does not decrease, measure heap used, committed, max, RSS, container memory, Metaspace, Code Cache, threads, and direct buffers together. Conclude a memory leak only with an unreasonable upward trend and evidence of long-retained objects or native allocations—not from a single committed or RSS snapshot.
