# Goals of NUMA-Aware Allocation in G1 Since Java 14

## 1. Focused Summary

**JEP 345 — NUMA-Aware Memory Allocation for G1**, integrated in **JDK 14**, adds the ability to allocate Java heap memory in the **Garbage-First Garbage Collector (G1 GC)** according to **NUMA — Non-Uniform Memory Access** hardware structure. The primary goal of this JEP is to **improve G1 performance on large machines with multiple NUMA nodes**, by **preferring to allocate and retain objects in memory close to where the Java thread or GC thread is executing**, thereby reducing high-latency remote memory accesses.

In brief:

- **Input:** multiple CPUs or CPU groups with different proximity to physical memory.
- **Problem:** a thread executing on node A that frequently reads/writes memory pages on node B pays the inter-node interconnect cost.
- **G1 enhancement:** organizes allocation in the **young generation**, especially **Eden** (new objects) and **Survivor** (objects surviving GC), with NUMA node awareness.
- **Expected outcome:** more **local memory** accesses, fewer **remote memory** accesses, potentially improving real-world throughput and latency.
- **Limitation:** this optimization is **best effort**; it does not guarantee every object always resides on the thread's node, does not automatically turn all of G1 into a NUMA scheduler, and **does not guarantee a fixed speedup percentage**.

In modern HotSpot, the key configuration for testing G1 NUMA is:

```bash
java -XX:+UseG1GC -XX:+UseNUMA -jar your-app.jar
```

This is an **illustrative command**, not a command guaranteed to be effective on every machine. `-XX:+UseG1GC` selects G1, while `-XX:+UseNUMA` **requests** NUMA optimization. The JVM/OS must still have an **available NUMA topology** and actual support. Check the **effective** flag, topology, and logs before drawing conclusions.

**What remains true in modern Java:** G1 NUMA awareness from Java 14 is a runtime/HotSpot enhancement that continues to be useful in modern JDKs; it is neither new Java language syntax nor a programming API that application code must call. Oracle JDK 25/27 still documents `-XX:+UseNUMA` in the `java` command reference.

This lesson uses only Java 17+ patterns and HotSpot options currently documented in active JDK releases; it does not present obsolete GC flags or recommend running unsupported Java 14 as a production default.

## 2. What Is NUMA and Why Does It Affect G1?

### 2.1. Non-Uniform Memory

In a simple **UMA (Uniform Memory Access)** architecture, RAM access time is assumed to be relatively uniform across CPUs. On a **NUMA** system, CPUs are organized into **nodes**, each attached to a portion of memory or a group of memory controllers.

Conceptual example:

```text
NUMA node 0                          NUMA node 1
+-------------------+                +-------------------+
| CPU cores group 0 |                | CPU cores group 1 |
| local RAM node 0  |                | local RAM node 1  |
+---------+---------+                +---------+---------+
          |                                    |
          +----------- interconnect ---------+
                    remote access
```

When a thread on a node 0 CPU reads a memory page on node 0, it typically experiences **lower access latency** than accessing a page on node 1. Actual cost depends on the CPU, interconnect, system load, caches, and whether the thread migrates CPUs.

Numbers often seen in illustrative diagrams, such as "local 80 ns, remote 140 ns," are **not hardware guarantees or Java benchmark figures**. Measure on a real machine and consult hardware specifications if quantitative comparison is needed.

**One socket does not necessarily equal one NUMA node**; the node count and structure depend on CPU/BIOS design and OS configuration. On a machine with one NUMA node or a container restricted to one node, **multi-node remote memory has no optimization opportunity of the kind JEP 345 targets**.

### 2.2. Impact on Allocation-Heavy Applications

A Java application handling requests across many threads may continuously create short-lived objects: request DTOs, collections, buffers, parser intermediates, serialization objects, computations, and so on. G1 allocates most new objects in **Eden regions**. If the RAM backing the Eden used by a thread lies far from the executing CPU node, many subsequent allocations and accesses may incur **remote-memory latency**.

During GC, live objects may be **evacuated/copied** to Survivor or Old regions. If destination region placement ignores NUMA, an object's physical location after GC can lose its prior locality.

JEP 345 targets exactly these two key opportunities in the **young generation**: **node-aware Eden allocation** and **node-aware Survivor allocation when GC copies objects**.

### 2.3. Distinguishing NUMA Locality from Cache Locality

- **CPU cache locality:** frequently used data is kept in L1/L2/L3 caches or accessed with favorable patterns.
- **NUMA memory locality:** RAM pages reside on a node closer to the CPU, avoiding interconnect traversal to a remote node.
- **G1 object placement:** the JVM chooses a suitable heap/region area to allocate objects; the operating system still determines backing physical pages.
- **CPU affinity/scheduling:** the OS decides which CPU a thread runs on over time.

These are related but **not identical**. Enabling NUMA-aware allocation does not automatically solve cache misses, CPU migrations, false sharing, contention, or application algorithms with poor locality.

## 3. G1 Manages the Heap in Regions

G1 divides the Java heap into many **equal-sized regions**. This is the management unit for allocation/reclamation, assigned roles over time:

| Region Type | Primary Role | Relation to JEP 345 Goals |
| --- | --- | --- |
| **Eden** | Receives most new objects created by application threads | Prefers allocation on the NUMA node of the running mutator |
| **Survivor** | Holds objects that survived young GC and were copied | Prefers destination region/buffer on the GC worker's NUMA node |
| **Old** | Holds long-lived or promoted objects | Does **not** carry the same per-thread locality commitment as Eden/Survivor |
| **Humongous** | Very large objects, needing multiple regions or placed in old generation | Distributed via a balancing/interleave strategy, not per-thread Eden placement |

G1 can reassign a region's role as memory demand changes; Eden, Survivor, and Old must not be viewed as three immutable physical areas in the heap. Modern JDKs continue to describe G1 as a regionalized, generational collector.

**Important:** a G1 region is a JVM concept, whereas a **NUMA node is defined at the physical CPU/RAM level**; each region is backed by one or more OS memory pages. The JVM can suggest a NUMA policy; the OS decides whether pages are actually allocated on the desired node, depending on permissions and available RAM.

### 3.1. A TLAB Is Not a NUMA Node

HotSpot usually allocates objects quickly in a **Thread-Local Allocation Buffer (TLAB)**, a per-thread allocation block that reduces contention when multiple threads create objects. JEP 345 **does not replace TLABs with nodes**; the enhancement is how G1 organizes the **backing allocation regions** so that TLABs and other allocations are more likely to receive NUMA-local memory.

For example, if four Java threads run on node 0: each thread can use its own TLAB, while the regions supplying memory are **preferred** to be on node 0. If the OS migrates a thread to node 1, existing objects' placement **does not automatically move instantaneously** with the thread.

### 3.2. G1 Regions Differ from OS Pages

Distinguish:

- **Object:** e.g., `new byte[2048]`.
- **TLAB / PLAB:** optimized allocation buffer for threads/GC workers.
- **G1 heap region:** JVM heap management unit.
- **OS memory page:** mapping unit from virtual memory to physical memory.
- **NUMA node:** group of CPUs and physical memory region.

A heap region can consist of many OS pages; with huge pages, the relationship can differ. Therefore, requesting NUMA-node placement at the G1 region level **is not a promise that every byte/page of the region is always placed strictly as desired**. Page size, huge pages, Linux policies, and RAM exhaustion can all affect placement.

## 4. Core Technical Goals of JEP 345

### 4.1. Overall Goal: Improving Performance on Large NUMA Machines

JEP 345 targets servers with multiple CPUs/NUMA nodes, especially applications with **significant heap sizes and allocation rates**. Increasing locality is expected to reduce remote memory access costs, improve CPU utilization and throughput, and in some workloads improve latency.

**This does not mean:** every Java 14+ application will run faster after adding `-XX:+UseNUMA`. If the heap and actual application mostly run/allocate on one node, or the workload is bottlenecked by disk, network, locks, or other GC pauses, the benefit may be zero or vary by configuration.

### 4.2. New Object Allocation Prefers the Java Thread's Node

Before this enhancement, G1 did not use NUMA-local regions per mutator thread at the granularity introduced by JEP 345. Afterward, G1 can maintain **mutator allocation regions per NUMA node**. When a Java thread requests memory and the JVM knows the CPU node it is running on, G1 **prefers** selecting an Eden allocation region corresponding to that node.

Conceptual diagram:

```text
Java thread T0 running on CPU node 0
    |
    v
G1 selects mutator allocation region preferring node 0
    |
    v
TLAB / new object in Eden region associated with node 0
    |
    v
Object access has a chance to use node 0 local RAM
```

This is a **placement preference**; it does not pin a Java thread to a node and does not require developers to call an API such as `allocateOnNode(0)`.

### 4.3. Preserving Locality for Objects Surviving Young GC

During a **young GC**, G1 copies surviving objects from Eden/old Survivor to a new Survivor or promotes them to Old.

JEP 345 extends locality into **Survivor evacuation**: GC workers can use per-NUMA-node Survivor allocation regions. A **Promotion-Local Allocation Buffer (PLAB)** helps workers copy multiple objects while reducing contention.

Diagram:

```text
Young GC / parallel GC workers
        |
        +--> worker on node 0
        |        |
        |        v
        |   PLAB / Survivor region preferring node 0
        |
        +--> worker on node 1
                 |
                 v
            PLAB / Survivor region preferring node 1
```

In this way, G1 tries **not to completely lose NUMA-locality benefits after every young collection**. However, where an object is copied still depends on the executing worker, available regions, and the OS; **there is no guarantee an object stays on the exact node where its creating thread ran** after every GC.

### 4.4. Distributing and Balancing Heap Regions

JDK 14 release notes explicitly state: for **Old and Humongous regions**, G1 attempts to **distribute them fairly evenly across NUMA nodes using strict interleaving**; placement of objects copied from young to old is effectively randomized under that strategy.

Two conclusions follow:

1. **Young Eden/Survivor** is the focus of per-thread/worker NUMA-aware placement in JEP 345.
2. **Old/Humongous** should not be described as always maintaining the same mutator locality as young. Memory regions must be balanced to avoid cramming the entire heap onto a single node.

Some detailed heuristics in HotSpot have continued to evolve across JDK releases. JDK 14 documentation serves as a milestone **explaining the design as introduced**, not a promise that all internal G1 structures in JDK 25+ remain unchanged. Base production operations only on **supported options and measurement results on the actual JVM**.

### 4.5. Goals *Not* Belonging to This JEP

JEP 345 **does not promise**:

- Changes to bytecode, Java syntax, `new`, or standard collection APIs.
- Making **every garbage collector** support NUMA the same way as G1; `-XX:+UseNUMA` behaves differently per collector.
- Automatically pinning threads to nodes or tuning affinity for the whole application.
- Ensuring the old generation always keeps objects on their birth node.
- Turning NUMA into a memory isolation/security boundary between tenants.
- Guaranteeing a fixed percentage increase in throughput or that every GC pause decreases.
- Replacing algorithm design, buffer sizing, data partitioning, and contention control in applications.

**Short answer to the topic:** the enhancement aims to improve **NUMA-local memory allocation for G1 on multi-node machines**, especially in Eden and Survivor, to **reduce remote-memory accesses and improve real-world performance when the workload fits**.

## 5. Conditions Required for G1 NUMA Optimization to Actually Take Effect

### 5.1. A NUMA Topology Visible to the JVM

A machine must have **multiple usable NUMA memory nodes**, and the OS/JVM must support it. For modern HotSpot, **Linux** is the appropriate hands-on environment to verify NUMA nodes, memory policies, and placement.

Check on Linux:

```bash
lscpu
numactl --hardware
```

These commands require the corresponding system tools (the `numactl` package may not be pre-installed). `lscpu` shows a CPU/node overview; `numactl --hardware` lists visible nodes and memory.

Do not test on a single-node laptop and conclude JEP 345 does not work, because **there are no distinct NUMA resources to compare**. Conversely, a multi-socket physical server **does not guarantee the JVM/container is permitted to use all nodes**.

### 5.2. Enabling G1 and Requesting NUMA Optimization

Standard HotSpot syntax still documented in JDK 25/27:

```bash
java -XX:+UseG1GC -XX:+UseNUMA -Xms4g -Xmx4g -jar your-app.jar
```

`-XX:+UseG1GC` selects G1; `-XX:+UseNUMA` requests the NUMA policy; `-Xms4g` and `-Xmx4g` here are only **example values for a machine with enough RAM**, not a mandatory heap size. In production, choose heap settings suited to load and memory limits.

For a baseline:

```bash
java -XX:+UseG1GC -XX:-UseNUMA -Xms4g -Xmx4g -jar your-app.jar
```

**Do not assume NUMA is enabled by default.** Modern documentation states that the default value of `UseNUMA` **depends on the garbage collector**. Even when `-XX:+UseNUMA` is passed, the JVM may still disable the optimization if the OS, topology, or bindings are unsuitable.

### 5.3. Checking the Effective Value, Not Just the Command Line

On Linux:

```bash
java -XX:+UseG1GC -XX:+UseNUMA -XX:+PrintFlagsFinal -version 2>&1 \
  | grep -E 'UseG1GC|UseNUMA'
```

Inspect the flag lines printed by the JVM, but do not treat the mere presence of `+UseNUMA` on the command line as proof that physical pages are placed on the right node. Check **OS/JVM logging**, CPU/memory node bindings, and NUMA page placement as well.

To view NUMA-related logs in a HotSpot version supporting this tag:

```bash
java -XX:+UseG1GC -XX:+UseNUMA -Xlog:numa*=debug \
  -jar your-app.jar
```

You can add `-Xlog:gc*=info` to observe GC activity. The `numa` tag was confirmed present in tested modern HotSpot builds; specific log contents depend on JDK, log level, and topology. **The absence of special NUMA lines in logs does not by itself prove whether the heap is optimized or not**: inspect flags, OS logs, and actual distribution.

### 5.4. Linux / Container Constraints That Can Nullify Benefits

- **cpuset CPU / mems:** a process or container can only use allocated CPUs/memory nodes. If only one memory node is available, the JVM cannot exploit two nodes.
- **CPU/memory node mismatch:** CPUs restricted to one node while memory is granted on another can make local allocation policies unsuitable or cause the JVM to disable them.
- **OS scheduling:** Java threads can be moved across CPUs/nodes as load shifts; already-allocated objects do not automatically migrate with the thread.
- **Linux memory policy:** `numactl --membind`, `--interleave`, `--cpunodebind` can alter the memory page policy seen by the JVM. Do not mix arbitrary policies in production without A/B testing.
- **RAM pressure:** a local node running low on memory can force the OS to use another node, or incur other page-retention/GC costs.
- **Virtualization:** guest NUMA topology depends on the hypervisor and virtual CPU layout, and need not match the physical host.
- **Huge pages:** change physical page size and OS placement behavior, potentially affecting region affinity accuracy.

**Conclusion:** NUMA awareness is coordination across **hardware → Linux scheduler/memory policy → HotSpot GC**, not an environment-independent boolean.

## 6. Runnable Java 17+: Checking an Allocation Program and G1 Selection

No standard Java SE API in `new` guarantees a specific object is placed on a specific NUMA node. We can write an **object-creation workload** and verify G1 is active; to measure **real locality**, you must run on multi-NUMA-node Linux with OS tools rather than relying on Java stdout.

**File `G1NumaAllocationDemo.java`:**

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class G1NumaAllocationDemo {
    static long produce() {
        List<byte[]> survivors = new ArrayList<>();
        long checksum = 0;

        for (int i = 0; i < 3_000; i++) {
            byte[] block = new byte[2_048];
            block[0] = (byte) (i % 128);
            checksum += Byte.toUnsignedInt(block[0]);

            if (i % 200 == 0) {
                survivors.add(block);
            }
        }
        return checksum + survivors.size();
    }

    public static void main(String[] args) throws Exception {
        boolean g1 = ManagementFactory.getGarbageCollectorMXBeans()
                .stream()
                .map(GarbageCollectorMXBean::getName)
                .anyMatch(name -> name.startsWith("G1 "));

        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Callable<Long> work = G1NumaAllocationDemo::produce;
            Future<Long> first = pool.submit(work);
            Future<Long> second = pool.submit(work);

            long total = first.get() + second.get();
            System.out.println("g1CollectorPresent=" + g1);
            System.out.println("workers=2");
            System.out.println("checksum=" + total);
        } finally {
            pool.shutdown();
        }
    }
}
```

Compile with a modern JDK targeting Java 17 APIs/bytecode:

```bash
javac --release 17 -encoding UTF-8 G1NumaAllocationDemo.java
```

Baseline run with G1:

```bash
java -Xms128m -Xmx128m -XX:+UseG1GC G1NumaAllocationDemo
```

Run requesting NUMA:

```bash
java -Xms128m -Xmx128m -XX:+UseG1GC -XX:+UseNUMA \
  -Xlog:numa*=debug G1NumaAllocationDemo
```

Run explicitly disabling NUMA:

```bash
java -Xms128m -Xmx128m -XX:+UseG1GC -XX:-UseNUMA G1NumaAllocationDemo
```

**Exact stdout verified on Windows, HotSpot/OpenJDK 24.0.2:**

```text
g1CollectorPresent=true
workers=2
checksum=376998
```

In that test, **all three modes printed the three lines above**, alongside any logs. This is **not** a speed metric, NUMA hit rate, or proof of local allocation. The program only confirms G1 is selected, two allocation tasks completed, and the checksum is correct.

### 6.1. Explaining the Code Parts

- `GarbageCollectorMXBean` is the standard Java GC management API; in HotSpot with G1, collector names usually start with `"G1 "`. This checks the GC type in the test environment, **not an API for verifying NUMA locality**.
- `ExecutorService` creates two worker Java threads to illustrate a multi-threaded application. There is **no** statement pinning the two threads to fixed NUMA nodes.
- Each worker creates 3,000 2 KiB byte arrays, touching `block[0]`; a small portion is temporarily retained in `survivors`. The total checksum is a **mathematically deterministic** value.
- `Byte.toUnsignedInt` converts a byte to 0–255; thus the checksum does not depend on byte sign.
- `Future.get()` waits for both workers to finish; `shutdown()` releases the executor. There is no race on `checksum` because each task uses its own local variable.
- The example uses a **128 MiB heap** and runs very briefly, so it is **unsuitable as a JEP 345 benchmark**. Evaluating locality requires a larger, longer workload tracking GC, CPU scheduling, memory pages, and repeated trials.

### 6.2. Actual Flag Outcome on the Verification Machine

On the tested Windows JDK 24.0.2 machine, the `-XX:+UseNUMA` request **was accepted by the JVM**, yet querying final flags showed **`UseNUMA = false`** while **`UseG1GC = true`**. Therefore, do not conclude G1's NUMA feature is active merely because the program runs.

This is a very instructive case of the difference between:

1. **Requested option** — the parameter the operator passes on the command line.
2. **Effective VM state** — whether the JVM actually enables the mechanism after checking OS/topology.
3. **Observed memory locality** — which node the OS actually places memory pages on and whether the workload benefits.

**Do not fabricate stdout about NUMA placement** from a Java program on a machine lacking a suitable Linux topology. The following sections outline how to measure in practice.

## 7. Proper Testing Procedure on Multi-NUMA-Node Linux

### Step 1 — Verify Topology and Usage Permissions

```bash
lscpu
numactl --hardware
```

Read the NUMA node count, CPUs per node, node RAM capacity, and access distances if displayed. In a container, check the CPU/memory limits granted to the process. Do not test on a machine permitted to use only one node and treat the results as a G1 NUMA benchmark.

### Step 2 — Compare Two Configurations Differing by a Single Flag

Use the **same JDK vendor/build, same app, same input/load, same heap, and same CPU/RAM limits**. For example, assuming a service needs a 4 GiB heap and the machine has sufficient RAM:

```bash
# Baseline: G1, NUMA optimization disabled
java -Xms4g -Xmx4g -XX:+UseG1GC -XX:-UseNUMA \
  -Xlog:gc*=info -jar your-service.jar

# Experiment: G1, NUMA optimization requested
java -Xms4g -Xmx4g -XX:+UseG1GC -XX:+UseNUMA \
  -Xlog:gc*=info -Xlog:numa*=debug -jar your-service.jar
```

`your-service.jar` is a **real application artifact**, not the file created in the demo above. If no test service is available, use a repeatable quantitative workload/benchmark. Do not use `-Xms4g` on a machine lacking resources or exceeding a container's memory limit.

More important than "turning on a flag," confirm the JVM runs **with that flag actually effective** and the workload is large enough to span multiple nodes. If GC/OS chooses to ignore NUMA due to hardware constraints, comparing the two configurations will measure no improvement.

### Step 3 — Collect Real Locality Metrics

On Linux, while the process is still running, use OS tools:

```bash
# PID is the actual process ID of the application under test.
numastat -p PID

# Requires appropriate permissions; inspect virtual memory mappings and NUMA pages:
cat /proc/PID/numa_maps
```

`numastat -p` and `/proc/PID/numa_maps` help observe **memory page distribution across nodes**. They do not automatically separate "G1 heap" from code cache, metaspace, native libraries, stacks, and other mappings; combine them with memory-mapping/JVM info when analyzing.

Also inspect:

- **GC logs** from `-Xlog:gc*=info` or targeted debug levels: pause types, durations, memory occupancy, allocation pressure.
- **Linux NUMA metrics:** local/remote access ratios or memory placement/counters provided by the OS/hardware; counter names depend on CPU.
- **CPU usage and thread migrations:** whether Java/GC thread execution locations are stable.
- **Throughput:** requests/s or transactions/s under **the same load**.
- **Latency:** end-to-end p50, p95, p99 and GC pause distribution.
- **Disk/network/lock contention:** ensure other factors are not bottlenecks masking NUMA effects.

Do not read a single `UseNUMA=true` line and declare "optimization succeeded." Nor should you look only at process-wide `numastat` totals and declare all Java objects local.

### Step 4 — Conduct a Controlled A/B Benchmark

- Perform **warmup** so JIT, class loading, and GC reach a representative state.
- Run multiple trials, balancing configuration order to reduce thermal/cache/background-load bias.
- Keep allocated cores, heap size, GC options, input, and process affinity/cpuset identical.
- Track node count, node capacity, kernel/BIOS, and platform history.
- Use datasets large enough to go through multiple GC cycles; testing a few thousand arrays over a few milliseconds is not representative.
- Archive logs, commit, JDK build, VM flags, workload type, and median/percentile results.
- Weigh CPU/memory/GC **cost** alongside gains; do not sacrifice system stability just for a good-looking benchmark.

**Conclusion criteria:** a credible improvement must appear in the **application's target metrics**, correlate with evidence of changed locality, and be repeatable. If there is no benefit or it causes a regression, you can stick with default G1/NUMA off and focus on optimizing other bottlenecks.

## 8. Scenarios Yielding Benefits vs. Scenarios Not Worth Enabling

| Condition | Realistic Expectation | How to Handle |
| --- | --- | --- |
| Multi-NUMA-node machine, large heap, allocation-heavy | Opportunity to increase local-memory access | Benchmark `-XX:+UseNUMA` alongside a control configuration |
| Frequent young evacuations, short/medium-lived objects | Eden/Survivor locality can matter | Inspect GC phases, throughput, page placement |
| Heap fits comfortably in one node, threads rarely migrate | Benefit may be minimal | Measure first; avoid enabling out of habit |
| One usable NUMA node | No significant cross-node optimization | Do not claim the flag will speed things up |
| Container restricts mems/cpus to one node | JVM may disable the feature | Check cpuset, JVM flags/logs |
| Old generation dominates performance | JEP 345 does not guarantee local placement for old | Analyze layout, long-lived data, GC, application access |
| Network/DB is the bottleneck | RAM locality optimization unlikely to boost total throughput | Measure end-to-end; address the primary bottleneck |
| Threads continuously migrate across nodes | Locality gains may be eroded | Inspect scheduling/affinity before concluding |
| Local node runs short on RAM | OS fallback/remote allocations may increase | Monitor capacity and NUMA counters |
| Windows dev machine lacking suitable topology | Flag may be disabled | Use only to check syntax/GC; benchmark on multi-node Linux |

**There is no "always enable NUMA for every JVM" configuration.** G1 is already designed to balance throughput, pause time, and memory footprint. The Oracle G1 tuning guide recommends **starting with reasonable defaults** (setting `-Xmx` and a pause goal if needed) and tuning only when data warrants it.

## 9. Properly Distinguishing Other JVM Optimizations

| Option/Concept | Role | Do Not Misunderstand As |
| --- | --- | --- |
| `-XX:+UseG1GC` | Selects G1 GC | Automatically enabling NUMA on all systems |
| `-XX:+UseNUMA` | Requests NUMA optimization from GC/VM if supported | Pinning all threads and objects |
| `-XX:-UseNUMA` | Disables VM-specific NUMA optimization | Disabling G1 or disabling GC |
| `-Xms` / `-Xmx` | Initial/maximum heap | Determining which node objects are allocated on |
| `-XX:G1HeapRegionSize` | Adjusts G1 region size (when genuinely needed) | NUMA node size or OS page size |
| `-XX:+AlwaysPreTouch` | Pre-touches heap pages at startup, increasing startup cost but potentially stabilizing runtime | Automatically guaranteeing per-node memory placement |
| `numactl --cpunodebind` | Restricts CPU nodes for a Linux process | Fully equivalent to `UseNUMA` |
| `numactl --membind` | Linux memory node policy | Guaranteeing every Java object is on a thread-local node |
| TLAB | Fast allocation block per Java thread | A NUMA node or G1 region |
| PLAB | Allocation block for GC workers copying objects | Guaranteeing Old promotions remain local |
| `-Xlog:gc*=info` | Modern GC logging | Directly measuring remote RAM access ratio |
| `-Xlog:numa*=debug` | Logs NUMA handling when JVM supports it | Replacing real page placement/latency measurement |

**Do not use legacy GC logging flags from articles predating unified logging.** With Java 17+, `-Xlog` is the supported way to observe GC/NUMA. Do not arbitrarily set `-Xmn` or fix young-generation size, as doing so can interfere with G1's ability to target pause times.

### 9.1. Considering `AlwaysPreTouch` and Heap Sizing

`-XX:+AlwaysPreTouch` makes the JVM touch heap pages at startup, which can shift page-fault costs from runtime to startup. On NUMA systems, when and how pages are allocated can affect where backing pages appear.

However, **pre-touch is not a NUMA-locality guarantee**. When evaluating, run A/B comparisons under identical `AlwaysPreTouch`, `Xms/Xmx`, transparent huge pages, scheduler, and OS policy settings. Similarly, `-Xms = -Xmx` can make heap resizing more stable in some workloads, but changing those two flags at the same time as `UseNUMA` makes it hard to isolate the cause of differences.

### 9.2. What Do JFR/JMX Help With?

**JMX `GarbageCollectorMXBean`** reads collector names and collection counts/times; it **does not return the physical node of individual Java objects**. **JFR** is useful for tracking allocations, GC events, thread behavior, and application load, but it **is not an API to look up exact NUMA locations of every object**. Use them alongside OS/hardware tools rather than attributing capabilities that do not exist in Java SE.

## 10. Common Misconceptions About JEP 345

### Mistake 1 — "Java 14 created an API to specify the node when creating an object"

False. JEP 345 enhanced **HotSpot G1 runtime allocation**; it did not add any Java construct like `newOnNode(0)`. Applications still use `new`, and GC/OS make placement decisions.

### Mistake 2 — "Enabling `UseNUMA` means it definitely works"

False. The runtime may reject or disable it based on OS/topology/cpuset. **Fix:** check effective flags, logs, and page-placement metrics on Linux.

### Mistake 3 — "G1 places all objects on the node of the first thread that created them"

False. Preferring local regions is best effort; threads can migrate, GC workers can copy objects, and old/humongous regions use different policies. **Fix:** distinguish Eden/Survivor from Old/Humongous.

### Mistake 4 — "NUMA is just a new name for TLAB"

False. TLAB reduces per-thread allocation contention; NUMA locality concerns memory page location relative to the CPU. The two techniques complement each other.

### Mistake 5 — "If CPUs have many cores, there must be multiple NUMA nodes"

False. NUMA topology cannot be inferred solely from core/socket count. **Fix:** inspect `lscpu` and `numactl --hardware`.

### Mistake 6 — "NUMA always boosts throughput by 20%"

False. Benchmark figures reported in the past were for a specific system and workload, not a guarantee. **Fix:** run A/B tests with your real workload, OS, JDK, and heap size.

### Mistake 7 — "Small heap sizes benefit just as much as large heaps"

Not necessarily. If all critical data fits within one node, remote accesses are already low. **Fix:** inspect locality and hot set before tuning.

### Mistake 8 — "Checking `java -XX:+PrintFlagsFinal` once is enough to prove locality"

Insufficient. Flags show JVM configuration; they do not measure latency or actual page placement. **Fix:** OS NUMA statistics + GC/performance metrics.

### Mistake 9 — "Local Windows can be used to validate Linux NUMA"

Invalid. G1/UseNUMA has platform and topology requirements; for instance, verified runs on Windows JDK 24 showed `UseNUMA=false` even when requested. **Fix:** run locality tests on multi-node Linux with access to the nodes.

### Mistake 10 — "Enabling the flag keeps the Old generation always local too"

False. JEP 345 focuses on the young generation; Old/Humongous placement aims for balance rather than per-thread locality like Eden. **Fix:** read the JEP scope accurately and inspect actual long-lived data.

### Mistake 11 — "CPU/node binding always improves NUMA"

Not necessarily. Binding a process to one node can cut remote accesses yet lose cores/RAM and raise contention or cause the JVM to disable NUMA heuristics. **Fix:** compare OS and JVM policies under controlled conditions.

### Mistake 12 — "With NUMA-aware GC, code optimization is unnecessary"

False. Lock contention, allocation pressure, cache misses, data structures, and algorithms can dominate performance. **Fix:** profile application bottlenecks first.

### Mistake 13 — "Just running a few thousand allocations measures the improvement"

False. Examples like `G1NumaAllocationDemo` are smoke tests, lacking the memory/duration to evaluate locality. **Fix:** benchmark with sufficient load and duration, and repeat measurements.

### Mistake 14 — "Disabling `UseNUMA` disables G1"

False. `-XX:-UseNUMA` only disables NUMA optimization; `-XX:+UseG1GC` still selects G1. The two flags serve separate responsibilities.

### Mistake 15 — "G1 NUMA was only in Java 14 and can no longer be used"

False. JEP 345 is the **milestone enhancement introduced in Java 14**, not a preview feature that was removed. Relevant flags remain documented in the `java` command of modern JDKs; when deploying, still verify implementation/platform behavior.

## 11. Real-System Deployment Checklist

- [ ] Enable intentionally only when hardware/VM has multiple usable NUMA nodes.
- [ ] Verified the JVM uses **G1** and checked `UseNUMA` effective state.
- [ ] Checked CPU/node topology, cpuset, and memory node policy of the process/container.
- [ ] Use a supported JDK vendor/build rather than keeping an outdated Java 14 runtime.
- [ ] Tested baseline `-XX:-UseNUMA` and experiment `-XX:+UseNUMA` under the same workload.
- [ ] Configured `-Xms`/`-Xmx` appropriately so differing heaps do not skew A/B comparisons.
- [ ] Confirmed sufficient RAM on nodes and evaluated memory pressure and fallback.
- [ ] Tracked allocations/GC pauses/throughput/p95/p99 on a real workload.
- [ ] Measured NUMA memory page placement/local-vs-remote using Linux/OS tools.
- [ ] If using `AlwaysPreTouch` or huge pages, kept the same policy across both trials.
- [ ] Did not read logs and infer all objects are local; examined complete data.
- [ ] Did not confuse Eden/Survivor awareness with guarantees for Old/Humongous.
- [ ] Considered effects of CPU migrations, locks, I/O, and other bottlenecks.
- [ ] For production, rolled out to an appropriate group of machines with a plan to disable upon regression.
- [ ] Recorded JDK build, GC flags, NUMA topology, dataset, metrics, and benchmark conclusions.
- [ ] Did not copy a historical benchmark speedup percentage as an application promise.

## 12. Guided Exercises

1. **Definition:** explain "local memory" and "remote memory" in a NUMA machine and why latencies differ.
2. **Goal:** state the main goal of JEP 345 and why allocation-heavy applications on large NUMA servers may benefit.
3. **Scope:** distinguish Eden/Survivor placement from Old/Humongous and explain why you cannot claim every object is local.
4. **Mechanism:** draw the path when a Java thread on node 0 requests memory: CPU → region/TLAB → pages/OS.
5. **Young GC:** explain why GC workers and PLAB/Survivor regions relate to preserving NUMA locality after GC.
6. **Flags:** write the command to enable G1 and request NUMA, then write the control command disabling NUMA while keeping G1.
7. **Effective state:** if the command line contains `+UseNUMA` yet the JVM reports `UseNUMA=false`, can you conclude NUMA is active?
8. **Hardware:** in a container whose `cpuset.mems` allows only one node, why might adding `UseNUMA` change nothing?
9. **Code:** compile `G1NumaAllocationDemo` with `--release 17`, run all three modes, and check the checksum; why can all three stdouts be identical?
10. **Monitoring:** design an A/B test measuring throughput, p95/p99, GC pauses, NUMA locality, and CPU migrations.
11. **Performance:** if the database/network is the real bottleneck, will enabling NUMA-aware allocation definitely cut latency?
12. **Affinity:** give one case where pinning CPUs to one node helps locality and one case where it causes resource starvation.
13. **Heap sizing:** why does changing both `Xmx` and `UseNUMA` in the same benchmark make root cause hard to determine?
14. **Runtime:** does selecting G1 with `UseG1GC` imply multiple NUMA nodes are present?
15. **Production:** propose a gradual rollout process for the NUMA option on Linux machines with enough nodes, including rollback thresholds.

**Answer hints:** (1) memory on the node close to the CPU is usually faster; (2) increase local access chances / reduce remote accesses to improve G1 performance; (3) young locality is the focus, old has no per-thread guarantee; (4) HotSpot and the OS jointly determine placement; (5) evacuation/copying to Survivor also needs affinity; (6) `-XX:+UseG1GC -XX:+UseNUMA` and `-XX:+UseG1GC -XX:-UseNUMA`; (7) no; (8) only one node is usable; (9) it is an allocation optimization and does not change computation results; (10) include workload, warmup, metrics, repeats; (11) no; (12) carefully measure resource limits; (13) change only one variable in A/B; (14) no; (15) canary, monitor, disable on regression.

## 13. Reliable and Currently Relevant References

- **OpenJDK JEP 345 — NUMA-Aware Memory Allocation for G1:** goal of optimizing performance on large NUMA machines: https://openjdk.org/jeps/345
- **Oracle JDK 14 Release Notes, JEP 345:** Eden/young allocations, Old/Humongous interleave, and `UseNUMA` flag: https://www.oracle.com/java/technologies/javase/14-relnote-issues.html
- **Oracle Java SE 25 `java` command reference:** `-XX:+UseG1GC`, `-XX:+UseNUMA`, and how to read current JVM options: https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- **Oracle Java SE 27 `java` command reference:** confirms `UseNUMA` continues to be documented in recent JDK docs: https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html
- **Oracle Java SE 25 G1 GC overview:** region model, young/old, evacuation, and modern G1 status: https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html
- **Oracle Java SE 25 G1 GC tuning:** starting with defaults, choosing heap/pause goals, and collecting unified GC logs: https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html
- **Sangheon Kim (OpenJDK engineer) — NUMA-Aware Memory Allocation for G1 GC:** technical explanation of mutator allocation regions, Survivor PLAB, and contextual benchmarks: https://sangheon.github.io/2020/11/03/g1-numa.html
- **Linux kernel NUMA Memory Policy documentation:** impact of policies on how the OS selects nodes for memory pages: https://www.kernel.org/doc/html/latest/admin-guide/mm/numa_memory_policy.html
- **Oracle Java SE 17 API — `GarbageCollectorMXBean`:** identifying collectors/metrics rather than physical memory page location: https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html

**Key takeaway:** G1's NUMA-aware allocation was added in **Java 14** to improve **local memory access for the Young Generation**, especially when allocating in Eden and copying live objects to Survivor. The effect on multi-node NUMA machines can be substantial, yet it **is only a best-effort runtime optimization**—it does not change Java semantics, does not guarantee all objects are local, and does not automatically speed up every workload. Enabling `UseNUMA` is a configuration step; **verifying effective flags, topology, and performance is the basis for deployment decisions**.