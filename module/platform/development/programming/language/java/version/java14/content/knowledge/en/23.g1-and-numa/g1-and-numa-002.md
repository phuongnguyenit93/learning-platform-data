# NUMA Nodes and Local vs. Remote Memory Access Costs in G1 GC

## 1. Why Can the Same RAM Read Take Different Amounts of Time?

On a machine with **Non-Uniform Memory Access (NUMA)**, the time a CPU takes to access RAM depends on **which CPU performs the access** and **which NUMA node holds the physical memory page**. Not all main memory is equidistant from every CPU.

A **NUMA node** is typically a group of processing and memory resources that are hardware-close to one another. A multi-socket CPU machine is an intuitive example, though **you should not strictly equate one NUMA node with one CPU socket**: how firmware, the operating system, and hardware partition topology can create multiple nodes within a single socket or nodes with differing characteristics.

- **Local memory access:** a thread running on a CPU belonging to one node reads/writes a RAM page located on the node near that CPU.
- **Remote memory access:** a CPU on one node reads/writes RAM placed on another node, having to traverse interconnects/cache-coherency paths and corresponding system resources.
- **NUMA locality:** the degree to which work can access data on the node near the running CPU.
- **NUMA distance:** a metric expressing relative distance/cost between nodes, such as what Linux exposes via `/sys/devices/system/node/nodeX/distance`. This is **not an absolute number of nanoseconds**.

Typically, *remote* RAM access has higher latency and may have tighter bandwidth limits than *local* access. However, the actual difference depends on machine architecture, cache hits/misses, memory controllers, inter-node links, load contention, and operating system policies. There is no universal "remote is always exactly 2x slower" ratio applicable to every machine.

**Java connection:** The G1 Garbage Collector gained NUMA-aware memory allocation optimization in JDK 14 (JEP 345). Modern JDKs still provide the HotSpot option `-XX:+UseNUMA`, but **having a NUMA-aware allocator does not mean the JVM guarantees every object always stays near the accessing thread**.

## 2. Two-NUMA-Node Model: "Local" and "Remote" Are Relative Concepts

Imagine a system with two nodes:

~~~text
        NUMA NODE 0                      NUMA NODE 1
  +----------------------+        +----------------------+
  | CPUs: 0,1,2,3        |        | CPUs: 4,5,6,7        |
  | Memory: RAM node 0   |        | Memory: RAM node 1   |
  +----------------------+        +----------------------+
        |    local                        |    local
        |                                 |
        +====== interconnect =============+
                 cross-node traffic
~~~

Suppose a thread is running on a **CPU belonging to node 0**:

- Reading a memory page on **node 0** is a **local** access.
- Reading a memory page on **node 1** is a **remote** access.

If the operating system later moves the thread to a **CPU belonging to node 1**, while the data remains on node 0, **the same data region** that was previously local can now become remote. Thus, "local" is not an immutable label of a Java object; it depends on the **executing CPU ↔ memory page** pair at the moment of access.

Example of a **hypothetical distance matrix for illustration**, not hardware measurements:

| CPU on node | RAM node 0 | RAM node 1 |
| --- | ---: | ---: |
| **Node 0** | 10 (local) | 20 (remote) |
| **Node 1** | 20 (remote) | 10 (local) |

In this table, `10` and `20` are **relative distance units**. You must not conclude 10 ns and 20 ns, or conclude that an actual machine has an exact 1:2 latency ratio. On Linux, the `distance` table may resemble this format, but the values depend on topology.

### Why Is Remote Usually More Expensive?

A DRAM access may pass through CPU caches, memory controllers, and the interconnect network between nodes. If the data is on another node, the path may be longer, incurring extra transfer and cache-synchronization overhead. When multiple threads concurrently use remote memory, **interconnect bandwidth** can also become a bottleneck, even if single-read latency does not change much.

Distinguish between:

1. **Cache hit:** reading data already present in a cache near the CPU; the read may not reach RAM at all, making it very hard to use for estimating NUMA DRAM latency.
2. **Local DRAM:** data is not found in cache and must be fetched from RAM near the CPU.
3. **Remote DRAM:** must access RAM located on another node; inter-node links can increase latency and reduce throughput.
4. **Load effects:** even on the same topology, different running thread counts, memory controller activity, memory configuration, and system pressure will yield different numbers.

Therefore, a Java benchmark reading an array of a few KB may only reflect **CPU cache**, not local/remote DRAM costs.

## 3. How Does NUMA Affect Java Applications?

An application may create an object on one thread while that object is read by many other threads. The path typically involves:

~~~text
Java thread running on CPU node A
        |
        v
Requests JVM to allocate an object
        |
        v
JVM / collector chooses a suitable heap region
        |
        v
Operating system maps physical memory pages
        |
        v
Thread accesses object (may be on node A or B)
        |
        v
Local or remote depending on actual CPU node and RAM node
~~~

There are at least **three independent decisions**:

- **Which CPU the thread runs on:** the Linux scheduler, CPU affinity, cpuset/cgroup, or container configuration can cause a thread to change location.
- **Which NUMA node memory pages are placed on:** memory allocation policy, first-touch, OS page placement/migration, and JVM memory distribution requests.
- **Where the object lives in the Java heap:** the collector manages heap regions and can allocate and copy objects across garbage collection cycles.

Note that **a Java object does not directly carry a "NUMA node ID" in the Java SE API**. Physical data resides in operating system **memory pages**, while G1 manages **heap regions** at the JVM level. One region may span multiple OS pages; the count and size at each layer do not necessarily align one-to-one.

Consequence: a thread that originally allocated an object on a local node **is not guaranteed** to keep that object near the thread forever. The thread can migrate, GC can relocate the object, a region can be accessed by multiple different threads, or the OS may not fulfill every placement preference exactly.

## 4. G1 GC and NUMA: What Does JEP 345 Solve?

**Garbage-First (G1)** is a collector designed for multi-CPU environments, large heaps, and balancing throughput with GC pause times. G1 divides the heap into many **regions** of equal size, containing eden, survivor, old regions, and regions dedicated to humongous objects.

In a NUMA context, the issue is:

- A thread on node A may frequently allocate new objects.
- If the object's memory is mostly allocated on RAM node B, the workflow will have to read/write **remote memory** once heap data is no longer in cache.
- When young GC copies surviving objects, if the copy is placed on another node, existing locality can degrade again.
- Increased remote traffic can hurt throughput and latency, especially on multi-node machines and memory-intensive workloads.

**JEP 345: NUMA-Aware Memory Allocation for G1** (introduced in **JDK 14**) improved G1's NUMA-aware allocation. The Oracle JDK 14 Release Notes state that G1 attempts to **allocate and keep objects on the same NUMA node in the young generation across GCs** when the appropriate feature is enabled.

A high-level view of this strategy:

1. The JVM/collector detects the NUMA nodes available to the process.
2. G1 tries to prefer heap regions belonging to the node near the allocating thread.
3. When copying surviving objects during a **young collection**, GC tries to preserve useful locality instead of distributing completely node-blindly.
4. The system still needs to share memory and accommodate long-lived objects, humongous objects, different threads, and heap pressure.

**Distinguish current conceptual knowledge from historical details:** JDK 14 documentation describes the initial JEP 345 implementation as attempting to distribute **Old/Humongous regions** across nodes via interleaving, while young-to-old placement did not guarantee equivalent locality. This was the **scope of the mechanism when the JEP was introduced**, not an immutable guarantee that all future G1 releases have those exact heuristics. For your running JDK version, rely on its own release notes and logging.

G1's optimization is **best effort**. It is not a system that guarantees "100% of objects are read from local RAM," and it does not eliminate the need to consider thread scheduling, container placement, OS memory policy, or application behavior.

## 5. How Is NUMA Cost Represented and Understood?

There are two **different** ways to describe it:

### 5.1. Relative NUMA Distance

Linux can provide `/sys/devices/system/node/node0/distance` and topology data via `numactl --hardware`. Numbers such as `10 20` are typically **distance/relative cost**.

They indicate something about near/far relationships in the topology **as reported by the OS**, but they are **not** DRAM read times in nanoseconds. Reading distance does not measure bandwidth, cache misses, load levels, or Java throughput.

### 5.2. Actual Latency and Bandwidth

If you want to know how much time remote access costs, you need to **benchmark on target hardware** with a workload designed to access DRAM, controlling CPU affinity, memory placement, and minimizing interference from caches or load contention.

Theoretical model example:

~~~text
T_average ≈ p_local * T_local + (1 - p_local) * T_remote
~~~

Where:

- `p_local`: fraction of actual DRAM accesses going to the local node.
- `T_local`: average latency of a local access.
- `T_remote`: average latency of a remote access.

This is only a **simple linear model to explain intuition**. Real programs involve prefetching, caches/coherence, multiple concurrent memory requests, queueing, and bandwidth bottlenecks, so total latency/throughput does not necessarily follow the formula directly.

If `T_remote > T_local`, reducing the remote access ratio **can** help improve average latency. However, you must measure under real conditions to know **by how much** and whether the gain outweighs scheduler/pinning/migration costs.

## 6. Java 17+ Program #1: Illustrating Local/Remote with a Relative Matrix

The purpose of this program is to **demonstrate the logic of the CPU node ↔ memory node relationship**, not to measure the RAM speed of the machine running it.

Create file **`NumaLocalityModelDemo.java`**:

~~~java
public class NumaLocalityModelDemo {
    private static final int[][] DISTANCE = {
            {10, 20},
            {20, 10}
    };

    static String access(int cpuNode, int memoryNode) {
        boolean local = cpuNode == memoryNode;
        return (local ? "local" : "remote")
                + "(distance=" + DISTANCE[cpuNode][memoryNode] + ")";
    }

    public static void main(String[] args) {
        System.out.println("cpu0-memory0=" + access(0, 0));
        System.out.println("cpu0-memory1=" + access(0, 1));
        System.out.println("cpu1-memory1=" + access(1, 1));
        System.out.println("cpu1-memory0=" + access(1, 0));
        System.out.println("localPlusRemote="
                + (DISTANCE[0][0] + DISTANCE[0][1]));
        System.out.println("twoLocal="
                + (DISTANCE[0][0] + DISTANCE[1][1]));
        System.out.println("illustrationOnly=true");
    }
}
~~~

Compile and run (JDK 17+):

~~~bash
javac --release 17 -encoding UTF-8 NumaLocalityModelDemo.java
java NumaLocalityModelDemo
~~~

**Verified stdout:**

~~~text
cpu0-memory0=local(distance=10)
cpu0-memory1=remote(distance=20)
cpu1-memory1=local(distance=10)
cpu1-memory0=remote(distance=20)
localPlusRemote=30
twoLocal=20
illustrationOnly=true
~~~

Reading the output:

- `cpu0-memory0` and `cpu1-memory1` are **local** because CPU and RAM share the same node in the model.
- `cpu0-memory1` and `cpu1-memory0` are **remote** because the access crosses to another node.
- The two values `localPlusRemote=30` and `twoLocal=20` are just sums of **hypothetical scores** showing that remote accesses can make the total cost higher.
- The line `illustrationOnly=true` serves as a reminder that the program **does not use Linux NUMA APIs**, does not read physical page locations, does not measure latency, and does not prove `20/10` is a real timing ratio.

To measure a real machine, you must inspect OS topology and design a benchmark controlling thread and memory page placement; sections 8 and 9 outline that approach.

## 7. Launching G1 and Understanding the Current `UseNUMA` Option

Relevant HotSpot flags:

| Option | Meaning | Points to Note |
| --- | --- | --- |
| `-XX:+UseG1GC` | Selects the G1 collector | G1 is often the default collector on modern HotSpot servers |
| `-XX:+UseNUMA` | Requests optimizations for NUMA architectures | Actual effectiveness depends on JVM, GC, OS, and topology |
| `-XX:-UseNUMA` | Disables corresponding NUMA optimizations when supported | Can be used as a controlled baseline configuration |
| `-XX:+PrintFlagsFinal` | Prints final JVM flag values | Shows whether `UseG1GC` and `UseNUMA` are true or false |
| `-Xlog:numa*=debug` | Enables unified logging for HotSpot NUMA-related tags | Log level and actual details depend on JDK/hardware; does not guarantee NUMA lines always appear |
| `-Xlog:gc*=info` | Logs GC activities using unified logging | Supplements G1 observation; does **not** become a NUMA latency measurement |

Oracle JDK 25/27 still documents `-XX:+UseNUMA`, while stating that **the default value depends on the garbage collector**. Therefore, do not claim the flag is always enabled or disabled by default across every Java/GC version.

Suggested command on a **multi-NUMA-node Linux** machine with a supporting JVM:

~~~bash
java -XX:+UseG1GC -XX:+UseNUMA -Xlog:numa*=debug -Xms2g -Xmx2g -jar app.jar
~~~

This is an **operational example**, not a benchmark run in this lesson and not an optimal configuration for every application. Replace `app.jar` with your program, choose an appropriate heap size, confirm the flags/log tags are supported by your JVM, and inspect actual results.

Check effective flags:

~~~bash
java -XX:+UseG1GC -XX:+UseNUMA -XX:+PrintFlagsFinal -version 2>&1 | grep -E 'UseG1GC|UseNUMA'
~~~

If the JVM prints `UseNUMA = false` even though you passed `-XX:+UseNUMA`, the system may not support that NUMA mode under current conditions. Do not rely on the command line parsing successfully to claim the allocator is placing pages by NUMA.

**Limited verification result on Windows JDK 24.0.2:** when run with `-XX:+UseG1GC -XX:+UseNUMA -XX:+PrintFlagsFinal`, the test machine returned `UseG1GC=true` but `UseNUMA=false`. This illustrates that **a requested flag may not take effect** on every OS/JVM, not a conclusion that every JDK build on Windows behaves identically.

**Do not apply blindly to production:** only consider toggling NUMA on real hosts with multiple nodes and performance evidence. Many small JVMs on a single-node machine or CPU/memory-constrained containers may see no meaningful benefit.

## 8. Checking Actual NUMA Topology on Linux

The following commands are for **Linux** and require sysfs access and `numactl`/`numastat` utilities. They **were not run on a multi-NUMA-node Linux machine in this lesson**, because the test environment was Windows. These are standard system-inspection commands supported by Linux documentation.

~~~bash
# Check nodes, CPU lists, RAM, and relative distances.
numactl --hardware

# Online node indices.
cat /sys/devices/system/node/online

# Distances from node0 to other nodes (if node0 exists).
cat /sys/devices/system/node/node0/distance

# CPUs belonging to node0.
cat /sys/devices/system/node/node0/cpulist

# Show NUMA policy of the current process.
numactl --show
~~~

**Hypothetical illustrative** sample, not measured output:

~~~text
node 0 cpus: 0 1 2 3
node 1 cpus: 4 5 6 7
node distances:
node   0   1
  0:  10  20
  1:  20  10
~~~

When reading:

- `node 0 cpus` are the logical CPUs attached to node0 at the OS level; it is **not the total number of Java threads**.
- `node distances` is a matrix of **relative costs reported by the OS**; you cannot turn `20` into "20 ns latency" just by reading this file.
- A host reporting **one NUMA node** has no "other remote node" access in the process-visible topology; running G1 with a NUMA flag does not create a second node.
- Containers/cpusets can make a process's **permitted CPUs and memory nodes** narrower than the full host topology; check what resources are actually usable.
- Node topology and memory placement are OS/hardware data, not properties available via `System.getProperty("numa.node")` in Java SE.

### Observing a Process's Memory

On Linux with `numastat`:

~~~bash
numastat -p <PID>
~~~

The `<PID>` placeholder should be replaced with the actual Java process ID. Depending on the `numastat` version, the output summarizes how memory is distributed across nodes. Distinguish **how many pages currently reside on which node** from **the latency of each access**: memory on node A does not prove every CPU reading it is on node A.

You can combine this information with GC logs and application metrics, but do not treat a single `numa` log line as a standalone throughput measurement.

## 9. How to Design Targeted Local and Remote Experiments

When you have a **real multi-NUMA-node Linux** machine, you can use `numactl` to control experimental conditions. A simple method is keeping the process's CPU affinity on node0 while changing the memory node policy across two runs.

Illustrative example, **use only on machines where node0 and node1 are verified valid**, with sufficient RAM, permissions, and acceptable policy effects:

~~~bash
# Prefer node0 CPUs and allocate memory on node0: hypothetical local condition.
numactl --cpunodebind=0 --membind=0 \
  java -XX:+UseG1GC -Xms2g -Xmx2g -jar workload.jar

# Still node0 CPUs but force node1 memory: hypothetical remote condition.
numactl --cpunodebind=0 --membind=1 \
  java -XX:+UseG1GC -Xms2g -Xmx2g -jar workload.jar
~~~

**Do not use these two commands as general production configurations.** `--membind` is a strict binding policy; if the bound node lacks memory or is outside the allowed cpuset, allocation can fail. In real workloads, a process also has JVM/GC threads, native memory, I/O, and OS activity; calling a run "100% local" just because of a flag is **oversimplifying**.

For reliable conclusions, you need to:

1. Verify topology, RAM per node, CPU affinity, and the node set the process is permitted to use before running.
2. Keep the **same JDK/collector, heap, input, worker thread count, warmup, and load conditions** across runs.
3. Run long enough to get past JVM warmup/JIT, measure multiple times, and examine medians, percentiles, variance, and resources.
4. Measure **metrics that matter to the application**: throughput, p95/p99 latency, GC pause time, CPU utilization, page faults, and memory bandwidth if tools allow.
5. Observe `numastat -p PID` or equivalent monitoring to verify there is actually a difference in memory placement.
6. Avoid benchmarks whose data fits entirely in cache; data must have access patterns representative of DRAM or real applications.
7. Only after establishing the hardware local/remote difference should you additionally compare **G1 with `UseNUMA` on/off** under controlled conditions.
8. Record factors outside the JVM: Linux NUMA balancing, process migration, cgroup/cpuset, shared host contention, huge pages, and kernel version.

**Important:** comparing local/remote using `numactl` is one type of experiment; comparing `-XX:+UseNUMA` against `-XX:-UseNUMA` is another. Do not mix the two results to claim G1 "reduces remote latency by X%" without distinguishing hardware cost from collector behavior.

## 10. Java 17+ Program #2: Confirming G1 Is Active Without Claiming to Measure NUMA

Java SE has standard APIs to observe **GC beans, heap, and CPU count**, but no guaranteed portable API that returns the **NUMA node of every Java object**. The following program only verifies the G1 environment and explicitly states that limitation.

Create file **`G1EnvironmentDemo.java`**:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;

public class G1EnvironmentDemo {
    public static void main(String[] args) {
        boolean g1Selected = false;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            if (bean.getName().startsWith("G1 ")) {
                g1Selected = true;
            }
        }
        if (!g1Selected) {
            throw new AssertionError("Run this demonstration with -XX:+UseG1GC");
        }

        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        System.out.println("g1Selected=" + g1Selected);
        System.out.println("heapMaxPositive="
                + (memory.getHeapMemoryUsage().getMax() > 0));
        System.out.println("processorsPositive="
                + (Runtime.getRuntime().availableProcessors() > 0));
        System.out.println("numaNodeFromStandardJavaAPI=not-exposed");
    }
}
~~~

Compile and run on HotSpot/OpenJDK JDK 17+:

~~~bash
javac --release 17 -encoding UTF-8 G1EnvironmentDemo.java
java -XX:+UseG1GC -Xmx256m G1EnvironmentDemo
~~~

**Verified stdout on HotSpot/OpenJDK:**

~~~text
g1Selected=true
heapMaxPositive=true
processorsPositive=true
numaNodeFromStandardJavaAPI=not-exposed
~~~

Explanation:

- `ManagementFactory.getGarbageCollectorMXBeans()` provides JVM GC metadata; in HotSpot with G1, GC bean names start with `"G1 "`.
- `heapMaxPositive=true` confirms `-Xmx256m` yields a positive heap limit; it does **not** determine which node memory pages belong to.
- `processorsPositive=true` only confirms the JVM sees more than 0 processors; it does **not** tell how many NUMA nodes exist, because CPU count does not equal node count.
- The line `numaNodeFromStandardJavaAPI=not-exposed` is an intentional message distinguishing JVM management info from topology/physical placement. It is not the result of an API query that finds an object's node.
- GC bean names are implementation details that may differ on other JVMs. This example targets HotSpot/OpenJDK; the `startsWith("G1 ")` check **is not a universal standard for identifying every GC across all Java virtual machines**.

In other words: the program can confirm **G1 is selected**, but `ManagementFactory` alone cannot be used to claim objects reside on node0 or to measure the local/remote access ratio.

## 11. When Does NUMA Locality Help and When Is the Benefit Unclear?

NUMA locality is likely worth considering when:

- The machine has multiple physical/logical NUMA nodes **actually used by the process**, not merely many cores within one node.
- The heap/object working set is large with heavy DRAM access, making remote memory costs visible.
- Many threads allocate and consume most data near where they run; locality can optimize along those groupings.
- Remote links or bandwidth are under load, and profilers/OS counters show significant remote accesses.
- Placement can be controlled or at least the impact of NUMA tuning can be measured and verified.

It may offer **little improvement or be hard to prove** when:

- Only one node is available, or a container/cpuset restricts to one node.
- The working set mostly fits in CPU caches with little RAM access.
- Objects are widely shared across threads on multiple nodes; there is no single "local for all" location.
- The scheduler frequently migrates threads, the OS auto-balances memory pages, or GC relocates objects.
- The real bottleneck is lock contention, I/O, database, network, or algorithms, not NUMA.
- The overhead of enforcing affinity, migration, and lost load-balancing outweighs local memory gains.
- The workload/OS does not support or ignores `UseNUMA`, even when the option is passed.

Do not cite a fixed improvement percentage for all applications. JEP 345 and historical benchmarks help explain the **potential** of NUMA-aware allocation, but **do not replace dedicated measurements for your running application on your current JDK/OS/hardware**.

## 12. Common Misconceptions

**Mistake 1 — "A NUMA node is one core."**  
False. A node typically includes multiple CPUs/CPU threads and a memory region; you cannot count cores to deduce the number of NUMA nodes.

**Mistake 2 — "A NUMA node always equals one CPU socket."**  
Not necessarily. Hardware configuration, BIOS/firmware, and the OS can partition nodes differently from socket boundaries.

**Mistake 3 — "Node0 always has RAM close to every CPU."**  
False. Local/remote is relative to the executing CPU. Node0 is local to CPUs on node0, but remote to CPUs on other nodes.

**Mistake 4 — "NUMA distance=20 means 20 ns."**  
False. Linux `distance` data is a **relative distance metric**, not a direct latency measurement.

**Mistake 5 — "Once a thread creates an object, the object always stays near the thread."**  
False. The thread can migrate nodes, GC can move the object, the OS can place/migrate pages, and data can be shared across multiple nodes.

**Mistake 6 — "JEP 345 makes all old objects in G1 always local."**  
False. The initial enhancement focuses on young generation locality; there is no such universal guarantee. Specific heuristics can evolve across JDK versions.

**Mistake 7 — "Enabling `UseNUMA` means NUMA optimization is definitely active."**  
False. You must verify the effective flag and supporting topology. A JVM may report `UseNUMA=false` in practice even though the command line requested it.

**Mistake 8 — "If the heap has many regions, each region must be a NUMA node."**  
False. Heap regions are G1's management unit; NUMA nodes are OS/hardware topology. One node contains many regions, and each region spans multiple OS pages.

**Mistake 9 — "Forcing all threads onto one node is always better."**  
Not necessarily. If the node becomes overloaded or runs low on RAM, forcing affinity/membind can reduce throughput or cause allocation failures.

**Mistake 10 — "Running a small-array microbenchmark measures NUMA DRAM."**  
Unreliable. The array may reside mainly in CPU cache; JVM JIT, warmup, prefetching, and concurrent load easily dominate the measurement.

**Mistake 11 — "`-XX:+UseG1GC` automatically enables all NUMA optimizations."**  
Do not infer that. The value and effectiveness of `UseNUMA` depend on GC/JVM/OS and must be checked separately.

**Mistake 12 — "`numastat -p` gives us per-Java-object latency."**  
No. It gives process memory distribution statistics, not per-access latency or the node of an arbitrary Java object.

**Mistake 13 — "Remote RAM is always slower by an exact fixed factor."**  
False. CPU caches, interconnects, memory bandwidth, topology, and load determine real performance.

**Mistake 14 — "Seeing a benchmark improve means it was caused by G1 NUMA."**  
Not necessarily. You must compare the same JDK/heap/workload and separate changes in NUMA policy, GC, topology/CPU affinity, and noise sources.

## 13. Practical Checklist When Handling G1 + NUMA Performance

1. **Identify topology**: at least how many NUMA nodes, which CPUs belong to which node, and available RAM per node?
2. **Identify workload**: is the heap large or small, is per-thread object locality clear, or is data widely shared?
3. **Check G1**: verify `UseG1GC` and JVM version instead of assuming from the `java` command alone.
4. **Check actual `UseNUMA`**: inspect `PrintFlagsFinal` and logs, do not rely solely on the input option.
5. **Inspect OS policy**: affinity, cpuset/container, NUMA balancing, page placement, and resource limits.
6. **Measure before changing**: throughput, tail latency, GC pauses, CPU utilization, memory bandwidth, and per-node memory distribution.
7. **Form a testable hypothesis**: e.g., "remote traffic is high when node1 workers continuously read data on node0."
8. **Change one factor at a time**: default, `UseNUMA` on, `UseNUMA` off, or node policy in separate runs; do not arbitrarily mix heap and thread count changes.
9. **Repeat trials**: warm up sufficiently, collect multiple samples, measure variance, and discard noisy runs with external load.
10. **Assess trade-offs**: locality may improve while fairness, throughput, GC pauses, or resource utilization degrade.
11. **Avoid optimizing single-node machines**: if there is no useful remote node, forcing NUMA has no clear purpose.
12. **Document JDK/OS/hardware**: benchmark numbers must include the environment; do not promise identical results on another machine.

## 14. Self-Check Questions

**Question 1.** A CPU on node0 reads RAM on node1—is this local or remote?  
**Answer:** **Remote**, because the CPU and memory belong to two different nodes.

**Question 2.** If a thread moves from CPU node0 to CPU node1 while the data remains on RAM node0, can locality change?  
**Answer:** **Yes**. Data that was local to CPU node0 can become remote to CPU node1.

**Question 3.** `numactl --hardware` shows two nodes with distances 10 and 20; does this mean remote latency is 20 ns?  
**Answer:** **No**. These are relative distance values provided by the operating system, not nanoseconds.

**Question 4.** Which JDK introduced JEP 345, and what does it aim to improve?  
**Answer:** JDK 14. It makes G1 more NUMA-aware when allocating/retaining young objects to increase the chance of local memory access.

**Question 5.** Does running `-XX:+UseNUMA` prove every object is local?  
**Answer:** **No**. You must check whether the flag is effective, topology, OS placement, and workload; the mechanism only attempts to optimize.

**Question 6.** Does Java's `GarbageCollectorMXBean` return the NUMA node of an arbitrary object?  
**Answer:** **No**. It is used to observe GC information, not as a portable API to query physical page mapping.

**Question 7.** Do many cores on one NUMA node mean multiple NUMA nodes?  
**Answer:** **No**. Core count and NUMA node count are two distinct metrics.

**Question 8.** Why is a small object array benchmark insufficient to conclude how much slower remote DRAM is?  
**Answer:** The data may sit in CPU cache; proper measurement methodology and control over CPU/memory placement are required.

**Question 9.** `numastat -p PID` reports pages on node0. Are all accesses guaranteed to be local?  
**Answer:** **No**. Threads may run on different nodes; placement statistics do not measure each individual access.

**Question 10.** When should you avoid actively forcing `numactl --membind`?  
**Answer:** When nodes/sufficient RAM/permissions have not been verified, when the workload has not been measured, or in production where strict binding can cause out-of-memory failures and reduce load-balancing capability.

## Official Documentation and Further Reading

- **OpenJDK JEP 345 — NUMA-Aware Memory Allocation for G1** (added in JDK 14): https://openjdk.org/jeps/345
- **Oracle JDK 14 Release Notes — JEP 345**: describes G1 young NUMA locality goals, Old/Humongous differences, and the `-XX:+UseNUMA` flag: https://www.oracle.com/java/technologies/javase/14-relnote-issues.html
- **Oracle JDK 25 — Java Command**: `-XX:+UseNUMA` remains supported, default depends on collector; `-XX:+UseG1GC` and unified logging: https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- **Oracle JDK 25 — Garbage-First (G1) Garbage Collector**: heap regions, young/old, evacuation, and pause/throughput trade-offs: https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html
- **Oracle Java SE 17 — G1 GC Tuning**: recommends starting with defaults and measuring real workloads before tuning: https://docs.oracle.com/en/java/javase/17/gctuning/garbage-first-garbage-collector-tuning.html
- **Linux manual — numactl(8)**: `--hardware`, `--cpunodebind`, `--membind`, `--localalloc`, and `--show`: https://man7.org/linux/man-pages/man8/numactl.8.html
- **Linux kernel sysfs ABI — node distance/cpulist/meminfo**: https://www.kernel.org/doc/html/latest/admin-guide/abi-stable-files.html
- **Linux manual — numa(3)**: NUMA nodes, memory policies, and first-touch/page faults: https://man7.org/linux/man-pages/man3/numa.3.html