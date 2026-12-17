# Distinguishing the Java Heap from Total Process Memory

## 1. Why `-Xmx` Is Not the Memory Limit of the Application

When operating a Java application, we often look at the Java heap and flags such as `-Xms` or `-Xmx`. However, a JVM process also needs many other memory regions to run: class metadata, platform thread stacks, JIT machine code, garbage collector structures, direct buffers, native libraries, and memory-mapped files.

Therefore, **the Java heap is only one part of process memory**. An application can use less heap than `-Xmx` and still be terminated by the operating system or container because total process memory exceeds the limit.

For example, a container has a 2 GiB limit. The application sets `-Xmx1500m`, yet outside the heap there are still Metaspace, code cache, thread stacks, direct buffers, GC structures, and native libraries. If total resident memory exceeds the container limit, the process can be terminated by the OOM killer even though the heap is not full.

To diagnose accurately, it is necessary to distinguish:

- **Heap usage:** objects/arrays currently in use within the Java heap.
- **JVM native memory:** memory allocated outside the heap by the JVM or native libraries.
- **Process memory:** memory attributed to the process from the operating system's perspective, consisting of many types of mappings and memory pages.
- **Container memory:** memory usage accounted by the container/cgroup resource controller, which may differ from simple RSS reporting.

## 2. Memory Map of a JVM Process

A Java process typically uses the following memory groups:

```text
JVM Process
├── Java heap
│   ├── Young generation / Eden / Survivor (collector-dependent)
│   └── Old generation or collector-specific heap regions
│
├── JVM native memory
│   ├── Metaspace and Compressed Class Space
│   ├── Code Cache (JIT machine code)
│   ├── Platform thread stacks
│   ├── GC structures and remembered sets
│   ├── Compiler, symbol, handle, and runtime structures
│   └── JVM-managed direct buffer/native allocations
│
├── Library and application native memory
│   ├── JNI / FFM / C-C++ libraries
│   ├── Custom native allocators and caches
│   └── Allocations outside NMT
│
└── Memory-mapped regions
    ├── Mapped files / mapped buffers
    ├── Shared libraries
    └── Other runtime mappings
```

This diagram is a conceptual map, not an addition of completely independent regions. Some regions may be reserved without being resident; mappings may share pages with other processes; accounting depends on the operating system and tools.

## 3. Java Heap: Where Objects and Arrays Live

The Java heap is the runtime memory region used to allocate most Java objects and arrays. The garbage collector manages the lifecycle of objects in the heap based on reachability.

Basic flags:

```bash
java -Xms512m -Xmx1500m -jar app.jar
```

- `-Xms`: initial/minimum heap size per JVM configuration.
- `-Xmx`: maximum heap limit.

`-Xmx1500m` does not mean the process only uses at most 1500 MiB. It only limits the Java heap; native memory and other mappings still require their own budget.

### 3.1. Heap Used, Committed, and Max

When reading heap metrics, distinguish:

- **Used:** the amount of space currently occupied by objects in the heap at the time of measurement.
- **Committed:** the amount of heap memory the JVM has committed for use.
- **Max:** the maximum heap limit the JVM is configured/allowed to use.

Normally `used <= committed <= max`, though exact values and shrinking/growing behavior depend on the collector, JVM flags, and runtime state.

Hypothetical example:

| Heap metric | Value | Meaning |
|---|---:|---|
| Used | 620 MiB | Objects currently occupy about 620 MiB |
| Committed | 900 MiB | The JVM has committed 900 MiB of heap |
| Max | 1500 MiB | The heap can grow up to 1500 MiB |

If heap used is 620 MiB, you cannot conclude that the process only consumes 620 MiB. Heap committed, native memory, stacks, code cache, and other regions still consume additional resources.

### 3.2. A Heap Dump Only Reflects the Heap

A heap dump is useful for analyzing the object graph, instance counts, and retained heap. It is not a full snapshot of total process memory. A heap dump does not directly provide a complete picture of native thread stacks, the Metaspace allocator, code cache, library native allocations, or all operating system mappings.

If RSS grows while heap usage stays stable, expand the investigation to native memory and process mappings instead of analyzing only a heap dump.

## 4. Native Memory and Off-Heap Regions

### 4.1. Metaspace and Compressed Class Space

HotSpot stores most class metadata in Metaspace, allocated from native memory. When an application loads many classes, generates proxies, or retains old class loaders, Metaspace can grow even when heap usage does not increase proportionally.

Compressed Class Space is an address range reserved for part of class metadata when compressed class pointers are used. It belongs to HotSpot's Metaspace organization, not the Java heap.

Related flags:

```bash
java -XX:MaxMetaspaceSize=512m -jar app.jar
```

`MaxMetaspaceSize` limits Metaspace according to HotSpot policy; it does not limit every native allocation in the process. If you encounter `OutOfMemoryError: Metaspace` or `Compressed class space`, increasing `-Xmx` does not directly expand that metadata region.

### 4.2. Thread Stack

Each platform thread typically has its own native stack. The stack holds execution frames, local state, and data needed for method calls and native transitions. Total stack memory can be significant if an application creates many platform threads.

`-Xss` configures the thread stack size in the manner supported by the JVM:

```bash
java -Xss1m -jar app.jar
```

This is not a flag limiting the total number of threads or total native memory of the process. Total stack reservation/commit also depends on the thread count, operating system, guard pages, and how the JVM allocates stacks.

Virtual threads have a different stack model: continuation stack chunks are managed in the heap and can be saved/restored when unmounted. Do not multiply the virtual thread count by `-Xss` and treat it as total native stack; carrier platform threads are the ones that have native stacks.

### 4.3. Code Cache

The JIT compiler generates machine code from bytecode and stores compiled code in the **Code Cache**, a native memory region. The code cache has its own limit and is managed by the JVM.

Common flag:

```bash
java -XX:ReservedCodeCacheSize=256m -jar app.jar
```

If the code cache is exhausted or fragmented in a way that prevents the runtime from satisfying compilation, the JVM may reduce or pause certain JIT compilation activities. This is a different issue from a Java heap OOME.

### 4.4. Garbage Collector and Runtime Structures

Collectors need native memory for structures that manage the heap and the collection process. Examples can include remembered sets, mark bitmaps, region metadata, card tables, task queues, and synchronization structures. Exact names and sizes depend on the collector.

Compiler threads, VM threads, symbol tables, handles, synchronization structures, and other runtime components can also use native memory. Do not assume every native byte belongs to Metaspace or thread stacks.

### 4.5. Direct ByteBuffer

`ByteBuffer.allocateDirect()` creates a buffer whose data resides outside the Java heap via the JDK's direct buffer mechanism:

```java
import java.nio.ByteBuffer;

ByteBuffer buffer = ByteBuffer.allocateDirect(64 * 1024 * 1024);
buffer.putInt(0, 42);
```

The `ByteBuffer` wrapper object is still a Java object on the heap, while the backing data region of the direct buffer is allocated off-heap. This is useful for certain I/O paths and native interoperability, yet direct memory still consumes the process memory budget.

`-XX:MaxDirectMemorySize` can limit the capacity of JDK-managed direct buffers:

```bash
java -XX:MaxDirectMemorySize=512m -jar app.jar
```

This limit is not a ceiling for all native memory. JNI, FFM, native libraries, or memory mappings can consume other regions. Unreferenced direct buffers may take time to clean up; do not rely on immediate GC to release native backing memory.

### 4.6. JNI, Foreign Function & Memory, and Native Libraries

Applications can allocate native memory through JNI, the Foreign Function & Memory API, or C/C++ libraries. These allocations may not appear in a heap dump.

Conceptual example with the FFM API on supported JDKs:

```java
// Exact API depends on the JDK version and FFM enablement/standardization.
// Native memory needs to be tied to an appropriate Arena/ResourceScope
// and released according to the chosen lifecycle.
```

When using native memory, clearly define who owns the memory region, when it is released, and how to prevent access after closing. Native memory leaks can cause RSS to grow continuously even while heap objects are garbage-collected normally.

## 5. Virtual Address, Reserved, Committed, and Resident Memory

Operating system tools can display multiple memory metrics. They are not synonymous.

- **Virtual address space / VIRT:** the virtual address range used or reserved by the process. It can include reserved regions that do not yet occupy physical RAM.
- **Reserved:** virtual address space set aside for a specific purpose.
- **Committed:** regions for which the operating system/runtime has committed backing according to the platform model. The exact meaning differs between Windows and Linux.
- **Resident Set Size (RSS):** pages currently resident in RAM for the process as reported by the operating system.
- **Proportional Set Size (PSS):** on supported systems, allocates shared pages proportionally across processes.
- **Private memory:** the portion of pages private to the process as defined by the tool/operating system.

Example:

| Metric | Hypothetical value | Interpretation |
|---|---:|---|
| Virtual size | 5.0 GiB | The process has total virtual address ranges/mappings of about 5 GiB |
| RSS | 1.7 GiB | About 1.7 GiB of pages are currently resident |
| Heap used | 700 MiB | Objects currently use about 700 MiB |
| Heap committed | 1.2 GiB | The JVM has committed 1.2 GiB of heap |

You cannot subtract heap used from virtual size to infer native memory. Virtual size can include reservations, shared libraries, file mappings, and non-resident regions. RSS can also count shared pages differently from PSS.

## 6. Total Process Memory: A Budgeting Model

For preliminary budgeting, memory can be grouped as follows:

```text
Process memory footprint
  = Java heap resident/committed contribution
  + Metaspace and class space contribution
  + platform thread stacks
  + code cache and JIT/compiler memory
  + GC/runtime native structures
  + direct buffers and mapped regions
  + JNI/FFM/third-party native allocations
  + shared libraries and other OS mappings
```

This is a mental model, not an exact formula for summing metrics. A committed region is not necessarily fully resident; shared mappings can be counted multiple times; cgroup accounting can include page cache and kernel memory according to its own policies.

Hypothetical budget example for a 2 GiB container:

| Group | Target budget |
|---|---:|
| Heap resident/committed contribution | 1100 MiB |
| Metaspace and class space | 180 MiB |
| Thread stacks | 120 MiB |
| Code cache and JIT | 100 MiB |
| GC/runtime native | 120 MiB |
| Direct buffers | 180 MiB |
| JNI/native libraries and other | 100 MiB |
| OS variance / headroom | 148 MiB |
| **Total** | **2048 MiB** |

These values are illustrative only. In deployment, measure the real workload and leave headroom for peak allocation, thread bursts, GC, native libraries, and page accounting. Do not set `-Xmx` equal to the entire container memory limit.

## 7. Container Memory Limit and OOM Kill

In container environments, the memory limit can be lower than the physical RAM of the host machine. Modern JVMs can detect containers and adjust ergonomics, but configuration still needs verification in the actual runtime.

Common flags:

- `-XX:MaxRAMPercentage`: percentage of available RAM used by ergonomics to compute max heap.
- `-XX:InitialRAMPercentage`: percentage used by ergonomics to compute initial heap.
- `-XX:MaxRAM`: RAM limit used by the JVM in ergonomic calculations on supported environments.

Example:

```bash
java -XX:MaxRAMPercentage=60 -jar app.jar
```

60% does not mean the entire process uses at most 60% of the memory limit. It controls ergonomic heap sizing; native memory still needs its own budget.

On Linux cgroup v2, files such as `memory.max`, `memory.current`, and `memory.events` show the limit, current usage, and OOM events of the cgroup. On cgroup v1, file names and structure differ. When a process is killed by the kernel, there may be no Java `OutOfMemoryError` in the logs because the JVM had no opportunity to throw an exception.

## 8. Native Memory Tracking (NMT)

**Native Memory Tracking** is a HotSpot feature used to track certain groups of native memory managed by the JVM. NMT must be enabled at JVM startup; it cannot be enabled retroactively in full for an already running process that started without it.

Start in summary mode:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Or detail mode for deeper breakdown and higher overhead:

```bash
java -XX:NativeMemoryTracking=detail -jar app.jar
```

Take a baseline and view statistics:

```bash
jcmd 24680 VM.native_memory baseline
jcmd 24680 VM.native_memory summary
```

After running the workload:

```bash
jcmd 24680 VM.native_memory summary.diff
```

Common categories in NMT include:

- `Java Heap`
- `Class` (related to class metadata/Metaspace)
- `Thread`
- `Code`
- `GC`
- `Compiler`
- `Internal`
- `Other`

Category names and details depend on the version. NMT classifies allocations managed by the JVM; it is not guaranteed to track every native allocation performed directly by third-party libraries. Therefore, NMT is not a complete measurement of RSS and does not replace OS tools.

### 8.1. Reserved and Committed in NMT

NMT typically displays reserved and committed per category. Reserved reflects the address range the JVM reserves; committed reflects the committed portion. These two numbers should not be treated as RSS or total physical RAM used.

If `reserved` is large while `committed` is small, it does not mean the entire reserved range occupies RAM. If RSS grows while NMT stays stable, there may be allocations outside NMT's scope, changes in mapping residency, page cache, or other OS accounting.

## 9. Observing DirectByteBuffer and Buffer Pools

Java provides `BufferPoolMXBean` to inspect buffer pool metrics, including direct and mapped buffers where supported by the runtime:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

public class BufferPoolMetrics {
    public static void main(String[] args) {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
            System.out.println("name=" + pool.getName());
            System.out.println("count=" + pool.getCount());
            System.out.println("used=" + pool.getMemoryUsed());
            System.out.println("capacity=" + pool.getTotalCapacity());
        }
    }
}
```

`getMemoryUsed()` and `getTotalCapacity()` are metrics per buffer pool; they do not necessarily equal the RSS increase because of page residency, alignment, allocator overhead, and mapping behavior. Use them as a complementary view.

## 10. Operating System Tools for Inspecting Process Memory

### 10.1. Linux

Common commands:

```bash
ps -o pid,rss,vsz,comm -p 24680
cat /proc/24680/status
cat /proc/24680/smaps_rollup
```

- `VmSize`/VSZ reflects virtual address space as reported by Linux.
- `VmRSS`/RSS reflects resident pages.
- `smaps_rollup` provides an aggregate mapping summary, including private/shared and PSS on supported kernels.

To check cgroup v2:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
```

Actual paths depend on cgroup namespaces and how the container runtime mounts the hierarchy.

### 10.2. Windows

On Windows, you can use Task Manager, Process Explorer, or VMMap to inspect working set, private bytes, commit size, and memory mappings. These columns are not synonymous with JVM heap used. Match the exact PID and understand each metric's definition before comparing.

## 11. Heap Dump, NMT, and OS Metrics Complement Each Other

| Tool | Questions answered | Limitations |
|---|---|---|
| Heap dump / Eclipse MAT | Which objects are alive? Which objects hold large retained heap? | Does not fully show native allocations |
| GC log | How do heap/GC change? What are GC pauses and phases? | Does not account for total process memory |
| NMT | Which JVM-managed native memory categories exist and where are they growing? | Does not cover all third-party native allocations; is not RSS |
| BufferPoolMXBean | How much are direct/mapped buffer pools using per JVM metrics? | Does not exactly equal RSS or total native memory |
| OS process metrics | What are RSS, virtual size, and private/shared memory? | Does not directly explain the Java object graph or Java allocation sites |
| cgroup metrics | How much memory is the container using and are there OOM events? | Accounting scope depends on cgroup version/runtime |

For a complete explanation, it is usually necessary to correlate at least heap metrics, NMT, and OS/container metrics at the same timestamps.

## 12. Investigation Workflow When RSS Grows While Heap Is Stable

1. **Confirm the exact process and limits:** get the PID, container memory limit, `memory.current`/RSS, and the time of growth.
2. **Measure the heap:** inspect used, committed, max, GC logs, and post-GC trends.
3. **Measure NMT:** if enabled, capture `VM.native_memory summary` and compare against the baseline with `summary.diff`.
4. **Check Metaspace:** inspect class counts, class loader stats, and metadata trends.
5. **Check threads:** inspect platform thread count, `-Xss`, thread stack usage, and thread dumps.
6. **Check code cache/GC:** correlate NMT Code, GC, Compiler categories and runtime metrics.
7. **Check direct/mapped buffers:** read `BufferPoolMXBean`, `MaxDirectMemorySize` configuration, and buffer lifecycles.
8. **Check native allocations:** review JNI, FFM, C/C++ libraries, custom allocators, and memory mappings.
9. **Correlate with OS metrics:** use `/proc/PID/smaps_rollup`, Process Explorer/VMMap, or equivalent tools to find growing mappings/private bytes.
10. **Reproduce and compare:** run a controlled workload, capture baseline/diff, and change one factor at a time.

If NMT is stable while RSS grows, do not immediately conclude that NMT is wrong. Previously reserved/committed regions may have become resident, libraries outside NMT may have allocated more, or OS accounting may have changed. Combine mapping and native allocator diagnostics.

## 13. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| `-Xmx` is the process memory limit | `-Xmx` only limits the Java heap |
| Heap used equals process RSS | RSS also includes native memory, mappings, stacks, and other pages |
| Reserved means RAM is already occupied | Reserved mainly reserves virtual address space; committed/resident are different concepts |
| A heap dump shows all JVM memory | A heap dump focuses on the Java heap/object graph |
| Metaspace is inside the Java heap | HotSpot allocates Metaspace from native memory |
| DirectByteBuffer only uses heap | The wrapper is on the heap; backing memory resides off-heap via the direct buffer mechanism |
| `MaxDirectMemorySize` limits all native memory | It limits JDK-managed direct buffers, not JNI/FFM/native libraries in general |
| NMT accurately measures all RSS | NMT tracks JVM-managed allocation categories and has scope limits |
| Virtual threads each need a separate `-Xss` native stack like platform threads | Virtual threads use continuation stack chunks; carrier platform threads have native stacks |
| A container only kills when the Java heap is full | The container/kernel can OOM kill because total memory accounting exceeds the limit |
| High RSS always means a memory leak | It may be page residency, caches, mappings, or legitimate native allocations; check trends and sources |

## 14. Knowledge Self-Check

1. Why is `-Xmx` not the total process memory limit?
2. Distinguish between heap used, committed, and max.
3. Where do Metaspace, code cache, and platform thread stacks reside?
4. Which part of a DirectByteBuffer is on the heap and which part is off-heap?
5. What does `MaxDirectMemorySize` limit and what does it not limit?
6. Distinguish between virtual size, reserved, committed, RSS, and PSS.
7. Why is a heap dump insufficient to explain rising RSS?
8. When must NMT be enabled and what are its limitations?
9. What type of memory does `BufferPoolMXBean` help monitor?
10. Why do virtual threads not require a separate native stack like platform threads?
11. When a container is OOM killed without a Java OOME, which metrics should be checked?
12. Design an analysis workflow when the heap is stable but RSS increases continuously.

## 15. Takeaways

The Java heap holds only part of a JVM process's memory. Beyond the heap, there are Metaspace, class space, platform thread stacks, code cache, GC/runtime structures, direct buffers, JNI/FFM/native libraries, and memory mappings. `-Xmx` only limits the heap; reserved, committed, RSS, PSS, and cgroup memory are distinct measurements. When RSS rises while the heap stays stable, correlate NMT, buffer pool metrics, thread count, OS mappings, and container accounting. Heap dumps explain object retention; NMT and operating system tools help locate off-heap memory.
