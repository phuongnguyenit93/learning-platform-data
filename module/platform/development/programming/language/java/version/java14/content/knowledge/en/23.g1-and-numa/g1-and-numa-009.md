# Limits of G1 and NUMA Optimization When Hardware or Workload Patterns Are Unsuitable

> **Module Java 14 — G1 and NUMA.** JEP 345 (*NUMA-Aware Memory Allocation for G1*) added NUMA-location awareness when G1 allocates memory in Java 14. This mechanism remains relevant in modern HotSpot/JDK releases, yet **it is not a "turn on to make faster" switch**. If the machine has only one usable NUMA node, a small heap, constantly migrating threads, cross-node shared memory, or bottlenecks in CPU/I/O, the benefit may be zero, or performance may even degrade. This lesson uses only currently applicable knowledge, with JVM commands documented in JDK 25 and Java 17+ code; it does not use obsolete GC logging flags.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain NUMA, local/remote memory, node distance, heap regions, and their relationship to the **G1 Garbage Collector**.
2. Understand that JEP 345 aims to improve **Eden** and **Survivor** allocation with NUMA locality, without guaranteeing the entire object graph is always local.
3. Distinguish **unfavorable hardware conditions** from **workload patterns insensitive to NUMA**.
4. Explain why CPU-bound, I/O-bound, small heaps, off-heap memory, heavy sharing, or thread migration make NUMA tuning ineffective.
5. Check the CPUs/memory nodes that the **Java process is actually permitted to use**, not just host physical topology.
6. Use current JVM options: `-XX:+UseG1GC`, `-XX:+UseNUMA`, `-XX:-UseNUMA`, `-XX:+PrintFlagsFinal`, and unified logging `-Xlog`.
7. Run A/B measurements using the same JDK, same workload, same heap, same CPU affinity, and same logging; interpret throughput, p95/p99 latency, GC pauses, memory placement, and variance.
8. Write standalone Java 17 examples, knowing which stdout is deterministic and which measurements are non-fixed.
9. Decide when to **keep defaults**, when to prioritize NUMA optimization, and how to roll back when there is no benefit.

## 2. What Problem Does NUMA Solve?

**NUMA (Non-Uniform Memory Access)** means RAM access cost varies according to the relationship between the CPU and the node holding the memory page. On some multi-socket/multi-NUMA-node servers:

- A thread running on a CPU of node 0 typically accesses local RAM on node 0 with lower latency.
- If a thread reads/writes a memory page belonging to node 1, access may cross the interconnect, consuming inter-node bandwidth and taking extra time.
- Real behavior depends on CPU, DRAM, caches, topology, scheduler, and OS policies. There is no fixed slowdown ratio for all machines.

Conceptual diagram:

~~~text
NUMA node 0                    NUMA node 1
+------------------+           +------------------+
| CPU cores        |           | CPU cores        |
| Local memory 0   |           | Local memory 1   |
+--------+---------+           +---------+--------+
         |                               |
         +--------- interconnect --------+
                      |
              Remote access cost
~~~

**This is only a diagram**, not a mandatory layout for every multi-CPU machine. On a machine with only one usable NUMA node, there is no goal of "reducing remote accesses to another node" within the process.

### Terms to Distinguish

| Term | Meaning |
| --- | --- |
| NUMA node | A group of CPU and memory resources with close access affinity. |
| Local memory | Memory pages on the node near the CPU executing the thread. |
| Remote memory | Memory pages on another node, potentially costing more latency/bandwidth. |
| CPU affinity | The list of CPUs on which a thread/process is permitted to run. |
| Memory policy | Which memory nodes are allowed or preferred for page allocation. |
| Node distance | A relative cost indicator between nodes provided by the OS. |
| UMA | Uniform Memory Access model; reduces potential gains from NUMA placement. |
| Java heap | Object memory area managed by GC; **not the entire RSS** of the process. |
| G1 region | A heap unit managed by G1, which may be used as Eden, Survivor, or Old. |
| Working set | The portion of data actually accessed frequently while the application runs. |

**Many CPU cores do not mean many NUMA nodes.** A VM or container may see a large CPU count while its memory policy allows only one node. Decisions must be based on the topology visible to the process, not guessed from CPU labels.

## 3. What Does G1 NUMA-Aware Actually Change?

G1 divides the heap into **regions**; new objects are typically allocated in **Eden**, and objects surviving a young collection are copied to Survivor or promoted into the Old generation. G1 combines parallel/concurrent operations with targeted pauses, but it is not a real-time collector and does not guarantee every pause stays below a threshold.

**JEP 345**, introduced in Java 14, focuses on **locality of G1 allocations**:

- A mutator thread allocating new objects can prefer an Eden region attached to the NUMA node near that thread.
- During young evacuation, GC workers can allocate Survivor regions considering the NUMA node to reduce remote memory costs.
- G1/OS must still satisfy memory availability, heap balancing, garbage collection, region selection, and other goals.
- When necessary, the allocator can take a region not on the preferred node; proximity to the CPU is a **preference**, not an absolute constraint.

Data flow example:

~~~text
Worker on CPU node 0
       |
       v
Create object -> Eden prefers node 0 locality
       |
       v
Young GC -> Survivor/Old regions
       |
       v
Another thread on node 1 uses the same object
       |
       v
Remote memory accesses can still occur
~~~

**Do not over-extrapolate:** the original enhancement primarily targets the **young generation** allocation path. It does not claim the entire Old generation, every cache line, native allocations, or object graphs are automatically placed near every accessing thread. As described by JEP 345's implementer, G1 Old region allocation in the initial release is not governed by NUMA node the way Eden/Survivor are. Later JDKs may evolve the implementation, yet **there is no guarantee every object becomes local**.

## 4. Unsuitable Hardware: Signs to Check First

### 4.1. Only One Usable NUMA Node

A small machine, laptop, cloud VM, or single-node-bound container has no significant cross-node memory path to improve. On such systems:

- `-XX:+UseNUMA` may produce no effect or be limited by the platform.
- A few percent difference in a single run is very likely benchmark noise.
- Prioritize GC, algorithms, allocation reduction, or I/O if they are the bottleneck.

Do not force NUMA configuration to chase an "optimization" lacking hardware basis.

### 4.2. Multi-Node Server Where the JVM Is Restricted to One Node

For example, a 4-node server where a container is only granted CPUs on node 2 and memory policy `cpuset.mems.effective=2`. A host having four nodes **does not mean the Java process can distribute memory across all four**.

**Rule:** check both *host topology* and the CPU/memory nodes **permitted** for the process. Containers/cgroups, hypervisors, `numactl`, and schedulers can sharply narrow the effective scope.

### 4.3. Heap and Working Set Much Smaller Than One Node's Memory

Suppose each node has 64 GiB of RAM while the Java heap is only 1 GiB, hot data is small, and allocations are low. Much of the data can fit comfortably on one node/cache; remote memory accesses are too few for changing page placement to yield a noticeable gain.

**Do not turn this example into a hard threshold.** A 1 GiB heap can occasionally host a very memory-sensitive workload; a 64 GiB heap can still see no benefit if data/CPU layout is unfavorable. You must measure.

### 4.4. Small Remote/Local Memory Gap

A platform with a fast interconnect, an application with high cache-hit rates, or nearly sequential data access may see negligible remote penalties relative to other components.

`numactl --hardware` shows **relative node distances**, not direct application latency in nanoseconds. If the performance difference is smaller than test run noise, there is no basis to declare NUMA tuning effective.

### 4.5. Memory Node Under Heavy Pressure or Imbalance

If the node near a thread is nearly out of RAM, preferring local allocation can cause fallback, reclaim, swap, or uneven distribution:

- One node lacks headroom while other nodes have plenty of RAM.
- Cross-interconnect data traffic still occurs.
- Page migration or reclaim adds extra overhead.
- Another process competes for memory bandwidth on the same node.
- p99 latency worsens even though GC pauses do not increase.

**The NUMA flag does not replace capacity planning.** Check free memory per node, RSS, heap, native memory, and host load.

### 4.6. JVM/OS Does Not Support the Same Code Path

G1 NUMA-aware improvements were initially implemented for Linux; do not assume every OS/JDK vendor/collector behaves identically. Oracle JDK 25 still describes `-XX:+UseNUMA` while noting **the default value depends on the garbage collector**. Check flags/logs on the exact runtime being deployed.

**Do not copy very old JVM documentation** claiming the flag applies only to Parallel GC or is always off by default. Conversely, do not claim "with G1 by default, NUMA is always on." Verify against the actual runtime.

## 5. Unsuitable Workload Patterns: NUMA Is Not the Bottleneck

### 5.1. CPU-Bound Computation

Arithmetic loops, compression, or processing small data residing mostly in CPU caches can be limited by instruction/CPU throughput rather than DRAM locality. Enabling `UseNUMA` will not reduce the number of computations.

**Measure instead:** CPU profiler, cycles/instructions, lock contention, and cache-miss rates. If compute is the bottleneck, optimize algorithms, concurrency, and data structures first.

### 5.2. I/O-Bound or Latency External to the JVM

An API heavily calling databases, HTTP services, or disk and waiting on I/O typically has request latency governed by downstream systems. If GC consumes very little CPU/total time, reducing remote heap memory accesses may not visibly reduce request p99.

**Measure instead:** tracing DB/network time, connection pools, queueing, timeouts, retries, and backpressure.

### 5.3. Low Allocation or Mostly Long-Lived Data

G1 NUMA-aware young allocation may have little impact on applications creating few new objects and mostly reading long-lived objects or large immutable datasets. Such objects may sit in the Old generation, native memory, or memory-mapped files.

**Measure instead:** allocation rate, GC pauses, per-generation heap occupancy, and local/remote accesses. Do not assume all old objects are placed optimally merely due to a JVM flag.

### 5.4. The Same Object Shared by Threads Across Multiple Nodes

If threads on node 0 and node 1 frequently mutate the **same counter/hash map/queue**, allocating the object near one node cannot make it local to every CPU. Cache-line ownership and cache coherence also incur overhead.

**Consider instead:** per-node sharding, per-thread/per-shard aggregators, reducing shared mutable writes, and checking data ownership. Even so, pinning or sharding can create workload imbalance; it is not a blind one-size-fits-all solution.

### 5.5. Frequent Thread Migration

A thread allocates while running on node 0, then the OS scheduler moves it to node 1. Pages allocated under the old locality can become remote on subsequent reads. A thread pool whose workers migrate continuously across nodes can make locality unstable.

**Do not automatically lock all threads to a single node**: hard pinning can impair the scheduler's ability to balance load. Use CPU affinity only with measurements and an architecture suited to worker/data partitioning.

### 5.6. Bottleneck Lies in Off-Heap/Native Memory

G1's `-XX:+UseNUMA` **does not govern all memory traffic** of a process:

- `ByteBuffer.allocateDirect` and buffers from native libraries.
- JNI, malloc, memory-mapped files, or OS caches.
- Thread stacks, code cache, metadata, and driver/GPU memory.
- OS page cache serving I/O.

If most memory bandwidth sits outside the Java heap, changing G1 region allocation may not have enough impact. Do not look only at `-Xmx` and assume it represents the entire memory footprint; measure RSS and relevant allocation sources.

### 5.7. Very Short or Constantly Changing Loads

A benchmark running under a second can be affected far more by startup, class loading, JIT compilation, CPU frequency, background jobs, and page faults than by NUMA differences. Production workloads with brief bursts may likewise fail to reach steady state to benefit.

**Measure instead:** separate warm-up and steady-state windows, multiple repetitions, result distributions, and differences larger than noise.

## 6. When **Might** NUMA Be Worth Testing?

An environment with multiple genuinely usable NUMA nodes, large heap/working set, heavy allocation, threads processing data with natural locality, and significant remote memory traffic **is likely** to benefit.

Favorable signs:

- Nodes show meaningful differences in local/remote latency or bandwidth.
- The service carries enough load for memory and GC to be performance factors.
- Thread-to-data affinity is relatively stable.
- No severe memory pressure causes cross-node fallback.
- CPU/memory/GC measurement tools are available and safe A/B testing is possible.

**Likely does not mean certain.** G1 allocation algorithms, OS memory policies, huge pages, and GC pause/throughput trade-offs still affect outcomes.

### Decision Matrix

| Situation | NUMA Priority | Action |
| --- | --- | --- |
| 1 usable node | Very low | Do not tune for NUMA; inspect other bottlenecks. |
| Multi-node host, container uses only 1 | Low | Verify cpuset first. |
| 2–4 nodes, large heap, heavy allocation | Worth testing | Run A/B with same JDK/heap/workload. |
| Heavy cross-node data sharing | Not via GC alone | Reduce contention / partition data first. |
| CPU-bound, high cache-hit rate | Low | Use CPU profiler. |
| DB/network dominates latency | Low | Optimize I/O and tracing. |
| Off-heap dominates | Depends on other memory allocator | Measure native memory/counters. |
| One node nearly out of RAM | Risky | Capacity planning, memory policy. |
| 1% difference within 5% noise | Unproven | Run more trials, statistical analysis. |
| Good throughput but poor p99/SLO | May be unsuitable | Decide based on SLO. |

## 7. Inspecting Topology on Linux Rather Than Guessing from CPU Cores

The following commands are for Linux with `lscpu` and `numactl`, not Java syntax:

~~~bash
lscpu
lscpu -e=CPU,NODE
numactl --hardware
~~~

`numactl --hardware` typically displays nodes, CPUs, RAM capacity per node, and **node distances**. Stdout is machine-dependent, with no fixed reference numbers to compare against.

### Cgroup v2 and Containers

Check online nodes and effective resources if the system uses the cpuset controller in cgroup v2:

~~~bash
cat /sys/devices/system/node/online
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/cpuset.mems.effective
~~~

- `cpuset.cpus.effective`: logical CPUs actually permitted for use.
- `cpuset.mems.effective`: memory nodes permitted for allocation.
- These paths **may not exist** on cgroup v1 or other configurations. In that case, locate the process's actual mount/cgroup rather than concluding NUMA does not exist.
- A value such as `cpuset.mems.effective=1` can mean the container is allowed to use only node 1 despite a multi-node host.

To inspect memory distribution of a running process on Linux:

~~~bash
numastat -p 12345
~~~

`12345` is an **illustrative PID**; replace with your actual Java PID. The tool requires appropriate permissions. Results only describe per-node page distribution, **not directly the application's local/remote accesses**; evaluating memory bandwidth/latency requires a profiler or CPU/kernel hardware counters.

### CPU/Memory Binding Is a Benchmark Variable

Example using node 0 when it exists and policy permits:

~~~bash
numactl --cpunodebind=0 --membind=0 java -version
~~~

This only illustrates affinity/policy. If in A/B testing one run binds to node 0 while the other gets all nodes, the comparison does not isolate the effect of `UseNUMA`. Keep **identical affinity and memory policy** across both configurations.

## 8. Checking How the JVM Actually Configures GC and NUMA

### 8.1. Identifying Version and Logging Tags

~~~bash
java -version
java -Xlog:help
~~~

Use a JDK supporting Java 17+ and G1; keep vendor/build consistent across tests. `java -Xlog:help` lists **Unified JVM Logging** tags on that specific runtime, avoiding copying obsolete flags from old Java docs.

### 8.2. Checking Active Flags Instead of Guessing

On Linux/Unix with `grep`:

~~~bash
java -XX:+UseG1GC -XX:+PrintFlagsFinal -version 2>&1 | grep -E 'UseG1GC|UseNUMA'
~~~

Explicitly test enabling:

~~~bash
java -XX:+UseG1GC -XX:+UseNUMA -XX:+PrintFlagsFinal -version 2>&1 | grep -E 'UseG1GC|UseNUMA'
~~~

Explicitly test disabling:

~~~bash
java -XX:+UseG1GC -XX:-UseNUMA -XX:+PrintFlagsFinal -version 2>&1 | grep -E 'UseG1GC|UseNUMA'
~~~

On PowerShell, replace `grep` with `Select-String`. Read both warnings and exit codes; an option printed as true **does not yet prove** the JVM has multiple usable memory nodes or that heap pages are placed locally as desired.

**Version note:** Oracle JDK 25 still lists `-XX:+UseNUMA` with a **collector-dependent** default. Do not state a specific default without checking the runtime.

### 8.3. Unified Logging for G1/NUMA

Example on HotSpot with corresponding tags, after compiling `NumaAllocationDemo` from section 10:

~~~bash
java -XX:+UseG1GC -XX:+UseNUMA -Xms512m -Xmx512m -Xlog:gc*,numa*=debug:file=gc-numa.log:uptime,level,tags NumaAllocationDemo
~~~

An option focused on heap NUMA logs on runtimes supporting this tag combination:

~~~bash
java -XX:+UseG1GC -XX:+UseNUMA -Xms512m -Xmx512m -Xlog:gc+heap+numa=debug:file=gc-numa-regions.log:uptime,level,tags NumaAllocationDemo
~~~

This is **diagnostic syntax**; verify via `java -Xlog:help` on the exact runtime. If a tag is unsupported by your JVM, adjust the logging configuration for your vendor/version. **Do not infer that silent logs mean optimization succeeded.**

For performance benchmarking, avoid enabling heavy debug logging in one run and not the other; logging carries its own overhead.

## 9. Confounding Variables to Control

| Variable | Potentially Misleading Effect |
| --- | --- |
| Different JDK builds | GC/JIT/runtime improvements across versions cannot be attributed to NUMA. |
| Different `-Xms`/`-Xmx` | Changes memory pressure and GC frequency. |
| Different CPU quota/cpuset | Changes worker count and CPU availability. |
| Different memory policies | One run can use multiple nodes while the other is bound to one node. |
| `-XX:+AlwaysPreTouch` | Can change page commit/touch timing and startup. |
| Different large pages/THP policies | Affects TLB, page placement, and fragmentation. |
| Debug GC logging in only one run | Logging overhead skews throughput difference. |
| Different workload input/concurrency | No longer an A/B test under identical conditions. |
| Node memory pressure from other processes | Causes fallback/remote allocation and noise. |
| CPU frequency/thermal/JIT warm-up | Especially large in short benchmarks. |

**Do not change multiple knobs at once.** Comparing `UseNUMA` requires groups A and B to differ only in the **NUMA flag**, holding all other conditions equivalent.

## 10. Standalone Java 17 Example: Allocation Load with Controlled Checksum

Create file **`NumaAllocationDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class NumaAllocationDemo {
    private static volatile Object retained;

    public static void main(String[] args) throws Exception {
        int workers = args.length > 0 ? Integer.parseInt(args[0]) : 4;
        int iterations = args.length > 1
                ? Integer.parseInt(args[1]) : 20_000;
        if (workers < 1 || workers > 16 || iterations < 256) {
            throw new IllegalArgumentException(
                    "workers must be 1..16 and iterations >= 256");
        }

        ExecutorService pool = Executors.newFixedThreadPool(workers);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Long>> results = new ArrayList<>();

        long begin = System.nanoTime();
        try {
            for (int worker = 1; worker <= workers; worker++) {
                final int id = worker;
                results.add(pool.submit(() -> {
                    start.await();
                    byte[][] window = new byte[256][];
                    long local = 0;

                    for (int i = 0; i < iterations; i++) {
                        byte[] block = new byte[4_096];
                        block[0] = (byte) id;
                        window[i & 255] = block;
                        local += block[0] & 255;
                    }

                    for (byte[] block : window) {
                        local += block[0] & 255;
                    }
                    retained = window;
                    return local;
                }));
            }

            start.countDown();
            long checksum = 0;
            for (Future<Long> result : results) {
                checksum += result.get();
            }

            long elapsedMs = (System.nanoTime() - begin)
                    / 1_000_000;
            System.out.println("workers=" + workers);
            System.out.println("iterations=" + iterations);
            System.out.println("checksum=" + checksum);
            System.out.println("elapsedMs=" + elapsedMs);
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 NumaAllocationDemo.java
java -XX:+UseG1GC -Xms512m -Xmx512m NumaAllocationDemo
~~~

**Three deterministic stdout lines with default arguments:**

~~~text
workers=4
iterations=20000
checksum=202560
~~~

Followed by `elapsedMs=<measured value>`; this number **varies by machine and run**, so do not expect a fixed value.

Checksum explanation: four workers have ids 1, 2, 3, 4; each worker adds its id `20_000` times and adds the final 256 elements in the window. Sum of ids is 10, so checksum = `(20_000 + 256) * 10 = 202560`.

**Note:** this is an example creating many byte arrays to observe GC/flags, **not a production-representative NUMA benchmark**. Changing `iterations`, thread count, and heap settings can noticeably alter load. JIT, escape analysis, scheduler, caches, and usable memory nodes all affect results.

## 11. Standalone Java 17 Example: CPU-Bound Is Not a Good NUMA Test

Create file **`CpuBoundNoAllocationDemo.java`**:

~~~java
public class CpuBoundNoAllocationDemo {
    private static volatile long result;

    public static void main(String[] args) {
        long sum = 0;
        for (long i = 1; i <= 1_000_000L; i++) {
            sum = (sum + i) % 1_000_000_007L;
        }
        result = sum;
        System.out.println("sumMod=" + result);
    }
}
~~~

Run:

~~~bash
javac --release 17 CpuBoundNoAllocationDemo.java
java -XX:+UseG1GC CpuBoundNoAllocationDemo
~~~

**Exact stdout:**

~~~text
sumMod=496500
~~~

This example generates no significant allocation pressure inside the loop and finishes very quickly. Thus it **is insufficient to test memory locality**. Do not conclude NUMA never helps any CPU-bound task; conclude only that this test does not measure the mechanism we are examining.

## 12. Java 17 Example: JVM Resources Are Not NUMA Node Count

Create file **`RuntimeResourcesDemo.java`**:

~~~java
public class RuntimeResourcesDemo {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();
        long mib = 1024L * 1024L;

        System.out.println("os=" + System.getProperty("os.name"));
        System.out.println("cpus=" + runtime.availableProcessors());
        System.out.println("maxHeapMiB=" + runtime.maxMemory() / mib);
    }
}
~~~

Run:

~~~bash
javac --release 17 RuntimeResourcesDemo.java
java RuntimeResourcesDemo
~~~

Output **depends on the environment**:

~~~text
os=<actual OS name>
cpus=<logical processors visible to JVM>
maxHeapMiB=<heap limit visible to JVM>
~~~

This is a **description of the output format**, not literal stdout. `availableProcessors()` and `maxMemory()` do not tell you the number of NUMA nodes or remote DRAM latency. To learn topology, use the OS tools and memory policies covered earlier.

## 13. Proper A/B Benchmarking

After compiling `NumaAllocationDemo`, on Linux/HotSpot with G1 and enough memory, here is an example of two commands differing only in the NUMA flag:

**A — NUMA-aware disabled:**

~~~bash
java -XX:+UseG1GC -XX:-UseNUMA -Xms512m -Xmx512m -Xlog:gc*:file=gc-off.log:uptime,level,tags NumaAllocationDemo 4 20000
~~~

**B — NUMA-aware enabled:**

~~~bash
java -XX:+UseG1GC -XX:+UseNUMA -Xms512m -Xmx512m -Xlog:gc*:file=gc-on.log:uptime,level,tags NumaAllocationDemo 4 20000
~~~

Both commands have identical `-Xms`/`-Xmx`, collector, log level, class, and inputs. Run **multiple times** in alternating A/B order; do not conclude from a single run. On a multi-NUMA-node server, a small demo may not be strong/representative enough; use a **production-like workload** with realistic request rates and allocation profiles.

### Things That Must Stay Constant

1. Same JDK vendor/build and JVM version.
2. Same GC collector and all other GC options.
3. Same heap size, memory node policy, and CPU affinity.
4. Same cgroup CPU/memory quotas.
5. Same inputs, worker count, duration, warm-up, and background load.
6. Same kernel/THP/huge pages, if possible.
7. Same logging level and measurement tools.
8. Same throughput/latency calculation methodology.

If you need NUMA debug logging to verify the feature, run a **separate diagnostic pass**. Enabling debug logs in B but not in A introduces another confounding variable into throughput comparisons.

### Metrics to Collect

| Metric | Why It Matters |
| --- | --- |
| Throughput (req/s, ops/s) | Measures business performance, not just GC. |
| p50/p95/p99 latency | Detects worsening tail latency even when averages look better. |
| GC pause count/duration | Shows whether NUMA affects GC behavior. |
| CPU utilization / GC CPU | Reveals extra GC/concurrency overhead. |
| Java heap & RSS | Detects memory footprint and native pressure. |
| Per-node memory usage | Detects node imbalance. |
| Local/remote memory accesses | Verifies whether locality actually changed when hardware supports counters. |
| Page faults / reclaim / swap | Detects memory pressure causing slowdowns. |
| Variance across runs | Distinguishes real improvements from benchmark noise. |

**The demo is not enough to claim percentage improvements.** For production decisions, use a representative workload with warm-up, run multiple trials, evaluate against SLOs, and report variance.

## 14. Interpreting Results: Which Observations Are Sufficient vs. Insufficient?

| Observation | What Can Be Stated | What Cannot Be Concluded Alone |
| --- | --- | --- |
| `UseNUMA=true` | The flag in the VM is true | Every page is local or throughput will increase. |
| One usable memory node | Not granted multiple nodes | The host lacks multiple physical sockets. |
| `numastat -p` shows heap across nodes | The process uses RAM on multiple nodes | Remote accesses are low or high. |
| G1 NUMA logs show info | The VM performs NUMA-related activity | Application benefits have been realized. |
| GC pauses decrease | A GC metric may have improved | Request p99 definitely improved. |
| Throughput +1%, noise 5% | More data needed | NUMA delivered a reliable improvement. |
| Throughput up, p99 up | There is a trade-off | The change is automatically good for the SLO. |
| CPU-bound demo unchanged | That demo is insensitive to memory locality | No Java application benefits. |
| NUMA on yet remote accesses remain high | Locality is imperfect | The VM definitely has a bug. |

Report measurements alongside **JDK version, topology, allowed nodes, affinity, heap, load, and trial count**. Historical benchmarks from a machine with a huge heap only illustrate potential benefit, **not a guaranteed prediction for another application**.

## 15. Huge Pages and GC Tuning Should Not Be Mixed with NUMA

`-XX:+UseLargePages` and `-XX:+UseTransparentHugePages` are separate options that can affect TLB, fragmentation, and placement. Oracle notes that large pages can sometimes starve regular pages or make OS allocation harder when fragmented. Do not change `UseNUMA` and THP/large-page settings simultaneously while isolating NUMA effects.

For G1, Oracle documentation recommends **starting with defaults**, setting `-Xmx` and a pause-time goal when justified. Do not arbitrarily fix young generation size with `-Xmn`: G1 uses young-size flexibility to meet pause targets. `-XX:MaxGCPauseMillis` is a **soft goal**, not a hard SLA for every pause.

Factors that often have a larger impact than NUMA in many applications: undersized heap, Full GCs, humongous allocations, high allocation rate, shared locks, DB queries, network tail latency, and contention.

## 16. Troubleshooting Procedure

When "NUMA is enabled, yet the app is not faster":

1. **Check JDK and flags:** same HotSpot build? What are the effective values of `UseG1GC` and `UseNUMA`?
2. **Check usable topology:** are there at least two nodes? Is cpuset/cgroup restricting the process?
3. **Check memory policy and node headroom:** is there memory pressure/fallback/reclaim?
4. **Identify the bottleneck:** remote DRAM or CPU/I/O/locks?
5. **Check allocation profile:** are young allocations large enough for G1 locality to help?
6. **Check worker/data mapping:** are threads migrating heavily or sharing a broad object graph?
7. **Check other knobs:** did heap, huge pages, THP, affinity, or logging change between A/B?
8. **Warm-up and repetition:** were enough trials run, discarding unrepresentative runs?
9. **Check both p99 and throughput:** was average gain traded for worse tail latency?
10. **Decide/roll back:** if there is no stable improvement aligned with SLOs, keep the configuration simple or disable cleanly.

Responsible optimization is **finding the bottleneck and proving the change resolves it**, not forcing a JVM option because it sounds "high-performance."

## 17. Exercises and Answers

### Exercise 1 — Single-node

A container only receives `cpuset.mems.effective=0`. Is enabling `UseNUMA` guaranteed to make it faster?

**Answer:** no. There are not multiple usable memory nodes to optimize cross-node; check container limits and the real bottleneck.

### Exercise 2 — I/O-bound Workload

An API takes 200 ms due to DB calls, while GC takes very little time. Can increasing NUMA locality guarantee p99 drops to 100 ms?

**Answer:** no. Optimize queries, networking, queueing, or caching first.

### Exercise 3 — Cross-node Shared Data

Threads on nodes 0 and 1 continuously update a shared map. Does G1 automatically move the object close to both?

**Answer:** no. Look for sharding/partitioning or reducing shared mutable contention where feasible.

### Exercise 4 — Flawed A/B

A: `-XX:-UseNUMA -Xmx512m`, 4 workers. B: `-XX:+UseNUMA -Xmx8g`, 32 workers. Can you draw conclusions about NUMA?

**Answer:** no; too many variables changed. Compare with identical heap, JDK, thread count, affinity, input, and measurement.

### Exercise 5 — Testing Java 17 Code

~~~bash
javac --release 17 NumaAllocationDemo.java
java -XX:+UseG1GC -Xms512m -Xmx512m NumaAllocationDemo

javac --release 17 CpuBoundNoAllocationDemo.java
java CpuBoundNoAllocationDemo

javac --release 17 RuntimeResourcesDemo.java
java RuntimeResourcesDemo
~~~

- `NumaAllocationDemo`: verify checksum `202560`, but **do not hardcode `elapsedMs`**.
- `CpuBoundNoAllocationDemo`: `sumMod=496500`.
- `RuntimeResourcesDemo`: three environment-dependent values; do not infer NUMA from them.

### Exercise 6 — Target Constraints

NUMA on raises average throughput by 2% while p99 violates the SLO. How should you choose?

**Answer:** if the p99 SLO is mandatory, do not pick a configuration based on throughput alone. Decide from overall results and stability.

### Exercise 7 — Small Heap

On a two-node machine with 64 GiB per node, an application has a 1 GiB heap and low allocations. Why do NUMA on and off look nearly identical?

**Answer:** the working set likely fits within one node/cache, remote traffic is low, and overhead/measurement noise dominates. Do not treat 1 GiB as a universal threshold.

## 18. Deployment Checklist

- [ ] Identified JDK version/vendor and effective G1/NUMA flags?
- [ ] More than one NUMA node **usable by the process**?
- [ ] Checked CPU affinity, effective memory nodes, and container limits?
- [ ] Evidence that the workload is affected by remote DRAM/memory locality?
- [ ] Reviewed heap allocation profile, Old/young ratio, and native/off-heap memory?
- [ ] Checked memory headroom and contention per node?
- [ ] Held JDK/GC/heap/threads/affinity/logging identical in A/B?
- [ ] Executed warm-up and multiple runs rather than a single measurement?
- [ ] Collected p95/p99, throughput, GC pauses, CPU, and memory metrics?
- [ ] Repeatable gain **above noise** without violating SLOs?
- [ ] Rollback plan ready if NUMA on is unsuitable?
- [ ] Documented environment and results for operations verification?

## 19. Current Technical Sources

1. [OpenJDK JEP 345 — NUMA-Aware Memory Allocation for G1](https://openjdk.org/jeps/345): goal of introducing NUMA-aware G1 allocation in Java 14; design context, not a performance guarantee.
2. [Oracle Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `UseG1GC`, `UseNUMA`, `PrintFlagsFinal`, logging, and heap/large-page management.
3. [Oracle Java SE 25 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html): regions, young/old, GC pauses, throughput, and G1 ergonomics.
4. [Oracle Java SE 25 — G1 Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html): recommending defaults, avoiding fixed young sizing, and evaluating pause/throughput.
5. [Linux kernel — Control Group v2](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html): meaning of `cpuset.cpus.effective` and `cpuset.mems.effective`.
6. [Sangheon Kim — NUMA-Aware Memory Allocation for G1 GC](https://sangheon.github.io/2020/11/03/g1-numa.html): explains Eden/Survivor implementation, initial limits with Old regions, and workload examples; use as historical technical context and verify the target JDK when examining internals.
7. [Oracle Java SE 25 — GC Tuning Guide](https://docs.oracle.com/en/java/javase/25/gctuning/index.html): basis for choosing GC and tuning based on workload.

**Key takeaway:** G1 NUMA awareness helps improve locality under specific conditions, **not always**. With one node, small heaps, CPU/I/O-bound workloads, cross-node shared data, native memory, or restricted containers, the effect can be negligible or negative. Do not conclude from CPU count, a true flag, or a short benchmark: verify topology, run fair A/B tests, and decide using SLOs and measurement evidence.