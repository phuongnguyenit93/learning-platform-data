# Distinguishing Host Memory, Container Limits, and Java Heap in Java 10+ Applications

## 1. Three Different Numbers, Three Different Questions

When deploying a Java application into Docker or Kubernetes, it is common to see numbers like:

- The Linux host has **16 GiB RAM**.
- The container is configured with **memory limit = 1 GiB**.
- The JVM is configured with **`-Xmx640m`**.

These three numbers are **not three ways of measuring the same memory region**:

1. **Host physical memory:** the total physical RAM of the machine running the workload; it is shared among the operating system, multiple containers, and other processes.
2. **Container memory limit:** the limit enforced by **Linux cgroups** on a group of processes, which typically includes memory that can be charged for the Java heap, native memory, file cache, and other components.
3. **Java heap:** the region managed by the JVM to allocate most Java objects and arrays; its **maximum** is usually controlled by `-Xmx` or computed by the JVM through ergonomic options such as `-XX:MaxRAMPercentage`.

**Example:**

```text
Host RAM = 16 GiB
+-------------------------------------------------------------+
| Operating system, kernel, processes, and other containers   |
|                                                             |
|       Container (memory limit = 1 GiB)                      |
|       +-----------------------------------------------+     |
|       | Java process:                                 |     |
|       |   Max Java heap = 640 MiB (-Xmx640m)          |     |
|       |   Metaspace, code cache, thread stacks        |     |
|       |   Native libraries, direct buffers, GC...     |     |
|       |                                               |     |
|       | Other items in cgroup: cache, kernel,         |     |
|       | sidecar processes / charged components        |     |
|       +-----------------------------------------------+     |
+-------------------------------------------------------------+
```

**Do not infer that the JVM is allowed to use the full 16 GiB just because the host has 16 GiB.** If the cgroup hard limit is only 1 GiB, it can trigger reclaim or an OOM-kill when usage within the cgroup scope exceeds the limit according to kernel conditions.

**Also do not infer that `-Xmx640m` is the "RAM limit of the JVM".** It limits the **Java heap**, but the JVM also allocates many types of memory outside the heap.

> Rule of thumb: **Host RAM ≠ cgroup memory limit ≠ Java heap max ≠ Java heap used ≠ process RSS**.

This is the core knowledge of the **Container Memory** topic in the Java 10 module. Java 10 introduced default HotSpot container awareness on supported platforms; the guidance here focuses on APIs and mechanisms that **remain valid in modern JDKs**. **cgroup v2** support arrived in JDKs newer than Java 10, so you must verify the actual runtime version.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish host RAM, cgroup limit, JVM heap max, and memory currently in use.
2. Explain why `-Xmx` is not the memory limit of the entire container.
3. Name the memory regions outside the Java heap that can increase a process's RAM footprint.
4. Read the concepts `reserved`, `committed`, `used`, `free`, and `max`.
5. Understand HotSpot `-XX:+UseContainerSupport` in supported Linux environments.
6. Distinguish `-Xmx`, `-Xms`, `-XX:MaxRAMPercentage`, and `-XX:MaxRAM`.
7. Know the difference between cgroups v1 and v2; read `memory.max`/`memory.current`/`memory.events` in the appropriate environment.
8. Recognize the hierarchical nature of cgroups: a limit on a parent can also constrain a child.
9. Understand that Kubernetes `memory request` and `memory limit` are not the same.
10. Distinguish `java.lang.OutOfMemoryError` thrown by the JVM from container **OOMKilled** by the operating system.
11. Understand why the operating system can kill the JVM even when the heap has not reached `-Xmx`.
12. Use `Runtime`, `MemoryMXBean`, and JVM tools to inspect heap memory.
13. Use `-XshowSettings:vm`, `-XshowSettings:system`, and `-Xlog:os+container=trace` depending on the platform.
14. Use `jcmd VM.native_memory` when Native Memory Tracking is enabled.
15. Design a memory budget with headroom for native/non-heap, page cache, and burst loads.
16. Test a standalone Java 17+ example without needing Docker on a local machine.
17. Know the limitations of RSS, NMT, heap usage, and cgroup usage measurements.
18. Have an investigation checklist for container memory incidents instead of blindly increasing `-Xmx`.

## 3. What Is Host Memory?

**Host RAM** is the physical resource that the operating system can manage for all workloads on a node. When inspecting server metrics:

```bash
free -h
cat /proc/meminfo
```

on Linux, you observe the operating system's view of memory. These numbers **do not by themselves prove** how much RAM a specific container is allowed to consume.

If a node has 16 GiB and is running 10 containers, a single container is not automatically allowed to use up to 16 GiB. Other containers, the operating system, kernel caches, and processes outside the container can all consume RAM.

### Why Can `free -h` Inside a Container Be Misleading?

In many environments, `/proc/meminfo` and tools that read it can still reflect **host-level memory** rather than the hard limit of the cgroup containing the process. A shell inside a container may display "16 GiB total" even when the container is limited to 1 GiB.

Therefore:

- To know **host RAM**: use node information or OS metrics.
- To know the **actual memory limit of the workload**: check the container/orchestrator and the corresponding cgroup.
- To know **Java heap max**: check JVM settings and `Runtime.getRuntime().maxMemory()`.
- To know **process resident footprint**: use RSS/PSS from OS metrics; do not use `Runtime.maxMemory()` as a substitute.

### Not Every Host Has a Guaranteed Amount of RAM "Available for the Container"

The kernel also manages reclaim, swap, huge pages, memory pressure, and cgroup priorities. A cgroup limit is a resource ceiling; it **does not guarantee** that the exact amount of RAM is physically free on the host at all times. A node under memory pressure can affect latency, reclaim, and OOM policy even when the container has not exhausted its own quota.

## 4. A Container Limit Is Actually a Cgroup Limit

On Linux, **cgroups** group processes into a hierarchy, enabling resource limiting and accounting. Docker and Kubernetes use this mechanism to enforce policies on containers and workloads.

The **container memory limit** is usually not a value the JVM sets itself. It is a limit written by the platform into the files or configuration of the cgroup **memory controller**.

### With cgroup v2

Key interfaces:

| File | Meaning |
| --- | --- |
| `memory.max` | Hard limit of the memory controller; `max` means no hard limit is set at that cgroup |
| `memory.current` | Total memory currently charged to the cgroup **and its descendants** |
| `memory.peak` | Peak memory usage recorded; reset capability/scope depends on the interface |
| `memory.high` | Threshold that triggers reclaim/throttling; **not an OOM-kill hard limit by itself** |
| `memory.events` | Memory pressure event counters, `high`, `max`, `oom`, `oom_kill`, etc. |
| `memory.events.local` | Event counters local to the current cgroup |
| `memory.stat` | Breakdown of charged memory, such as `anon`, `file`, `kernel` |
| `memory.swap.current` / `memory.swap.max` | Swap tracking and limits via a separate mechanism |

According to Linux kernel documentation, `memory.max` is the **hard memory limit**. When memory usage reaches the threshold and cannot be reduced via reclaim under kernel conditions, the cgroup **OOM killer** may be invoked.

### `memory.max` Is in Bytes, Not MiB

For example, if the file contains:

```text
1073741824
```

this is `1,073,741,824` bytes = **1 GiB = 1,024 MiB**, not 1,073,741,824 MB.

If it contains:

```text
max
```

then **that** cgroup has no hard limit set; however, an **ancestor cgroup** may still have a limit, and the host still has physical limits. Do not interpret `max` as "infinite actual RAM".

### With cgroup v1

Paths commonly seen in the corresponding mount layout:

```text
memory.limit_in_bytes
memory.usage_in_bytes
memory.failcnt
memory.stat
```

However, mount paths and hierarchy layouts vary by distro/runtime. Do not hardcode the assumption that every modern Linux system has a file at `/sys/fs/cgroup/memory/memory.limit_in_bytes`: cgroup v2 has a different interface, and a container's mount namespace may differ.

**Keep knowledge current:** cgroup v1 may still exist in some environments, but v1 instructions should not be treated as the default configuration of modern Linux. This lesson uses v2 for the primary explanation and mentions v1 so you can read running systems accurately.

## 5. Cgroups Are Hierarchical, Not a Single "Container" Label

A cgroup tree can look like this:

```text
Parent workload / slice        memory.max = 2 GiB
   |
   +-- Pod or service group    memory.max = 1 GiB
          |
          +-- Java container   memory.max = max
          |
          +-- Helper process/container (if under the same parent)
```

If a child sets `memory.max=max`, it **does not have the right to bypass the 1 GiB limit** on the parent. The Linux kernel enforces limits and accounting **hierarchically**, so the effective memory budget can be smaller than the number you read at the current cgroup node.

You need to distinguish **three scopes**:

1. **JVM process:** a single process with its own heap/native/thread stacks and mappings.
2. **Container cgroup:** may contain one or more processes; accounting is not limited to the Java process.
3. **Parent cgroup / Pod / service:** may impose shared constraints depending on how the runtime/orchestrator is configured.

**The Pod cgroup and container cgroup do not always coincide.** To explain a memory event accurately, you must inspect the **actual cgroup of the JVM PID**, ancestor limits, and event counters on the exact branch.

### Why Does This Affect Choosing `-Xmx`?

Suppose the JVM observes one limit, but a parent has a lower cap or another process consumes significant memory; the effective budget for the heap can still be smaller than expected. Container awareness helps the JVM read supported limits—it is **not a license to exceed hierarchical constraints, host RAM, or other processes**.

## 6. Java Heap: Only Part of JVM Memory

The Java heap is the runtime region where most Java instances and arrays are allocated. The JVM can manage it with garbage collectors such as G1, ZGC, or Parallel GC depending on configuration.

```bash
java -Xms128m -Xmx640m -jar app.jar
```

In this example command:

- `-Xms128m`: configures the **initial Java heap size** to approximately 128 MiB in JVM units.
- `-Xmx640m`: sets the **maximum Java heap size** at 640 MiB.
- **Neither flag sets a hard limit for the entire process**, and certainly not the container cgroup limit.
- Metaspace, JIT code cache, thread stacks, and direct/native buffers still exist outside the heap scope bounded by `-Xmx`.

`-Xmx` also does not mean the JVM **immediately uses 640 MiB of physical RAM**. The JVM can reserve address space, commit needed regions, and touch physical pages according to collector/flag behavior.

### What Does the Java Heap Include?

For example:

- Objects created with `new`.
- Most Java arrays such as `byte[]`.
- Many objects from collections, domain models, and JSON parsers.
- Certain backing objects and intermediate structures allocated on the heap by libraries.

Be careful with objects that represent **off-heap memory**: the Java object of `ByteBuffer.allocateDirect(...)` itself may have metadata on the heap, but the direct byte region it manages belongs to **native/direct memory**.

### Java Heap Is Not All "Java Memory"

A Java application can be OOM-killed by the container while heap usage is low if:

- There are many threads and stack allocations.
- JIT code cache/metaspace grows.
- JNI or native libraries use a lot of memory.
- Direct buffers or memory-mapped files create memory pressure.
- File/page cache, kernel memory, or another process in the cgroup consumes resources alongside it.

Therefore, looking only at heap usage in a dashboard is **not enough** to conclude that the entire container still has plenty of RAM.

## 7. How Do Reserved, Committed, Used, Free, and Max Differ?

Terms frequently seen in JVM metrics:

| Term | Interpretation |
| --- | --- |
| **Reserved** | A range of **virtual address space** set aside by the JVM for a region; not all of it uses physical RAM |
| **Committed** | The portion of a memory region backed by a JVM/OS commitment, capable of being backed on access; not synonymous with all being private RSS |
| **Used** | The amount currently reported as used in the corresponding JVM region; for the heap, this may still include uncollected garbage objects |
| **Free within committed heap** | Free space according to JVM accounting within the currently committed heap; not free host RAM |
| **Max heap** | Upper bound on the heap that the JVM will try to respect; not cgroup `memory.current` |
| **RSS (resident set size)** | Memory pages of the process currently resident according to the OS; may include shared mappings and cannot simply be added directly to certain other metrics |
| **Cgroup memory.current** | Total memory **charged** to the cgroup by the Linux memory controller, including components outside a single JVM |
| **Host available memory** | OS metric of allocation headroom on the host, not the cgroup budget |

### Example of Heap Reporting

Suppose at a given moment:

```text
-Xmx (max)         640 MiB
Heap committed     256 MiB
Heap used          170 MiB
Heap free ~         86 MiB (within committed)
```

You cannot conclude from this that "the container is only using 170 MiB". RSS also includes committed heap pages that have been touched, metaspace, stacks, JIT, and direct buffers; the cgroup may also charge page cache and other processes.

**Distinguish the subtractions:**

- `committed - used` is the free heap space under current accounting, when both values come from the same source/definition.
- `max - used` is not the remaining physical RAM of the container.
- `container limit - memory.current` indicates **instantaneous headroom** under cgroup accounting (ignoring dynamic changes, reclaim, and throttling); it does not mean there is free heap available to allocate arbitrarily.

## 8. What Types of Memory Exist Outside the Java Heap?

| Item | Example / explanation | Directly bounded by `-Xmx`? |
| --- | --- | --- |
| **Metaspace** | Class metadata, methods, classloaders | **No** |
| **Code cache** | Machine code generated by JIT | **No** |
| **Thread stacks** | Stacks of platform threads | **No** |
| **GC/native VM structures** | Structures supporting the collector/JVM runtime | **No** |
| **Direct/native buffers** | `ByteBuffer.allocateDirect`, networking buffers | **No** |
| **JNI and native libraries** | `malloc` outside the heap, C/C++ libraries | **No** |
| **Memory-mapped files** | File-backed mappings with resident pages | **No** |
| **Page cache / tmpfs** | Cached file pages, certain file data in the memory controller | **No** |
| **Kernel memory** | Page tables, kernel stacks, slab, socket buffers under cgroup accounting | **No** |
| **Other processes in the same cgroup** | Helper processes, workers depending on packaging | **No** |

**Some categories have their own limits**, such as `-XX:MaxMetaspaceSize` or `-XX:MaxDirectMemorySize`, but setting those flags does **not** suddenly cap the entire process at `-Xmx`, nor should you configure them randomly just to avoid OOM.

### `MemoryMXBean` Non-Heap Is Not All Native Memory

`ManagementFactory.getMemoryMXBean().getNonHeapMemoryUsage()` only reports **non-heap memory managed/monitored by the JVM through this interface**. It is not an "absolute sum of every byte outside the heap", and it does not include all native library allocations, page cache, or memory of other processes.

Therefore:

```text
Heap usage + Non-heap MemoryMXBean usage
             ≠ guaranteed process RSS
             ≠ cgroup memory.current
```

This is why **multiple layers of metrics** are needed when investigating memory.

## 9. A Hypothetical Budget: 16 GiB Host, 1 GiB Cgroup, 640 MiB Heap

Suppose a workload has:

| Item | Hypothetical size |
| --- | ---: |
| Host physical memory | 16,384 MiB |
| Container hard limit | 1,024 MiB |
| Maximum Java heap (`-Xmx`) | 640 MiB |
| JVM non-heap/native consumption at hypothetical peak | 220 MiB |
| Other cgroup charges at hypothetical peak | 80 MiB |
| **Total accounted in model** | **940 MiB** |
| **Margin against hard limit** | **84 MiB** |

Calculation:

```text
1,024 MiB (container memory limit)
- 640 MiB (hypothetical maximum used heap)
- 220 MiB (JVM memory outside heap, hypothetical)
-  80 MiB (other cgroup charges, hypothetical)
=  84 MiB headroom
```

**This is a design illustration**, not a measurement on Docker/Kubernetes; the items must be **non-overlapping** in the model. Do not take an RSS value that already includes the heap and add `-Xmx` to it, because that will **double-count**.

If the maximum heap is increased to **960 MiB** while keeping the other items:

```text
960 + 220 + 80 = 1,260 MiB > 1,024 MiB
```

The model becomes **over-budget when all items peak together**, even though a 960 MiB heap is still **smaller than** the 16 GiB host RAM.

**Do not claim that a 640 MiB heap is always safe for a 1 GiB container.** An 84 MiB headroom can be too small if JIT, direct buffers, thread stacks, or cache spike. A real budget must be based on **measured workload peak/percentiles** plus a margin for spikes.

### A Non-Obvious Consequence

A procedure that only looks at host memory might suggest `-Xmx8g` because the machine has 16 GiB. Inside a 1 GiB container, that is dangerous sizing even if the JVM manages to start: actually using heap anywhere near 8 GiB will collide with the cgroup cap.

Conversely, a heap with `-Xmx640m` does not mean the JVM is guaranteed to be able to use 640 MiB: other items can consume the budget first.

## 10. Why Java 10 Matters: HotSpot Container Awareness

Before the JVM had proper container awareness, **ergonomic defaults** for heap size and processor count could be based on host resources instead of container limits.

**Java 10** introduced HotSpot support for detecting Docker/cgroup resource constraints on supported platforms. The mechanism is enabled by default where appropriate via the flag:

```text
-XX:+UseContainerSupport
```

The **JDK 26** launcher documentation describes `UseContainerSupport` for **Linux**, enabled by default in supported environments; disable it with:

```text
-XX:-UseContainerSupport
```

**Do not use the disable flag as a fix for container memory issues.** If you turn it off, the JVM may use host resources as the basis for ergonomic sizing and risk choosing heap/GC threads unsuitable for the cgroup.

### Cgroup v1 vs. v2 Is a Separate Issue from "Java 10 Is Already Container-Aware"

Java 10's initial support focused on the cgroup interface available at that time. **Cgroup v2** was introduced into mainline HotSpot in **JDK 15**, and then backported to other maintained JDK lines. You must not assume that **original JDK 10** fully understands cgroup v2 on modern Linux.

Therefore, in real operational environments:

1. Check the **JDK release, update, and vendor build**.
2. Check whether cgroup v1 or v2 is in use.
3. Verify whether the JVM recognizes the memory controller properly.
4. Read container detection logs or launcher settings.
5. Observe actual memory limits and max heap before tuning.

Even under the same "Java 11" tag, older and newer update builds can have different cgroup support capabilities. Do not rely solely on a feature version number to infer full container detection support.

## 11. `-Xmx` vs. `-XX:MaxRAMPercentage`

There are two common ways to set maximum heap:

### Approach A — Set an Absolute Size

```bash
java -Xms128m -Xmx640m -jar app.jar
```

Pros: clear max heap contract, easy to predict and audit. Cons: when running the same image across containers with different limits, the 640 MiB cap does not scale automatically.

### Approach B — Use a Percentage of the Memory Basis Used by the JVM

```bash
java -XX:MaxRAMPercentage=60.0 -jar app.jar
```

On **container-aware Linux HotSpot**, if the JVM accurately detects a ~1 GiB container limit, the percentage-based target will usually be near **60% of the memory basis** (around 614.4 MiB before ergonomic adjustments). The final result can differ due to rounding, compressed references, GC, small sizes, other flags, or JVM limits.

**Do not claim that `MaxRAMPercentage=60.0` always yields an exact heap of 614,400,000 bytes.** The percentage affects the **ergonomics process that determines max heap**, not an independent cgroup hard limit or total RSS.

### Quick Comparison

| Characteristic | `-Xmx640m` | `-XX:MaxRAMPercentage=60.0` |
| --- | --- | --- |
| Unit | Byte/memory size | Percentage of the JVM's memory basis |
| Suitable for | Fixed-size containers, explicit configuration | Images reused across multiple memory limits |
| Adapts when container limit changes at JVM startup? | No | Possibly, if detection and ergonomics support it |
| Automatically guarantees avoiding OOMKilled? | No | No |
| Counts native memory toward heap limit? | No | No |
| Need to verify actual max heap value? | Yes | **Even more necessary** |

If both `-Xmx` and a max percentage are configured simultaneously, **`-Xmx` is the explicit maximum heap setting**; do not expect the two flags to create two cumulative "memory fences". Avoid overlapping configurations without a clear reason.

### `-XX:MaxRAM` Is Not a Container Limit

`-XX:MaxRAM` can alter the **memory basis value the JVM uses for heap ergonomics**. It does not rewrite `memory.max` and does not create a kernel-level hard memory limit. If the cgroup is actually capped at 1 GiB, passing a larger `MaxRAM` does not raise the cgroup limit.

## 12. `-Xms` and Committed Heap: Do Not Confuse Initial with Maximum

`-Xms` adjusts the initial heap size; `-Xmx` adjusts the upper bound of the heap.

Example:

```bash
java -Xms128m -Xmx640m -jar app.jar
```

The JVM can expand or adjust committed heap according to the collector and workload. Distinguish:

- **Initial heap / reserved virtual address space**.
- **Current committed heap**.
- **Heap used** (including uncollected garbage).
- **Physical resident pages** of the process.

Certain GCs and flags (such as `-XX:+AlwaysPreTouch` on HotSpot) can cause many pages to be touched early, affecting RSS/startup. Thus, you cannot claim "`-Xms640m -Xmx640m` is just a declaration and has zero impact on real resources".

**Do not automatically set `-Xms=-Xmx` solely because you are running in a container.** That configuration has trade-offs in startup, commit, resident memory, and GC ergonomics. Measure against product goals.

## 13. Metrics from `Runtime.getRuntime()`

Java provides built-in APIs:

```java
Runtime r = Runtime.getRuntime();

long maxHeap = r.maxMemory();
long currentTotal = r.totalMemory();
long freeWithinCurrentTotal = r.freeMemory();

long usedEstimate = currentTotal - freeWithinCurrentTotal;
```

Per the API semantics:

- `maxMemory()`: upper bound on the Java heap that the JVM will attempt to use; on some JVMs it may be `Long.MAX_VALUE` if there is no inherent limit.
- `totalMemory()`: total memory currently reported in the JVM heap (typically corresponding to committed heap in JVM terms).
- `freeMemory()`: free memory **within the currently available heap** as defined by the JVM.
- `totalMemory()-freeMemory()`: API-level estimate of heap memory in use.
- `maxMemory()` is **not** host RAM, cgroup limit, RSS, total process memory, or remaining memory.

**Common mistake:**

```java
// Semantically wrong:
long containerFree = Runtime.getRuntime().maxMemory()
                   - Runtime.getRuntime().freeMemory();
```

This subtraction does not measure remaining container RAM. It also mixes **maximum heap** with **free memory within the current total heap**, so it is not even the true "heap used" number.

To estimate heap used via `Runtime`, use `totalMemory() - freeMemory()` at the same point in time; and still understand that it is not process RSS.

## 14. `MemoryMXBean`: Heap Used, Committed, and Max

Standard API:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

MemoryUsage heap =
        ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

System.out.println(heap.getUsed());
System.out.println(heap.getCommitted());
System.out.println(heap.getMax());
```

`MemoryUsage` distinguishes:

- `getInit()`: initial size, or `-1` if undefined.
- `getUsed()`: amount currently in use according to memory pool accounting.
- `getCommitted()`: amount the JVM has committed for the memory pool.
- `getMax()`: upper limit, or `-1` if undefined.

**Heap used may include dead objects that GC has not yet reclaimed.** Do not use a single heap used snapshot to conclude how many objects are still reachable or that a leak exists.

Another API:

```java
MemoryUsage nonHeap =
        ManagementFactory.getMemoryMXBean().getNonHeapMemoryUsage();
```

`nonHeap` is useful for JVM-managed non-heap pools, but it is **not** the sum of all native allocations, and does not replace NMT or cgroup metrics.

### Why Do Java APIs Not Automatically Report the Container's Hard Limit?

`Runtime.maxMemory()` and `MemoryMXBean.getHeapMemoryUsage()` are designed for the **heap**, and do not provide a standard Java SE API with a contract to "return the exact `memory.max` of the cgroup containing this PID, accounting for ancestors, swap, and the orchestrator".

Therefore, container diagnostics must combine:

- JVM APIs → **heap behavior**.
- HotSpot diagnostics → **JVM internal/native allocation**.
- Linux cgroup metrics → **hard limit and usage within cgroup scope**.
- Orchestrator/container status → **declared memory limit, OOMKilled, restarts/events**.

## 15. Inspecting Values the JVM Uses at Startup

On a supported runtime, run:

```bash
java -XshowSettings:vm -version
```

The launcher can print the estimated **Max. Heap Size** and runtime information. This is information reported by the **running JVM**, not a number you guess as 25% of host RAM.

To inspect operating system/container metrics when supported by the platform:

```bash
java -XshowSettings:system -version
```

A Linux JVM with cgroup support can show the provider and effective memory limit/processor counts. However, on some platforms (for example, **Windows JDK 24 in the lab**), the command may report:

```text
Operating System Metrics:
    No metrics available for this platform
```

**That does not contradict heap data**: `-XshowSettings:system` is a platform/provider-dependent diagnostic, not a contract to always provide cgroup metrics on every OS.

### Viewing Detailed Container Detection with HotSpot Logging

On **Linux HotSpot supporting the tag**:

```bash
java -Xlog:os+container=trace -version
```

The log can display the cgroup version, controller, limit, and how the VM detects resources. Enable `trace` primarily for diagnostics because the output can be verbose.

**Do not test and assume the flag always works on Windows:** JDK 26 documentation states `UseContainerSupport` applies only to Linux. In a Windows JDK 24 test environment, `-XX:+UseContainerSupport` is unrecognized. Check the JVM/platform before using optional flags.

### Viewing Final Flags

```bash
java -XX:+PrintFlagsFinal -version
```

Look for `MaxHeapSize`, `InitialHeapSize`, `MaxRAMPercentage`, and `UseContainerSupport` **when the corresponding runtime has those flags**. These values are one piece of evidence for understanding JVM ergonomics, but do not replace cgroup `memory.current` or process RSS measurements.

## 16. Checking Linux cgroup v2 from Inside a Container

On systems where cgroup paths are mounted at `/sys/fs/cgroup` in a direct layout:

```bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
```

**Do not assume every container has this exact path.** In some runtimes, the process lives in a child cgroup or a different mount namespace, or you need to read `/proc/self/cgroup` and `/proc/self/mountinfo` to determine the corresponding path.

```bash
cat /proc/self/cgroup
cat /proc/self/mountinfo
```

To measure the **exact cgroup containing the JVM process**, do not read metrics from a shell belonging to a different cgroup if the system has moved processes or nested additional groups. Verify the exact PID/cgroup and ancestor constraints.

### Briefly Reading an Example

```text
memory.max       = 1073741824 bytes (1 GiB)
memory.current   = 734003200 bytes (700 MiB)
```

The remaining margin by subtraction at that exact moment is:

```text
1,024 MiB - 700 MiB = 324 MiB
```

This is **not** "324 MiB of heap still available to use". The JVM still needs native memory, the OS performs reclaim, memory items fluctuate continuously, and the cgroup hierarchy may enforce limits at a parent.

### What Does `memory.events` Show?

A file may contain counters:

```text
low 0
high 0
max 12
oom 3
oom_kill 1
```

The values above are a **simulated example**, not measurements from the learner's machine:

- `high`: number of times the cgroup was throttled/reclaimed due to exceeding `memory.high`.
- `max`: number of times the cgroup hit its hard boundary and had to attempt reclaim.
- `oom`: number of times the cgroup entered an OOM condition as defined by the kernel.
- `oom_kill`: number of processes within the cgroup scope killed by the OOM killer.

**Do not use `oom_kill` alone to immediately identify which JVM was killed** if the cgroup contains multiple processes/children. Combine timestamps, logs, and container status. `memory.events` usually reports **hierarchical** counters, while `memory.events.local` reflects the local cgroup.

## 17. Docker: Memory Limit Is a Runtime Constraint, Not `-Xmx`'s

A Linux test environment example (requires Docker and the corresponding JDK image):

```bash
docker run --rm --memory=1024m eclipse-temurin:21-jdk \
    java -XshowSettings:vm -XshowSettings:system -version
```

Here:

- `--memory=1024m` is enforced on the container by **Docker** using kernel mechanisms.
- The `-XshowSettings` options ask **the JVM to report what it detects**.
- Modern JVMs on Linux can use that hard limit as the basis for heap ergonomics.
- The Max Heap Size value is **not necessarily equal to 1,024 MiB**; `-Xmx`/ergonomics still bounds the Java heap separately.
- If the container runs inside a system with a different limit on a parent cgroup, check the effective limit as well.

### When You Need to Specify a Clear Heap Budget

```bash
docker run --rm --memory=1024m eclipse-temurin:21-jdk \
    java -Xms128m -Xmx640m -XshowSettings:vm -version
```

This example does not require building an application JAR, because `-version` starts the VM enough to inspect settings. For a real application, JVM options go **before `-jar app.jar`**.

**Do not treat the Docker example as a RAM measurement verified on the current machine:** these commands illustrate how to proceed in a Linux container environment. The QA code for this lesson was run with a standalone JVM on Windows, without pretending to have verified the Docker runtime here.

### Is `docker stats` Equivalent to `memory.current`?

Not necessarily. `docker stats` presents metrics according to the Docker/cgroup version and may apply display rules that subtract certain types of cache. Use `docker stats`, raw cgroup files, and process/heap metrics together rather than forcing these numbers to match.

## 18. Kubernetes: Requests Differ from Limits

Example memory manifest:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: memory-example
spec:
  containers:
    - name: app
      image: eclipse-temurin:21-jdk
      command: ["java", "-Xms128m", "-Xmx640m", "-version"]
      resources:
        requests:
          memory: "512Mi"
        limits:
          memory: "1Gi"
```

**Meaning:**

- `requests.memory = 512Mi`: value used by the scheduler when placing workloads, affecting resource/QoS policy; **not Java heap** and **not a hard memory limit**.
- `limits.memory = 1Gi`: memory limit enforced by the runtime/kernel on the container via the active mechanism.
- `-Xmx640m`: Java heap upper bound, **not total memory limit**.
- `-Xms128m`: initial heap size according to the JVM.
- The `eclipse-temurin:21-jdk` image is a Linux JDK example, not necessarily the runtime version used for QA on Windows.

Kubernetes has multiple scopes: container, Pod, node, Quality of Service, and eviction policy. **OOMKilled** due to a container exceeding its memory limit is not the same event as **Pod eviction** due to node resource pressure; always read the actual termination reason.

### Investigating a Killed Pod

```bash
kubectl describe pod memory-example
kubectl get pod memory-example -o jsonpath='{.status.containerStatuses[*].lastState.terminated.reason}'
```

These commands inspect Pod status/events. **Do not infer from "exit code 137" alone** that exceeding the cgroup memory limit is the sole cause: 137 typically indicates the process received `SIGKILL`, which can also come from other sources. Check the `OOMKilled` reason, `memory.events`/node logs, and restart context.

## 19. Standalone, Deterministic Java 17+ Example: Model + Real JVM Inspection

Create the file **`ContainerMemoryBoundariesDemo.java`**:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

public final class ContainerMemoryBoundariesDemo {
    private static final long MIB = 1024L * 1024L;

    record Budget(long hostMiB, long containerLimitMiB,
                  long maxHeapMiB, long otherJvmMiB,
                  long otherChargesMiB) {
        Budget {
            if (hostMiB <= 0 || containerLimitMiB <= 0
                    || maxHeapMiB < 0 || otherJvmMiB < 0
                    || otherChargesMiB < 0) {
                throw new IllegalArgumentException("invalid budget");
            }
        }

        long totalChargedMiB() {
            return Math.addExact(
                    Math.addExact(maxHeapMiB, otherJvmMiB),
                    otherChargesMiB);
        }

        long headroomMiB() {
            return containerLimitMiB - totalChargedMiB();
        }

        boolean fits() {
            return totalChargedMiB() <= containerLimitMiB;
        }
    }

    public static void main(String[] args) {
        // Illustrative model, NOT a real host/container measurement.
        Budget sample = new Budget(16_384, 1_024, 640, 220, 80);
        Budget tooLarge = new Budget(16_384, 1_024, 960, 220, 80);

        System.out.println("modelHostMiB=" + sample.hostMiB());
        System.out.println("modelContainerLimitMiB="
                + sample.containerLimitMiB());
        System.out.println("modelMaxHeapMiB=" + sample.maxHeapMiB());
        System.out.println("modelOtherJvmMiB=" + sample.otherJvmMiB());
        System.out.println("modelOtherChargesMiB="
                + sample.otherChargesMiB());
        System.out.println("modelTotalChargedMiB="
                + sample.totalChargedMiB());
        System.out.println("modelHeadroomMiB=" + sample.headroomMiB());
        System.out.println("modelWithinLimit=" + sample.fits());
        System.out.println("oversizedHeapWithinLimit=" + tooLarge.fits());
        System.out.println("heapIsNotContainerLimit="
                + (sample.maxHeapMiB() != sample.containerLimitMiB()));

        Runtime runtime = Runtime.getRuntime();
        long maxHeap = runtime.maxMemory();
        long committed = runtime.totalMemory();
        long usedEstimate = committed - runtime.freeMemory();

        MemoryUsage heap =
                ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
        MemoryUsage nonHeap =
                ManagementFactory.getMemoryMXBean().getNonHeapMemoryUsage();

        System.out.println("runtimeMaxHeapPositive=" + (maxHeap > 0));
        System.out.println("runtimeHeapWithin128MiB="
                + (maxHeap <= 128 * MIB));
        System.out.println("runtimeCommittedWithinMax="
                + (committed <= maxHeap));
        System.out.println("runtimeUsedWithinCommitted="
                + (0 <= usedEstimate && usedEstimate <= committed));
        System.out.println("mxbeanHeapUsedWithinCommitted="
                + (heap.getUsed() >= 0
                && heap.getUsed() <= heap.getCommitted()));
        System.out.println("mxbeanNonHeapUsedWithinCommitted="
                + (nonHeap.getUsed() >= 0
                && nonHeap.getUsed() <= nonHeap.getCommitted()));
    }
}
```

Compile and run on JDK 17+:

```bash
javac --release 17 -encoding UTF-8 ContainerMemoryBoundariesDemo.java
java -Xms32m -Xmx128m ContainerMemoryBoundariesDemo
```

**Expected exact stdout verified on the lab HotSpot/JDK:**

```text
modelHostMiB=16384
modelContainerLimitMiB=1024
modelMaxHeapMiB=640
modelOtherJvmMiB=220
modelOtherChargesMiB=80
modelTotalChargedMiB=940
modelHeadroomMiB=84
modelWithinLimit=true
oversizedHeapWithinLimit=false
heapIsNotContainerLimit=true
runtimeMaxHeapPositive=true
runtimeHeapWithin128MiB=true
runtimeCommittedWithinMax=true
runtimeUsedWithinCommitted=true
mxbeanHeapUsedWithinCommitted=true
mxbeanNonHeapUsedWithinCommitted=true
```

### The Two Groups of Numbers in the Example Have Completely Different Sources

**The `model...` group** is **hypothetical** data hardcoded by the program to illustrate allocation breakdown:

- Host = 16,384 MiB.
- Container limit = 1,024 MiB.
- Heap cap = 640 MiB.
- Other JVM memory = 220 MiB.
- Other cgroup charges = 80 MiB.
- Total = 940 MiB; headroom = 84 MiB.
- If the heap cap changes to 960 MiB while the other items remain unchanged, it exceeds the budget.

This is **not** the result of reading real cgroup, host RAM, or container memory.

**The `runtime...`/`mxbean...` group** reads the actual APIs of the **running JVM**. The example prints only **boolean invariants** so it does not depend on committed heap numbers or machine-specific GC schedules. When run with `-Xmx128m`, `runtimeHeapWithin128MiB=true` was verified on HotSpot JDK 24. This exact heap cap check should not be treated as a guarantee across all JVM implementations if they interpret launcher flags differently.

### Why Not Print "containerLimitMiB" Using `Runtime`?

Because `Runtime.getRuntime().maxMemory()` only provides the **maximum Java heap**, not the cgroup's hard memory limit. Labeling `maxMemory` as the container limit produces **false** monitoring information.

When practicing on a Linux container, add the cgroup commands from section 16 to measure **cgroup `memory.max`/`memory.current`**, rather than redefining the `Runtime` API.

### Why Use `Math.addExact`?

To add `long` budget items and detect overflow instead of silently wrapping around. This is especially important when handling memory bytes on large systems. The model uses MiB for readability; JVM APIs return **bytes**, so units must be converted consistently before comparing.

## 20. Analyzing Each Output Line of the Program

1. `modelHostMiB=16384`: host has 16 GiB **in the simulated data**, not describing the actual test environment.
2. `modelContainerLimitMiB=1024`: cgroup is assumed to have a 1 GiB hard limit.
3. `modelMaxHeapMiB=640`: heap upper bound chosen in the budget.
4. `modelOtherJvmMiB=220`: hypothetical non-heap JVM memory.
5. `modelOtherChargesMiB=80`: other items charged to the cgroup, **non-overlapping** with the previous two.
6. `modelTotalChargedMiB=940`: 640 + 220 + 80.
7. `modelHeadroomMiB=84`: 1,024 - 940.
8. `modelWithinLimit=true`: the simulated budget does not exceed the limit.
9. `oversizedHeapWithinLimit=false`: changing heap to 960 MiB pushes the projected total over 1 GiB.
10. `heapIsNotContainerLimit=true`: 640 differs from 1,024, showing two distinct scopes.
11. `runtimeMaxHeapPositive=true`: the running JVM reports a positive max heap.
12. `runtimeHeapWithin128MiB=true`: the launcher bounded the heap with `-Xmx128m` on the test runtime.
13. `runtimeCommittedWithinMax=true`: currently reported heap memory does not exceed the upper bound.
14. `runtimeUsedWithinCommitted=true`: used amount computed from `Runtime` is within current committed.
15. `mxbeanHeapUsedWithinCommitted=true`: `MemoryMXBean` measurement shows heap used ≤ committed.
16. `mxbeanNonHeapUsedWithinCommitted=true`: `MemoryMXBean` measurement shows non-heap used ≤ committed.

Some invariants are **sample checks**, not definitions of full OS memory accounting. For example, `MemoryMXBean` non-heap may not know about all native buffers. Do not present these booleans as proof that a container can never be OOMKilled.

## 21. JVM `OutOfMemoryError` and Container `OOMKilled` Are Different

These are the two most commonly confused events.

### Case A — Java Heap Runs Out of Space

For example, the JVM has:

```text
-Xmx = 512 MiB
Container limit = 1 GiB
```

The application tries to retain more objects than the heap can allocate. If the collector cannot reclaim enough, the JVM may throw:

```text
java.lang.OutOfMemoryError: Java heap space
```

This can happen **even when cgroup `memory.current` has not reached 1 GiB**.

- Exception reported by the JVM/Java memory subsystem.
- An `OutOfMemoryError` stack trace may be visible.
- `-XX:+HeapDumpOnOutOfMemoryError` can help capture a heap dump **if there are sufficient permissions/memory/disk** and proper configuration.
- The container may keep running or the application may stop depending on how the error is handled.

**Do not say every `OutOfMemoryError` is heap space**: there are also `Direct buffer memory`, `Metaspace`, `unable to create native thread`, and other causes.

### Case B — Linux OOM-Kill Due to Cgroup Memory

Example:

```text
-Xmx = 640 MiB
Container hard limit = 1 GiB
Current heap used = 500 MiB
JVM + native + cache + other items grow sharply
```

When total memory charged to the cgroup reaches the limit and reclaim is insufficient, **the kernel may kill a process**. In Kubernetes, the commonly observed status is:

```text
Reason: OOMKilled
Exit Code: 137
```

This can occur **while the heap is still below `-Xmx`** because the killer checks **cgroup usage**, not the Java heap alone.

- The JVM can receive `SIGKILL` and **have no chance to throw/catch a Java exception**.
- `-XX:+HeapDumpOnOutOfMemoryError` does not guarantee producing a dump when the kernel kills the process.
- Information to inspect includes Pod/container terminated reason, cgroup `memory.events`, node logs, and cgroup memory graphs.
- `exit code 137` **alone is not enough** to conclude OOMKilled; check the reason, signal, and infrastructure events.

### Case C — Node Pressure or Pod Eviction

Kubernetes also has eviction when a node experiences memory pressure or under corresponding governance policies. This is **not necessarily** a cgroup OOM-kill of the process.

**Proper diagnosis means classifying the cause first**; increasing `-Xmx` in Case B can make the situation **worse**.

## 22. Why Is Heap Only at 50% Yet the Container Is Near Its Limit?

A realistic scenario:

```text
Container memory limit   1,024 MiB
Java heap maximum          640 MiB
Java heap used             330 MiB
Non-heap/JVM native        280 MiB
Direct buffers/native      170 MiB
File cache/kernel/etc      200 MiB
Modeled total              980 MiB
Headroom                    44 MiB
```

These numbers are **illustrative**, not a measurement. Note that categories must avoid overlap: direct buffers/native are separated here from the `Non-heap/JVM native` line to illustrate a **non-overlapping** budget.

Even though the heap is only using 330 MiB out of the 640 MiB allowance, the cgroup is already close to 1 GiB. Another burst of direct buffer allocations or page cache can push it over the limit.

**Do not fix this by simply increasing max heap.** First ask:

- Does the JVM have too many platform threads?
- Are there abnormally many direct buffers or native allocations?
- Does the application perform heavy file I/O or use `tmpfs`?
- Is there another process in the same cgroup?
- Is Metaspace/code cache growing, or is there a classloader leak?
- Does cgroup `memory.current` grow with traffic even when heap used stabilizes after GC?

### Be Careful When Adding Real Memory Metrics

**Do not add process RSS + Java heap used**: resident heap pages are already **included in RSS** in many cases. Likewise, do not add `memory.current + RSS`: process pages in the cgroup are already charged to `memory.current` by kernel accounting.

The mathematical budget above uses **mutually exclusive defined items**, not a recommendation to take five arbitrary charts and add them together.

## 23. Native Memory Tracking (NMT): When Is It Useful?

HotSpot supports **Native Memory Tracking** to observe many categories of native allocations **managed by the JVM**.

Enable at startup:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Then, from JDK tools with permission to attach to the process:

```bash
jcmd <pid> VM.native_memory summary
```

`<pid>` here is placeholder syntax to be replaced with the **actual PID**, not a command you can run verbatim. Depending on the container image, `jcmd` may not be present in a JRE-only runtime image; JDK tools and appropriate permissions are required.

How to inspect changes over time:

```bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
```

**Important limitations of NMT:**

- Tracks **JVM native allocations managed by the JVM**, not covering all native memory allocated by **third-party/JNI libraries** outside tracking scope.
- Not a direct substitute for process RSS or cgroup `memory.current`.
- Output shows `reserved` and `committed`; do not add up `reserved` numbers and call that physical RAM used.
- Incurs performance and memory overhead; enabling `summary`/`detail` in production should be weighed carefully.
- Cannot be turned on mid-flight for a running process if tracking was not enabled at startup.
- If the process is OOMKilled abruptly, the tool may not have time to attach; collect metrics proactively or reproduce in an environment with sufficient resources.

### A Practical Analysis Flow

If heap used after GC is stable while RSS/cgroup usage grows:

1. Check `NativeMemoryTracking=summary` if enabled.
2. Inspect `Thread`, `Class`/Metaspace, `Code`, `GC`, `Internal`, and other reported categories.
3. Cross-check thread count, native direct buffer pools, JNI allocations, and memory-mapped files.
4. Compare with `memory.stat` `anon/file/kernel` to distinguish cgroup file/cache from anonymous memory.
5. Do not conclude "NMT is not growing so there cannot be a native leak": third-party allocations may lie outside NMT.

## 24. GC Tuning Cannot Replace a Cgroup Memory Budget

Some GC techniques can change **heap commitment/residency**, but they do not raise the container hard limit.

For example, you might choose:

```bash
java -XX:+UseG1GC -Xms128m -Xmx640m -jar app.jar
```

G1 manages the Java heap with its own strategy; it cannot reclaim JNI allocations or kernel page cache simply by running young/full GC.

If a container is OOMKilled due to **native memory**, adding `-XX:MaxGCPauseMillis` or forcing frequent GC is unlikely to help. If the container is killed because heap + native together exceed the budget, lowering max heap sometimes creates headroom; however, if the real live heap needs close to 640 MiB, reducing it too far causes Java OOME or GC thrashing.

**Two questions must be checked separately:**

1. **How much live Java heap does the application need?** → heap profiling, heap after GC, allocation rate.
2. **How much total memory does the cgroup need to operate safely?** → `memory.current`/`peak`/`events`, RSS/native/file/cache, workload concurrency.

If you only answer question 1, you can still get OOMKilled. If you only answer question 2, you might set `-Xmx` too small and force the JVM to GC continuously.

## 25. Choosing a Practical Heap Budget

There is no single `-Xmx / memory limit` ratio suitable for every application. Saying "heap = 60% of container memory" is a **hypothesis to test**, not a mandatory recommendation.

A well-grounded process:

1. **Define the workload:** request rate, concurrency, batch size, data structures, request payload.
2. **Determine the effective cgroup limit:** runtime flags, `memory.max`/ancestors, or container configuration.
3. **Measure peak heap used after GC** and variation under load.
4. **Measure native/non-heap:** NMT, thread stacks, direct buffers, code cache, metaspace, JNI.
5. **Measure cgroup charges:** `memory.current`, `memory.peak`, `memory.stat`, page cache/tmpfs.
6. **Calculate margin:** startup spikes, class loading, scale events, traffic bursts, uncollected garbage, cache.
7. **Choose `-Xmx` or `MaxRAMPercentage`** so the live set fits and the cgroup retains headroom.
8. **Run load tests** on the exact target OS/JDK/container setup.
9. **Monitor OOME/OOMKilled and GC pauses**, not just average memory.
10. **Adjust** based on real data rather than an immutable "rule of thumb".

### When Using Percentages Across Multiple Environments

```bash
java -XX:MaxRAMPercentage=60.0 -XX:InitialRAMPercentage=10.0 -jar app.jar
```

Depending on collector/JVM ergonomics and detected container limit, the two percentages influence **heap sizing** accordingly. This is not a full native memory allocation. This command still needs **exact output verification on the real runtime**; for very small or very large containers, percentage targets may be inappropriate and other flags also interact.

### When Choosing Absolute Sizes

```bash
java -Xms128m -Xmx640m -jar app.jar
```

Easy to audit when the container limit is fixed, but if a deployment moves from a 1 GiB container to 512 MiB, you must **revisit the configuration**. Do not keep `-Xmx640m` in a smaller environment without re-evaluating the budget.

## 26. Scenario 1: Changing JDK, Same Docker Limit, Different Max Heap

An older image may use a JDK that does not understand the host's cgroup version; it uses host RAM as its basis and chooses an inappropriately large max heap. After upgrading to a modern JDK, the JVM reads the effective container limit and selects smaller ergonomic heap sizing.

**Symptoms:**

- Same Docker `--memory=1g`.
- `Runtime.maxMemory()` or `-XshowSettings:vm` differs between the two JDK builds.
- OOMKills may decrease once the JVM sees the true limit, though it is not an absolute guarantee.

**How to handle:**

1. Record the JDK release/vendor/build and cgroup v1/v2.
2. Check `UseContainerSupport` on Linux.
3. Compare `-XshowSettings:vm`, `-XshowSettings:system`, and `-Xlog:os+container=trace`.
4. Check other flags such as `-Xmx` or `MaxRAMPercentage`.
5. Run load tests observing `memory.current`/peak and native usage.

**Do not try to reuse legacy flags from old JDK 8/10 articles** when modern JDKs have container support enabled by default. The focus is **verifying the current runtime**.

## 27. Scenario 2: Java Heap Is Not Full, Yet the Pod Is OOMKilled

Example:

```text
Pod restart reason: OOMKilled
Container memory limit: 1024 MiB
Xmx: 640 MiB
Heap after GC: 300 MiB
Cgroup memory.current before kill: ~1024 MiB
```

**Do not wrongly conclude that "Java heap metrics are buggy".** Both numbers can be accurate because they measure **different layers**.

The investigation sequence should be:

1. Confirm the termination reason/exit code and restart timestamp.
2. Read cgroup `memory.events` or container memory and pressure metrics.
3. Compare memory growth against heap used after GC.
4. Check native allocations, direct buffers, thread count, JNI, mmap, page cache, and other processes.
5. Check memory limits of parent cgroups/Kubernetes.
6. Check whether another process was OOM-killed in the same cgroup.
7. Fix the actually large memory consumer instead of blindly increasing or decreasing `-Xmx`.

If a native library consumes large amounts of memory not tracked by NMT, you may need an OS profiler or appropriate native tooling, not just a Java heap dump.

## 28. Scenario 3: Java OOME While the Container Still Has Plenty of RAM

Example:

```text
Container memory limit: 2 GiB
Xmx: 512 MiB
Heap after full GC: ~510 MiB
Container memory.current: 900 MiB
Exception: java.lang.OutOfMemoryError: Java heap space
```

Because the Java heap is a region with its **own separate limit**, the JVM can throw OOME when the heap cannot hold live objects, even while the container has not hit its hard limit.

Approach:

- Check for memory leaks/retention or oversized caches.
- Measure the live set and capture a heap dump.
- If the application genuinely needs more Java heap and the container has headroom, consider increasing `-Xmx`.
- Always re-check the native budget and `memory.current` after increasing heap.
- Do not assume OOME only happens when the host is out of RAM.

**OOME and OOMKilled require two distinct diagnostic strategies**, even though both can appear in a system configured too close to its limits.

## 29. Common Mistakes When Configuring Container Memory for the JVM

### Mistake A — "The host has 32 GiB, so the JVM in the container can use 32 GiB"

False if the cgroup/parent has a smaller limit. **Fix:** read the effective cgroup memory limit and JVM settings separately.

### Mistake B — "`-Xmx` is the max RAM for the entire JVM"

False. It only bounds the **Java heap**. **Fix:** budget native/non-heap, file/cache, and all charged processes.

### Mistake C — "Low heap used means it cannot be OOMKilled"

False. Container limits apply to total memory charged to the cgroup. **Fix:** check `memory.current`/`events` alongside RSS/native.

### Mistake D — "`memory.max=max` means the process has unlimited RAM"

False. Ancestor limits and host physical pressure may still apply. **Fix:** check the hierarchy and node constraints.

### Mistake E — "`MaxRAMPercentage=75` means the container uses at most 75% of RAM"

False. The flag adjusts **heap ergonomics**, not all memory allocations. **Fix:** measure native/cgroup usage and set proper headroom.

### Mistake F — "`free -h` inside the container is the hard memory limit"

Not reliable. **Fix:** use the cgroup memory controller and launcher detection.

### Mistake G — "`MemoryMXBean` non-heap is all native memory"

False. It does not cover all libraries/JNI or kernel memory. **Fix:** NMT + OS + cgroup metrics.

### Mistake H — "Adding NMT `reserved` shows how much physical RAM the JVM uses"

False. Reserved is virtual address space. **Fix:** distinguish committed/resident and metric scopes.

### Mistake I — "Add heap used to RSS to compute container usage"

False because you can **double-count** resident heap pages. **Fix:** use `memory.current` for total cgroup usage; break down components with appropriate tools.

### Mistake J — "Java 10 definitely understands modern Linux cgroup v2"

False; cgroup v2 support appeared after Java 10 and was backported differently. **Fix:** run a maintained JDK, verify release/update and real logs.

### Mistake K — "Exit code 137 proves cgroup OOMKilled"

Insufficient evidence; 137 usually corresponds to `SIGKILL`. **Fix:** confirm Kubernetes/Docker/node events and cgroup counters.

### Mistake L — "Enabling `HeapDumpOnOutOfMemoryError` will give a heap dump after a kernel OOM-kill"

Not guaranteed; the JVM can be killed immediately. **Fix:** collect profiling proactively and monitor cgroup usage; address native pressure.

### Mistake M — "Kubernetes memory request is a memory cap"

False. Memory request is primarily used for scheduling/resource management. **Fix:** read `limits.memory` and the effective kernel controller limit.

### Mistake N — "Increasing `Xmx` always fixes memory errors"

No. It can leave **less native headroom** and increase OOMKilled risk. **Fix:** separate Java OOME from OS kill and adjust the right layer.

### Mistake O — "Setting `MaxRAMPercentage=100%` maximizes RAM utilization"

Very risky because native memory, thread stacks, GC structures, and caches still need budget. **Fix:** leave a margin backed by load tests.

### Mistake P — "Always pass the `UseContainerSupport` option on every OS"

No. Support and flag recognition depend on HotSpot/platform; Java 26 docs describe this feature for Linux. **Fix:** check release and platform; do not expect Windows/Mac to behave like Linux cgroups.

### Mistake Q — "Not seeing NMT grow means there cannot be a native leak"

False; allocations from native/JNI libraries outside NMT scope may not be recorded. **Fix:** use appropriate OS/native profiling tools.

## 30. Pre-Release Review and Operations Checklist

1. What is the **actual host RAM**? Are other nodes/containers sharing it?
2. What is the **active cgroup limit**? Are there ancestor limits?
3. Does the kernel use **cgroup v1 or v2**? Are you checking the right files/mount path?
4. Does the JDK version/vendor/build have **appropriate container awareness**?
5. Is `UseContainerSupport` enabled by default on supported Linux?
6. Does the JVM read the limit accurately via `-XshowSettings:system`/container logs?
7. Do you know the real max heap from `Runtime.maxMemory` or VM settings?
8. Are you using `-Xmx` or `MaxRAMPercentage`? Are there overriding/overlapping flags?
9. Have you distinguished `-Xms`, committed heap, and heap used?
10. Have you left headroom for **metaspace, code cache, thread stacks, GC, JNI, and direct buffers**?
11. Have you accounted for **page cache/tmpfs/kernel memory** and other processes in the same cgroup?
12. Have you avoided double-counting heap and RSS in dashboards?
13. Have you measured `memory.current`/`memory.peak` in the right scope?
14. Are you monitoring `memory.events`, especially `high`, `max`, `oom`, and `oom_kill`?
15. Have you distinguished **Java OOME**, **container OOMKilled**, and **Pod eviction**?
16. Have you measured **peak under workload** rather than only average/idle memory?
17. Have you checked after-GC live heap to determine actual need?
18. If using NMT, do you understand NMT's limitations and overhead?
19. Have you bounded or evaluated abnormal direct buffers/threads/classloading?
20. Have you run integration/load tests with the exact target OS/JDK/container memory limit?
21. Is the application designed to avoid data loss if the JVM is OOMKilled/restarted?
22. Are health checks, retry policies, graceful degradation, and monitoring in place?
23. Do you have an incident plan using layer-appropriate logs/metrics instead of randomly raising `Xmx`?
24. Have you confirmed no legacy or unsupported JVM flags are used?

## 31. Exercises and Answers

**Question 1.** Host has 32 GiB RAM, container limit 1 GiB, `-Xmx512m`. Are these three values equal?

**Question 2.** Which limit does `Runtime.getRuntime().maxMemory()` measure?

**Question 3.** When heap used = 250 MiB and max heap = 512 MiB, can you infer that the container is only using 250 MiB?

**Question 4.** Does `memory.max` in cgroup v2 containing `max` mean the entire machine has unlimited RAM?

**Question 5.** Does `memory.current` measure only the Java heap or all memory charged to the cgroup?

**Question 6.** Does `-XX:MaxRAMPercentage=60` limit native memory as well?

**Question 7.** How do `-Xms` and `-Xmx` differ in meaning?

**Question 8.** Why must you not add `RSS + heap used` to report total usage?

**Question 9.** Which cgroup v2 file tracks the number of OOM-kills?

**Question 10.** If the Java heap fills up and throws `java.lang.OutOfMemoryError: Java heap space`, does it necessarily lead to container OOMKilled?

**Question 11.** If a container is OOMKilled, does `-XX:+HeapDumpOnOutOfMemoryError` guarantee creating a heap dump?

**Question 12.** Is Kubernetes `requests.memory` a hard limit?

**Question 13.** Can you set `-Xmx1024m` in a 1 GiB container without leaving room for native memory?

**Question 14.** Why are `memory.high` and `memory.max` not equivalent?

**Question 15.** Can cgroup v2 support be assumed present in every JDK 10 build?

**Question 16.** Why does `MemoryMXBean.getNonHeapMemoryUsage()` not replace NMT and OS metrics?

**Question 17.** In the model of a 1,024 MiB container, 640 MiB heap, 220 MiB `otherJvm`, and 80 MiB `otherCharges`, what is the headroom?

**Question 18.** If the heap is changed to 960 MiB, what is the modeled total and does it still fit?

**Question 19.** Why can a parent cgroup limit a workload even when the child has `memory.max=max`?

**Question 20.** How do you distinguish JVM heap OOME from cgroup OOMKilled during an incident investigation?

**Question 21.** Does `-XshowSettings:system` necessarily display cgroup data on Windows?

**Question 22.** When `Runtime.totalMemory()-freeMemory()` is low but RSS is high, what else should be inspected?

**Question 23.** Does `-XX:MaxRAM` overwrite kernel cgroup `memory.max`?

**Question 24.** Why is there no single universal heap/container ratio suitable for all systems?

**Answers:**

1. No. Host RAM, cgroup hard limit, and Java heap upper bound have different scopes.
2. The Java heap maximum reported by the JVM, not host RAM or container hard limit.
3. No. Native, non-heap, file/page cache, and other processes can use memory.
4. No; only that cgroup has no hard limit set, while ancestors and the host still have limits.
5. Total memory charged to the cgroup and its descendants according to the Linux controller.
6. No. It affects heap ergonomics, not total process RSS/cgroup usage.
7. `-Xms` is initial heap; `-Xmx` is maximum heap.
8. Resident heap pages are typically already included in process RSS; adding them double-counts.
9. `memory.events` or `memory.events.local` with the `oom_kill` key according to scope.
10. No. The JVM can throw/catch the heap error even when the container remains below its limit.
11. No. The kernel can send `SIGKILL` before the JVM has a chance to handle or dump.
12. No. Request is for resource scheduling/management; limit is a separate constraint.
13. You should not; the JVM and system still need significant memory outside the Java heap.
14. `memory.high` typically triggers reclaim/throttling; `memory.max` is the hard limit that can lead to an OOM kill.
15. No. Cgroup v2 support appeared after Java 10; you must verify the runtime.
16. `MemoryMXBean` only measures memory pools managed by the JVM; NMT/OS provide other perspectives and also have limitations.
17. 84 MiB.
18. 960 + 220 + 80 = **1,260 MiB**, exceeding 1,024 MiB.
19. Cgroups are hierarchical; limits on a parent cannot be bypassed by a child.
20. Check Java exceptions/stack traces versus container termination reason, exit status, cgroup events, and node logs.
21. No. The command may report `No metrics available for this platform`.
22. JVM thread stacks, metaspace/JIT, native/direct buffers, JNI, file mappings, and page cache.
23. No. It only affects the basis used for JVM heap ergonomics.
24. Because live heap, native allocations, thread count, caches, GC, and traffic spikes vary.

## 32. Summary: Four Numbers to Place Side by Side

A dashboard/troubleshooting view for a Java container should have at least:

1. **Effective cgroup memory limit** — the budget enforced by the kernel.
2. **Cgroup current/peak memory** — actual usage currently charged.
3. **Java heap max/used/committed** — state of the Java heap region.
4. **JVM/native/process memory and OOM events** — helps locate overages outside the heap.

**Key takeaways:**

- **Host physical RAM** is a node resource, not identical to the container's quota.
- **Container limit** is typically enforced by cgroups, with its own hierarchy and accounting.
- **`-Xmx` sets maximum Java heap**, not a hard cap for the whole JVM, native memory, cache, or cgroup.
- **`-XX:MaxRAMPercentage`** computes heap max from the memory the JVM uses as its basis, not total RAM limit.
- **`-Xms`, `committed`, `used`, `max`, `RSS`, and `memory.current` mean different things**; do not add or subtract across mismatched scopes.
- **Java OOME** can occur while the container still has RAM; **OOMKilled** can occur while the Java heap is not full.
- Java 10 marked a step forward in container awareness; modern JDKs also need proper support for the deployed Linux **cgroup v2**.
- To choose a budget, measure **heap, native, cache, concurrency, and cgroup peak** under realistic workloads.
- Do not rely on legacy JVM options or assume metrics are displayed identically across Windows, Linux, and JDK vendors.

## 33. Official Sources and Still-Applicable Documentation

1. [Oracle Java SE 26 — The java Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): `-Xmx`, `-Xms`, `-XX:MaxRAMPercentage`, `-XX:MaxRAM`, `UseContainerSupport`, `-Xlog:os+container`, NMT.
2. [Oracle Java SE 26 — MemoryMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap and non-heap management; `used/committed/max` values.
3. [Oracle Java SE 26 — MemoryUsage](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryUsage.html): `init`, `used`, `committed`, `max`.
4. [Oracle Java SE 26 — Runtime](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.html): `maxMemory()`, `totalMemory()`, `freeMemory()`.
5. [Oracle Java SE 26 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html): Native Memory Tracking and `jcmd VM.native_memory`.
6. [Linux Kernel — Control Group v2](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html): `memory.max`, `memory.current`, `memory.events`, `memory.stat`, `memory.high`, and hierarchy.
7. [Oracle Java SE 10 — java launcher options](https://docs.oracle.com/javase/10/tools/java.htm): context for the introduction of `UseContainerSupport` and container detection on supported platforms.
8. [OpenJDK JDK-8230305 — Cgroups v2 support](https://bugs.openjdk.org/browse/JDK-8230305): timeline of adding cgroup v2 support after Java 10.
9. [OpenJDK JDK-8146115 — Improve docker container detection](https://bugs.openjdk.org/browse/JDK-8146115): foundation of HotSpot container memory awareness.
10. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): distinguishing requests, limits, and container resource management.
11. [Kubernetes — Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/): effect of resource requests/limits on QoS.