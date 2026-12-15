# Comparing JVM Configuration Against Container Memory Metrics

*Parent topic: Container Memory — Java 10. This Knowledge article teaches how to read **JVM memory**, **process memory**, and **whole cgroup/container memory**, placing them alongside Docker/Kubernetes limits to avoid wrong conclusions about heap, native memory, RSS, and OOM. The content focuses on HotSpot on Linux cgroup v1/v2 and Java APIs still applicable in modern JDKs; standalone examples compile with Java 17 or later.*

## 1. Practical Question: JVM Reports 256 MiB Heap, Container Uses 500 MiB — Is There a Bug?

Suppose a Java service runs with:

```bash
java -Xms64m -Xmx256m -jar app.jar
```

and a container has a 512 MiB memory limit. You observe:

- The JVM reports `Runtime.getRuntime().maxMemory()` around 256 MiB.
- `MemoryMXBean.getHeapMemoryUsage().getUsed()` may be only 100 MiB.
- Linux cgroup v2 `memory.current` of the container may be 300–500 MiB.
- Dashboards may display RSS, working set, or another memory metric.

**These numbers do not have to be equal.** They measure **different domains**:

1. **Heap max**: the limit/capacity of the Java object heap the JVM is configured to use.
2. **Heap used/committed**: heap space actually in use/committed per Java management APIs.
3. **Native/non-heap memory**: metaspace, code cache/JIT, thread stacks, GC structures, direct buffers, and off-heap allocations.
4. **Process RSS**: resident memory pages of a process, potentially including shared pages.
5. **Cgroup `memory.current`**: total memory accounted by the kernel for the cgroup **and descendant cgroups**, including multiple memory types across processes, file cache, and kernel-related charges.

Therefore:

```text
   Container memory limit (memory.max) — kernel limit
   ┌──────────────────────────────────────────────────────────┐
   │ Java process:                                            │
   │   ┌─────────────── Java heap ─────────────────────┐      │
   │   │ used; committed; maximum (-Xmx/ergonomics)    │      │
   │   └───────────────────────────────────────────────┘      │
   │   Metaspace / class metadata / JIT code cache            │
   │   Thread stacks / JVM runtime structures                 │
   │   Direct/mapped buffers / other native allocations       │
   │   Shared file-backed mappings (per OS accounting)        │
   │                                                          │
   │ Other processes in cgroup, page cache, kernel charges    │
   └──────────────────────────────────────────────────────────┘

   memory.current = kernel cgroup accounting, NOT heap.used
```

The diagram only classifies **cost sources**, not an exact arithmetic addition formula: categories can overlap, pages may be shared, caches can be reclaimed, values fluctuate over time, and counters are not captured atomically at the same instant.

**Most important rule:** `-Xmx` **is not an RSS limit**, and `memory.max` **is not the Java heap maximum**.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Explain `-Xms`, `-Xmx`, `InitialRAMPercentage`, `MaxRAMPercentage`, and `UseContainerSupport` in a modern way.
2. Use `Runtime.maxMemory()`, `totalMemory()`, `freeMemory()`, and `MemoryMXBean` without confusing the different number types.
3. Identify off-heap memory such as metaspace, code cache, JVM native allocations, and NIO direct buffers.
4. Read `BufferPoolMXBean` to examine direct/mapped buffers; understand those numbers are also not all native memory.
5. Use HotSpot Native Memory Tracking (NMT) and `jcmd` for the right purposes, knowing which areas NMT does not cover.
6. Read cgroup v2 `memory.max`, `memory.current`, `memory.peak`, `memory.stat`, `memory.events`, and `memory.swap.current`.
7. Know the corresponding cgroup v1 filenames and watch out for huge "unlimited" sentinel values.
8. Distinguish Kubernetes `requests.memory` from `limits.memory`, Docker `--memory`, parent cgroup limits, and swap.
9. Understand why `-Xmx` smaller than the memory limit can still encounter `OOMKilled`.
10. Distinguish Java `OutOfMemoryError` from kernel OOM kill / exit code 137.
11. Compare two containers or two JVM configs using the **same app/JDK/workload**, sampling at matching times and avoiding double-counting.
12. Write a Java 17+ program printing heap/non-heap/cgroup info side by side and another testing heap vs. direct memory.
13. Choose heap thresholds and headroom empirically rather than relying on a single fixed ratio for every app.
14. Accurately explain cases of `memory.max=max`, heap `max=-1`, large NMT `reserved`, and container memory usage rising due to page cache.

## 3. Java 10 Milestone and Practice in Modern JDKs

**Java 10** improved HotSpot's container awareness on Linux: the JVM could detect cgroup/Docker resource limits instead of defaulting to all host RAM. This is the context for the "Container Memory" topic in the Java 10 module.

On modern JDKs such as Java 17/21/25, the core tools remain applicable:

- `-XX:+UseContainerSupport`: HotSpot/Linux supports containers/cgroups and usually enables it by default. `-XX:-UseContainerSupport` disables detection and is not a recommended optimization when deployed in containers.
- `-XX:MaxRAMPercentage=p`: lets the JVM choose max heap based on the memory it detects as available, considering environment constraints where supported.
- `-XX:InitialRAMPercentage=p`: input percentage for initial heap sizing when using automatic selection.
- `-Xmx<size>` and `-Xms<size>`: set maximum and initial Java heap to absolute sizes.
- `-XshowSettings:system`: inspects system/container info detected by the launcher on supporting platforms, especially Linux.
- `-Xlog:os+container=debug`: inspects HotSpot cgroup/container detection logs.
- `-XX:NativeMemoryTracking=summary|detail` and `jcmd VM.native_memory`: analyzes part of native/JVM memory.
- `MemoryMXBean`, `MemoryPoolMXBean`, `BufferPoolMXBean`: management APIs still applicable in modern Java.

**Avoid legacy `MaxRAMFraction`/`InitialRAMFraction` formulas**: Fraction-based options have been deprecated; use percentage flags or `-Xmx` when explicit control is needed.

**Do not promise two JDK vendors or HotSpot versions pick identical default heaps** merely from the same memory limit. Ergonomics, GC, modules/runtime images, and cgroup support can differ; measure on the JDK you plan to deploy.

## 4. Comparison Table by Measurement Domain

| Measurement layer | Metric / API | Unit | Which question does it answer? |
| --- | --- | --- | --- |
| JVM config | `-Xmx`, `-Xms` | Memory size | What are the heap's configured max and initial sizes? |
| JVM config | `MaxRAMPercentage` | % | How does the JVM pick max heap from detected budget when `Xmx` is unset? |
| JVM runtime | `Runtime.maxMemory()` | Bytes | Roughly how large can the Java heap grow at most? |
| JVM runtime | `Runtime.totalMemory()` | Bytes | Total heap space currently allocated/committed by JVM per Runtime |
| JVM runtime | `Runtime.freeMemory()` | Bytes | Unused space **inside currently allocated heap**, not free container RAM |
| JVM management | `MemoryMXBean.heap.used` | Bytes | Roughly how much used capacity does the heap currently hold? |
| JVM management | `MemoryMXBean.heap.committed` | Bytes | How much heap has the JVM committed? |
| JVM management | `MemoryMXBean.heap.max` | Bytes or `-1` | Maximum heap limit if defined |
| JVM management | `MemoryMXBean.nonHeap.*` | Bytes | Certain JVM-managed non-heap regions; **excludes** some native memory |
| NIO | `BufferPoolMXBean.getMemoryUsed()` | Bytes or `-1` | Estimated memory of direct/mapped buffer pools |
| HotSpot NMT | `reserved` and `committed` by category | Bytes | Analyzes JVM-managed native/virtual regions; not synonymous with container current |
| Process OS | RSS / PSS / private memory | Bytes | Resident/shared pages of the process per OS |
| Cgroup v2 | `memory.max` | Bytes or `max` | Hard memory ceiling of the cgroup |
| Cgroup v2 | `memory.current` | Bytes | Memory currently accounted to the cgroup and descendants |
| Cgroup v2 | `memory.peak` | Bytes | Peak usage recorded by kernel, with kernel-specific reset/availability semantics |
| Cgroup v2 | `memory.high` | Bytes or `max` | Reclaim/throttling threshold; differs from hard limit |
| Cgroup v2 | `memory.stat` | Bytes by key | Breakdown of charges by memory type |
| Cgroup v2 | `memory.events` | Counters | OOM, high/max, OOM kill events |
| Cgroup v2 | `memory.swap.current` | Bytes | Swap usage tracked separately under cgroup v2 |
| Docker/Kubernetes | `--memory` / `limits.memory` | Bytes/unit notation | How much did the deployment platform ask the kernel to cap? |

**Do not directly sum every row.** For example, `heap.committed` sits inside process costs, NMT overlaps with heap/non-heap, RSS includes shared pages, and `memory.current` also covers cache/kernel/other processes. Summing them **double-counts**.

## 5. Deeply Understanding Java Heap: Used, Committed, Max

Suppose you run:

```bash
java -Xms64m -Xmx256m -jar app.jar
```

A measurement might show:

```text
heap.usedMiB       = 50
heap.committedMiB  = 66
heap.maxMiB        = 256
```

**This is only a labeled illustrative example, not fixed stdout**. A real program may report different values due to GC, heap alignment, or sampling timing.

Relationships to understand:

- **Used**: heap space currently in use per JVM metrics. Can fluctuate sharply between GC cycles.
- **Committed**: space prepared and backed by the JVM as ready to use; not necessarily all pages immediately resident in physical RAM.
- **Max**: upper bound to which the JVM can expand the heap; does **not** say the JVM is using all of it right now.
- **`-Xms`** is the desired initial heap size (and typically tied to initial committed space), not directly a count of resident physical RAM.
- **`-Xmx`** is the heap limit; it does not count metaspace, threads, direct/native memory, JIT code, kernel cache, or sidecar processes.
- **`Runtime.freeMemory()`** is only the unused space inside the heap currently allocated by the JVM; not "how many MiB are free in the container".

`MemoryMXBean.getNonHeapMemoryUsage()` represents certain "non-heap" regions described by the memory management API. It **does not include all native memory** of HotSpot, thread stacks, native libraries, or all direct buffers. Therefore **`heap.used + nonHeap.used` is not RSS, and certainly not `memory.current`**.

### 5.1. Why Can `Runtime.maxMemory()` and `-Xmx` Differ from a Round Number?

The JVM may adjust size for garbage collector page/region granularity, heap alignment, and ergonomics. Do not assert `"256 MB"` as a literal string if you wrote `-Xmx256m` and the runtime reports a figure differing by a few MiB.

To verify the actual chosen value, use `Runtime.maxMemory()` and/or print flags at startup:

```bash
java -Xms64m -Xmx256m -XX:+PrintFlagsFinal -version
```

In the very long output, look for flags like `InitialHeapSize`, `MaxHeapSize`, `MaxRAMPercentage`, and `UseContainerSupport`. This helps **inspect JVM configuration**, without claiming the container is currently using that exact amount of RAM.

### 5.2. `MaxRAMPercentage` and `-Xmx` Are Not the Same

Two configurations:

```bash
java -XX:MaxRAMPercentage=50.0 -jar app.jar
java -Xmx256m -jar app.jar
```

The first command lets the JVM **automatically compute** maximum heap from runtime-detected memory using GC/ergonomics rules. The second specifies an **absolute maximum heap**.

If the container has `memory.max` around 512 MiB, `MaxRAMPercentage=50` typically yields a max heap near 256 MiB, though the final result depends on runtime. If the container limit rises to 1 GiB without changing the first command, the JVM can pick a larger max heap. With the second command, `-Xmx256m` keeps a 256 MiB heap max target even when the container gains extra headroom.

**When `-Xmx` is explicitly set, do not try to infer maximum heap from `MaxRAMPercentage`.** Verify the actual flags to ensure environment variables like `JAVA_TOOL_OPTIONS` or startup scripts do not inject extra flags.

## 6. What Else Does a Java Process Use Outside the Heap?

### 6.1. Metaspace and Class Metadata

Class metadata is largely managed by HotSpot outside the Java object heap. Class loading, multiple classloaders, or dynamic class generation can increase metaspace while `heap.used` stays low.

`-XX:MaxMetaspaceSize` can set a separate ceiling when needed; it does not pull all non-heap into `-Xmx`. You can also check `MemoryPoolMXBean` for pools named "Metaspace", keeping in mind pool types/names depend on JVM implementation.

### 6.2. JIT and Code Cache

The JVM compiles hot methods into native machine code stored in code cache. This memory is also not the Java heap holding application objects. Its footprint can change as warmup and request patterns evolve.

### 6.3. Platform Thread Stacks

Each platform thread has a stack and native structures, generally tied to `-Xss` and OS/JVM setup. **`-Xss` is not a ceiling on total JVM memory**. Many threads increase needed native pages and reserved virtual memory, though reserved does not mean all resident.

With virtual threads (Java 21+), stack and scheduling use a different model from platform threads; do not multiply virtual thread count by `-Xss` and treat it as accurate resident memory.

### 6.4. Direct/Mapped Buffers

`ByteBuffer.allocateDirect(...)` allocates off-heap memory for buffer contents. `BufferPoolMXBean` reports memory estimates for `direct` or `mapped` pools. This differs from heap used and may exclude third-party library native allocations.

`-XX:MaxDirectMemorySize` bounds direct-buffer memory per HotSpot's contract, **not** a cap on all native allocations. Some libraries use custom native allocators; diagnosing requires identifying which library owns them.

### 6.5. GC, NMT, libc, and Kernel Charges

GC metadata, HotSpot native areas, library code, `mmap`, native libraries (JNI), memory allocators, page tables, and kernel data structures can all enlarge process/cgroup footprint. No single Java heap API covers all of that memory.

### 6.6. File Cache and Other Processes in the Cgroup

Cgroup `memory.current` can include **filesystem page cache**, `tmpfs`/shared memory, kernel charges, and memory of **other** processes in the same cgroup/descendants. A sidecar, shell, monitoring agent, or multiple JVMs can raise `current` together.

Thus, from `memory.current` alone without checking `memory.stat` and process count in the cgroup, you cannot conclude "Java heap leak".

## 7. Java 17+ Program Comparing Three Information Groups

Create **`ContainerMemoryProbe.java`**. This example:

- Prints Java version and processor count of the process.
- Prints JVM heap max and `MemoryMXBean` heap/non-heap usage.
- Prints direct/mapped buffer pools if present.
- Attempts to read **cgroup v2** files at the common `/sys/fs/cgroup` path; if missing, prints `unavailable`.
- Does not misreport cgroup v2 output on Windows/cgroup v1 as "0" or "unlimited".

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ContainerMemoryProbe {
    private static final long MIB = 1024L * 1024;

    private static String mib(long bytes) {
        return bytes < 0 ? "unknown" : Long.toString(bytes / MIB);
    }

    private static void report(String prefix, MemoryUsage usage) {
        System.out.println(prefix + ".usedMiB=" + mib(usage.getUsed()));
        System.out.println(prefix + ".committedMiB="
                + mib(usage.getCommitted()));
        System.out.println(prefix + ".maxMiB=" + mib(usage.getMax()));
    }

    private static void cgroup(String name) {
        Path file = Path.of("/sys/fs/cgroup", name);
        try {
            if (Files.isReadable(file)) {
                System.out.println("cgroup." + name + "="
                        + Files.readString(file)
                          .trim().replace("\n", ";"));
            } else {
                System.out.println("cgroup." + name
                        + "=unavailable");
            }
        } catch (Exception ex) {
            System.out.println("cgroup." + name
                    + "=read-error:"
                    + ex.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        System.out.println("javaFeature="
                + Runtime.version().feature());
        System.out.println("processors="
                + Runtime.getRuntime().availableProcessors());
        System.out.println("heap.maxRuntimeMiB="
                + mib(Runtime.getRuntime().maxMemory()));

        var memory = ManagementFactory.getMemoryMXBean();
        report("heap", memory.getHeapMemoryUsage());
        report("nonHeap", memory.getNonHeapMemoryUsage());

        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(
                        BufferPoolMXBean.class)) {
            if (pool.getName().equals("direct")
                    || pool.getName().equals("mapped")) {
                System.out.println("buffer."
                        + pool.getName() + ".usedMiB="
                        + mib(pool.getMemoryUsed()));
            }
        }

        cgroup("memory.max");
        cgroup("memory.high");
        cgroup("memory.current");
        cgroup("memory.peak");
        cgroup("memory.events");
    }
}
```

Compile and run on JDK 17+:

```bash
javac --release 17 ContainerMemoryProbe.java
java -Xms64m -Xmx256m -XX:MaxDirectMemorySize=64m ContainerMemoryProbe
```

**Example run on OpenJDK 21 in a Linux cgroup v2 with a 4 GiB memory limit**; sample lines captured at one point:

```text
javaFeature=21
processors=4
heap.maxRuntimeMiB=256
heap.usedMiB=2
heap.committedMiB=66
heap.maxMiB=256
nonHeap.usedMiB=2
nonHeap.committedMiB=8
nonHeap.maxMiB=unknown
buffer.mapped.usedMiB=0
buffer.direct.usedMiB=0
cgroup.memory.max=4294967296
cgroup.memory.high=max
cgroup.memory.current=543936512
cgroup.memory.peak=589357056
cgroup.memory.events=low 0;high 0;max 0;oom 0;oom_kill 0;oom_group_kill 0
```

**This is a real measurement sample, not fixed stdout to assert on every machine.** `processors`, `used/committed`, `memory.current`, `peak`, event counters, and pools all vary by runtime, container, and timing. A JDK 17 or 25 run need not report the exact numbers of this JDK 21 sample.

Sample explanation:

1. `-Xmx256m` made the JVM report 256 MiB max heap on the test runtime.
2. `heap.usedMiB=2` only means the heap uses little memory, not that the container uses only 2 MiB.
3. `nonHeap.usedMiB=2` is not total native memory.
4. `memory.max=4294967296` equals **4096 MiB (4 GiB)** for this cgroup.
5. `memory.current=543936512` is **cgroup kernel accounting**, potentially including multiple processes/cache; do not infer all ~519 MiB came from the tiny program's Java heap.
6. `memory.high=max` means this cgroup sets no explicit high threshold; it does not prove no ancestors impose limits.
7. Event counters at 0 in the sample only show no events were recorded in that cgroup at read time; they do not prove other deployments will not hit OOM.

### 7.1. Portability Notes

The Java program **still runs on Windows/macOS**: Linux `/sys/fs/cgroup` paths do not exist, so the cgroup section prints `unavailable`. That is not a Java heap bug. It can also print `unavailable` on Linux **cgroup v1**, or when the mount namespace does not expose v2 files at that exact path.

Do not claim this is a universal parser for every cgroup layout. In production, select the exact controller/path from `/proc/self/cgroup` and `mountinfo` if the environment is complex. The probe's goal is **placing measurement domains side by side** for analysis, not replacing a cgroup monitoring agent supporting full v1/v2.

### 7.2. Why Keep Cgroup Values in Bytes Instead of Converting to MiB?

Cgroup files report bytes. Printing raw values helps inspect kernel data without losing remainders from integer division. On dashboards, you can convert:

```text
MiB = bytes / 1_048_576
GiB = bytes / 1_073_741_824
```

Do not confuse MB (decimal) with MiB (binary). Values like `-Xmx256m` follow JVM sizing semantics and may undergo alignment; read the **actual value from APIs/flags** when precision is needed.

## 8. Java 17+ Example: Distinguishing Heap Allocation and Direct Buffer

The following program intentionally allocates small, controlled amounts to show a direct buffer is not counted as a byte array inside the Java heap. Do not run tests that trigger OOM or push up to the memory limit on shared machines.

Create **`HeapDirectFootprintDemo.java`**:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;

public final class HeapDirectFootprintDemo {
    private static final int MIB = 1024 * 1024;

    private static long directUsed() {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(
                        BufferPoolMXBean.class)) {
            if (pool.getName().equals("direct")) {
                return pool.getMemoryUsed();
            }
        }
        return -1;
    }

    public static void main(String[] args) {
        byte[] heap = new byte[16 * MIB];
        ByteBuffer direct = ByteBuffer.allocateDirect(8 * MIB);

        for (int i = 0; i < heap.length; i += 4096) {
            heap[i] = 1;
        }
        for (int i = 0; i < direct.capacity(); i += 4096) {
            direct.put(i, (byte) 1);
        }

        int result = heap[0] + direct.get(0);
        System.out.println("result=" + result);
        System.out.println("directPoolAtLeast8MiB="
                + (directUsed() >= 8L * MIB));
        System.out.println("heapMaxMiB="
                + Runtime.getRuntime().maxMemory() / MIB);
    }
}
```

Compile and run:

```bash
javac --release 17 HeapDirectFootprintDemo.java
java -Xms64m -Xmx256m -XX:MaxDirectMemorySize=64m HeapDirectFootprintDemo
```

Stdout verified on OpenJDK 21 with those flags:

```text
result=2
directPoolAtLeast8MiB=true
heapMaxMiB=256
```

**Takeaway:** The 16 MiB byte array lives on the Java heap; the 8 MiB direct buffer payload lives off-heap and is reported separately as an estimate by `BufferPoolMXBean`. Both can affect container memory accounting. However, **do not** take `16 + 8` and infer `memory.current` must rise by exactly 24 MiB: class loading, file cache, page accounting, GC, padding, and measurement timing also affect it.

**Test limits:** output `result=2` is deterministic; the other two lines reflect the tested HotSpot/JDK configuration. If another runtime uses a different GC or alignment, `heapMaxMiB` may deviate from the round number, and direct-pool estimates must be checked per API.

## 9. Reading Cgroup v2: Limits, Usage, Peak, Events

On **Linux cgroup v2**, files can usually be read via the `/sys/fs/cgroup` mount inside an appropriately configured container:

```bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.high
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.swap.current
```

Not every file exists across all kernels/runtime images/mounts. Do not conclude "no memory limit" simply because your guessed path does not exist: it may be cgroup v1, a different mount, a different cgroup namespace, or different permissions.

### 9.1. `memory.max`: Hard Limit

Example:

```text
536870912
```

That is **512 MiB**. If the file returns `max`, that cgroup has no explicit hard limit in the read file; this does **not** mean the whole node has infinite RAM. Parent/ancestor cgroups may impose lower limits, the host has physical limits, and Kubernetes scheduling still applies.

The Linux memory controller can reclaim pages; memory limits and OOM enforcement are dynamic. Do not expect `memory.current` to always stay strictly below the hard limit at every single sampling instant.

### 9.2. `memory.current`: Currently Used in Cgroup

Per kernel documentation, `memory.current` is total memory currently used by the **cgroup and its descendants**. It does not mean "heap of the Java process" or "RSS of the Java PID", nor is it the sole number for the container if related cgroups/processes are nested across multiple layers.

It can include:

- Anonymous memory potentially related to heap/native memory.
- File-backed page cache and some shared memory/`tmpfs`.
- Kernel-accounted memory such as page tables, socket buffers, and slab.
- Other processes in the same cgroup.

Read `memory.stat` to understand its components rather than taking a high `memory.current` and self-diagnosing a Java heap leak.

### 9.3. `memory.peak`: Highest Usage

`memory.peak` on cgroup v2 supports peak tracking. In modern kernels, reset semantics may be tied to a specific file descriptor; **do not arbitrarily write to reset it in production** when only observation is permitted.

A very short-lived Java program can start and exit quickly; by the time you read `peak` afterward, pages may have been reclaimed or other processes may still be present. Record the observation window and when the cgroup was created.

### 9.4. `memory.high` Differs from `memory.max`

- `memory.high`: threshold triggering reclaim/throttling under high memory pressure, not an absolute ceiling like `max`.
- `memory.max`: ultimate hard limit; the kernel can OOM-kill if reclaim is insufficient.
- `memory.low` and `memory.min`: memory protection mechanisms against reclaim per kernel contract, not Java heap flags.

Do not use `memory.high` to deduce maximum Java heap. A pod may have its memory limit expressed via `max`, while `high`/`low` are applied separately under other policies.

### 9.5. `memory.swap.current`

On cgroup v2, swap is tracked separately via `memory.swap.current` and managed via `memory.swap.max` when exposed. Swap is not identical to resident RAM, and a container can slow down due to swapping even when heap used does not appear to exceed limits.

Do not assume swap is disabled simply because `--memory` was passed; observe Docker/kernel swap settings directly. Never add raw swap counters to `memory.current` and call the sum "RSS".

## 10. Reading `memory.stat` to Understand Why Usage Is Large

Useful fields:

| Key in cgroup v2 | Meaning and notes |
| --- | --- |
| `anon` | Anonymous memory, typically including resident parts of heap and native allocations |
| `file` | Filesystem cache memory, including `tmpfs`/shared memory per kernel accounting |
| `kernel` | Certain total kernel memory charges, potentially encompassing multiple detailed categories |
| `kernel_stack` | Kernel stack memory |
| `pagetables` | Page tables; not Java object heap |
| `sock` | Socket/network buffer charges |
| `slab` | Slab allocator-related charges |
| `shmem` | Shared/`tmpfs` memory broken out further |
| `file_mapped` | Mapped file-backed memory info, kernel-dependent |
| `inactive_file` / `active_file` | Portions of file cache by kernel state, often used in working-set dashboard formulas |

Example:

```bash
cat /sys/fs/cgroup/memory.stat
```

**Fields follow a key–value format; ordering can change and kernels add new keys.** Never parse with assumptions like "line 3 is always `anon`" or assume every Linux kernel exposes the exact same list.

Do not add `anon+file+kernel+shmem+file_mapped` and compare to `memory.current`: some fields are **overlapping breakdowns/views**. Kernel docs advise looking up keys by name and understanding their semantics rather than summing arbitrarily.

### 10.1. Why Is Java Heap Used Low While `file` Is High?

A service reading JARs, writing temp files, handling uploads, reading a local database, or using volumes can build up page cache. The kernel may charge those cache pages to the cgroup. Some cache is reclaimable under memory pressure, though that does not mean every `file` byte can be dropped instantaneously without impacting performance.

If a "container memory" dashboard climbs while Java heap used stays flat, check `memory.stat` to see how `file`, `anon`, and kernel charges shift. Do not attribute everything to a `byte[]` leak.

### 10.2. Multiple Processes or Sidecars

If two JVMs share one cgroup, `memory.current` does not separate each JVM automatically. If a pod has multiple containers, each container normally has its own cgroup and metrics; pod-level aggregated metrics may be sums or higher-level hierarchy references. Determine the **metric scope** before comparing against a JVM process.

**A Java process must not take the entire container usage and subtract only its heap to deduce "JVM native memory".** The remainder can include file cache, other processes, and kernel memory.

## 11. Cgroup v1: Still Exists, Different Filenames

Some Linux runtimes still use cgroup v1 or hybrid setups. In the v1 memory controller, common names are:

| Role | Cgroup v2 | Cgroup v1 (location varies by mount) |
| --- | --- | --- |
| Hard limit | `memory.max` | `memory.limit_in_bytes` |
| Current usage | `memory.current` | `memory.usage_in_bytes` |
| Peak usage | `memory.peak` | `memory.max_usage_in_bytes` |
| Usage details | `memory.stat` | `memory.stat` (different keys/semantics) |
| Events/OOM | `memory.events` | `memory.failcnt`, `memory.oom_control`, and logs |
| Swap | `memory.swap.current` | May involve `memory.memsw.*` when kernel supports |

Common example paths for cgroup v1:

```bash
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.stat
```

**These are only example paths**, not every host/container mounts the same layout. Cgroup v1 can return an enormous integer when no effective limit is set. **Do not treat large sentinel integers as real physical RAM**. Cross-check the actual cgroup, container config, and host/ancestor memory limits.

If deploying on cgroup v2, there is no need to revert to legacy v1 parsing "tricks" just to study Java 10. Conversely, when infrastructure truly uses v1, understand its semantics properly instead of trying to read `memory.max` and defaulting to "0".

## 12. Checking Whether the JVM Truly Detects the Container

Two commands supporting modern HotSpot diagnostics on Linux:

```bash
java -XshowSettings:system -version
java -Xlog:os+container=debug -version
```

Notes:

- Run **inside the container** with the exact runtime/JDK image and cgroup context. Running `java -version` on the host cannot prove the container JVM sees `memory.max`.
- `-XshowSettings:system` and container detail level depend on platform/JDK. On Windows, do not expect Linux cgroup output.
- `-Xlog:os+container` is **HotSpot** debug logging; not an immutable Java SE API across every vendor.
- `-XX:+UseContainerSupport` is normally enabled by default on supported HotSpot/Linux, yet can be disabled by options from the environment.
- Check `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, launcher scripts, or Helm manifests if the actual JVM receives different flags from what you expect.
- Parent cgroup limits and nested mounts can make you inspect a file that does not reflect the JVM's true budget.

**Do not use `-XX:-UseContainerSupport` to "fix" discrepancies by letting the JVM see host RAM.** Turning off container support can size the heap far beyond the pod's memory limit and raise OOM kill risk.

### 12.1. Inspecting Active Heap Flags

```bash
java -XX:+PrintFlagsFinal -version
```

When comparing:

```bash
java -XX:MaxRAMPercentage=50.0 -XX:+PrintFlagsFinal -version
java -Xmx256m -XX:+PrintFlagsFinal -version
```

Look for `MaxHeapSize` and flag origin ("command line" vs. "ergonomic/default"). Do not read only `MaxRAMPercentage=50` and assume the heap ceiling if `-Xmx`/launcher/GC flags are active.

## 13. Running the Same Application in Docker with Two Memory Limits

For an accurate comparison, build **one image** from `ContainerMemoryProbe.java` and run it with different container limits, keeping code, JDK, and environment as identical as possible.

Create **`Dockerfile`**:

```dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /src
COPY ContainerMemoryProbe.java .
RUN javac --release 17 ContainerMemoryProbe.java && \
    jar --create --file memory-probe.jar \
    --main-class ContainerMemoryProbe ContainerMemoryProbe.class

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /src/memory-probe.jar /app/memory-probe.jar
ENTRYPOINT ["java","-XX:MaxRAMPercentage=50.0","-jar","/app/memory-probe.jar"]
```

Build on a Linux host or an active Docker Desktop Linux Engine:

```bash
docker build -t java-memory-probe:21 .
```

The `21-jdk`/`21-jre` tags are examples using a supported, common JDK; for reproducible benchmarks, pin the image digest and record the actual JDK build. Without a running Docker Engine, having only the `docker` CLI will **not** enforce cgroup quotas.

### 13.1. Testing `MaxRAMPercentage` When Memory Limit Changes

```bash
docker run --rm --memory=512m java-memory-probe:21

docker run --rm --memory=1g java-memory-probe:21
```

Both commands run the **same image and same `MaxRAMPercentage=50`**, with different hard limits. Expectations on container-aware HotSpot/Linux:

- At 512 MiB, `heap.maxRuntimeMiB` is typically around 256 MiB (may vary with ergonomics).
- At 1 GiB, `heap.maxRuntimeMiB` can rise to around 512 MiB.
- `cgroup.memory.max` in cgroup v2 shows the actual exposed hard limit.
- `cgroup.memory.current` can differ widely from heap used and is non-constant, due to kernel-charged components.
- There is no single mandatory numeric stdout across every JDK/GC/container runtime.

**Do not treat an increased max heap as proof that `memory.current` immediately increased by that amount**. Max heap is **capacity**; cgroup current is **usage**.

### 13.2. Testing Fixed `-Xmx` When Memory Limit Changes

Reuse the same image while overriding `ENTRYPOINT`:

```bash
docker run --rm --memory=512m \
  --entrypoint java java-memory-probe:21 \
  -Xms64m -Xmx256m -jar /app/memory-probe.jar

docker run --rm --memory=1g \
  --entrypoint java java-memory-probe:21 \
  -Xms64m -Xmx256m -jar /app/memory-probe.jar
```

When the JVM starts with `-Xmx256m`, the target heap ceiling stays around 256 MiB in both cases; because the container limit differs, **off-heap headroom** differs. Looking only at `heap.maxRuntimeMiB` misses the difference in memory pressure risk when the limit shrinks.

### 13.3. Matrix to Record

| Scenario | Memory limit | Java heap policy | Expectation for max heap | What must be measured |
| --- | --- | --- | --- | --- |
| A | 512 MiB | `MaxRAMPercentage=50` | Near 256 MiB if detection works | `memory.max`, current, heap max/used, native, events |
| B | 1 GiB | `MaxRAMPercentage=50` | Near 512 MiB if detection works | Same as A, holding workload constant |
| C | 512 MiB | `-Xmx256m` | Near 256 MiB | Headroom, peak/current, native, OOM |
| D | 1 GiB | `-Xmx256m` | Near 256 MiB | Headroom, peak/current, native, OOM |
| E | 512 MiB | `-Xmx450m` | Near 450 MiB | Higher OOM risk due to lack of non-heap headroom |
| F | 1 GiB | `-Xms128m -Xmx512m` | Near 512 MiB | Used/committed and peak under heavy load |

The "near" figures are **conditional configuration estimates**, not real benchmark results. When testing E or a low-headroom setup, never run dangerous memory-pressure workloads on shared infrastructure; design monitored tests in isolated environments only.

## 14. Kubernetes: `requests.memory` Differs from `limits.memory`

An illustrative Pod manifest:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: java-memory-study
spec:
  containers:
    - name: app
      image: your-registry/java-memory-probe:21
      resources:
        requests:
          memory: "256Mi"
        limits:
          memory: "512Mi"
```

`your-registry/java-memory-probe:21` is an **illustrative image path**, to be replaced with a real image in a cluster-accessible registry.

Explanation:

- `requests.memory: "256Mi"`: information helping the scheduler pick a node and expressing resource requests under Kubernetes policy; it **does not automatically set JVM `-Xmx256m`**.
- `limits.memory: "512Mi"`: container memory limit enforced by the kernel/cgroups on the Linux node.
- If container memory exceeds what the kernel can reclaim within the limit, the process may be OOM-killed. Kubernetes typically marks status **`OOMKilled`** when it detects this cause.
- Advanced mechanisms such as MemoryQoS can apply additional protection/throttling on cgroup v2; hence requests can influence how the system protects/reclaims when enabled, **yet still does not make request a hard limit or Java heap max**.
- If a namespace has a `LimitRange`/admission policy, effective values may be defaulted/adjusted. Inspect the **admitted** Pod and container cgroup rather than only the initial YAML.

**Do not blindly set `-Xmx` equal to memory request or memory limit unless sizing rules have been designed and tested.** The JVM can use percentage-based ergonomics from the limit it detects; the application must still leave room for native/GC/threads/caches.

### 14.1. "Working Set" Dashboards Also Need Source Verification

Some Kubernetes/cAdvisor dashboards present working set or container memory usage using custom calculations (e.g., subtracting part of inactive file cache). This **does not automatically equal** Java heap used, cgroup `memory.current`, or a process's RSS. Read the exact metric name, definition, and cgroup scope in your monitoring stack.

Do not take a 400 MiB figure on a dashboard and infer `-Xmx` is 400 MiB.

## 15. HotSpot Native Memory Tracking (NMT)

When heap used stays flat while container memory keeps rising, **Native Memory Tracking** can help analyze internal JVM memory.

Enable NMT right at startup:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Or when finer breakdown is needed:

```bash
java -XX:NativeMemoryTracking=detail -jar app.jar
```

Once a **process has run long enough** and compatible JDK `jcmd` is available, run:

```bash
jcmd <pid> VM.native_memory summary scale=MB
```

`<pid>` must be replaced with the actual PID, not literal shell redirection. You can take a baseline and diff:

```bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
```

In production, attach tools/permissions, Java process identity, container PID namespace, JDK installation, and security policies can affect whether `jcmd` can connect. **JRE-only** images may omit `jcmd`; use an appropriate diagnostic/JDK image where permitted.

### 15.1. What NMT Can and Cannot Measure

NMT records HotSpot-internal memory regions under groups like Java Heap, Class, Thread, Code, GC, Compiler, and Internal. It usually reports:

- **Reserved**: virtual address range set aside; does not mean all of it is in RAM.
- **Committed**: memory committed by the JVM; still not a perfect mirror of `memory.current`/RSS.
- **Category breakdown**: helps isolate which HotSpot subsystem grew between two points in time.

**Oracle-documented limits:** NMT does not cover every allocation of **third-party native code** and some JDK library allocations; it also **does not provide complete information on CDS archive memory**. Therefore **NMT total committed does not necessarily equal RSS or cgroup current**.

NMT incurs overhead, especially `detail`; do not enable it broadly across all production processes without evaluating performance impact and observability cost.

### 15.2. Native Leaks Differ from Java Heap Leaks

If `heap.used` grows after every GC and heap dumps show retained objects, the issue may lie in the Java object graph. If `heap.used` is flat while RSS/cgroup grows, inspect native allocators, direct buffers, threads, memory-mapped files, kernel/file cache, or other processes.

**Avoid absolute guesses:** a Java heap leak can also raise committed heap/RSS, and GC activity can make native metrics fluctuate. Look at multi-sample trends, breakdowns, and workloads.

## 16. NIO Direct Buffers and What Is Missing from `nonHeap.used`

`ByteBuffer.allocateDirect` requests off-heap memory for byte contents. `BufferPoolMXBean` has existed for a long time, remains in Java SE 17/21, and provides:

- `getName()`: buffer pool name, e.g., `direct`/`mapped`.
- `getCount()`: estimated number of buffers in the pool.
- `getTotalCapacity()`: total capacity in bytes.
- `getMemoryUsed()`: estimated bytes used by the JVM for the pool or `-1` if unavailable.

`getMemoryUsed()` and `getTotalCapacity()` can differ due to alignment, allocator, and implementation details. **Do not add `BufferPoolMXBean` onto `MemoryMXBean.nonHeap.used` as guaranteed disjoint sets**, nor use buffer pools to claim all off-heap allocations have been accounted for.

When an application uses Netty, JNI, or native libraries, direct/native regions may exist that do not appear fully in buffer pool MXBeans. For deeper diagnosis, combine NMT (within NMT's limits) and OS tools like `/proc/<pid>/smaps_rollup`.

## 17. Java `OutOfMemoryError` Differs from Kernel OOM Kill

This is the most important distinction when an app appears "out of memory".

| Symptom | Who detects first? | What to inspect |
| --- | --- | --- |
| `java.lang.OutOfMemoryError: Java heap space` | JVM/GC cannot allocate object in heap | `heap.used`/`max`, live objects, GC logs, heap dump if suitable |
| `OutOfMemoryError` relating to direct buffer memory | JVM cannot satisfy direct-buffer allocation per limits/conditions | Direct pool, `MaxDirectMemorySize`, native pressure |
| `OutOfMemoryError: Metaspace` | JVM runs out of class metadata capacity | Classloaders, metaspace limits, class unloading |
| Native allocation failure | JVM/native allocator cannot allocate required region | NMT, native logs, OS limits, virtual address space |
| `OOMKilled` / `SIGKILL` when cgroup exhausts memory | Linux kernel/cgroup OOM enforcement | `memory.max`, `memory.current`/`peak`, `memory.events`, container runtime/Kubernetes status |
| `exit code 137` | Process received `SIGKILL` in Linux shell/container context | Verify `SIGKILL` source; do not assume every 137 is OOM |

**A kernel OOM kill can occur before Java can throw `OutOfMemoryError` or write a heap dump.** Conversely, the JVM can throw `OutOfMemoryError: Java heap space` even when the cgroup has spare memory because `-Xmx` hit its ceiling.

### 17.1. `memory.events` Must Be Read by Delta and Scope

For example, a cgroup v2 file may contain keys:

```text
low 0
high 0
max 0
oom 0
oom_kill 0
oom_group_kill 0
```

Different keys/versions may appear; these are **not fixed numbers**.

- `max`: number of times the hard max boundary was reached per kernel accounting, not number of killed processes.
- `oom`: OOM events in the cgroup per kernel semantics.
- `oom_kill`: number of processes killed by the OOM killer related to the cgroup, not equivalent to Java `OutOfMemoryError` count.
- `high`: relates to crossing the high/reclaim/throttling threshold.

Because counters can accumulate since cgroup creation and `memory.events` can carry hierarchical information, measure **deltas before/after** the exact incident window and inspect `memory.events.local` when separating this cgroup's events from descendants.

### 17.2. Why Can `-Xmx < memory.max` Still Be OOM-Killed?

Suppose:

```text
cgroup memory.max     = 512 MiB
Java maximum heap     = 384 MiB
Native + metaspace    = ~80 MiB (illustrative)
Other/cache/kernel    = ~80 MiB (illustrative)
Potential combined    = ~544 MiB
```

The `~80 MiB` figures are only hypothetical examples, not standard default estimates for every JVM. Yet they show **the limit can be exceeded even while the Java heap stays below `-Xmx`**. Reserve headroom for off-heap regions and peaks.

Do not fix by arbitrarily raising `-Xmx` near the limit or disabling the OOM killer. Measure the resource breakdown and adjust config from evidence while considering throughput/GC needs.

## 18. Process RSS/PSS Does Not Equal Container `memory.current`

On Linux, tools such as:

```bash
cat /proc/<pid>/smaps_rollup
```

Replace `<pid>` with the real PID, running only when you have permission to inspect the process and the system exposes `/proc`.

- **RSS**: resident pages attributed to the process, including shared pages that can be double-counted if you sum RSS across multiple processes.
- **PSS**: apportions shared pages proportionally by the number of mapping processes, often useful when comparing combined footprints of multiple processes.
- **Private_Dirty/Private_Clean**: helps inspect pages belonging solely to the process per the OS.
- **Cgroup `memory.current`**: memory charged to the cgroup and descendants, not a simple sum of RSS.

Some page cache pages are not mapped into a Java process's RSS yet are still accounted in the cgroup. Some shared pages appear in multiple processes' RSS. Therefore **do not compute `native = memory.current - heap.used`** and do not claim the sum of RSS across all processes must equal `current`.

When multiple containers/sidecars exist, identify the metric scope and which subject owns which charges. Do not arbitrarily add `memory.stat.anon + memory.stat.file + memory.stat.shmem` because breakdown fields overlap.

## 19. Designing Reliable Measurements: Same Time, Same Scope

### 19.1. Capture a Layered Snapshot

Within a controlled measurement window, collect:

1. **JVM settings**: JDK vendor/build; `-Xms`, `-Xmx`, `MaxRAMPercentage`, `UseContainerSupport`, GC, `MaxDirectMemorySize`, NMT mode.
2. **JVM measurements**: heap used/committed/max, non-heap, direct buffer pools, GC/threads.
3. **Process measurements**: RSS/PSS, native breakdown (if permitted), file descriptors/threads as needed.
4. **Cgroup measurements**: `memory.max`, `current`, `peak`, `high`, `stat` keys `anon`/`file`/`kernel`, swap, and `events`.
5. **Kubernetes/Docker**: applied request/limit, cgroup path, container ID/node, restart reason/`OOMKilled`, image digest.
6. **Workload**: request rate, data, I/O load, GC pauses, warmup timing, and logging.

Not every source can deliver an atomic snapshot at the exact same nanosecond. Record timestamps/time windows and avoid expecting sequentially collected samples to balance to the exact byte.

### 19.2. Comparing Baseline and Peak

For a long-running service:

- **After startup/ready**: measure baseline to see class loading and initial heap.
- **After warm-up**: measure once JIT, connection pools, and caches stabilize.
- **Under target load**: measure heap, direct/native, file cache, and current/peak.
- **When load drops**: check whether memory is reclaimed; a committed heap staying high does not prove a leak.
- **After natural GC**: examine the live heap trend, without forcing full GC in production just to "make RAM look pretty".
- **Across multiple replicas**: measure per cgroup/container, avoiding mixing scopes with pod/node totals.

A freshly started process with tiny heap used can hit much larger native/cache peaks during normal operation. **Do not size limits solely from startup measurements.**

### 19.3. Controlled Headroom Calculation

There is no universal ratio "`Xmx` must equal 80% of memory limit" for every Java service. Choose headroom by observation:

```text
Container memory budget
  >= needed peak committed/resident Java heap
   + peak native/non-heap/direct/thread/GC contribution
   + kernel + file cache + sibling processes in cgroup
   + margin for variance and bursts
```

This is a **cost checklist**, not an exact sum computable directly from overlapping metrics. Analyze per real process/cgroup, maintain margin for peaks/fragmentation, and pick `-Xmx` or `MaxRAMPercentage` after benchmarking.

Do not look solely at max heap and treat `limit - Xmx` as "the exact MiB of native memory guaranteed safe to use": if part of the heap is not yet resident, runtime headroom differs, while the kernel also accounts page cache and other processes.

## 20. Practical Combination of `-Xms`, `-Xmx`, NMT, and Cgroups

A safe operational procedure:

1. Start from the deployment memory limit and real cgroup.
2. Use percentage sizing or `-Xmx` per policy, keeping ample native headroom.
3. Print `Runtime.maxMemory()`/`MemoryMXBean` from the **real process**.
4. Read `memory.max`/`current`/`stat`/`events` from **that process's cgroup**.
5. For native pressure, enable NMT selectively in a diagnostic environment.
6. Use `jcmd` on the appropriate process (with permissions) to inspect native summary/diff.
7. Read `memory.stat` and process RSS/PSS to rule out file cache/other processes.
8. Distinguish Java `OutOfMemoryError` from kernel OOM kill using logs and cgroup events.
9. Run the same workload across multiple memory limits/heap policies.
10. Compare peaks, tail latency, throughput, error rate, GC time, and restart count.
11. Record run metadata to reproduce and finalize `-Xmx`/memory limit.
12. Alert before the cgroup nears its hard limit and watch event trends, not just when `OOMKilled` fires.

### 20.1. Inspection Commands in Linux Containers

```bash
# Inside a container with cgroup v2 files:
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events

# JVM/HotSpot:
java -XshowSettings:system -version
java -Xlog:os+container=debug -version
```

These commands read different configs; to measure a running process, you also need JVM metrics or to attach `jcmd` to the corresponding process. Do not substitute `java -version` output from a brand-new JVM for the heap measurements of another running service.

### 20.2. Do Not Run Dangerous OOM Tests on Shared Machines

To test behavior when limits are too low, do so only in container/staging environments with resource limits, monitoring, and clear rollback. Misconfiguration can trigger `SIGKILL`, service disruption, or node-wide memory pressure. This lesson focuses on **comparison and diagnosis**; it does not ask you to intentionally allocate unbounded memory to "prove" kernel OOM.

## 21. Edge Cases and Interpretation Traps

### 21.1. `memory.max=max` Yet JVM Heap Is Limited

A cgroup with no hard limit set in `memory.max` is still constrained by host/ancestors or JVM flags; `Runtime.maxMemory()` might be only a few GiB due to `MaxRAMPercentage` or `-Xmx`. Do not assume "unlimited" means infinite RAM is available.

### 21.2. `MemoryUsage.getMax() == -1`

Per the Java management API, `-1` can mean **undefined** for a memory pool/area. Do not convert it into "-1 MiB capacity" or "guaranteed infinite". For reporting, the lesson prints `unknown`.

### 21.3. Very Large NMT `reserved`

The JVM can reserve a large **virtual address space** while committed and resident are much smaller. If NMT reports 4 GiB reserved, do not claim it has occupied 4 GiB of physical RAM.

### 21.4. High `heap.committed` Yet Heap Used Drops After GC

The JVM does not always return committed heap pages to the OS immediately after every GC. Collectors have different shrink/uncommit policies. High committed heap and low heap used for a period do not by themselves prove a leak.

### 21.5. Stable Heap Used, Rising `memory.current`

Inspect native allocations, direct/mapped buffers, threads, page cache, kernel charges, or other processes. If `memory.stat.file` climbs, it may reflect I/O activity. If `anon` climbs, inspect process/NMT/OS breakdowns; do not jump to conclusions about the cause.

### 21.6. Kubernetes Working Set Lower Than `memory.current`

Some working-set metrics exclude part of inactive file cache by definition. Different numbers do not necessarily indicate a bug; inspect metric implementation and kernel charges. OOM enforcement still follows actual cgroup limits/pressure, not merely the threshold drawn on a dashboard.

### 21.7. `memory.events.oom_kill` Does Not Increment Yet Container Restarts

Could be due to health checks, application exceptions, manual restarts, node eviction, or another mechanism. Exit 137 typically corresponds to `SIGKILL`, yet **is insufficient to prove** a memory cgroup OOM without checking reason/events/logs.

### 21.8. Limit Changes While the JVM Is Running

The JVM can determine maximum heap and certain ergonomics at startup. Changing a cgroup memory limit while a process runs **does not necessarily cause `Runtime.maxMemory()` to be re-selected accordingly**, and the Java heap cap may remain fixed. When adjusting memory policies, check whether a JVM restart is needed and re-measure the live process.

### 21.9. Mapped Files and Shared Pages

CDS/AppCDS pages, shared libraries, and memory-mapped files can appear in the RSS of multiple JVMs. **Summing RSS across all JVMs easily double-counts shared pages**, while cgroups apply their own charging rules. With multiple JVMs, PSS/private memory and cgroup accounting are usually more informative than naive addition.

### 21.10. Swap and Container OOM

If swap is enabled, some anonymous pages may be swapped out, raising latency; if swap is restricted, OOM can occur sooner. Docker `--memory-swap` has **RAM+swap** semantics when combined with `--memory`. Never assume a memory limit automatically disables swap across all setups.

## 22. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "`-Xmx=512m` means the container uses at most 512 MiB." | `-Xmx` limits Java heap, not RSS/native/cache |
| "`MemoryMXBean.heap.used` is `memory.current`." | One measures JVM heap, the other measures the entire cgroup |
| "Heap used + nonHeap used = total JVM RSS." | NonHeap MXBean excludes some native memory; RSS also depends on pages/mappings |
| "`Runtime.freeMemory()` is the pod's free RAM." | It is unused space inside the currently allocated Java heap |
| "Heap max equals current heap used." | Max is capacity; used is instantaneous measurement |
| "`-Xms` is always wholly resident in RAM." | Initial heap/committed does not equal resident pages |
| "`MaxRAMPercentage` sets the container's hard limit." | Only affects JVM Java heap sizing |
| "`MaxRAMPercentage=50` always yields exactly 50% on every JDK." | Ergonomics/GC/alignment and runtime affect it |
| "Once `-Xmx` is set, the JVM needs no native headroom." | Still needs metaspace, threads, GC, direct buffers, and cache |
| "`MaxDirectMemorySize` limits all off-heap memory." | Only controls part of JVM direct buffer memory |
| "`MemoryMXBean.nonHeap` contains all JNI allocations." | No |
| "NMT committed equals container current." | NMT does not cover third-party/JDK library, kernel/file cache, and other accounting |
| "NMT reserved is physical RAM used." | Reserved is virtual address space |
| "`memory.max=max` means host RAM is infinite." | Ancestor/host limits can still apply |
| "`memory.current` contains only one Java process." | Includes cgroup + descendants and potentially multiple processes/cache |
| "`memory.stat.file` is all Java heap leak." | Can be page cache/`tmpfs`/shared memory |
| "You can add all `memory.stat` fields to get total." | Some fields are overlapping breakdowns |
| "K8s request 256Mi automatically sets `-Xmx256m`." | Request is mainly for scheduling/resource policy, not setting `Xmx` |
| "A memory limit makes the JVM throw `OutOfMemoryError` before kernel kill." | Kernel can `SIGKILL` the process without a Java exception |
| "Exit 137 is always `OOMKilled`." | Requires OOM event/reason; `SIGKILL` has multiple sources |
| "Java heap OOME means the container hit its limit." | Heap can exhaust `-Xmx` even while cgroup has headroom |
| "Cgroup v1 and v2 use the same filenames." | Different interfaces/paths and certain semantics |
| "`memory.peak` is always peak since app start." | Follows cgroup lifetime/reset, not necessarily matching app start |
| "`-XshowSettings:system` on Windows must show cgroups." | Linux container detection is platform-dependent |
| "Having the Docker CLI means Docker Engine and Linux cgroups are present." | No; daemon/runtime must be active |
| "Heap metrics and container metrics must match byte-for-byte." | Different scopes, memory types, and sampling times |
| "One startup measurement suffices to size production." | Must measure peak/trends under representative workloads |
| "An OOM from a native leak will show up completely in NMT." | NMT does not cover all third-party native/JDK library allocations |

## 23. Exercises and Answers

### Exercise 1 — Three Different Numbers

`heap.max=256 MiB`, `heap.used=90 MiB`, `memory.current=390 MiB`. Is there a measurement bug?

**Answer:** No evidence of a bug. Heap max is limit/capacity, heap used is object heap usage, while cgroup current includes native regions, cache, kernel, and possibly other processes.

### Exercise 2 — Choosing the Right Tool

To find the maximum Java heap chosen by the JVM when running a pod, what should you inspect?

**Answer:** `Runtime.getRuntime().maxMemory()` or `MemoryMXBean.heap.max` from **that process itself**, cross-checked with `-XX:+PrintFlagsFinal`/startup flags. Do not infer from Kubernetes `requests.memory`.

### Exercise 3 — Container Limited to 512 MiB

Is using `-Xmx500m` guaranteed safe?

**Answer:** No. The JVM also uses native/non-heap/threads/GC, file cache, and kernel charges. Measure peaks and leave headroom; there is no single fixed optimal ratio.

### Exercise 4 — Percentage vs. Absolute

Same image, `MaxRAMPercentage=50`, increasing container limit from 512 MiB to 1 GiB. Is max heap guaranteed fixed at 256 MiB?

**Answer:** No. If the JVM detects the limit and uses percentage ergonomics, maximum heap can generally grow. With explicit `-Xmx256m`, the heap ceiling does not automatically grow just from raising the limit.

### Exercise 5 — Cgroup `memory.max`

The file returns `536870912`. What is the limit in MiB?

**Answer:** 512 MiB because `536870912 / 1_048_576 = 512`.

### Exercise 6 — Cgroup `memory.high`

`memory.high=400 MiB`, `memory.max=512 MiB`. Which one is the hard limit?

**Answer:** `memory.max`. `high` is a reclaim/throttling threshold in the memory controller, not a hard cap like `max`.

### Exercise 7 — Swap

A container has `memory.current=400 MiB`, `memory.swap.current=100 MiB`. Can you call the JVM's RSS 500 MiB?

**Answer:** No. Cgroup memory and swap accounting differ from process RSS, and multiple processes/charges may be present. Define the exact metric being computed.

### Exercise 8 — File Cache

`heap.used` is unchanged, while `memory.stat.file` and `memory.current` both grow after the service reads many files. Can you conclude a Java heap leak?

**Answer:** No. File cache can raise cgroup usage. Continue tracking `anon`/native/heap trends and observe reclaim behavior.

### Exercise 9 — NMT

NMT reports `reserved=8 GiB`, `committed=350 MiB`. Has the JVM definitely occupied 8 GiB of physical RAM?

**Answer:** No. Reserved is virtual address space, not resident pages.

### Exercise 10 — Java Heap OOME

The JVM throws `OutOfMemoryError: Java heap space`, yet `memory.current` is only 55% of `memory.max`. Why?

**Answer:** `-Xmx` can be hit before the container runs out of RAM. Raising the container limit alone will not automatically raise the JVM's heap cap if `-Xmx` is fixed.

### Exercise 11 — `OOMKilled`

Kubernetes records `OOMKilled`, with no Java OOME stack trace. Is that absurd?

**Answer:** No. The kernel can kill the process when the cgroup runs out of memory before the JVM can throw/catch an exception. Inspect `memory.events`, peak/limit, and container reason.

### Exercise 12 — Direct Buffer

In `HeapDirectFootprintDemo`, does the 8 MiB direct buffer necessarily sit inside Java heap used?

**Answer:** No. Direct buffer data is off-heap memory; `BufferPoolMXBean` can report direct pool memory used. The Java wrapper object can still sit in the heap.

### Exercise 13 — Parent Cgroup

`memory.max=max` in the current cgroup. Can you conclude there is no hard limit anywhere?

**Answer:** No. Parent/ancestor cgroups or node RAM can still impose limits.

### Exercise 14 — Multiple JVMs

Two JVMs map shared pages; can summing their RSS double-count?

**Answer:** Yes. PSS helps apportion shared pages, while cgroup `memory.current` is a cgroup-level metric.

### Exercise 15 — Cgroup v1

On a system lacking `/sys/fs/cgroup/memory.max` yet having `memory.limit_in_bytes`, did Java ignore the memory limit?

**Answer:** Cannot conclude that. It may be cgroup v1; read the appropriate controller/path and JVM container logs.

### Exercise 16 — CI Test

Should you assert `memory.current == heap.used` on every runner to catch leaks?

**Answer:** No. They measure two different domains. Assert correctness, API invariants, and monitor trends/thresholds derived empirically on representative workloads.

### Exercise 17 — NMT Limitation

NMT misses growth coming from a third-party C library. Are OS metrics necessarily wrong?

**Answer:** No. NMT does not cover all third-party native allocations. Use OS tools or allocator profilers when needed.

### Exercise 18 — Increasing Limit at Runtime

Container limit increases, yet `Runtime.maxMemory()` of a running JVM stays unchanged. Is that a JVM bug?

**Answer:** Not necessarily. Maximum heap and ergonomics can be chosen at startup. Verify flags/version and consider restarting if the new policy needs a different heap cap.

## 24. Deployment and Operations Checklist

1. **Are you reading `-Xmx`, heap used, or container memory?** Label each number's scope clearly.
2. Recorded JDK vendor/build, GC, image digest, JVM arguments, and env flags?
3. Identified whether the host uses cgroup v1, v2, or another layout?
4. Read the process/cgroup's exact `memory.max`/`memory.limit_in_bytes`?
5. Checked ancestor limits, swap, and container policies?
6. Distinguished Kubernetes requests from hard limits?
7. Used `Runtime.maxMemory()`/`MemoryMXBean` to verify actual heap?
8. Understood `Runtime.freeMemory` is not container free RAM?
9. Distinguished heap used, committed, and max?
10. Checked that non-heap memory does not cover all native allocations?
11. Inspected direct buffers and native library footprint when needed?
12. Used `-XX:MaxRAMPercentage` or `-Xmx` under an explicit policy?
13. Avoided deprecated Fraction flags in new code/configs?
14. Left headroom for metaspace, JIT, stacks, GC, and page cache?
15. Checked `UseContainerSupport` and cgroup detection logs when in doubt?
16. Measured container current/peak/stat/events with matching scope and timestamps?
17. Avoided double-counting `heap`, NMT, RSS, and cgroup counters?
18. Analyzed `memory.stat.file`/`anon`/`kernel` when container current is high?
19. Read `memory.events.oom`/`oom_kill` by delta and proper hierarchy?
20. Distinguished Java OOME from cgroup `OOMKilled` and exit 137?
21. Enabled NMT at the right time and understood it excludes third-party libraries?
22. Read NMT committed separately from virtual reserved?
23. Looked at RSS/PSS/private rather than summing RSS across multiple JVMs?
24. Run the exact same app/JDK/workload when comparing memory limits and heap policies?
25. Measured startup, steady state, and peak under representative load?
26. Considered GC policy, virtual threads/platform threads, and native caches?
27. Kept image/JAR/JDK constant when benchmarking container limits?
28. Avoided unbounded OOM testing on shared production/CI runners?
29. Logged sufficient metadata to compare builds after JDK upgrades?
30. Established alert policies and restart/rollback procedures for memory pressure or OOM?
31. Avoided relying on a single snapshot while the JVM was idle?
32. Understood working-set dashboards do not automatically equal cgroup current or Java heap?

## 25. Summary

**JVM settings and container memory metrics must be cross-referenced, never conflated.** `-Xmx`/`MaxRAMPercentage` govern Java heap capacity; `MemoryMXBean` reports JVM heap/non-heap regions; `BufferPoolMXBean` helps track part of direct/mapped memory; HotSpot NMT breaks down part of internal memory. Meanwhile, Linux cgroup `memory.max`/`current`/`peak`/`stat`/`events` manage and record **cgroup memory**, which can include native memory, file cache, kernel charges, and multiple processes.

Java 10 marked an expansion in HotSpot's container resource detection, yet modern guidance must apply cgroup v1/v2 accurately for the environment, use currently supported percentage/absolute flags, modern NMT/JDK tools, and Kubernetes memory requests/limits in their true sense. **Low heap used does not guarantee the container has abundant memory; `-Xmx` lower than `memory.max` also does not guarantee avoiding `OOMKilled`.**

To operate on solid evidence: collect **JVM heap + non-heap/native + process RSS/PSS + cgroup limit/current/stat/events** during the same load phase, understand metric scopes and overlaps, distinguish Java OOME from kernel OOM, and only then choose heap policies, memory limits, and alert thresholds. The Java 17+ examples show how to print these values side by side without asserting a false "memory equality".

### Still-Applicable Official References

- [Oracle Java SE 21 — The java Command: `MaxRAMPercentage`, `InitialRAMPercentage`, `UseContainerSupport`, `NativeMemoryTracking`](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html)
- [Oracle Java SE 17 — `Runtime`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html)
- [Oracle Java SE 17 — `MemoryMXBean`](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryMXBean.html)
- [Oracle Java SE 21 — `BufferPoolMXBean`](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/BufferPoolMXBean.html)
- [Oracle Java SE 21 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html)
- [Linux Kernel — Control Group v2 Memory Controller](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html)
- [Docker — Resource Constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [OpenJDK JDK-8146115 — Improve Docker container detection](https://bugs.openjdk.org/browse/JDK-8146115)
- [Oracle Java SE 21 — `jcmd` command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)