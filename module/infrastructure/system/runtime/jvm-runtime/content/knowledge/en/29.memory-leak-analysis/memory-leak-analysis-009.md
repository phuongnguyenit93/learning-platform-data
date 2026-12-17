# Reconciling Heap with NMT When RSS Grows While Heap Is Stable

## Lesson Objectives

A JVM can maintain nearly stable heap usage across multiple GC cycles while the process's RSS keeps climbing steadily. In such cases, looking solely at heap dashboards will not explain the additional memory growth. The discrepancy may come from HotSpot-managed native memory, direct buffers, thread stacks, code cache, Metaspace, JNI or native libraries, memory mappings, page cache, allocator fragmentation, or container accounting.

Native Memory Tracking (NMT) provides visibility into native memory regions tracked by HotSpot. RSS and operating system metrics reflect memory pages currently resident or accounted to the process/container in their own ways. Both data sources complement each other, yet do not measure the same quantity. NMT reserved is not resident memory; NMT committed is not synonymous with RSS; heap used does not encompass all native memory.

This lesson walks through a workflow reconciling three data layers: heap, NMT, and OS/container. You will identify the exact process, take baselines and diffs, read NMT categories, break down RSS with procfs or OS tools, and apply patterns to isolate root causes. The goal is to form testable hypotheses rather than labeling a memory leak from a single chart line.

After this lesson, you will be able to:

- Distinguish heap used/committed, NMT reserved/committed, and RSS/PSS.
- Explain why RSS can grow while heap stays stable.
- Enable NMT at the right time and take baselines/diffs via `jcmd`.
- Interpret `Thread`, `Class`, `Code`, `GC`, `Compiler`, `Internal`, `Other`, and `Arena` categories.
- Reconcile NMT with `BufferPoolMXBean`, thread counts, Metaspace, and Code Cache.
- Break down RSS into anonymous, file-backed, shared, and mapped memory on Linux.
- Read cgroup memory usage when a process runs inside a container.
- Recognize native leaks, allocator retention, fragmentation, and memory mappings.
- Design measurements aligned to the same process, workload, and timeline.
- Write evidence-backed conclusions that explicitly note memory NMT does not track.

## 1. Starting with the Right Questions

When heap is stable yet RSS rises, the question to answer is not just "which memory is growing?" You must distinguish:

1. Which native memory is the JVM committing more of?
2. Which pages is the OS making resident?
3. Which memory category is the container accounting?
4. Is newly allocated memory still in use, or was it freed yet retained by the allocator?
5. Does the trend keep growing after the workload stops and cleanup finishes?

A process can grow RSS without a leak. For example, an allocator may retain pages for reuse, file mappings may be touched making pages resident, or a thread pool may spawn workers under load. Conversely, a genuine native leak may not show up in a heap dump and may not be tracked by NMT if allocations come from libraries outside NMT's scope.

### 1.1. Three Observation Layers

~~~text
                    JVM application
                          |
          +---------------+---------------+
          |               |               |
       Java heap      HotSpot native   External native
       objects        memory           libraries / JNI
          |               |               |
    MemoryMXBean          NMT         library-specific tools
          |               |               |
          +---------------+---------------+
                          |
                  Operating system
                          |
             RSS / PSS / mappings / pages
                          |
                   Container cgroup
                  memory.current/stat
~~~

Each layer has its own scope and accounting rules:

- Heap metrics describe the heap pools exposed by the JVM.
- NMT tracks certain internal allocations and memory regions of HotSpot.
- OS metrics reflect memory mappings, resident pages, shared pages, and other memory types.
- Container metrics can include memory beyond process RSS, such as page cache or kernel memory depending on cgroup configuration.

Do not add numbers from the three layers as though they were three disjoint parts.

### 1.2. Defining the Problem Before Collecting Data

Document clearly:

- How much did RSS grow and over what time span?
- When is heap used stable: pre-GC, post-GC, or average?
- Is it the exact same PID and uptime?
- Did traffic, concurrency, thread count, or deployment change?
- Is the process running directly on the host or inside a container?
- Did memory limits and CPU quotas change?
- Is RSS a per-process metric or total container memory usage?

Without fixing these conditions, comparing two snapshots may be meaningless.

## 2. Understanding Memory Quantities Correctly

### 2.1. Heap Used

Heap used is the number of object bytes currently occupied in the heap per JVM accounting at read time. Before a GC, the value can include unreachable objects not yet reclaimed.

To evaluate the live set, look at heap trends after comparable collections. Do not force Full GC in production just to produce a clean data point; doing so can alter workload and latency.

Stable heap used does not mean all Java process memory is stable. Thread stacks, Metaspace, Code Cache, direct buffers, GC structures, and native libraries sit outside the heap.

### 2.2. Heap Committed

Heap committed is the heap capacity the JVM has committed for use under runtime management. It can exceed heap used.

Committed heap is not synonymous with RSS. Part of the committed region may not have resident pages yet; the OS may fault pages into RAM only when touched. Conversely, RSS can grow due to native or mapped memory even while heap committed stays flat.

### 2.3. NMT Reserved

Reserved is the address space region the JVM has set aside for a purpose. A reservation does not mean the entire region has been backed by physical memory or is resident.

A large virtual address region can be reserved while only a fraction is committed. Therefore, never use total reserved to explain RSS directly.

### 2.4. NMT Committed

NMT committed describes memory committed within regions tracked by NMT. It is a useful view into how much additional memory HotSpot has committed per category.

However, NMT committed is not a measurement of RSS. It does not indicate whether all those pages are resident at sampling time, nor does it fully cover allocations from native libraries outside NMT's scope.

### 2.5. RSS

Resident Set Size is the amount of process memory pages currently resident in RAM as reported by the OS. RSS can include:

- Anonymous pages.
- Heap and native allocations faulted into RAM.
- Resident thread stacks.
- Resident file-backed mappings.
- Shared pages mapped into the process.
- Runtime and library regions.

RSS typically counts full shared pages in each process that maps them. Thus, summing RSS across multiple processes can double-count shared pages.

### 2.6. PSS

Proportional Set Size apportions shared pages proportionally across the processes sharing them. PSS is often more useful when analyzing the memory a process is truly responsible for in environments with heavy shared mappings.

PSS is not always exposed by every tool/platform. On Linux, it can be read from `smaps` or `smaps_rollup` if kernel support and permissions allow.

### 2.7. Virtual Size and Committed Address Space

Virtual size represents the mapped or reserved address space reported by the OS. A 64-bit process can have a massive virtual address space without consuming corresponding RAM.

Do not conclude a memory leak simply because virtual size is large. Distinguish reserved, committed, resident, and cgroup-accounted memory.

### 2.8. Comparison Table

| Quantity | Source | Meaning | Do Not Infer |
|---|---|---|---|
| Heap used | `MemoryMXBean` | In-use object memory in the heap | Total process memory |
| Heap committed | `MemoryMXBean` | Committed heap capacity | Exact RSS |
| NMT reserved | NMT | Address space reserved by HotSpot | Physical memory used |
| NMT committed | NMT | Memory committed by HotSpot in tracked areas | Full RSS |
| RSS | OS | Resident pages of the process | Exclusive total process memory |
| PSS | OS | Shared pages apportioned proportionally | Heap live set |
| cgroup `memory.current` | cgroup | Memory accounted to the cgroup | Java heap or process RSS alone |

## 3. Why Does RSS Grow When Heap Is Stable?

There are multiple categories of causes. Classify before choosing tools.

### 3.1. Growing HotSpot Native Memory

HotSpot regions that can grow outside the heap:

- Thread stacks and native thread structures.
- Metaspace/class metadata.
- Code Cache holding compiled code.
- GC internal structures.
- Compiler data structures.
- Internal runtime structures.
- Symbol, arena, and bookkeeping allocations.
- Certain native buffers or other runtime areas.

These categories may appear in NMT under their corresponding groups. Read diffs to locate which category grew rather than looking only at the total.

### 3.2. Direct and Mapped Buffers

Direct `ByteBuffer`s have backing memory outside the Java heap. The Java wrapper object can be tiny on the heap while the native buffer is much larger.

`MappedByteBuffer` maps a file into address space. As pages are touched, RSS can grow due to resident file-backed pages.

Use `BufferPoolMXBean` to monitor direct/mapped buffer pools exposed by the JVM. However, do not assume this bean measures every native buffer created by JNI or third-party libraries.

### 3.3. JNI and Native Libraries

Native libraries can use `malloc`, `mmap`, custom allocators, or OS APIs. Examples:

- Compression/image/video libraries.
- TLS/crypto providers.
- Native database/network drivers.
- Native caches.
- JNI code managing its own buffers.
- Allocators such as jemalloc, tcmalloc, or mimalloc.

These allocations may not appear fully in NMT. If RSS grows while NMT stays nearly flat, investigate outside HotSpot.

### 3.4. Thread Stacks and Native Threads

Each native thread can require a stack and runtime structures. If thread count rises, reserved/committed stack memory can increase even if the heap is unchanged.

A thread pool keeping workers alive after a workload can be valid behavior. Thread leaks usually manifest as unbounded thread count growth, executors never shut down, or native workers never terminating.

Compare `ThreadMXBean` count, OS thread count, and NMT `Thread` category. Note that configured stack size does not mean the entire stack is resident.

### 3.5. Allocator Retention and Fragmentation

When an application frees native allocations, the allocator can retain pages in arenas/caches for reuse rather than returning them immediately to the OS. RSS can stay high or rise to a plateau even after live allocations drop.

Fragmentation can leave many memory blocks free yet ineligible to return to the OS or satisfy different allocations. There is a distinction between:

- Bytes still used by the application.
- Bytes retained by the allocator.
- Bytes returned to the OS.
- Resident pages counted into RSS by the OS.

RSS failing to drop immediately after freeing does not automatically prove a leak.

### 3.6. File-Backed Mappings and Page Cache

File mappings, JARs, shared libraries, database files, or memory-mapped data can increase RSS as pages are accessed. Page cache can also affect container accounting.

Distinguish anonymous RSS from file-backed RSS via `smaps`/`smaps_rollup`. If file-backed grows, inspect mapping paths and file access activity.

### 3.7. Metaspace and ClassLoader Activity

Metaspace is native memory used for class metadata. Continuous class loading, dynamic proxies, generated classes, or unreleased class loaders can grow Metaspace.

Heap may not rise noticeably if wrapper object counts are small or heap snapshots do not capture metadata. However, class loader leaks usually also show signs of Java object retention. Combine `ClassLoadingMXBean`, the Metaspace pool, and NMT `Class`.

### 3.8. Code Cache and JIT

The JIT compiler emits native machine code into Code Cache. Workloads with many generated methods, class churn, or heavy compiler activity can grow Code Cache.

Monitor the Code Cache pool, NMT `Code` category, and compilation events. Initial Code Cache growth can be valid warm-up; continuous growth past steady state warrants investigation.

### 3.9. GC and Compiler Internal Structures

Collectors and compilers can allocate native structures, worker queues, remembered sets, marking metadata, or compilation structures. Some scale with heap size, thread count, or workload.

If NMT `GC` or `Compiler` rises, inspect GC logs/JFR, collector, heap geometry, and concurrency. Do not automatically conclude it is a leak.

## 4. What Does NMT Track and Not Track?

### 4.1. NMT Is a HotSpot Tool

Native Memory Tracking monitors certain memory regions managed by HotSpot. It groups allocations by category and, in `detail` mode, can provide deeper call-site details.

NMT is very useful for comparing native memory changes inside the JVM, but it is not a complete accounting tool for the entire process.

### 4.2. Common Categories

Names and groupings can vary by JDK. Common categories include:

| Category | Example Scope |
|---|---|
| `Java Heap` | Heap reservation/commit reported by NMT |
| `Class` | Class metadata, Metaspace, and related structures |
| `Thread` | Thread stacks and native thread-related memory |
| `Code` | Code Cache and compiled code memory |
| `GC` | Garbage collector internal memory |
| `Compiler` | JIT compiler structures |
| `Internal` | Internal JVM native structures |
| `Other` | Certain allocations outside specific groups |
| `Symbol` | Symbol table and related memory |
| `Arena Chunk` | Memory chunks managed by arena allocators |
| `Module` | Module/runtime metadata depending on version |

Do not hardcode the category list across all JDKs. Use output from the actual running process and JDK.

### 4.3. NMT Does Not Cover All Native Allocations

NMT does not fully track every allocation made by third-party native code. JNI libraries can allocate memory using their own allocators or OS APIs not instrumented by HotSpot NMT.

OS-managed regions such as file-backed mappings, shared memory, or page cache also require OS tools to observe. Never treat NMT total as total process memory.

### 4.4. NMT Is Not an RSS Profiler

NMT reports reservation/commit information by category, not whether individual pages are resident. If NMT committed grows by 500 MiB, RSS may grow less, more, or differently at the same instant.

Conversely, RSS can grow due to file mappings or allocator retention that NMT does not reflect.

### 4.5. NMT Has Overhead

NMT maintains bookkeeping to track allocations. `detail` mode generally carries higher overhead than `summary` due to finer-grained tracking.

Enabling NMT in production requires assessing overhead, particularly for latency-sensitive workloads or high allocation-rate processes. Enable it at startup and keep configuration identical across comparisons.

## 5. Enabling NMT and Taking a Baseline

### 5.1. NMT Must Be Enabled at Startup

Example enabling `summary`:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Or `detail`:

~~~bash
java -XX:NativeMemoryTracking=detail -jar app.jar
~~~

Mode names and availability must be checked on your specific JDK. NMT cannot be fully enabled by adding a flag after the process has already started; if the process was started without NMT, plan a restart to enable it.

### 5.2. Checking Status

~~~bash
jcmd <pid> VM.native_memory summary
~~~

If NMT is not enabled, the command reports that tracking is unsupported or disabled. Do not treat empty output as zero memory.

You can check help:

~~~bash
jcmd <pid> help VM.native_memory
~~~

### 5.3. Taking a Baseline

Once the application has warmed up and reached a representative state:

~~~bash
jcmd <pid> VM.native_memory baseline
~~~

The baseline is the reference point for later diffs. Record timestamp, uptime, workload, and process identity alongside the baseline.

### 5.4. Getting a Summary Diff

After a workload interval:

~~~bash
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

The diff shows changes in reservation/commit per category relative to the latest baseline. Read both absolute values and deltas.

### 5.5. Getting a Detail Diff

If summary indicates a growing category without pinpointing the source:

~~~bash
jcmd <pid> VM.native_memory detail.diff scale=MB
~~~

Detail output can be verbose and large. Use it only when deeper source tracing is required; check cost and JDK support.

### 5.6. Multi-Stage Baseline Workflow

You can establish checkpoints:

1. After JVM startup.
2. After warm-up.
3. After a workload cycle.
4. After workload stops and cleanup finishes.
5. After an idle/cooldown period.

Do not overwrite the meaning of a baseline by forgetting its corresponding timestamp or workload. A diff is only useful when you know which two states it compares.

## 6. Reading NMT Output

### 6.1. Reserved and Committed

NMT output typically displays reserved and committed in bytes or requested units.

Illustrative example:

~~~text
Total: reserved=6200MB, committed=2450MB
- Java Heap (reserved=4096MB, committed=2048MB)
- Class (reserved=900MB, committed=180MB)
- Thread (reserved=320MB, committed=48MB)
- Code (reserved=240MB, committed=90MB)
- GC (reserved=180MB, committed=70MB)
- Compiler (reserved=30MB, committed=12MB)
- Internal (reserved=210MB, committed=35MB)
~~~

These are hypothetical numbers for reading practice. Large reserved does not mean large RSS. Committed also does not mean all pages are resident.

### 6.2. Reading Diffs by Category

Example:

~~~text
- Thread: committed +96MB
- Class: committed +4MB
- Code: committed +2MB
- GC: committed +1MB
- Internal: committed +3MB
~~~

If `Thread` rises sharply alongside thread count, inspect thread lifecycles and stack configuration. If `Class` rises alongside loaded class count, inspect class loader churn/Metaspace. If no category explains the RSS delta, investigate native allocations outside NMT and OS mappings.

### 6.3. Do Not Look Only at Total

Total can mask one category growing while another shrinks. Read every category and compare both reserved and committed.

If NMT total committed rises by 200 MiB while RSS climbs 1 GiB, the gap must be explained by regions outside NMT scope, residency behavior, or timing/accounting differences.

### 6.4. Arena Chunks

Arena allocations can retain memory in chunks for reuse. Some chunks may persist after operations finish. This is a cue to analyze by category/call site, not automatic proof of a leak.

### 6.5. Detail Output and Call Sites

NMT detail can help pinpoint where allocations happen inside HotSpot. However, NMT call sites are not full stack traces for every application/native-library allocation.

If allocations belong to JNI or a third-party allocator, library/allocator-specific tools or OS profilers are required.

## 7. Measuring Heap Properly Before Reconciling

### 7.1. Using MemoryMXBean

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

MemoryUsage heap =
        ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

System.out.printf(
        "used=%d committed=%d max=%d%n",
        heap.getUsed(), heap.getCommitted(), heap.getMax());
~~~

Record `used`, `committed`, and `max` with timestamps. If `max` is `-1`, preserve it as unknown rather than turning it into `0`.

### 7.2. Measuring After Natural Collections

To compare live-set trends, use GC logs or JFR to locate points after natural collections. Do not force Full GC between measurements just to lower heap usage; forced GC can change behavior and skew comparisons.

### 7.3. MemoryPoolMXBean

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;

for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {
    var usage = pool.getUsage();
    if (usage != null) {
        System.out.printf(
                "%s used=%d committed=%d max=%d%n",
                pool.getName(),
                usage.getUsed(),
                usage.getCommitted(),
                usage.getMax());
    }
}
~~~

Pool names depend on collector/JDK. Record actual names and types rather than assuming every JVM shares the same Eden/Survivor/Old Gen names.

### 7.4. Class Loading

~~~java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

ClassLoadingMXBean classes =
        ManagementFactory.getClassLoadingMXBean();

System.out.printf(
        "loaded=%d totalLoaded=%d unloaded=%d%n",
        classes.getLoadedClassCount(),
        classes.getTotalLoadedClassCount(),
        classes.getUnloadedClassCount());
~~~

Current `loaded` count, `totalLoaded`, and `unloaded` are distinct quantities. Class churn can increase Metaspace allocations; inspect class loader lifecycles and NMT `Class`.

### 7.5. BufferPoolMXBean

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
            "%s count=%d used=%d capacity=%d%n",
            pool.getName(),
            pool.getCount(),
            pool.getMemoryUsed(),
            pool.getTotalCapacity());
}
~~~

Buffer pool metrics help track certain direct and mapped buffers. They are not an inventory of all native allocations.

## 8. Breaking Down RSS on Linux

### 8.1. Reading Process Status

~~~bash
grep -E 'VmRSS|VmHWM|VmSize|Threads' /proc/<pid>/status
~~~

These fields help track current RSS, peak RSS, virtual size, and thread count. They are snapshots and can change immediately after reading.

### 8.2. Reading smaps_rollup

~~~bash
cat /proc/<pid>/smaps_rollup
~~~

Kernels supporting `smaps_rollup` provide aggregated mapping metrics such as RSS, PSS, shared/private clean/dirty, and other fields. Access depends on user, ptrace policy, and namespaces.

### 8.3. Reading Detailed smaps

~~~bash
cat /proc/<pid>/smaps
~~~

`smaps` provides per-mapping details and fields such as `Size`, `Rss`, `Pss`, `Private_Clean`, `Private_Dirty`, `Shared_Clean`, `Shared_Dirty`, `Anonymous`, and `VmFlags` depending on the kernel.

Look for mappings growing by path, anonymous regions, shared libraries, or files. File mappings can have large RSS when pages are accessed even if the Java heap is unchanged.

### 8.4. pmap

~~~bash
pmap -x <pid>
~~~

`pmap` can help group mappings and RSS by region. Output and precision depend on platform/tool version. Use `smaps` when deeper Linux detail is needed.

### 8.5. Distinguishing Anonymous from File-Backed

- Anonymous memory usually relates to heap, stacks, and native allocations.
- File-backed memory can be shared libraries, JARs, mapped files, or file cache pages.
- Shared memory can be mapped by multiple processes.
- Private dirty pages reflect pages modified and no longer shared intact.

RSS growing primarily in file-backed mappings warrants a different investigation direction than rising anonymous RSS.

### 8.6. Do Not Naively Sum Mapping RSS

RSS per mapping in `smaps` can include pages shared across processes. When summing across processes, use PSS or appropriate cgroup accounting to avoid double-counting.

## 9. Reconciling Container Memory

### 9.1. Process RSS Differs from Cgroup Memory

Container memory usage can include memory types not fully represented by the Java process's RSS, such as page cache or kernel memory depending on cgroup version/configuration.

If container dashboards climb while process RSS stays flat, inspect memory of other processes in the cgroup, file cache, and kernel categories.

### 9.2. cgroup v2

In cgroup v2, commonly used files include:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
~~~

Actual paths may differ if the process is in a nested cgroup or the container runtime mounts cgroups elsewhere.

### 9.3. Reading memory.stat

Fields such as `anon`, `file`, `kernel`, `kernel_stack`, `pagetables`, and `sock` help classify memory accounting by kernel version. Names/fields can vary across kernels.

- `anon` growing: inspect process anonymous allocations, stacks, and native heap.
- `file` growing: inspect page cache and file-backed mappings.
- `kernel_stack` growing: inspect thread counts/kernel stacks.
- `sock` growing: inspect network socket memory.
- `pagetables` growing: inspect mapping footprint and address-space usage.

Do not assume every field always exists or shares identical semantics across kernels.

### 9.4. memory.events

Watch `high`, `max`, `oom`, and `oom_kill` if exposed. If the cgroup approaches its limit or sees OOM events, examine total memory accounting rather than `Xmx` alone.

### 9.5. Xmx Is Not the Container Memory Limit

The process also needs Metaspace, Code Cache, thread stacks, direct/native buffers, JNI libraries, allocators, mappings, and OS accounting. Setting `Xmx` close to `memory.max` can cause the container to OOM even when the heap never reaches `Xmx`.

## 10. Matrix for Reconciling Heap, NMT, and RSS

| Observation | Initial Hypothesis | Verification Step |
|---|---|---|
| Heap stable, NMT `Thread` rises, RSS rises | Thread/native stack growth | Compare Java/OS thread counts and thread lifecycles |
| Heap stable, NMT `Class` rises | Metaspace/class metadata growth | `ClassLoadingMXBean`, Metaspace pool, classloader churn |
| Heap stable, NMT `Code` rises | Code Cache/JIT growth | Code Cache pool, compilation events |
| Heap stable, NMT `GC` rises | GC internal structures | GC logs, collector, heap geometry |
| Heap stable, NMT nearly flat, anonymous RSS rises | JNI/native allocator or area outside NMT | Library metrics, allocator profiling, `smaps` |
| Heap stable, file-backed RSS rises | Mapped files/page cache | `smaps` mapping paths, file access patterns |
| Heap stable, `BufferPool` direct rises | Direct buffer usage/retention | `BufferPoolMXBean`, owner lifecycle |
| Heap stable, cgroup `file` rises, process RSS flat | Page cache or another process in the cgroup | `memory.stat`, process list, mount activity |
| NMT committed drops, RSS stays high | Allocator/OS keeping resident pages or timing skew | `smaps`, allocator stats, repeated samples |
| RSS rises then plateaus after warm-up | Cache/allocator/pool ramp-up | Soak test and post-cleanup trend |
| Both heap and RSS rise | Java retention or overall workload growth | GC logs, heap dump, NMT, and OS metrics |

The matrix provides investigative directions only. Each conclusion must be verified using multiple snapshots, the exact process, and the same timeline.

## 11. Repeatable Investigation Workflow

### Step 1: Verify Process Identity

Record:

- PID and process start time.
- Host/container identity.
- JDK vendor/version and VM version.
- JVM command line.
- Heap limits and GC collector.
- Uptime.
- Cgroup path and memory limit.

PIDs can be reused. Do not compare two measurements if accidentally captured from two different processes.

### Step 2: Capture Simultaneous Baseline

Collect within the same time window:

- Heap used/committed/max.
- Memory pool usage.
- NMT summary.
- RSS/PSS and `smaps_rollup`.
- cgroup `memory.current`/`stat`.
- Thread count.
- `BufferPoolMXBean`.
- Class loading and Code Cache.
- CPU, workload throughput, and request latency.

Record start/end timestamps for each query group. MXBeans, NMT, and OS files do not form a single atomic snapshot.

### Step 3: Enable NMT in the Right Mode

If the process lacks NMT, plan a restart with `summary` or `detail`. Assess overhead before enabling in production.

Keep the mode identical across comparisons. Do not compare a `summary` from one run with a `detail` from another as though they shared the same granularity.

### Step 4: Set NMT Baseline After Warm-Up

Wait for startup, class loading, JIT, and pool ramp-up to stabilize. Then:

~~~bash
jcmd <pid> VM.native_memory baseline
~~~

Record timestamp, uptime, and workload state.

### Step 5: Repeat the Same Workload

Run a workload with identical request mix, concurrency, payload, and duration. Take NMT diffs and OS snapshots at predetermined intervals.

Do not change `Xmx`, collector, thread pools, or native libraries between runs if trying to isolate the cause.

### Step 6: Inspect Growing Categories

Use `summary.diff` to pick categories to investigate. If `Thread` grows, check thread count. If `Class` grows, check Metaspace and class loading. If NMT does not explain RSS, focus on external native allocations and OS mappings.

### Step 7: Wait for Workload to Stop and Clean Up

Drain requests, return connections to pools, shut down executors per contract, and wait through a cleanup window. Capture a post-cooldown snapshot.

If RSS plateaus without rising further, it may be allocator retention or caches. If it continues climbing across equivalent cycles, dig deeper for the source.

### Step 8: Collect Detail or Profiler Data When Needed

Enable NMT `detail`, native profilers, allocator statistics, or library-specific instrumentation only when summary/OS evidence is insufficient. Document overhead and collection duration.

### Step 9: State Conclusions by Confidence Level

Classify:

- Identified growing category and owner.
- Consistent evidence yet allocation site not yet isolated.
- RSS growing outside NMT scope; native/OS profiler needed.
- Memory grew with workload and legitimately plateaued.
- Insufficient data to distinguish leak from retention.

Never claim "no leak" solely because NMT did not grow.

## 12. Practical Example: RSS Grows, NMT Thread Grows

Suppose after warm-up:

| Metric | Baseline | After 30 minutes |
|---|---:|---:|
| Post-GC heap used | 1.4 GiB | 1.5 GiB |
| Heap committed | 2.0 GiB | 2.0 GiB |
| NMT `Thread` committed | 120 MiB | 360 MiB |
| Java live threads | 180 | 520 |
| Process RSS | 2.8 GiB | 3.2 GiB |

A reasonable hypothesis is growing native threads/stack structures. Next:

1. Check a thread dump to identify thread groups and executor names.
2. Check whether OS thread count matches.
3. Check NMT `Thread` detail if needed.
4. Check whether executors are created per request or tenant and whether they are shut down.
5. Compare stack size, thread pool maximums, and task lifecycles.
6. Confirm whether thread count returns to baseline after the workload ends.

RSS grew by only 400 MiB in the example while NMT `Thread` committed rose 240 MiB. Do not expect the two deltas to match exactly; residency behavior and accounting differ.

## 13. Example: RSS Grows While NMT Is Nearly Unchanged

Suppose:

| Metric | Baseline | After 30 minutes |
|---|---:|---:|
| Post-GC heap used | 2.2 GiB | 2.2 GiB |
| NMT committed | 1.1 GiB | 1.12 GiB |
| RSS | 3.5 GiB | 5.0 GiB |
| `smaps` anonymous RSS | 2.8 GiB | 4.2 GiB |
| `smaps` file-backed RSS | 0.7 GiB | 0.8 GiB |

NMT grew only slightly while anonymous RSS climbed by 1.4 GiB. Possibilities:

- JNI or native library allocations outside NMT.
- Allocator arenas/fragmentation.
- Direct/native buffers not categorized by NMT as expected.
- Native workers or runtimes outside NMT's scope.

Next steps:

1. Check `BufferPoolMXBean`.
2. Check native library metrics and ownership.
3. If using an allocator with statistics, read allocated/active/resident/retained bytes.
4. Run a native allocation profiler or OS tools on staging/canary.
5. Repeat the workload and observe after cleanup.
6. Check whether RSS grows unboundedly or reaches a plateau.

Do not conclude "NMT didn't see it, so there is no leak." The accurate conclusion is that the growth is not explained by the observed NMT categories.

## 14. Example: RSS Grows Due to File-Backed Mappings

An application uses memory-mapped files to read data. Heap used is stable, NMT is stable, and RSS grows with accessed files/pages.

Check:

- `smaps` mapping paths.
- File-backed RSS and shared/private pages.
- Mapped buffer count/capacity if exposed by the JVM.
- Cache/mapping lifecycles.
- Cgroup `memory.stat` `file`.
- Page cache behavior.

If file-backed RSS rises and then drops or plateaus with the working set, this may be caching behavior. If mappings are continuously created without being unmapped/closed per contract, inspect the mapped region lifecycle.

Do not use total RSS to conclude a Java heap leak in this scenario.

## 15. Distinguishing Leaks from Allocator Retention

### 15.1. Three Byte Layers

A useful distinction:

1. **Live allocation:** memory the application/library still owns and can access.
2. **Allocator-retained memory:** memory freed at the application level yet kept in allocator arenas/caches.
3. **Resident memory:** pages currently resident and counted into RSS by the OS.

These three quantities can differ substantially.

### 15.2. Common Patterns

- Live allocations rise alongside RSS: suspect a leak or workload growth.
- Live allocations drop while allocator active/resident stays high: retention/fragmentation.
- Allocator returns pages to the OS, RSS drops: release is reflected down to the OS.
- RSS rises while live allocations stay flat: inspect mappings, page cache, and accounting.

### 15.3. Using Allocator Statistics When Available

Some allocators expose metrics such as allocated, active, resident, mapped, or retained. Semantics differ by allocator/version.

Do not compare metric names across two allocators without reading documentation. If the allocator does not expose stats, a native profiler or controlled allocate/free experiment on staging may be needed.

### 15.4. Do Not Arbitrarily Force the Process to Return Memory

Do not call allocator-specific APIs or swap allocators in production just to make RSS drop before understanding the cause. Some allocators retain memory to improve reuse performance. Changing them can worsen fragmentation or latency.

## 16. Measurement Risks and Limitations

### 16.1. Temporal Skew

Heap, NMT, RSS, and cgroup files are read sequentially. During collection, the process continues allocating and freeing memory. Record timestamps and duration for each group.

### 16.2. NMT Overhead

NMT alters runtime cost. When comparing a process with NMT enabled against one with NMT disabled, note explicitly that these are two different configurations. Use identical modes in benchmarks.

### 16.3. Attach and Permissions

`jcmd` attach can fail due to a different user, container namespaces, disabled attach mechanisms, PID namespaces, or runtime configuration. Run under the exact user/process namespace and verify command support.

### 16.4. Non-Atomic Snapshots

There is no standard operation to atomically capture heap, NMT, RSS, PSS, and cgroup memory together. Use short capture windows, timestamps, and repeated samples to reduce skew.

### 16.5. Counters vs. Gauges

Heap usage/RSS are gauges; NMT diff is the delta between baseline and present; GC count or total loaded classes are counters. Do not interpret them the same way.

### 16.6. Process Restarts

When a process restarts, the PID may be reused, NMT baselines are lost, and counters reset. Attach process start time/uptime to every sample.

### 16.7. Kernel and Cgroup Versions

`smaps`, `smaps_rollup`, and cgroup fields depend on kernel/version. Container runtimes may mount cgroups at different paths. Verify the actual schema before writing automation.

## 17. Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| Stable heap means stable process memory | Native, mapped, and thread memory can still grow |
| NMT committed equals RSS | The two metrics have different semantics |
| NMT reserved is memory in use | Reserved is primarily address space |
| NMT covers all JNI allocations | Native code outside HotSpot may not be tracked |
| Rising RSS definitely means a leak | Can come from page cache, mappings, or allocator retention |
| RSS not dropping after free means a leak | Allocators can retain pages for reuse |
| `Xmx` is the process memory limit | Processes have many native areas outside the heap |
| Heap dumps explain all RSS growth | Heap dumps do not cover all native/OS allocations |
| Reserved thread stacks are all resident | Stack pages become resident only as accessed |
| NMT total diff is enough to conclude | Category diffs and OS reconciliation are needed |
| cgroup `memory.current` equals process RSS | Cgroups can include file/kernel memory and other processes |
| `BufferPoolMXBean` measures all direct/native memory | It exposes only runtime-tracked buffer pools |
| One snapshot is enough to identify the cause | Baselines, diffs, and time-series samples are needed |
| NMT not rising means no native leak | Leaks can lie outside NMT's scope |

## 18. Checklist for Investigating Rising RSS with Stable Heap

- [ ] Verify exact PID, process start time, and container.
- [ ] Compare heap used at the same phase, especially after natural collections.
- [ ] Record heap committed and max separately.
- [ ] Enable NMT from startup in the appropriate mode.
- [ ] Take an NMT baseline after warm-up.
- [ ] Capture `summary.diff` by category.
- [ ] Check whether `Thread`, `Class`, `Code`, `GC`, or `Internal` grew.
- [ ] Check `BufferPoolMXBean`.
- [ ] Check thread count and thread lifecycles.
- [ ] Check class loading, Metaspace, and Code Cache.
- [ ] Read RSS/PSS and `smaps_rollup`.
- [ ] Distinguish anonymous RSS from file-backed RSS.
- [ ] Check cgroup `memory.current`/`stat`/`events`.
- [ ] Check for native libraries/JNI/allocators outside NMT scope.
- [ ] Check for mapped files, page cache, or shared memory.
- [ ] Confirm workload, concurrency, and warm-up are equivalent across measurements.
- [ ] Capture a post-drain/cooldown snapshot to distinguish growth from retention.
- [ ] State any unobserved memory regions in the conclusion.

## Key Takeaways

When RSS rises while heap is stable, reconcile three data layers: heap metrics, NMT, and OS/container metrics. Heap used describes only in-heap object memory; NMT reserved/committed describe HotSpot-tracked regions; RSS/PSS describe resident pages per OS accounting. They cannot replace or be directly added to one another. Enable NMT at startup, take a baseline after warm-up, inspect `summary`/`detail` diffs by category, and cross-check against thread counts, Metaspace, Code Cache, and `BufferPoolMXBean`. If NMT does not explain RSS, break down `smaps` into anonymous and file-backed mappings, and inspect cgroup `memory.stat`, JNI/native libraries, and allocator statistics. Repeat the same workload, record timestamps, and observe after cleanup to distinguish leaks from caches, allocator retention, or valid plateaus. NMT does not fully track every native allocation; hence, flat NMT does not prove the absence of a native leak. A solid conclusion identifies the growing category, corresponding OS evidence, and the bounds of unmeasured regions.
