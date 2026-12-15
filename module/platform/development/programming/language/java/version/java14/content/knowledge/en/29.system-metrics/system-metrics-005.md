# Distinguishing Operating System Metrics from Java Heap — Reading JVM Memory Indicators Correctly

## 1. Why Must Operating System Metrics Be Separated from Java Heap?

When monitoring a Java application, you often encounter questions like:

- "The machine has **32 GiB of RAM**, so why does the JVM only have a **2 GiB heap**?"
- "`Runtime.freeMemory()` still has plenty left, yet the container got **OOMKilled**."
- "Process memory keeps rising, while `MemoryMXBean.getHeapMemoryUsage().getUsed()` barely changes."
- "I set `-Xmx512m`, so why does the Java process sometimes take more than 512 MiB?"
- "`getFreeMemorySize()` still shows plenty of memory; does that mean Java can allocate all of it?"

These questions **cannot be answered by comparing byte-valued numbers as if they measured the same thing**. There are at least four distinct scopes:

1. **Operating environment**: total/free memory visible to the JVM from the OS, virtualized environment, or container.
2. **Java heap**: the region managed by the JVM to allocate most Java objects and arrays; governed by `-Xms`, `-Xmx`, GC, and runtime policies.
3. **JVM non-heap / native**: regions such as metaspace, code cache, thread stacks, NIO direct buffers, and native memory used by the JVM or libraries. Not all of these appear in `MemoryMXBean.getNonHeapMemoryUsage()`.
4. **OS-accounted process memory**: resident set/RSS, commit, virtual address space, and cgroup/container limits are separate concepts, not Java heap.

**Objective:** choose the right API for the question asked, read `used/committed/max` accurately, avoid using "free" RAM to infer "free" heap, and diagnose heap errors, native memory issues, and container memory pressure with the right tools.

**Version scope:** `com.sun.management.OperatingSystemMXBean.getTotalMemorySize()` and `getFreeMemorySize()` were introduced in **Java 14** and **remain in use in current JDKs**. The old names `getTotalPhysicalMemorySize()`/`getFreePhysicalMemorySize()` have been **deprecated since Java 14**; this lesson prefers the new names. All main examples compile with **Java 17+** and avoid legacy APIs.

## 2. Memory Scope Diagram

```text
┌────────────────── OS / container operating environment ──────────────────┐
│ Total memory seen by OS/container    — getTotalMemorySize()               │
│ Free memory reported by OS           — getFreeMemorySize()                │
│                                                                          │
│   ┌────────────────── Java PROCESS / JVM ────────────────────┐           │
│   │                                                         │           │
│   │  ┌────────── Managed Java heap ───────────────┐         │           │
│   │  │ Heap used       — MemoryMXBean heap.used     │         │           │
│   │  │ Heap committed  — heap.committed             │         │           │
│   │  │ Heap max        — heap.max / -Xmx             │         │           │
│   │  └─────────────────────────────────────────────┘         │           │
│   │                                                         │           │
│   │  JVM managed non-heap    — MemoryMXBean nonHeap          │           │
│   │  Direct/mapped NIO pools — BufferPoolMXBean              │           │
│   │  Thread stacks, JIT, GC, JNI/native libraries, etc.     │           │
│   │                                                         │           │
│   └─────────────────────────────────────────────────────────┘           │
│                                                                          │
│ Other processes, file cache, kernel memory, OS limits ...                │
└──────────────────────────────────────────────────────────────────────────┘
```

This diagram illustrates **different accounting layers** only; it does not depict every VM mechanism, physical RAM detail, or OS page-mapping behavior. In particular, **there is no simple addition** `heap used + nonheap used + direct used = process RSS`, due to memory mappings, native structures, reserved regions, shared pages, and differing measurement scopes.

## 3. API Selection Table: Where to Look for Each Question

| Question | Current API | What Is Measured | Do Not Misinterpret As |
| --- | --- | --- | --- |
| How much total memory does the runtime environment have? | `com.sun.management.OperatingSystemMXBean.getTotalMemorySize()` | Total memory of the operating environment | `-Xmx` or heap capacity |
| How much free memory does the runtime environment have? | `getFreeMemorySize()` | Free memory per OS/environment | Free space inside the JVM heap |
| How much heap is the JVM currently using? | `MemoryMXBean.getHeapMemoryUsage().getUsed()` | Heap used at observation time | Process RSS |
| How much heap has the JVM currently committed? | `getHeapMemoryUsage().getCommitted()` | Memory guaranteed for heap management | Identical to used or max |
| What is the maximum heap? | `getHeapMemoryUsage().getMax()` | Max heap (or `-1` if undefined) | Total OS/container RAM |
| How much JVM non-heap does the bean report? | `getNonHeapMemoryUsage()` | Memory managed by non-heap memory pools | **All** native memory of the process |
| How much unused heap does Runtime currently have? | `Runtime.getRuntime().freeMemory()` | Free space in current total heap from Runtime's view | Free OS memory |
| What is Runtime's current total heap? | `Runtime.getRuntime().totalMemory()` | Heap currently available for JVM objects | Total OS memory |
| What is Runtime's heap limit? | `Runtime.getRuntime().maxMemory()` | Max the JVM will attempt to use | RSS limit or container memory quota |
| Approximate NIO direct buffer memory? | `BufferPoolMXBean.getMemoryUsed()` for `"direct"` pool | Direct buffer pool memory | All native/direct allocations |
| Process memory recorded by the OS? | Appropriate OS/container tools; NMT aids internal JVM analysis | RSS/working set/cgroup usage per tool | `getHeapMemoryUsage().getUsed()` |
| Virtual memory committed to the process? | `OperatingSystemMXBean.getCommittedVirtualMemorySize()` | Process committed virtual memory per OS/JDK | **RSS** |

The metrics in this table are returned in **bytes**, except CPU metrics and fields with different contracts. When displaying MiB, divide by `1024 * 1024`; do not mistakenly divide by one million if labeling **MiB**.

## 4. Reading OS Memory with `OperatingSystemMXBean`

### 4.1. Two Interfaces with the Same Name in Different Packages

Standard Java provides:

```java
java.lang.management.OperatingSystemMXBean
```

This base interface describes the OS name, architecture, processors, and system load average. It **does not contain** `getTotalMemorySize()`/`getFreeMemorySize()`.

Module `jdk.management` provides the extended interface:

```java
com.sun.management.OperatingSystemMXBean
```

Although its package name begins with `com.sun`, this is a **documented management API of the JDK `jdk.management` module**, not an internal `sun.*` workaround. It provides memory, swap, and process CPU metrics. Still, to keep code portable across JVMs that do not provide this extension, check `instanceof` before casting.

### 4.2. Reading OS/Environment Memory

```java
import java.lang.management.ManagementFactory;
import com.sun.management.OperatingSystemMXBean;

var basic = ManagementFactory.getOperatingSystemMXBean();

if (basic instanceof OperatingSystemMXBean os) {
    long total = os.getTotalMemorySize();
    long free = os.getFreeMemorySize();

    System.out.println("OS total bytes = " + total);
    System.out.println("OS free bytes = " + free);
} else {
    System.out.println("Extended OS memory metrics unavailable");
}
```

This is a **snippet** inside a method; the full example in Section 9 includes imports, class, and `main`. When using a **named module**, declare the appropriate module dependencies such as `requires java.management;` and `requires jdk.management;` (see Section 12).

**Exact meaning:**

- `getTotalMemorySize()`: total memory provided by the **JVM's operating environment** per the API. That environment can be a **native host**, virtual machine, or **container-managed environment**, depending on OS, JDK, and configuration.
- `getFreeMemorySize()`: **free** memory reported by that environment at sampling time. It **does not** describe unallocated heap space.
- Numbers can change between two reads; they are **not an atomic snapshot** synchronized with heap, GC, and process metrics.

**Do not assert** that this value always equals **physical host RAM**. In containers, container-aware JDKs may report a resource context different from the underlying host. Check cgroup limits and metrics exposed by orchestration to determine actual memory quotas.

### 4.3. Old Java 14 APIs to Avoid

Since Java 14, Oracle Javadoc marks the historical methods as deprecated:

| Old Method (deprecated since 14) | Current Replacement Method |
| --- | --- |
| `getTotalPhysicalMemorySize()` | `getTotalMemorySize()` |
| `getFreePhysicalMemorySize()` | `getFreeMemorySize()` |
| `getSystemCpuLoad()` | `getCpuLoad()` |

Code dealing with memory should use **the two new methods**. Do not copy old examples using deprecated methods just because they still compile on some JDK versions. Renaming from "PhysicalMemory" to "Memory" also underscores that virtual/container OS environments can differ from host physical RAM.

### 4.4. Other OS/Process Metrics

`com.sun.management.OperatingSystemMXBean` also includes:

- `getTotalSwapSpaceSize()`, `getFreeSwapSpaceSize()`: swap of the operating environment.
- `getCommittedVirtualMemorySize()`: virtual memory committed to the process per the API definition; may return `-1` if unsupported.
- `getProcessCpuTime()`: process CPU time (nanoseconds, may be `-1`).
- `getCpuLoad()`, `getProcessCpuLoad()`: **CPU load**, not memory capacity.

Do not use `getCommittedVirtualMemorySize()` as a formula for **RSS** or "heap committed". **Virtual address space, committed virtual memory, and resident memory** are three related but **distinct** quantities.

## 5. Reading Java Heap Properly with `MemoryMXBean`

Standard API:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

MemoryUsage heap =
        ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

long used = heap.getUsed();
long committed = heap.getCommitted();
long max = heap.getMax();
long init = heap.getInit();
```

This is a **snippet**, valid on Java 17+ inside a method with the proper imports. `MemoryUsage` returns four values describing the JVM-managed heap at sampling time.

### 5.1. `used`, `committed`, `max`, and `init`

| Field | Meaning | How to Read Correctly |
| --- | --- | --- |
| `init` | Initial size requested by the JVM for memory management; may be `-1` | Not the amount currently in use |
| `used` | Bytes currently used in the heap | May include objects not yet collected by GC |
| `committed` | Bytes committed/guaranteed for memory management | `committed >= used` |
| `max` | Maximum bytes the JVM is allowed to manage for heap; may be `-1` | Does not guarantee the JVM can allocate up to max if the OS lacks resources |

Per the `MemoryUsage` contract:

```text
0 <= used <= committed

If max >= 0:
    committed <= max

If init or max is undefined:
    value may be -1
```

**Illustrative example with hypothetical numbers:**

```text
heap.used       = 300 MiB
heap.committed  = 512 MiB
heap.max        = 1024 MiB

Unused space inside committed heap  ≈ 512 - 300 = 212 MiB.
Theoretical headroom up to max      ≈ 1024 - 300 = 724 MiB.
```

Do not call `724 MiB` "guaranteed OS RAM still available to allocate". The `max` limit is a **heap ceiling set/interpreted by the JVM**, not a real allocation guarantee and not inclusive of process native memory.

### 5.2. `used` May Contain Uncollected Garbage

`MemoryMXBean.getHeapMemoryUsage().getUsed()` measures heap memory occupied by objects, including **unreachable objects not yet collected by GC**. Therefore:

- Heap used rising before a GC cycle does not prove a memory leak.
- Heap used dropping after GC is normal.
- To investigate a leak, compare samples over time, GC history, and **retained heap after appropriate GC cycles**, rather than relying on a single snapshot.

**Do not** call `System.gc()` after every measurement to "clean up the metric"; `gc()` is only a hint to GC, incurs overhead, and neither guarantees full collection nor provides a uniquely accurate measurement.

### 5.3. Heap Memory Pools

A JVM can have multiple heap pools corresponding to the active collector's regions. `ManagementFactory.getMemoryPoolMXBeans()` lets you inspect memory pool types, names, and usage.

Pool names such as `G1 Eden Space`, `G1 Old Gen`, or those of other collectors **depend on implementation/collector/JDK**, so do not hardcode a list. `getHeapMemoryUsage()` provides aggregate heap used/committed via the bean, suited to high-level monitoring.

## 6. `Runtime.totalMemory/freeMemory/maxMemory` Are Heap, Not OS RAM

`java.lang.Runtime` has three long-standing methods that **remain supported**, not legacy APIs:

```java
Runtime rt = Runtime.getRuntime();

long total = rt.totalMemory();
long free = rt.freeMemory();
long max = rt.maxMemory();
```

Meaning:

- `totalMemory()`: total memory **currently available to the JVM** for current/future objects, closely matching **currently committed heap** on common JVMs.
- `freeMemory()`: estimated free memory **within the JVM's current total heap**; not free OS RAM.
- `maxMemory()`: maximum heap the JVM will **attempt to use**, typically influenced by `-Xmx`; not host/container memory.

A common approximation:

```java
long currentlyUsedApprox =
        rt.totalMemory() - rt.freeMemory();
```

Measured at a **different instant** from `MemoryMXBean.getHeapMemoryUsage().getUsed()`, the results may not match identically due to sampling timing and collector activity. Do not assert exact equality between `MXBean` and `Runtime` calls across JDKs.

**These two subtractions are not the same:**

```text
rt.totalMemory() - rt.freeMemory()
    ≈ JVM heap currently in use

os.getTotalMemorySize() - os.getFreeMemorySize()
    ≈ memory no longer reported free in the operating environment
```

The second value can include memory from **all other processes**, the kernel, and system-dependent caches/accounting; **it cannot be attributed to Java heap usage**.

### 6.1. `Runtime.freeMemory` Is Not "Heap Remaining Up to `-Xmx`"

If the JVM has not yet expanded the heap to `-Xmx`, `Runtime.freeMemory` reflects only free space in the **current heap**. The JVM may still be able to grow committed heap in ways `freeMemory()` does not directly show.

Therefore, inspect `heap.used`, `heap.committed`, and `heap.max` together to understand:

- Current occupancy inside committed heap.
- Configured expansion room for the heap.
- Real allocation/GC pressure, **without** simply using `OS free` to infer expansion capability.

### 6.2. `-Xms` and `-Xmx` Control Heap Bounds

Example:

```bash
java -Xms64m -Xmx256m -cp . MemoryScopesDemo
```

`-Xms` specifies initial or minimum heap size depending on JVM semantics; `-Xmx` sets the upper bound. They **do not cap the total process size at that exact number**, because non-heap and native memory are still present. Collectors/runtimes may resize committed heap dynamically based on demand and configuration.

If `heap.max` returns `-1` (undefined), do not divide `used / max`; if `Runtime.maxMemory()` returns `Long.MAX_VALUE` (no inherent limit per contract), that likewise does not mean the host has infinite RAM.

## 7. Non-Heap, Direct Buffers, and Process Native Memory

### 7.1. `MemoryMXBean.getNonHeapMemoryUsage()`

```java
MemoryUsage nonHeap =
        ManagementFactory.getMemoryMXBean().getNonHeapMemoryUsage();

System.out.println(nonHeap.getUsed());
```

Non-heap includes **JVM-managed memory pools** such as areas storing class metadata and JIT-compiled code depending on the implementation. This is **not** a count of **all native bytes** allocated by the process. Stacks, allocator bookkeeping, third-party JNI libraries, mapped memory, and certain runtime regions may sit outside what you might expect to sum from this bean.

**Do not mechanically sum** `heap.used + nonHeap.used` and call it "total Java process RAM": those are just two measurements across two JVM-managed scopes.

### 7.2. `BufferPoolMXBean` for NIO Direct/Mapped Buffers

Java NIO can use **off-heap/direct buffers**. Current API:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.println(pool.getName()
            + ": " + pool.getMemoryUsed());
}
```

Inspecting the `"direct"` pool helps track **estimated memory of the direct buffer pool**; a `"mapped"` pool may also exist if provided by the runtime. `getMemoryUsed()` can return `-1` when no estimate is available.

**Limitation:** `BufferPoolMXBean` tracks buffer pools exposed by the JVM and does not cover **all off-heap allocations**, especially native allocations via JNI/C libraries or custom mechanisms.

### 7.3. Thread Stacks, Metaspace, and JIT Code

A Java process has multiple memory consumers:

- Java heap for objects/arrays.
- Metaspace/class metadata and code cache.
- Thread stacks and thread management structures.
- Direct/mapped buffers and native I/O.
- JVM GC/runtime structures.
- Memory allocated by JNI/native libraries.
- Shared memory mappings and reserved/committed regions depending on implementation.

Total OS-reported process memory can exceed `-Xmx` **without being a bug**. Lowering `-Xmx` may free part of the total budget, but does not prove the true cause of native memory growth.

## 8. Do Not Confuse "Process Memory" with "Java Heap"

### 8.1. RSS / Working Set

**RSS (Resident Set Size)** on Unix-like systems and **working set** on Windows are OS metrics for resident memory pages, with platform/tool-specific semantics. They:

- Do not equal `MemoryMXBean.heap.used`.
- Can include code/shared libraries, resident committed heap, stacks, buffers, and native allocations.
- Can be affected by OS paging, page cache, shared pages, and memory reclamation.

`com.sun.management.OperatingSystemMXBean` **does not provide a standard universal `getProcessRss()` method**. When RSS/working set is needed, use appropriate **OS/process/container metrics**, never renaming `getCommittedVirtualMemorySize()` to "RSS".

### 8.2. `getCommittedVirtualMemorySize()` Is Not RSS

`getCommittedVirtualMemorySize()` reports **virtual memory committed to the process** per the JDK/OS contract, and may return `-1` if unsupported. Its value can differ sharply from RSS, because **committed virtual, reserved virtual, and resident physical** are not the same quantity.

Do not take `getCommittedVirtualMemorySize() - heap.used` as "total native used" — this subtraction mixes non-equivalent memory scopes.

### 8.3. CPU Is a Separate Axis

`getProcessCpuLoad()` and `getCpuLoad()` reflect **recent CPU load**; they say nothing about how much RAM a process uses. `getProcessCpuTime()` is **cumulative CPU time** in nanoseconds, not memory. Avoid conflating metrics when designing dashboards.

## 9. Runnable Java 17+ Program: Inspecting OS, Heap, Non-Heap, and Direct Buffers

This example uses:

- `MemoryMXBean`: `heap.used/committed/max` and `nonHeap.used`.
- `Runtime`: heap `total/free/max`.
- `com.sun.management.OperatingSystemMXBean`: `os.total/free` and `process.committedVirtual` when supported by the implementation.
- `BufferPoolMXBean`: `"direct"` pool estimate if present.
- Several contract **invariants** to verify validity rather than assuming every machine has the same RAM.

Create file **`MemoryScopesDemo.java`**:

```java
import com.sun.management.OperatingSystemMXBean;
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

public class MemoryScopesDemo {
    private static String mib(long bytes) {
        return bytes < 0 ? "N/A"
                : (bytes / (1024L * 1024L)) + " MiB";
    }

    private static boolean valid(MemoryUsage usage) {
        return usage.getUsed() >= 0
                && usage.getCommitted() >= usage.getUsed()
                && (usage.getMax() < 0
                    || usage.getCommitted() <= usage.getMax());
    }

    public static void main(String[] args) {
        MemoryMXBean bean = ManagementFactory.getMemoryMXBean();
        MemoryUsage heap = bean.getHeapMemoryUsage();
        MemoryUsage nonHeap = bean.getNonHeapMemoryUsage();
        Runtime runtime = Runtime.getRuntime();

        System.out.println("heapInvariant=" + valid(heap));
        System.out.println("nonHeapInvariant=" + valid(nonHeap));
        System.out.println("runtimeFreeWithinTotal="
                + (runtime.freeMemory() >= 0
                && runtime.freeMemory() <= runtime.totalMemory()));

        System.out.println("heap.used=" + mib(heap.getUsed()));
        System.out.println("heap.committed=" + mib(heap.getCommitted()));
        System.out.println("heap.max=" + mib(heap.getMax()));
        System.out.println("nonHeap.used=" + mib(nonHeap.getUsed()));
        System.out.println("runtime.total=" + mib(runtime.totalMemory()));
        System.out.println("runtime.free=" + mib(runtime.freeMemory()));
        System.out.println("runtime.max=" + mib(runtime.maxMemory()));

        var basic = ManagementFactory.getOperatingSystemMXBean();

        if (basic instanceof OperatingSystemMXBean os) {
            System.out.println("extendedOsBean=true");
            long total = os.getTotalMemorySize();
            long free = os.getFreeMemorySize();

            System.out.println("os.total=" + mib(total));
            System.out.println("os.free=" + mib(free));
            System.out.println("osValuesNonNegative="
                    + (total >= 0 && free >= 0));
            System.out.println("process.committedVirtual="
                    + mib(os.getCommittedVirtualMemorySize()));
        } else {
            System.out.println("extendedOsBean=false");
            System.out.println("os.memory=unavailable via this bean");
        }

        BufferPoolMXBean direct =
                ManagementFactory
                .getPlatformMXBeans(BufferPoolMXBean.class)
                .stream()
                .filter(p -> p.getName().equals("direct"))
                .findFirst()
                .orElse(null);

        if (direct != null) {
            System.out.println("direct.pool.present=true");
            System.out.println("direct.pool.memory="
                    + mib(direct.getMemoryUsed()));
        } else {
            System.out.println("direct.pool.present=false");
        }

        System.out.println("heapAndOsAreDifferentScopes=true");
    }
}
```

### 9.1. Compiling and Running

With JDK 17+:

```bash
javac --release 17 MemoryScopesDemo.java
java -Xmx128m MemoryScopesDemo
```

If compiled to another directory, pass `-cp` accordingly when running. On a standard JDK, `com.sun.management.OperatingSystemMXBean` belongs to `jdk.management`; in a **named module**, add the dependency in `module-info.java` as shown in Section 12.

### 9.2. Observed Run Output (One Sample, Not Constant Numbers)

Compiled with `javac --release 17` and run on **OpenJDK 24.0.2/Windows** with `-Xmx128m`:

```text
heapInvariant=true
nonHeapInvariant=true
runtimeFreeWithinTotal=true
heap.used=2 MiB
heap.committed=128 MiB
heap.max=128 MiB
nonHeap.used=1 MiB
runtime.total=128 MiB
runtime.free=124 MiB
runtime.max=128 MiB
extendedOsBean=true
os.total=130835 MiB
os.free=60201 MiB
osValuesNonNegative=true
process.committedVirtual=233 MiB
direct.pool.present=true
direct.pool.memory=0 MiB
heapAndOsAreDifferentScopes=true
```

**This is a single measurement on a specific test environment, not mandatory stdout on every machine.** `os.total`, `os.free`, `heap.used`, `heap.committed`, `nonHeap.used`, `runtime.free`, `direct.pool.memory`, and `process.committedVirtual` can all differ across OSes/JDKs, container configs, GCs, and separate runs. MiB values use integer division, so a byte count below 1 MiB prints as `0 MiB`, **which does not mean strictly zero bytes**.

The invariant lines `heapInvariant=true` and `nonHeapInvariant=true` verify relationships guaranteed by `MemoryUsage`. `runtimeFreeWithinTotal=true` was verified on this runtime; in real monitoring tools, read each metric once per sampling window to minimize skew across sequential calls.

### 9.3. Running with a Different Heap Ceiling

```bash
java -Xmx256m MemoryScopesDemo
```

In a verified run with `-Xmx256m` (same JDK/host):

```text
heapInvariant=true
nonHeapInvariant=true
runtimeFreeWithinTotal=true
heap.used=2 MiB
heap.committed=256 MiB
heap.max=256 MiB
nonHeap.used=1 MiB
runtime.total=256 MiB
runtime.free=252 MiB
runtime.max=256 MiB
extendedOsBean=true
os.total=130835 MiB
os.free=60176 MiB
osValuesNonNegative=true
process.committedVirtual=364 MiB
direct.pool.present=true
direct.pool.memory=0 MiB
heapAndOsAreDifferentScopes=true
```

**Exact comparison across the two samples:** when `-Xmx` changed from 128 to 256 MiB, `heap.max` changed accordingly, while `os.total` **remained 130835 MiB**. `os.free` also changed (60201 → 60176 MiB) due to OS state at sampling time; that does not mean "the JVM automatically used 25 MiB of heap".

`process.committedVirtual` changed from 233 to 364 MiB, **not** an RSS measurement or an exact Java object allocation. Never infer a leak from two startup snapshots.

### 9.4. Testing with `-Xms` Smaller Than `-Xmx`

To observe a case where **committed heap is less than max**, try:

```bash
java -Xms32m -Xmx256m MemoryScopesDemo
```

`heap.committed` may be lower than `heap.max` depending on JDK/GC. Do not assume it will be strictly `32 MiB` on every collector, as the runtime may apply its own heap-management policies under the contract. No fixed stdout is given for that run.

### 9.5. Why Use `instanceof` for the OS Extension?

`ManagementFactory.getOperatingSystemMXBean()` has return type `java.lang.management.OperatingSystemMXBean`. On common JDKs it also implements `com.sun.management.OperatingSystemMXBean`, but you should not cast unconditionally when writing tools targeting diverse JVMs. `instanceof` + pattern variable (Java 16+) prevents `ClassCastException` and provides a clean path when the extension is absent.

## 10. Three Real-World Scenarios for Reading Metrics Properly

### 10.1. Low OS Memory, Low Java Heap Used

**Observation:**

```text
os.free is very low
heap.used is well below -Xmx
```

You cannot conclude a JVM memory leak or that GC needs to run. OS memory may be affected by other processes, cache, cgroup memory, or native usage. Steps:

1. Check `heap.used/committed/max` and GC trends.
2. Check OS/process metrics or cgroup memory usage for the **exact PID/container**.
3. Check direct buffers, thread count, metaspace, and native memory if the Java process is suspected.
4. Trace off-heap allocations rather than just calling `System.gc()`.
5. Verify whether the OS metric describes the host, VM, or container.

### 10.2. Process RSS Rising While Heap Stays Nearly Flat

**Possibilities:**

- Direct buffers, native allocations via JNI/libraries.
- Metaspace, code cache, thread stacks, GC structures.
- Memory mappings or OS working-set behavior.
- Increasing JVM committed/reserved memory even when heap used has not grown proportionally.

**Do not:** immediately conclude a heap dump will identify every native leak. Heap dumps focus on the Java heap and do not capture all native allocations. Combine process metrics, buffer pools, JFR/GC data, and NMT where appropriate.

### 10.3. `-Xmx` Not Reached Yet, but Container Gets OOMKilled

`-Xmx` caps the **heap**; container memory accounting also includes other memory types and processes under cgroup/OS rules. Native memory, direct buffers, page cache counted toward quota under certain policies, or other processes in the same container can create memory pressure.

That a process can still grow its heap **by configuration** does not mean the container has enough memory to back new pages. `OutOfMemoryError: Java heap space` and the OS **killing** a container are two distinct failure modes; a kill may leave no chance to log a Java exception stack trace.

## 11. Distinguishing Out-of-Memory Failure Modes

| Symptom | Suspected Area | Where to Check |
| --- | --- | --- |
| `OutOfMemoryError: Java heap space` | Heap allocation cannot be satisfied | `heap.used/max`, GC logs, heap dump |
| `OutOfMemoryError: Direct buffer memory` | Direct buffer limit/allocation | `BufferPoolMXBean`, direct memory policy |
| Metaspace OOM | Class metadata / metaspace | Non-heap pool, class loading, NMT |
| Native thread creation failure | Thread stacks, OS resources/limits | Thread count, OS limits, native memory |
| Container OOMKilled | Container memory limit / process accounting | Container/cgroup metrics and kernel/container events |
| RSS rising while heap is stable | Native/mapped/buffer/thread or OS accounting | Process RSS + NMT/BufferPool/OS |
| Low OS free, small Java heap | Overall system, not just JVM | OS/container and other processes |

Specific OOM messages can vary by JVM/JDK/platform. Rely on the **actual exception or kernel reason** instead of guessing one cause solely from the height of a "memory" bar on a dashboard.

## 12. Java Modules, Portability, and Container Environments

### 12.1. Using `jdk.management` in a Named Module

If the program is organized as a **named Java module** with `module-info.java`, and sources import both `MemoryMXBean` and `com.sun.management.OperatingSystemMXBean`, declare:

```java
module example.metrics {
    requires java.management;
    requires jdk.management;
}
```

This is an **illustrative module descriptor** for a modular project. The complete demo in Section 9 uses the classpath and needs no descriptor when run from a single Java file with the commands shown.

`java.management` provides `MemoryMXBean`/`MemoryUsage`/`BufferPoolMXBean`; `jdk.management` provides the `com.sun.management.OperatingSystemMXBean` extension. If building a minimal runtime image via `jlink`, keep the needed modules; if running on a JVM without the JDK extension, code with direct imports may not be portable at compile/link time — consider per-runtime adapters.

### 12.2. Do Not Assume OS Bean Equals "Real Host RAM"

Oracle Javadoc states the operating environment can be a native OS, virtualized environment, or container-managed environment. This matters when observing:

- Pods/containers with a `memory limit` smaller than node RAM.
- JVMs using `-XX:MaxRAMPercentage`/ergonomics to size max heap from resources detected at startup.
- Cgroup memory quota, current usage, and OOM events reported by the orchestrator as an independent source to cross-check.
- Container-awareness behavior varying across JDK vendors, OSes, runtime flags, and cgroup support levels.

**Do not directly compare** `getTotalMemorySize()` against a `kubectl top` figure and declare the API broken; they may measure different targets or intervals. Clearly label **host/container/process/PID** in metric labels.

### 12.3. In Containers, Budget Both Heap and Native Memory

A logical budget (not a guaranteed formula):

```text
Container/OS memory budget
  ≥ Actual resident/committed heap under load
  + Native allocations, direct buffers, stacks, metadata, JVM overhead
  + Other memory charged to the container quota
  + Safety headroom
```

Never treat `-Xmx = container memory limit` as a safe configuration. How much non-heap/native headroom is needed depends on load, thread model, libraries, GC, and workload; observe real metrics and test under near-production stress.

## 13. Native Memory Tracking: When Heap Cannot Explain Process Memory

On the **HotSpot JVM**, Native Memory Tracking (**NMT**) is a diagnostic tool for **internal JVM memory**. It is **off by default** and must be enabled at JVM startup, for example:

```bash
java -XX:NativeMemoryTracking=summary -Xmx256m -cp . MemoryScopesDemo
```

This **enables NMT and runs the demo**; it does not automatically emit a report after the process exits. To inspect NMT on a **running** process, use JDK `jcmd` with the right PID and attach permissions:

```bash
jcmd <pid> VM.native_memory summary
```

`<pid>` is a **placeholder to replace with an actual PID**, not literal shell text. You can capture a baseline and inspect changes over time:

```bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
```

**Important notes:**

- NMT adds overhead. Oracle documents roughly **5–10%** overhead for this feature; weigh this before enabling in production.
- NMT is HotSpot-specific and implementation-dependent; not every JVM has this command.
- NMT **does not count all native allocations**, particularly from third-party native libraries and certain JDK components per VM documentation.
- NMT has `summary` and `detail` levels; `detail` is heavier and useful for pinpointing allocation sites.
- NMT `reserved`/`committed` does **not** automatically equal **RSS**. Do not compare them as numbers that must match identically.
- Requires a live process and attach permission, which may not be available in locked-down containers or production environments.

For a short-lived Java demo finishing in milliseconds, `jcmd` may run **after the process has already exited**; to try NMT yourself, use a longer-running application or test environment with sufficient observation time.

## 14. Designing Scope-Accurate Dashboards and Alerts

### 14.1. Unambiguous Metric Naming

Suggested meaningful names:

| Metric Label | Suggested Scope | Unit |
| --- | --- | --- |
| `jvm_memory_heap_used_bytes` | `MemoryMXBean.heap.used` | bytes |
| `jvm_memory_heap_committed_bytes` | `MemoryMXBean.heap.committed` | bytes |
| `jvm_memory_heap_max_bytes` | `MemoryMXBean.heap.max` | bytes |
| `jvm_memory_nonheap_used_bytes` | `MemoryMXBean.nonHeap.used` | bytes |
| `jvm_buffer_direct_memory_used_bytes` | BufferPoolMXBean direct | bytes |
| `os_environment_memory_total_bytes` | OperatingSystemMXBean total | bytes |
| `os_environment_memory_free_bytes` | OperatingSystemMXBean free | bytes |
| `process_resident_memory_bytes` | OS/process resident metric, **not** from `MemoryMXBean` | bytes |
| `container_memory_usage_bytes` | Container/cgroup usage metric | bytes |

These names are **illustrative conventions**, not claims that a specific exporter uses these exact strings. When using Micrometer, Prometheus exporters, or JMX exporters, check their **actual names/labels and semantics**.

### 14.2. Useful Ratios and Their Limits

**Heap used / max**:

```text
heapUsedRatio = heap.used / heap.max
```

Compute only when `heap.max > 0` and metrics are valid. This measures usage against the **heap ceiling**, not OS RAM utilization.

**Heap used / committed**:

```text
heapCommittedUsageRatio = heap.used / heap.committed
```

Compute only when `committed > 0`. Reflects fullness of the **currently committed** heap at measurement time, not how many objects GC can reclaim.

**OS free / total**:

```text
osFreeRatio = os.free / os.total
```

Compute only when `os.total > 0`. Often used as an indicator of **operating environment** conditions, though OS "free" is not necessarily all allocatable memory or a single capacity gauge.

**Do not collapse everything into one "memory percent"**. A heap percentage chart and an OS/container percentage chart might both sit at 80% while **measuring completely different things**.

### 14.3. Observing Over Time Instead of a Single Snapshot

When investigating:

- Collect from the same PID/container with JDK/GC version tags.
- Record timestamps, intervals, and byte units.
- Inspect heap used **before/after GC cycles**, committed, and max.
- Compare process RSS/container usage with direct/mapped buffer metrics or NMT.
- Look for long-term upward trends, not just a brief peak.
- Do not force GC just to tidy up charts before identifying the bottleneck.
- Mark deployments, `-Xmx`/`-Xms` changes, thread-count changes, or native library changes.

One read of `MemoryMXBean` and one read of `OperatingSystemMXBean` **do not share an atomic clock/snapshot**. For dashboards, record timestamps and accept sampling skew.

## 15. Misconceptions to Avoid

### Misconception 1 — `Runtime.freeMemory()` is the machine's free RAM

**Wrong.** It estimates free memory inside the JVM's current object space. For OS/environment memory, use `OperatingSystemMXBean.getFreeMemorySize()` or OS/container metrics.

### Misconception 2 — `-Xmx256m` means the Java process cannot exceed 256 MiB

**Wrong.** `-Xmx` caps the **heap**, while the process also uses non-heap, native memory, thread stacks, and direct buffers.

### Misconception 3 — `heap.used` equals RSS

**Wrong.** RSS includes many regions beyond the heap, with different OS semantics.

### Misconception 4 — `heap.committed` is the volume of live objects in the heap

**Wrong.** `used` measures occupied space; `committed` is memory guaranteed for heap management. Uncollected dead objects can still count toward `used`.

### Misconception 5 — `heap.max` is guaranteed allocatable memory

**Wrong.** `max` is a management ceiling; the OS or container may run out of resources, causing allocations to fail before reaching max.

### Misconception 6 — `getTotalMemorySize()` is always physical host RAM

**Wrong.** Javadoc states the **operating environment** may be native, virtualized, or container-managed.

### Misconception 7 — `getCommittedVirtualMemorySize()` equals RSS or native used

**Wrong.** Committed virtual memory is not identical to resident memory or native allocations.

### Misconception 8 — `MemoryMXBean.getNonHeapMemoryUsage()` measures all native memory

**Wrong.** It accounts only for JVM non-heap memory pools; native libraries, stacks, and direct buffers require additional measurement sources.

### Misconception 9 — Heap used rising before GC proves a memory leak

**Inconclusive.** You need to observe GC behavior and retained memory over time.

### Misconception 10 — Low OS free memory is caused by the Java heap

**Not necessarily.** It could be other processes, caches, container quotas, or native allocations.

### Misconception 11 — `getTotalPhysicalMemorySize()` can be used as the latest API

**Not recommended.** The old name has been deprecated since Java 14; use `getTotalMemorySize()`.

### Misconception 12 — BufferPoolMXBean measures all native memory

**Wrong.** It reflects only JVM-exposed buffer pools, typically direct/mapped; it does not replace NMT/OS metrics.

### Misconception 13 — NMT gives the exact total RSS

**Wrong.** NMT tracks internal HotSpot JVM memory that it instruments, which does not cover all third-party allocations or OS resident pages.

### Misconception 14 — CPU load and memory usage are interchangeable on dashboards

**Wrong.** `getCpuLoad()` is a CPU ratio; `getTotalMemorySize()` is in bytes. Their units and meanings are not equivalent.

## 16. Self-Assessment Exercises

**Question 1.** Is `Runtime.freeMemory()` free heap or free OS memory?

**Answer:** Free space inside the JVM's current memory region for objects, not free OS memory.

**Question 2.** `heap.used = 300 MiB`, `heap.committed = 512 MiB`, `heap.max = 1024 MiB`. Approximately how much space is unused inside the committed heap?

**Answer:** Around **212 MiB**. You cannot yet guarantee allocating all 724 MiB up to max due to OS/GC/native constraints.

**Question 3.** Why can a Java process use 900 MiB of RAM when `-Xmx512m` is set?

**Answer:** The heap is not the whole process. There are also non-heap, stacks, direct/native allocations, memory mappings, and overhead.

**Question 4.** If `getHeapMemoryUsage().getMax() == -1`, should you calculate `used / max`?

**Answer:** No. `-1` means undefined; the ratio must be omitted or marked unavailable.

**Question 5.** Should `getTotalPhysicalMemorySize()` be used in new Java 17+ code?

**Answer:** No. This API has been deprecated since Java 14; use `getTotalMemorySize()`.

**Question 6.** A container was OOMKilled while heap used was low. What should you inspect?

**Answer:** Container memory limit/current usage and process/native memory, direct buffers, thread stacks, and co-located container processes; not just heap.

**Question 7.** What is `BufferPoolMXBean.getMemoryUsed()`?

**Answer:** An estimate of memory used by a buffer pool such as direct/mapped, **not** total native memory for the whole process. It may return `-1` if no estimate is available.

**Question 8.** Is `getCommittedVirtualMemorySize()` RSS?

**Answer:** No. Committed virtual memory and resident physical memory are two distinct metrics.

**Question 9.** Which tool can show HotSpot native memory aggregated by subsystem?

**Answer:** Enable `-XX:NativeMemoryTracking=summary` at JVM startup, then run `jcmd <pid> VM.native_memory summary` against a live process with attach permissions. NMT does not measure every native allocation.

**Question 10.** On the same host, running `-Xmx128m` then `-Xmx256m`, why does `heap.max` change while `os.total` can stay the same?

**Answer:** `-Xmx` limits the **JVM heap**, which does not alter the total memory of the OS environment.

**Question 11.** Does `heap.used` rising and then dropping sharply after GC indicate a memory leak?

**Answer:** No. `used` can include uncollected objects; observe retained usage and long-term trends.

**Question 12.** If you already have `nonHeap.used`, do you still need to inspect direct/native memory?

**Answer:** Yes, if investigating process/container memory; the non-heap bean does not necessarily encompass those native regions.

## 17. Checklist for Measuring Java Memory Without Scope Confusion

- [ ] Determine whether you need **OS/environment**, **container**, **process RSS**, **heap**, **non-heap**, or **direct buffers**.
- [ ] Use `getTotalMemorySize/getFreeMemorySize` from `com.sun.management.OperatingSystemMXBean` instead of names deprecated since Java 14.
- [ ] Use `MemoryMXBean.getHeapMemoryUsage()` for heap used/committed/max.
- [ ] Do not call `Runtime.freeMemory()` free OS RAM.
- [ ] Remember `-Xmx` limits the heap, **not** the entire process.
- [ ] Check for `MemoryUsage.max == -1` and potential unavailable API results.
- [ ] Base unit is bytes; if displaying MiB, divide by `1024²` and label accurately.
- [ ] Do not infer process RSS from `getCommittedVirtualMemorySize`.
- [ ] Distinguish `nonHeap.used` from all native allocations; check `BufferPoolMXBean` or NMT/OS when needed.
- [ ] In containers, inspect cgroup/monitoring platform limits, current usage, and OOM events.
- [ ] Collect time-series samples for the same PID/container, checking GC and workload changes.
- [ ] On HotSpot, enable NMT only when needed, factoring in its overhead; do not equate NMT with total RSS.
- [ ] If using named modules, declare `requires java.management; requires jdk.management;` when the extension is needed.
- [ ] Do not hardcode heap max or OS total in tests; assert invariants and semantics rather than one host's numbers.
- [ ] Choose separate alert thresholds for heap, process/container, and native memory; do not merge them into a single "memory percentage".

## 18. Current Official Documentation

1. [Oracle Java SE 26 — `MemoryMXBean`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap, non-heap, and `getHeapMemoryUsage/getNonHeapMemoryUsage`.
2. [Oracle Java SE 26 — `MemoryUsage`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryUsage.html): exact meaning of `init/used/committed/max` and `-1` values.
3. [Oracle Java SE 27 — `com.sun.management.OperatingSystemMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html): operating environment, `getTotalMemorySize`/`getFreeMemorySize` (since 14), deprecated methods, and process metrics.
4. [Oracle Java SE 21 — `OperatingSystemMXBean`](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html): compatibility support on Java LTS, host/VM/container.
5. [Oracle Java SE 25 — `BufferPoolMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/BufferPoolMXBean.html): direct/mapped pool memory usage.
6. [Oracle Java SE 25 — `Runtime`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html): `totalMemory/freeMemory/maxMemory`.
7. [Oracle Java SE 25 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/25/vm/native-memory-tracking.html): NMT configuration, `jcmd`, overhead, and uncovered scope.
8. [Oracle Java SE 17 — `MemoryMXBean`](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryMXBean.html): API cross-reference with Java 17+.