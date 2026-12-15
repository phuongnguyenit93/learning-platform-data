# Effects of Threads, CPU Limits, and Memory Placement on G1 and NUMA

> **Scope:** Part of **Java 14 → G1 and NUMA**. JEP 345 added NUMA-aware memory allocation for the **Garbage-First Garbage Collector (G1)** in JDK 14; G1 mechanisms, CPU/GC settings, and `-XX:+UseNUMA` remain relevant in current HotSpot JDKs. The material below targets **Java 17+ and JDK 21/25** in common use; no legacy tools or flags are used. Results must be interpreted on the **actual JDK, operating system, topology, and cgroup** before deciding on optimizations.

## 1. Objectives

After this lesson, you can:

1. Distinguish **logical CPUs**, **Java application threads**, **G1 parallel pause workers**, **concurrent GC threads**, and **NUMA nodes**.
2. Explain the impact of **CPU quota**, **CPU affinity/cpuset**, **memory limit**, and **NUMA memory nodes** on the JVM's ability to allocate and reclaim memory.
3. Understand NUMA locality: accessing RAM near the CPU typically has lower latency than accessing RAM on another node; this relationship is not a guarantee that every single operation is always faster.
4. Describe how G1 divides the Java heap into **regions** and attempts to allocate **Eden/young regions** according to the thread's NUMA node, within OS-permitted limits.
5. Know when to try `-XX:+UseNUMA` and when it may bring no benefit, be disabled, or incur management/memory-migration overhead.
6. Use `Runtime.getRuntime().availableProcessors()`, `-XX:ActiveProcessorCount`, `-XX:ParallelGCThreads`, and `-XX:ConcGCThreads` for their intended purposes.
7. Inspect `-XX:+UseContainerSupport`, CPU throttling, and **heap and non-heap** consumption in containers.
8. Measure actual state via **Unified Logging**, Linux tools such as `numactl`/`numastat`, and suitable JVM diagnostic commands.
9. Design comparisons of **NUMA on/off**, thread counts, CPU pinning, and memory policies without confusing correlation with causation.
10. Write/run Java 17+ examples with bounded allocation loads to observe differences via logs and metrics, without fabricating fixed performance stdout.

**Core principle:** G1 and NUMA optimize **where memory pages are placed and how CPUs access them**, whereas thread counts and CPU quotas determine **how much work can run concurrently**. If the two parts are misaligned, enabling a single flag may produce no benefit.

## 2. How Does G1 Operate Within the CPU and Memory Picture?

**G1** is a generational garbage collector that divides the Java heap into **regions** sized ergonomically based on the heap. G1 performs part of its work **stop-the-world (STW)** with multiple parallel threads and part **concurrently** while the application continues running.

Key components:

| Component | Role | Relation to CPU/NUMA |
| --- | --- | --- |
| **Mutator/application threads** | Run application code, create objects, access data | The CPU running the thread frequently accesses memory pages holding objects; page placement can produce local/remote accesses. |
| **G1 Eden regions** | Young generation area where most new objects are allocated | NUMA-aware allocation can associate Eden regions with nodes to increase the chance objects sit near the creating thread. |
| **Survivor regions** | Young generation area holding objects surviving GC | Copying/evacuation and node choice can affect locality across GC cycles. |
| **Old/humongous regions** | Hold long-lived or very large objects | Follow different policies/distribution from young regions; do not assume all old objects follow the accessing thread's node. |
| **Parallel GC workers** | Handle collection work during STW pauses | Can use many CPUs, affecting pause time and CPU contention. |
| **Concurrent GC workers** | Perform GC phases concurrently with mutators | Compete with the application for CPU when CPU quota is tight. |
| **Concurrent refinement workers** | Process remembered-set/card updates | Can consume CPU while the app runs; if they fall behind, extra work can spill into GC pauses. |
| **NUMA node** | Group of CPUs/physical memory with differing access costs | Locality depends on topology, affinity, memory policy, page placement, and thread migration. |

According to Oracle Java SE 25 documentation, G1 is designed to balance **throughput** and a **pause-time goal**; G1 is not a real-time collector. `-XX:MaxGCPauseMillis` is a **tuning target**, not an SLA guaranteeing every GC pause stays below a number.

**G1 regions do not equate to NUMA nodes.** A machine might have 2 NUMA nodes while the heap contains thousands of G1 regions. Each region is a heap management unit; physical pages backing a region are placed by the OS on specific nodes according to active policy/hints.

### 2.1. Why Are New Objects Strongly Related to NUMA?

Some applications have many threads frequently creating short-lived objects: request buffers, DTOs, parsing intermediates, or batch messages. If a thread runs on a CPU in node 0 while the object's memory page resides on node 1, accesses may traverse the interconnect and cost more than local accesses.

JEP 345 allows G1 to attempt to **allocate and keep young objects on the same NUMA node** across multiple GCs to reduce remote accesses. This mechanism does not promise every object or every allocation is local. If the scheduler moves a thread to a CPU on another node, the locality of existing data relative to that thread can change.

### 2.2. Conceptual Event Flow

```text
Application with multiple Java threads
      |
      +--> Thread A running on a CPU of node 0
      |        |
      |        +--> creates objects in an Eden region bound to node 0 (when feasible)
      |
      +--> Thread B running on a CPU of node 1
               |
               +--> creates objects in an Eden region bound to node 1 (when feasible)

G1 young GC:
      - Parallel workers evacuate/copy live objects
      - Attempt to preserve young data locality opportunities
      - Old/humongous placement follows different rules

OS:
      - Controls CPU affinity, allowed memory nodes, and page placement
      - May migrate threads/pages or fall back to another node
```

This is a **conceptual diagram**, not a description of every G1 algorithm in every release. Changes in GC, OS kernel, NUMA libraries, and permitted memory ranges can alter behavior.

## 3. What Is NUMA, and What Does "Local Memory" Mean?

**Non-Uniform Memory Access (NUMA)** is an architecture in which CPUs have differing RAM access distances/costs depending on which node physical memory is attached to.

Example of a two-socket server:

```text
        NUMA node 0                        NUMA node 1
  CPU cores 0...N                   CPU cores N+1...M
      |                                    |
    RAM 0                                 RAM 1
      \                                  /
       \--- inter-node interconnect ----/
```

The path **CPU node 0 → RAM node 0** is typically local; the path **CPU node 0 → RAM node 1** is remote. Actual node counts, CPU IDs, capacities, distances, and latencies depend on hardware/firmware/OS.

**Do not assume** CPUs 0–7 are always node 0 or that node 1 always has the same RAM capacity. On Linux, inspect directly:

```bash
numactl --hardware
numactl --show
lscpu -e=CPU,NODE,SOCKET,CORE,ONLINE
```

`numactl`/`lscpu` are Linux utilities; they must be installed and the process must have permission to inspect topology. Inside a VM/container, observed topology may be virtualized or restricted.

### 3.1. CPU Placement and Memory Placement Are Two Different Policies

| Control | Example | Effect |
| --- | --- | --- |
| CPU affinity | `taskset`, `numactl --cpunodebind=...` | Restricts which CPUs the scheduler may place the process/threads on. |
| Memory nodes allowed | Linux cpuset `mems`, `numactl --membind=...` | Restricts which RAM nodes pages may be allocated from. |
| Local/preferred allocation | `numactl --localalloc`, `--preferred=...` | Prefers a specific node, but may fall back per policy. |
| Interleaving | `numactl --interleave=...` | Spreads allocations across nodes to balance load, not necessarily maximizing locality. |
| JDK NUMA awareness | `-XX:+UseNUMA` with supporting collector/hardware | Lets the JVM leverage NUMA info; actual effectiveness depends on OS/process constraints. |
| Cgroup CPU quota | `cpu.max` (v2) | Caps total CPU time per period; does not directly pick RAM nodes. |
| Cgroup memory limit | `memory.max` (v2) | Caps total memory the container is allowed to use; not just the heap. |

**A process can run on 2 logical CPUs yet be permitted to use memory across multiple nodes**, or vice versa. CPU restrictions and memory node restrictions need not share the same topology.

### 3.2. Be Careful with a Single Node or Narrowed Cpuset

If a process is only permitted to use **one NUMA node**, there is no cross-node advantage for G1 to optimize young-region placement. If CPUs are allowed on node A while memory is only allowed on node B, the local allocation goal is also hard to achieve.

In current HotSpot releases, single-node cases or mismatched CPU/memory node configurations can cause NUMA optimization **not to be applied** even if `-XX:+UseNUMA` was passed. **Do not look only at the command-line flag and claim NUMA is effective.** Check startup logs and actual topology for that exact runtime.

In particular, Linux memory policies and cpusets are enforced by the OS before JVM hints. Strict `--membind` can cause allocation failures when the chosen node runs out of RAM, even if other nodes still have free RAM.

## 4. How Is G1's NUMA-Aware Feature from JDK 14 Still Relevant Today?

**JEP 345 — NUMA-Aware Memory Allocation for G1** brought NUMA awareness to G1. According to design descriptions and release notes:

1. G1 tries to allocate young regions close to the **allocating thread's NUMA node**.
2. G1 tries to keep data on a reasonable node when moving objects across young collections.
3. **Old** and **humongous** regions use a separate distribution strategy; do not assume their locality matches Eden.
4. The mechanism is enabled/tested with `-XX:+UseNUMA` on supported platforms; it does not guarantee identical effectiveness across all topologies.
5. Results depend on allocation rate, object lifetime, thread migration, and OS policies.

### 4.1. `-XX:+UseNUMA` Is Not a Global Speedup Button

A command usable on a qualifying HotSpot/Linux environment:

```bash
java -XX:+UseG1GC -XX:+UseNUMA -Xms2g -Xmx2g -jar app.jar
```

This is a **sample command** when you already have `app.jar`, a server with sufficient RAM, and two or more usable NUMA nodes. It is not a recommendation to copy directly into production.

To compare with the disabled configuration:

```bash
java -XX:+UseG1GC -XX:-UseNUMA -Xms2g -Xmx2g -jar app.jar
```

Differences are meaningful only under the **same JDK, workload, CPU quota/affinity, memory policy, heap settings**, and representative measurement conditions. With only one node, a small heap, or producers continuously migrating across nodes, `UseNUMA` may produce no measurable advantage.

**Do not claim `UseNUMA` is always enabled or always disabled by default** across all JDKs/collectors. Per Oracle's `java` documentation, the default depends on the GC; some platform combinations do not execute NUMA optimization. Verify effective flags and logs on the running JDK.

### 4.2. Why Doesn't Increasing NUMA Nodes Automatically Yield Higher Throughput?

Servers with more sockets/nodes can provide more CPU and memory bandwidth, but also increase RAM access non-uniformity. If a workload has few threads or a heap very small compared to local memory capacity, multi-node heap distribution may be unnecessary. Conversely, with a very large heap and many threads across nodes, remote memory access/NUMA imbalance can become a bottleneck.

**NUMA optimization does not replace reducing allocation rates or improving application algorithms.** When data is heavily shared across nodes, keeping an object near the thread that created it is not necessarily optimal for the thread that consumes it later.

## 5. How Does Application Thread Count Affect G1 and Locality?

An application with many threads can generate:

- **Higher allocation rate:** Many tasks create objects simultaneously → Eden fills faster → G1 young GC occurs more often.
- **More thread-local allocation buffers (TLABs):** HotSpot uses TLABs for fast allocation; they relate to where threads obtain allocation space, though each TLAB is not an independent NUMA node.
- **Remote accesses:** A thread executes on a different node from where the object's memory pages were placed, especially if the scheduler moves threads or data is passed between workers.
- **Increased native memory:** Each platform thread needs a stack and metadata; high thread counts can cause memory pressure even when the Java heap still has free space.
- **Contended CPUs:** Application threads, GC workers, JIT compilers, and OS tasks must share actually available CPUs.

| Situation | Potential Benefit | Risk |
| --- | --- | --- |
| Few threads, small heap, single socket | Simple, low cross-node cost | Little benefit from NUMA-aware G1. |
| Many threads balanced well across two sockets | More CPU and bandwidth; locality helps when data stays near workers | If allocation and data-sharing are uneven, one node can overload. |
| More threads than CPU quota | Can keep many I/O-waiting tasks active | CPU-bound work and GC contend for CPU, high context switches, throttling. |
| Threads frequently migrate across nodes | Scheduler flexibly balances load | Previously local memory can become remote after migration. |
| Tightly pinning threads/process to one node | Can stabilize locality and caches | Loses flexibility, risks local memory/CPU shortage, multi-node NUMA optimization ceases to apply. |

**Java threads are not CPUs.** `Executors.newFixedThreadPool(32)` creates up to 32 pool worker threads, not 32 CPU cores. `Runtime.availableProcessors()` reflects the processor count the JVM sees as available, not the number of application threads or NUMA sockets.

For Java 21+ with **virtual threads**, the number of virtual threads is even less a measure of physical CPUs or carrier threads. Even when using virtual threads, G1/NUMA behavior still depends on the actual running OS threads, allocations, and page placement.

### 5.1. High Thread Counts Can Worsen GC

Suppose a container has a quota equivalent to 2 CPUs, while the application thread pool has 64 threads running CPU-intensive jobs:

- Producers create many objects, pressuring the heap/GC.
- G1 concurrent marking must share CPU with those jobs.
- STW GC workers cannot obtain 64 CPU cores merely because the application has 64 threads.
- The OS may throttle execution once the cgroup period quota is exhausted.
- Request tail latency can climb even when total RAM is not full.

Inspect **CPU saturation, context switches, GC logs, allocation rate, throughput, and p95/p99 latency** before increasing thread counts. Optimal thread count depends on whether work is CPU-bound or I/O-bound; there is no universal formula for every application.

## 6. GC Worker Thread Counts: Parallel vs. Concurrent Differ

G1 uses several worker types. Key JVM options to know:

| Option | Meaning | Impact |
| --- | --- | --- |
| `-XX:ParallelGCThreads=N` | **Limits/guides thread count for parallel GC phases while the application is paused** | Too few: STW GC work drags on; too many relative to usable CPUs: overhead, scheduling, and contention. |
| `-XX:ConcGCThreads=N` | **Number of threads dedicated to concurrent GC marking** | Too few: marking may fall behind allocation/promotion; too many: steals CPU from application threads. |
| `-XX:G1ConcRefinementThreads=N` | Caps G1's concurrent remembered-set refinement threads | Shifts refinement work distribution and how much can spill into pauses. |
| `-XX:ActiveProcessorCount=N` | Overrides the active processor count HotSpot uses for heuristics | Affects GC thread pool sizes and other JVM mechanisms; does not create real CPUs. |

According to Oracle JDK 25's G1 guide, `ParallelGCThreads` is computed from usable CPUs and related heuristics; the number of **workers actually used in a given pause** can be lower than the maximum based on workload/heap size. `ConcGCThreads` is ergonomically chosen near a fraction of the parallel worker count, though it should not be written as a mandatory formula across all JDKs.

**Do not confuse:** G1 concurrent worker threads run while application threads are running; STW parallel workers run while the application is paused at GC pauses. The two affect latency differently.

### 6.1. Thread Count Example (Not a Default Recommendation)

```bash
java -XX:+UseG1GC \
  -XX:ActiveProcessorCount=4 \
  -XX:ParallelGCThreads=4 \
  -XX:ConcGCThreads=1 \
  -Xms512m -Xmx512m \
  -jar app.jar
```

This is an **experimental configuration** for a HotSpot JVM, not a pre-tuned optimal flag set. Sufficient RAM is required for heap and native memory; `app.jar` must exist; `-XX:ActiveProcessorCount=4` does not let a container run on four CPUs if quota/affinity is lower.

A better approach before data is gathered is to **leave G1 ergonomic defaults**, measure the problem, and then change **one variable at a time**. Oracle documentation recommends starting from defaults and considering `-Xmx` and pause targets before deep tuning.

### 6.2. When Should You Consider `ConcGCThreads`?

If logs show **concurrent marking is too slow** relative to allocation/promotion rates, old occupancy rises, and the app approaches a Full GC, concurrent worker count may be a factor to test. However, raising `ConcGCThreads` takes more CPU from the app and can worsen **throughput** or **tail latency** in CPU-constrained containers.

If the problem is a long **STW evacuation phase**, analyze pause phases/logs and `ParallelGCThreads`, heap/region/young sizing, allocation patterns, reference processing, and NUMA locality. Do not assume raising concurrent workers will shorten every STW pause.

## 7. CPU Quota, Cpuset, and `ActiveProcessorCount`

In Linux container environments, there are **three distinct concepts**:

1. **CPU affinity/cpuset:** The set of logical CPUs on which the process is permitted to run.
2. **CPU quota:** The CPU time budget per cgroup period, e.g., 200,000 µs of CPU time per 100,000 µs period corresponds to an average quota of 2 CPUs.
3. **HotSpot active processor count:** The value the JVM uses for many heuristics, derived from the OS/container or **overridden** with `-XX:ActiveProcessorCount`.

`Runtime.getRuntime().availableProcessors()` returns active processors **as observed by the JVM**. It can reflect container limits or JVM flags, yet **does not prove the number of physical cores or how much CPU quota is actually uncontended**.

### 7.1. `-XX:+UseContainerSupport`

Current HotSpot JDKs on Linux have **container detection** enabled by default per Java SE 25 documentation. The VM uses observed CPU/memory limits to set heuristics. You do not need to copy `-XX:+UseContainerSupport` into every command just to "enable" it; check runtime defaults first.

Use:

```bash
java -XshowSettings:system -version
java -Xlog:os+container=trace -version
```

Diagnostic outputs depend on container, cgroup version, OS, permissions, and JDK. `-Xlog:os+container=trace` is especially helpful for understanding **which CPU/memory limits HotSpot detected**. Do not treat stdout of these two commands as fixed across machines.

### 7.2. `-XX:ActiveProcessorCount` Is a Logical Override, Not OS Pinning

Example:

```bash
java -XX:ActiveProcessorCount=2 \
  -XX:+UseG1GC \
  G1ResourceProbe
```

The flag tells HotSpot to use **2** for relevant heuristics. It **does not**:

- Add two CPU cores to the cgroup;
- Replace `taskset`/`numactl` to pin threads;
- Increase the CPU quota granted by the OS;
- Move heap data to another NUMA node;
- Guarantee every GC pause uses exactly 2 workers.

Use the override when the JVM-detected CPU count **does not fit the actual budget** or for controlled experiments. Setting `ActiveProcessorCount=16` when the cgroup only grants 2 CPUs can make the JVM spawn more workers than useful CPU time, worsening contention/latency.

### 7.3. A 2 vCPU Limit Does Not Mean "2 NUMA Nodes"

A container may be capped at a 2 vCPU quota while running on a 2-socket, 4-NUMA-node host, or on a topology exposing only 1 virtual node. **CPU quota and node count are two independent axes**; inspect both scheduler/cgroup data and NUMA topology.

Example in Linux cgroup v2:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/cpuset.mems.effective
```

These paths are **examples for a process using a common cgroup v2 mount layout**; in a given container they may live at a different cgroup mount/path, not exist under cgroup v1, or have restricted permissions.

- `cpu.max` holds two fields (quota/period), or `max` if unlimited.
- `cpu.stat` provides kernel usage/throttling counters.
- `cpuset.cpus.effective` describes permitted CPUs.
- `cpuset.mems.effective` describes permitted memory nodes.

**Quota limits** cause throttling when thread groups exhaust CPU time, while **affinity** determines where they can run. Reading only one of the two is insufficient for diagnosis.

## 8. Memory Limits, Java Heap, and Native Memory

A common mistake is setting `-Xmx` equal to the container memory limit and assuming the JVM can run stably.

**A Java process uses substantial non-heap memory:**

- Platform thread stacks;
- Metaspace/class metadata;
- JIT code cache;
- JVM/native runtime structures;
- Direct buffers/mapped memory;
- Native libraries, TLS/network buffers;
- GC/JFR/monitoring overhead and other parts.

Therefore:

```text
Total process/container memory
  ≈ Java heap committed/used
  + thread stacks
  + metaspace/code cache
  + direct/native memory
  + runtime/GC overhead
  + related OS/container costs
```

This is a **component breakdown diagram**, not an exact RSS accounting formula: memory accounting tools use differing definitions, and cgroups may also charge page cache or other processes depending on configuration.

For example, with a **4 GiB** container limit: setting `-Xmx4g` can let native overhead push the container past its limit and trigger an OS **OOM kill**, even before the Java heap throws `OutOfMemoryError`. A choice like `-Xmx2g` leaves headroom, though the proper value depends on workload, thread count, frameworks/native libraries, and GC goals; **there is no fixed Xmx/container-limit ratio for every app**.

### 8.1. `-Xms`, `-Xmx`, and Physical Page Placement

- `-Xmx` sets the **maximum heap size**, not a demand that the OS allocate all physical pages immediately.
- `-Xms` guides initial heap size/commit at startup.
- `-XX:+AlwaysPreTouch` makes the JVM touch committed heap pages at startup, shifting part of page-fault work to launch time; this can slow startup and raise early memory footprint.
- With NUMA, **when physical pages are actually allocated/touched** and the OS policy can affect where they land. `AlwaysPreTouch` is not a guarantee every page is local to the worker that later uses it.

Oracle G1 documentation mentions combining `-Xms` equal to `-Xmx` with `-XX:+AlwaysPreTouch` as a way to **reduce variability from heap resizing/page backing** in certain workloads. Before applying it in a memory-tight container, however, measure startup, RSS/peak memory, cgroup OOM risk, and NUMA placement.

**Do not confuse `-Xmx` with `-XX:MaxRAMPercentage`:** `MaxRAMPercentage` is a proportional heuristic based on memory detected by the JVM; `-Xmx` sets an explicit bound. Neither makes non-heap memory free.

## 9. Selecting CPU and RAM Locations: Linux `numactl` Examples

The following commands should only be run on a **Linux host with `numactl` and permitted nodes**, not blindly on other machines/containers.

### 9.1. Inspect Topology and Policy First

```bash
numactl --hardware
numactl --show
lscpu -e=CPU,NODE,SOCKET,CORE
```

Suppose actual topology shows the process is permitted to use **nodes 0 and 1**; an experiment could be:

```bash
numactl --cpunodebind=0,1 --membind=0,1 \
  java -XX:+UseG1GC -XX:+UseNUMA \
       -Xms512m -Xmx512m G1AllocationDemo
```

- `--cpunodebind=0,1` restricts CPU nodes running the process;
- `--membind=0,1` restricts memory nodes for allocation;
- `-XX:+UseNUMA` gives G1 the chance to apply NUMA heuristics if conditions actually qualify;
- `-Xms/-Xmx` fixes initial/maximum heap for comparability;
- `G1AllocationDemo` is the complete program in the next section.

To test running **only on node 0**:

```bash
numactl --cpunodebind=0 --membind=0 \
  java -XX:+UseG1GC -XX:+UseNUMA \
       -Xms512m -Xmx512m G1AllocationDemo
```

A single-node configuration **is not an experiment measuring multi-node NUMA-aware benefits**; pinning to one node can make the JVM's NUMA mechanism unnecessary or disabled. It can perform better or worse due to changes in usable CPU count or memory capacity, so it must not be compared unconditionally against a two-node configuration.

### 9.2. `--membind` Differs from `--localalloc`

- `--membind=N`: allocates only on permitted memory nodes; if RAM is insufficient, allocation failures can occur.
- `--localalloc`: tries to allocate near the current CPU, falling back to another node if memory is scarce.
- `--interleave=...`: spreads allocations across nodes; useful for balancing load, not equivalent to maximum locality.
- `--cpunodebind` only restricts CPU nodes; it does not automatically choose the right memory policy for all pages.

When the container/OS restricts `cpuset.mems`, memory policies cannot exceed the actually permitted node set. If CPU quota is only 2 CPUs yet pinned across many nodes, too many threads still contend for a small CPU budget.

### 9.3. Mismatched CPU Node and Memory Node

For example, a process is allowed to run CPUs only on node 0 while memory is forced onto node 1 only: nearly all RAM accesses by threads running on node 0 must go remote. **Enabling `UseNUMA` cannot conjure local RAM on a node forbidden by the OS**.

Some recent HotSpot builds check CPU/memory node configurations and disable NUMA optimization when a mismatch is detected; this avoids applying an unsuitable strategy. That is why you must verify **NUMA status via logs** rather than trusting input flags alone.

**Operational warning:** overly strict `numactl`/affinity can cause apps to fail due to per-node RAM exhaustion or lose throughput due to fewer CPUs. Test with controlled workloads, record the policy, and do not experiment on production JVMs without a rollback plan.

## 10. Java 17+ Example 1: Checking CPUs and GC Visible to the JVM

Save file **`G1ResourceProbe.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public class G1ResourceProbe {
    public static void main(String[] args) {
        int processors = Runtime.getRuntime().availableProcessors();
        long maxHeapBytes = Runtime.getRuntime().maxMemory();

        boolean g1Selected = ManagementFactory
                .getGarbageCollectorMXBeans().stream()
                .map(GarbageCollectorMXBean::getName)
                .anyMatch(name -> name.startsWith("G1 "));

        System.out.println("active-processors=" + processors);
        System.out.println("g1-selected=" + g1Selected);
        System.out.println("max-heap-positive=" + (maxHeapBytes > 0));
    }
}
```

Compile with **JDK 17+**:

```bash
javac --release 17 G1ResourceProbe.java
java -XX:+UseG1GC -XX:ActiveProcessorCount=2 \
     -Xms64m -Xmx128m G1ResourceProbe
```

**Expected stdout on HotSpot supporting these flags:**

```text
active-processors=2
g1-selected=true
max-heap-positive=true
```

**Explanation:**

1. `availableProcessors()` returns the value reported by the JVM; it **does not** count NUMA nodes.
2. Because `-XX:ActiveProcessorCount=2` was passed, HotSpot exposes 2 CPUs to application/GC heuristics, even if the physical machine has more cores.
3. `ManagementFactory.getGarbageCollectorMXBeans()` lists the active collector names; typical G1 names are `G1 Young Generation` and `G1 Old Generation` on HotSpot. The code checks only for a collector whose name starts with `"G1 "`.
4. `maxMemory()` is not RSS/current physical memory and does not show which node heap pages live on. The code asserts only a positive value so stdout does not depend on how HotSpot rounds the heap.
5. None of the three lines **verifies whether `UseNUMA` is effective**. For that, check `-XX:+UseNUMA` together with OS topology/logs and memory placement.

**Example limitation:** the code uses standard `java.management`. A stripped-down runtime lacking the `java.management` module would need it added; on a full Java 17+ JDK this is not an issue.

### 10.1. Running Additional Configurations for Comparison

```bash
java -XX:+UseG1GC -XX:ActiveProcessorCount=1 \
     -Xms64m -Xmx128m G1ResourceProbe

java -XX:+UseG1GC -XX:ActiveProcessorCount=4 \
     -Xms64m -Xmx128m G1ResourceProbe
```

Only `active-processors` changes with the override; **you cannot infer G1 speed or NUMA placement** from those three lines. Actual CPU budget may be lower than the overridden value.

## 11. Java 17+ Example 2: Generating a Bounded Multi-Threaded Allocation Load

To produce observable allocation/GC activity, run a workload with a bounded task count, a moderate heap, and **without** retaining all arrays long-term.

Save file **`G1AllocationDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class G1AllocationDemo {
    static long allocate(int workerId) {
        long checksum = 0L;

        for (int round = 0; round < 200; round++) {
            byte[][] blocks = new byte[64][];

            for (int i = 0; i < blocks.length; i++) {
                byte[] bytes = new byte[16 * 1024];
                bytes[0] = (byte) (workerId + i + 1);
                blocks[i] = bytes;
            }

            for (byte[] bytes : blocks) {
                checksum += bytes[0];
            }
        }
        return checksum;
    }

    public static void main(String[] args) throws Exception {
        int workers = Math.max(1, Math.min(
                4, Runtime.getRuntime().availableProcessors()));

        ExecutorService pool = Executors.newFixedThreadPool(workers);
        try {
            List<Future<Long>> futures = new ArrayList<>();

            for (int i = 0; i < workers; i++) {
                final int workerId = i;
                Callable<Long> job = () -> allocate(workerId);
                futures.add(pool.submit(job));
            }

            long total = 0L;
            for (Future<Long> future : futures) {
                total += future.get();
            }

            System.out.println("workers=" + workers);
            System.out.println("tasks-finished=" + futures.size());
            System.out.println("checksum-nonzero=" + (total != 0));
        } finally {
            pool.shutdown();
        }
    }
}
```

Compile:

```bash
javac --release 17 G1AllocationDemo.java
```

Run with G1 and an override of 2 active CPUs:

```bash
java -XX:+UseG1GC -XX:ActiveProcessorCount=2 \
     -Xms64m -Xmx128m G1AllocationDemo
```

**Program's own stdout under successful execution:**

```text
workers=2
tasks-finished=2
checksum-nonzero=true
```

**Why are the three lines predictable?**

- `workers` is capped at 4 and derived from `availableProcessors()`, so with `ActiveProcessorCount=2` it equals 2.
- The program submits exactly `workers` tasks and waits for all `Future.get()` calls; it prints only after all tasks complete.
- Each task sums positive bytes for `workerId` 0–1 and `i` 0–63, so `total` is nonzero.
- Each round allocates roughly 1 MiB of arrays that are discarded on the next round; the workload can trigger multiple GCs, though **the GC count is not fixed**.
- Elapsed time and GC pauses are not printed because they depend on hardware, JIT, host load, and runtime configuration.

**Do not treat this as a standard NUMA benchmark.** Its size and complexity are small, and it does not control page placement, affinity, JIT warm-up, or host concurrency. It is strictly a **hands-on workload** to test flags, inspect GC logs, and understand the effect of worker count.

### 11.1. Enabling GC Logs to Observe Behavior

```bash
java -XX:+UseG1GC -XX:ActiveProcessorCount=2 \
     -Xms64m -Xmx128m \
     -Xlog:gc*=info \
     G1AllocationDemo
```

Output will include **run-dependent** GC log lines, typically showing pause/heap info and collection types. Do not hardcode GC counts or millisecond figures; measure on your own machine.

You can increase verbosity intentionally:

```bash
java -XX:+UseG1GC \
     -XX:ActiveProcessorCount=2 \
     -Xms64m -Xmx128m \
     -Xlog:gc*=debug \
     G1AllocationDemo
```

`debug` logs can be quite large; enable only in experiments or with proper rotation/retention.

## 12. Checking Effective CPU/G1/NUMA Settings

### 12.1. Important HotSpot Flags

On a HotSpot JDK with full tooling:

```bash
java -XX:+PrintFlagsFinal -version 2>&1 |
  grep -E 'UseG1GC|UseNUMA|ActiveProcessorCount|ParallelGCThreads|ConcGCThreads|G1ConcRefinementThreads'
```

`PrintFlagsFinal` lists flags and the final values determined by the JVM (potentially with origin/type). This is a Linux/macOS shell command with `grep`; on Windows use PowerShell equivalents such as `Select-String`.

However, **`UseNUMA=true` in flags does not prove the OS has two useful nodes or that the JVM placed local pages as expected**. A flag may be configured while the feature is constrained by topology/policy. Combine logs with OS tools.

### 12.2. GC Threads Do Not Always Run Concurrently Equal to the Flag Count

For instance, `ParallelGCThreads=8` represents the maximum/configured bound for G1 parallel workers in many phases. G1 may choose fewer workers for a given pause based on heap size and actual work; this value does not mean 8 real CPUs are running.

Inspect GC phase/worker output via Unified Logging:

```bash
java -Xlog:gc+task=debug,gc+phases=debug \
     -XX:+UseG1GC -Xmx256m G1AllocationDemo
```

Exact syntax/tags and detail levels may differ between JDKs. Use `java -Xlog:help` to inspect valid tags; do not assume every HotSpot build prints identical lines or worker counts.

### 12.3. NUMA Logs and Memory Page Location

Try on NUMA-capable Linux:

```bash
java -XX:+UseG1GC -XX:+UseNUMA \
     -Xlog:numa*=debug \
     -Xms512m -Xmx512m G1AllocationDemo
```

`-Xlog:numa*=debug` is a Unified Logging configuration to observe logs tagged `numa` if the JVM/build emits them. It **does not guarantee a NUMA line will appear**. If `-Xlog:help` does not list the tag or the VM lacks qualifying topology, read actual diagnostics and adjust rather than claiming activation succeeded.

On Linux, you can inspect a long-running process with:

```bash
numastat -p 12345
cat /proc/12345/numa_maps
```

**PID `12345` is only an example**; replace with the real PID of a JVM you manage. `numastat` or `/proc/PID/numa_maps` shows memory distribution per node, but **does not automatically identify every page as Java heap**. They can include stacks, code cache, shared libs, mappings, and other regions. To draw conclusions about the G1 heap, combine with JVM logs, memory mapping configurations/metrics, and controlled workload experiments.

**Notes:**

- Requires permission to inspect that process.
- If the program exits too quickly, run a long-lived workload/service to capture a snapshot.
- In containers, `/proc` and NUMA topology may be masked/virtualized.
- Node-level memory statistics are not direct latency or throughput; to measure performance, benchmark.

## 13. Why Can Setting `-XX:ParallelGCThreads` Too High Backfire?

Suppose the scheduler gives the JVM a 2-CPU quota:

```text
Application: 2 CPU-bound workers
G1 concurrent mark: adds GC worker
G1 refinement: may have additional workers
JIT / runtime / OS threads: continue needing CPU time
                       |
                       v
             Cgroup CPU quota = 2 vCPU
                       |
                       v
             CPU contention / throttling
```

If `-XX:ParallelGCThreads=16` is configured while CPU quota stays unchanged, G1 does not receive 16 real CPUs. GC phases requiring coordination across many workers can incur higher overhead; application tail latency can degrade.

Conversely, setting `ParallelGCThreads=1` on a many-core server with a large heap and high allocation rate can prolong STW work. **There is no single right thread count for every workload**; measure pause distribution, GC CPU time, application throughput, and scheduler throttling.

**Helpful GC logging:**

- `-Xlog:gc=info`: collection type and pause summary;
- `-Xlog:gc+phases=debug`: detailed phases;
- `-Xlog:gc+cpu=info`: GC-related CPU times in runtime format;
- `-Xlog:gc+task=debug`: task/worker details when logged;
- `-Xlog:os+container=trace`: CPU/memory limits detected by HotSpot on Linux.

Do not interpret `User/Sys/Real` of a GC pause as a simple unit equivalent to CPU count when multiple workers are active; **User CPU time** sums time across threads and can exceed wall-clock time.

## 14. Interaction Between CPU Quota and NUMA Placement

There are four important scenarios:

### 14.1. Multi-Node Host with Small CPU Quota

The host has node 0 and node 1, yet the container gets only 2 CPU-equivalents of time on average. Even if NUMA-aware allocation helps locality somewhat, parallel tasks can be bottlenecked by quota. Do not size thread pools/GC workers large based on socket count.

**Measure:** `availableProcessors()`, `cpu.max`, `cpu.stat` throttling, total runnable threads, throughput, and GC timing.

### 14.2. Cpuset Uses Only Node 0

The JVM may only run on CPUs of node 0. If memory is also only on node 0, most accesses may already be local without needing multi-node optimization. Enabling `UseNUMA` does not imply multi-node gains. If node 0 runs short of memory, strict `--membind=0` can cause memory allocation failures/OOM.

### 14.3. CPUs on Two Nodes, Memory on Only One Node

CPUs from node 1 may have to access memory on node 0, incurring remote latency. This setup can defeat G1 NUMA awareness expectations. Try adjusting memory node allowance or CPU pinning as the system permits; do not expect the JVM to override OS memory policy.

### 14.4. CPUs and RAM Across Multiple Nodes, Sufficiently Large Workload

This is the strongest case for testing `-XX:+UseNUMA`, when:

- Multiple NUMA nodes are genuinely available;
- Threads creating/processing data tend to associate with specific nodes;
- Heap and allocation pressure are high enough for locality to matter;
- The OS does not enforce memory placement conflicting with CPU placement;
- CPU quota does not throttle the workload too tightly.

Even then, run **NUMA on/off** benchmarks. Throughput/pause numbers may improve on one workload while remaining unchanged or worse on another.

## 15. How to Run a Reliable A/B Experiment

To avoid false inferences, build a variant matrix and run multiple iterations:

| Variant | G1 NUMA | CPU / GC Settings | OS Memory Placement | Goal |
| --- | --- | --- | --- | --- |
| A — Baseline | JDK default | Default ergonomics | Current OS policy | Establish pre-tuning baseline. |
| B — NUMA off | `-XX:-UseNUMA` | Same as A | Same as A | Isolate impact of NUMA-aware heuristics. |
| C — NUMA on | `-XX:+UseNUMA` | Same as A | Same as A | Measure locality/throughput/pause changes. |
| D — CPU tuning | Same as better of B/C | Test `ActiveProcessorCount` or GC threads **one variable at a time** | Hold constant | Identify CPU contention / GC work balance. |
| E — Placement policy | Same as chosen variant | Hold constant | Compare pinning/interleave/local policy under control | Test effects of OS node placement. |

**Do not simultaneously change** JVM version, heap, thread count, allocator, OS affinity, and workload, and then attribute all differences to `UseNUMA`. Results should record:

1. Exact JDK version, VM vendor, OS/kernel, NUMA node count, and CPUs per node.
2. `-Xms/-Xmx`, collector, relevant flags, page size/hugepages if any.
3. `cpu.max`/cpuset/mems, memory cgroup limit, and throttling behavior.
4. Application throughput (requests/s, jobs/s), p50/p95/p99 processing time.
5. GC pause count, p95/p99 pause, GC CPU cost, concurrent cycle duration, Full GC/evacuation failures if any.
6. CPU usage and memory locality: `numastat`, local/remote accesses via appropriate tools (with permissions).
7. Startup time, memory commit/RSS/peak, and OOM behavior.
8. Trial count, warm-up, variance, and median or distribution results, not just 1 measurement.

**Measure with real applications:** `G1AllocationDemo` only generates allocations and does not represent topology or production SLAs. To measure effectiveness, use a multi-threaded workload with production-like data distribution, sufficient duration, and warm-up separated from measurement.

### 15.1. Recognizing Good and Bad Outcomes

| Observation | Possible Indication | What to Check Next |
| --- | --- | --- |
| Throughput rises, remote memory drops, GC pauses stay stable | NUMA locality helped | Check CPU quota/throttling, stability across runs. |
| High CPU usage yet throughput does not rise | Too many threads / GC overhead | Inspect contention, GC phases, concurrent marking, run queue. |
| More frequent Young GCs | Higher allocation rate or smaller young generation | Inspect heap sizing/occupancy, object lifetime, STW logs. |
| Full GC / evacuation failure | Heap pressure, insufficient free regions, marking falling behind | Inspect old occupancy, marking cycles, heap headroom, and GC tuning. |
| `UseNUMA` on with no difference | Single node, small heap, OS limits, workload insensitive to locality | Verify logs and OS memory placement. |
| Enabling `AlwaysPreTouch` slows startup, raises RSS early | Pages touched at startup | Evaluate startup/SLA/memory cgroup instead of steady-state alone. |
| Node 0 runs out of memory while node 1 has free RAM | Overly strict `membind` / restricted `cpuset.mems` | Inspect OS policy; do not blindly raise `-Xmx`. |

## 16. Common Mistakes

| Misconception | Why It Is Wrong | How to Handle |
| --- | --- | --- |
| "`UseNUMA=true` always yields better performance." | Topology, OS constraints, thread migration, and workload determine results. | Run A/B tests and observe actual NUMA behavior. |
| "Java 14 G1 NUMA was only a preview and is obsolete." | JEP 345 integrated this capability into the JDK, and NUMA-related mechanisms remain in current JDKs. | Use a current stable JDK; check flags/docs for your exact version. |
| "N threads = N CPU cores." | Threads share CPU time; scheduling and blocking apply. | Check processor count/CPU quota/affinity and profile. |
| "`ActiveProcessorCount=8` grants 8 more CPUs." | It changes JVM heuristics, not cgroups or task affinity. | Align with the actual CPU budget. |
| "`ParallelGCThreads` is the number of threads always running." | Ergonomics/workload bound actual workers per pause. | Read GC task/phase logs. |
| "`ConcGCThreads` does not affect the app." | They run concurrently, competing with mutators for CPU. | Measure CPU saturation/throughput. |
| "CPU quota = NUMA node count." | Quota limits CPU time; nodes describe memory topology. | Check `cpu.max` and `numactl --hardware` separately. |
| "Setting `-Xmx` equal to memory limit is safe." | The JVM also uses native memory, thread stacks, metaspace, and buffers. | Leave headroom and monitor cgroup/peak RSS. |
| "`-Xmx` equals all physical pages already allocated." | Heap reservation/commit and page faults behave differently. | Inspect heap/OS mappings; distinguish reserved vs. committed. |
| "`AlwaysPreTouch` always speeds things up." | Can increase early startup/RSS and alter page placement. | Measure memory budget and startup. |
| "`--cpunodebind` automatically pins heap RAM." | CPU pinning and memory binding are separate mechanisms. | Choose memory policy intentionally. |
| "`--membind=0` is always safe." | When node 0 runs out of RAM, allocations can fail despite other nodes having RAM. | Check node capacity and fallback policy. |
| "One node is enough for NUMA optimization." | There is no cross-node local/remote difference to exploit. | Do not force `UseNUMA` if topology is unsuitable. |
| "`numastat -p` reflects only the Java heap." | Figures include many memory mappings. | Combine JVM logs/memory mappings and workload info. |
| "G1 is a real-time collector." | Pause goals are not hard deadline guarantees. | Measure pause percentiles and application SLAs. |
| "Seeing throughput change once proves NUMA did it." | Many noise variables: JIT, GC, CPU throttling, scheduler. | Repeat tests, isolate variables, use statistics. |

## 17. Self-Check Exercises

### Exercise 1 — Difference Between CPU Quota and CPU Affinity

A container has `cpu.max` indicating a quota equivalent to 2 CPUs, yet cpuset permits CPUs 0–7. Does this mean the app gets 8 full CPUs' worth of time?

**Answer:** No. The app can be scheduled onto any CPU in the cpuset, but total CPU time remains capped by the quota. `Runtime.availableProcessors()` may also apply ergonomics/container heuristics; check the actual runtime.

### Exercise 2 — `ActiveProcessorCount` and NUMA

When setting `-XX:ActiveProcessorCount=4` on a 2-NUMA-node server, what changes?

**Answer:** HotSpot treats the system as having 4 active processors for many heuristics, including GC threads; it **does not** move RAM to another node or create 4 real cores. CPU/NUMA placement is still governed by OS/cgroup/other flags.

### Exercise 3 — Parallel vs. Concurrent GC Threads

An application sees higher p99 latency due to long GC pauses. Is raising `ConcGCThreads` guaranteed to shorten those pauses?

**Answer:** No. `ConcGCThreads` adjusts concurrent marking; inspect G1 logs to identify the cause. STW phases require analyzing `ParallelGCThreads`, heap/regions, evacuation, and object profiles; adding concurrent workers can even contend for CPU.

### Exercise 4 — Single NUMA Node

A process is allowed to use CPUs and RAM only on node 0. Is `UseNUMA` guaranteed to improve throughput compared to off?

**Answer:** No. There is no multi-node locality to optimize; the JVM may disable the NUMA mechanism, and a single-node policy already prevents remote accesses to other nodes within those bounds.

### Exercise 5 — Thread Migration

Thread A allocates many objects while running on node 0, then the scheduler moves it to node 1. Do accesses to old objects automatically become local immediately?

**Answer:** No. Objects/pages may remain on node 0; accesses from node 1 can be remote until page migration/evacuation or another appropriate placement change occurs. Do not assume the JVM immediately moves every object to the new node.

### Exercise 6 — Container Memory Capacity

A JVM has a 4 GiB container memory limit and `-Xmx4g`, and the application creates many threads/direct buffers. Is it guaranteed not to be OOM killed before the heap fills?

**Answer:** No. Native memory and non-heap components also consume the container's budget; exceeding the total limit can trigger an OS kill.

### Exercise 7 — `numactl`

What is the difference between `--cpunodebind=0` and `--membind=0`?

**Answer:** The former restricts process execution to CPUs on node 0; the latter restricts memory allocations to node 0. The two mechanisms can be applied independently; using one does not automatically enforce the other.

### Exercise 8 — `UseNUMA` Does Not Speed Things Up

You enable `-XX:+UseNUMA`, yet throughput does not change. Can you conclude the mechanism is ineffective on all machines?

**Answer:** No. Check actually usable NUMA nodes, OS memory policy, CPU affinity, heap/workload size, thread migration, logs, and then A/B test. A result on one topology does not generalize to all topologies.

### Exercise 9 — `ParallelGCThreads` Value from Flags

`PrintFlagsFinal` reports `ParallelGCThreads=8`; does every GC pause use exactly 8 workers?

**Answer:** Not necessarily. This is the configured/maximum count; G1 may use fewer workers based on heap size, phase, and actual work. Check GC task/phase logs to verify.

### Exercise 10 — `-Xms` and `AlwaysPreTouch`

You set `-Xms` equal to `-Xmx` and enable `AlwaysPreTouch`. Why does startup slow down or memory RSS rise early?

**Answer:** The JVM touches committed pages at startup, forcing the OS to back them early. That is the trade-off of startup/memory footprint against stabilizing memory backing; NUMA placement must also be re-measured.

### Exercise 11 — Choosing Metrics

You want to prove NUMA-aware G1 benefits a service. Is looking only at GC pause count enough?

**Answer:** No. You need throughput, p95/p99 latency, CPU utilization/throttling, GC pause duration, memory locality, node balance, allocation rate, and statistics across multiple runs under identical conditions.

### Exercise 12 — NUMA and Old Objects

G1 creates a new object on node 0, and the object survives long enough to be promoted to old. Is the object guaranteed to stay on node 0 forever?

**Answer:** No. JEP 345 focuses locality on young allocation/GC; old/humongous regions follow different distribution strategies. Both the OS and GC can change placement; there is no invariant locality promise across an object's entire lifetime.

## 18. Checklist for Applying in Real Environments

1. **Verify runtime:** JDK vendor/build and active GC; `-XX:+UseG1GC` when an explicit baseline is needed.
2. **Record topology:** CPU/node/socket/memory capacities; `numactl --hardware`, `lscpu`.
3. **Record limits:** cgroup CPU quota, cpuset CPUs/mems, memory limit; any overrides applied by orchestrators.
4. **Read the JVM view:** `availableProcessors()`, `PrintFlagsFinal`, `-Xlog:os+container=trace`.
5. **Verify G1 settings:** `ParallelGCThreads`, `ConcGCThreads`, `UseNUMA`, heap size/pause goal.
6. **Distinguish node/region/thread:** a NUMA node is not a G1 region; worker count is not real CPU count.
7. **Inspect GC logs:** STW phases, concurrent marking, CPU costs, Full GC/evacuation failures.
8. **Inspect memory placement:** OS memory policy, `numastat`, mappings, node imbalance; do not use a single log line as proof.
9. **Keep headroom:** heap must not consume the entire container limit, especially with many threads/native buffers.
10. **Run fair A/B tests:** NUMA off/on and CPU/placement one variable at a time, with warm-up and multiple repetitions.
11. **Watch SLAs:** throughput alongside p95/p99 application latency; G1 pause goal is not hard real-time.
12. **Deploy safely:** version-control JVM flags, keep a rollback plan, and benchmark on the exact target JDK/OS/CPU topology.

## 19. Current References

1. [JEP 345 — NUMA-Aware Memory Allocation for G1](https://openjdk.org/jeps/345): official design introducing NUMA-aware young allocation into G1 in JDK 14; read to understand principles, without treating every implementation detail as immutable.
2. [Oracle Java SE 25 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html): regions, young/old, parallel/concurrent phases, and ergonomic defaults.
3. [Oracle Java SE 25 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html): balancing throughput/pauses, `ConcGCThreads`, refinement workers, `AlwaysPreTouch`, and diagnostic logs.
4. [Oracle Java SE 25 — `java` tool reference](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:+UseNUMA`, `-XX:ActiveProcessorCount`, `-XX:+UseContainerSupport`, `-XX:ParallelGCThreads`, `-XX:ConcGCThreads`, `-Xlog`.
5. [Oracle Java SE 25 — `Runtime.availableProcessors()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html#availableProcessors()): processor count reported by the JVM, not NUMA node count.
6. [Oracle Java SE 25 — `GarbageCollectorMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): collector info used in the `G1ResourceProbe` example.
7. [Oracle Java SE 25 — Unified Logging in `java`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#enable-logging-with-the-jvm-unified-logging-framework): log tags, levels, and `-Xlog` syntax.
8. [Linux kernel — NUMA Memory Policy](https://www.kernel.org/doc/html/latest/admin-guide/mm/numa_memory_policy.html): memory policies, cpusets, and the relationship between policies and OS limits.
9. [Linux `numactl(8)` manual](https://man7.org/linux/man-pages/man8/numactl.8.html): `--cpunodebind`, `--membind`, `--localalloc`, `--interleave`, and checking NUMA topology.
10. [Oracle JDK 14 Release Notes — JEP 345](https://www.oracle.com/java/technologies/javase/14-relnote-issues.html): initial milestone and described young/old/humongous mechanisms.
11. [JDK HotSpot source — Linux NUMA policy/validation](https://github.com/openjdk/jdk/blob/master/src/hotspot/os/linux/os_linux.cpp): checks actual NUMA conditions such as single-node or CPU/memory node mismatch in recent implementations; source changes by release, so cross-check your running JDK tag.

**Key takeaway:** G1 tries to leverage **CPU parallelism** for GC and **NUMA memory locality** for allocating young objects. CPU quotas, affinity, and allowed memory nodes can constrain both. `-XX:ActiveProcessorCount` adjusts **heuristics**, `-XX:+UseNUMA` provides **NUMA-aware capability** when the platform permits, and `numactl`/cgroups shape actual OS constraints. Measure on a real workload rather than promising a flag always makes an application faster.