# Non-Uniform Memory Access (NUMA) Architecture and Implications for G1 GC

> **Context:** Java 14 → *G1 and NUMA* → **Non-Uniform Memory Access Architecture**. NUMA-aware memory allocation support for the **G1 Garbage Collector** was improved by **JEP 345, released with JDK 14**. This mechanism remains relevant in modern HotSpot/JDK releases. All Java examples use **Java 17+**, require no preview features, and require no legacy APIs. This article clearly distinguishes **NUMA hardware architecture**, **operating system memory policies**, and **optimizations inside the JVM/G1**.

## 1. What Is NUMA?

**NUMA (Non-Uniform Memory Access)** is an architecture in which **memory access time depends on the location of the memory relative to the accessing CPU**.

On a system with multiple CPU sockets or multiple hardware domains, each domain may have its own memory controller and "local" RAM bank. A CPU typically reads/writes **local** memory faster than **remote** memory located in another domain; remote accesses may have to traverse inter-socket links or internal inter-domain interconnects.

**Key terms to understand:**

- **NUMA node:** a domain comprising a CPU/group of CPUs and memory pages with relatively close access characteristics. It is not always true that **1 NUMA node = 1 CPU socket**: BIOS configuration, NUMA-per-socket settings, virtual machines, and hardware topology can create multiple nodes within one socket or other special cases.
- **Local memory:** RAM pages belonging to the node close to the CPU running the thread.
- **Remote memory:** RAM pages belonging to another node; typically incurs different latency or bandwidth costs compared to local memory.
- **NUMA distance:** a relative metric reported by the OS describing access "distance" between nodes; it is not an absolute time in nanoseconds.
- **CPU affinity:** the set of CPUs on which a thread/process is permitted to run; when the scheduler moves a thread between nodes, previously local memory pages may become remote.
- **Memory placement / policy:** determines which node physical pages are allocated on, influenced by the OS, *first touch*, resource limits, and memory demand.

### Visual Illustration

~~~text
           NUMA NODE 0                     NUMA NODE 1
      +-------------------+            +-------------------+
      | CPU cores 0..N    |            | CPU cores N+1..M  |
      | local RAM bank    |            | local RAM bank    |
      +---------+---------+            +---------+---------+
                |                                |
           local access                     local access
                |                                |
                +---------- interconnect --------+
                        remote access path
~~~

This is a conceptual diagram, not a representation of a specific machine. Both nodes can still access each other's data within the same operating system address space; **remote does not mean access is forbidden**. It means the access cost may differ.

**Difference from UMA:** In a **Uniform Memory Access** model, memory access cost is treated as relatively uniform across CPUs and RAM regions. With NUMA, an inappropriate allocation/scheduling policy can cause an application to frequently read/write pages on a remote node even when local RAM is available.

## 2. Why Does NUMA Affect Java Applications?

A Java `Thread` executes on CPU cores chosen by the OS scheduler. HotSpot's Java heap is backed by physical memory pages placed by the OS across different NUMA nodes.

Imagine:

1. Thread `A` is running on a CPU belonging to **node 0**.
2. Thread `A` allocates many objects, and the pages containing them are placed by the OS on **node 0**.
3. Some time later, the scheduler moves `A` to a CPU on **node 1**, or another thread on node 1 frequently reads those objects.
4. Memory accesses that were originally local can become **remote**. If the accesses are large and repeated, interconnect latency and bandwidth limits can become a significant cost.

Similarly, if a thread runs on node 0 but the relevant heap pages are largely allocated on node 1 from the start, the application may pay the price for remote accesses.

| Scenario | What Happens | Observable Impact |
| --- | --- | --- |
| CPU reads data on a nearby node | Local memory access | Typically incurs less interconnect cost |
| CPU reads data on another node | Remote memory access | May increase latency, reduce effective bandwidth |
| Thread moves nodes after allocation | CPU location changes, RAM pages may not move | Previously local data can become remote |
| Local node runs low on RAM | OS may allocate on another node or apply a different policy | Local optimization may not be achievable |
| Multiple threads share data across two nodes | Data locality differs per thread | No single location is optimal for **every thread** |
| JVM/OS balances locality well | Part of the working set is close to the accessing thread | May increase throughput or reduce tail latency |

**Do not infer:** every Java operation requires physical DRAM access. Data may be served from CPU caches; the JVM/JIT may optimize code; cache coherence also has its own cost. NUMA is **one layer of the memory system**, not the sole explanation for application latency.

### NUMA Is Different from Garbage Collection

NUMA concerns **physical memory access cost by topology**. GC concerns **object lifecycle management/allocation/reclamation**. G1 can use NUMA information to **prioritize where to allocate heap regions**, but NUMA **does not change** object liveness conditions, thread-safety guarantees, or the Java Memory Model.

There is no standard Java syntax like `new Object()` to specify "this object must definitely reside on NUMA node 0" via a standard API. Where an object resides is a combined decision of the JVM, OS, topology, and GC process; its location may change after a GC cycle.

## 3. Page Placement, First Touch, and CPU Scheduling

### 3.1. Reserved Memory Does Not Mean Physical Memory Already Resides on a Node

When the JVM reserves a **virtual address** range for the heap, not all physical pages are necessarily allocated right away. The OS typically attaches physical pages when memory is committed/touched according to the active policy. Depending on the OS, `first touch` or the process memory policy influences which node pages are allocated on.

Therefore, `-Xmx16g` only sets the **maximum heap limit**; it does not prove that 16 GiB of physical RAM already exists on a specific node. Likewise, reporting heap as "committed" is not enough to deduce physical NUMA layout.

### 3.2. Do Not Treat "On the Same Machine" as "On the Same Node"

A process may be allowed to run across multiple nodes. The scheduler can migrate threads; threads within the same process also run on different CPUs. An object or page may be accessed by multiple threads, but it cannot be local simultaneously to every thread across multiple nodes.

**Consequences when optimizing:**

- Check **CPU affinity and memory-node allowance** of the process, especially in containers.
- Measure actual memory accesses, not just thread names.
- Do not force all threads onto one node if the workload needs the combined CPU/RAM of multiple nodes.
- Do not blindly enable memory interleaving or hard binding without checking how it interacts with JVM and GC policies.

### 3.3. NUMA Distance Reported by the Operating System

On Linux with NUMA support, `numactl --hardware` displays the nodes and distance matrix. An **illustrative** output format may look like:

~~~text
available: 2 nodes (0-1)
node 0 cpus: ...
node 1 cpus: ...
node distances:
node   0   1
  0:  10  21
  1:  21  10
~~~

The numbers in this example are **not measurements from the machine running this lesson**; actual output varies by hardware and firmware. In this representation, 10/21 is a **relative metric**. Do not conclude "remote takes exactly 21 ns" or "is exactly 2.1x slower" from the distance matrix.

## 4. How Does G1 GC Relate to NUMA?

**G1 (Garbage-First)** is a *region-based collector* in HotSpot. G1 divides the Java heap into many **regions**, which are used interchangeably for:

- **Eden regions:** where most normal objects are initially allocated.
- **Survivor regions:** hold objects that survive young GCs.
- **Old regions:** hold longer-lived objects; there is also a separate mechanism for very large (*humongous*) objects.

G1 collects different regions periodically and can **relocate/copy** objects to new regions. Therefore, NUMA locality depends not only on where an object was first allocated, but can also be affected by GC cycles.

### 4.1. What Did JEP 345 Add?

**JEP 345 — NUMA-Aware Memory Allocation for G1** was integrated in **JDK 14**. The goal of the enhancement is to help G1 allocate memory more efficiently on **multi-node NUMA** machines, especially by **allocating Eden regions close to the allocating thread's node** when possible.

Conceptually:

1. The JVM/OS identifies which NUMA nodes are usable.
2. G1 tracks regions corresponding to the nodes, and when an Eden region is needed for a thread, it prefers a region with an appropriate NUMA location.
3. If no suitable region remains or OS policy does not permit it, the system **can fall back** to another region.
4. When objects are copied/promoted by GC, the local/remote relationship may change.

This describes **locality-preferring behavior**, not a guarantee that every object will forever remain on the node near the thread.

**Limitation to remember:** the JEP 345 enhancement focuses on **young-generation/Eden allocation**; it does not turn the entire G1 heap into a mechanism that forces per-node object placement. Old/survivor regions, shared data, the scheduler, page migration, and OS policies still affect locality. On some configurations, bookkeeping/balancing overhead may cause actual gains to be small or nonexistent.

### 4.2. Allocation Model Before and After Locality Preference

~~~text
Without explicit locality awareness:
  Thread on node 0
       |
       +-- takes an arbitrary Eden region
                  |
                  +-- may be on node 0 or node 1

When G1 NUMA-aware is active:
  Thread on node 0
       |
       +-- prefers an Eden region bound to node 0
                  |
                  +-- no suitable region? valid fallback

G1 GC may copy objects to survivor/old regions.
NUMA placement is therefore a best-effort optimization, not an invariant.
~~~

If the heap is smaller than local RAM, the workload rarely touches RAM, or threads are not distributed across multiple nodes, NUMA-aware benefits may be hard to observe. Conversely, server applications with multiple CPU sockets, large heaps, and high allocation rates may have reason to test it.

### 4.3. NUMA Does Not Replace G1 Tuning

Independent tuning goals:

| Goal | Main Tool/Configuration | Notes |
| --- | --- | --- |
| Select collector | `-XX:+UseG1GC` | G1 is the common default on modern HotSpot servers, but verify the actual collector |
| Heap bounds | `-Xms`, `-Xmx` | Related to memory pressure and working set size |
| Pause target | `-XX:MaxGCPauseMillis=...` | Soft goal; does not guarantee every pause is below this level |
| NUMA allocation hint | `-XX:+UseNUMA` when supported by collector/OS | Evaluate on multi-node NUMA hardware; does not automatically improve performance |
| Evaluate GC | `-Xlog:gc*` and application metrics | GC logs alone do not prove local DRAM access |
| Evaluate NUMA | OS topology, `numastat`, page placement, and counters | Need to consider affinity, pressure, and remote accesses |

Do not simultaneously change heap size, GC algorithm, thread count, OS memory policy, and `UseNUMA` and then attribute all benchmark differences to a single option.

## 5. Determining Whether the Environment Has NUMA

### 5.1. Linux: Checking Topology

On a Linux server:

~~~bash
uname -s
uname -m
lscpu

# Which CPUs belong to which NUMA node:
lscpu -e=CPU,NODE,SOCKET,CORE

# When numactl is installed and available:
numactl --hardware

# Node information exported by the kernel via sysfs:
cat /sys/devices/system/node/online
~~~

**How to read this:**

- If there is only **one usable node**, you cannot expect multi-node local-vs-remote optimization to have a significant effect.
- Even if the physical machine has multiple sockets, you still need to **check the topology actually visible to the OS/container/JVM**, rather than inferring from the CPU model label.
- If `numactl` does not exist, that is a missing **OS utility** issue, not proof that the kernel lacks NUMA support. You can check `lscpu`/sysfs or install the tool according to machine administration policy.
- `uname -m` shows CPU architecture, **not** the number of NUMA nodes.
- The commands above **do not modify** allocation policies or permissions on the machine.

### 5.2. Checking Constraints of the Process/Container Itself

~~~bash
# Shows CPUs and memory nodes permitted for the current process:
grep -E 'Cpus_allowed_list|Mems_allowed_list' /proc/self/status

# For cgroup v2, if these files are present:
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/cpuset.mems.effective
~~~

A container/Kubernetes pod may see the host topology yet **be restricted in CPUs and memory nodes** by cpuset/cgroup. Thus, the host's total node count does not equal the number of nodes the JVM is actually permitted to use. If the cpuset files do not exist, check the cgroup version and mount structure of the environment; **do not assume a JVM error**.

### 5.3. Do Not Use Simple Java APIs to "Count Nodes"

~~~java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println(processors);
~~~

Code snippet placed inside a method. `availableProcessors()` reports the number of processors visible to the JVM as usable in its environment, **not the number of NUMA nodes**. `Runtime.maxMemory()` reports the Java heap limit, **not how much RAM each NUMA node has**.

In standard Java SE, there is no standard `new Object()` or `Thread.currentThread()` call that returns "the NUMA node containing the object or thread" to replace OS/JVM tools. To measure page placement, use appropriate OS/JFR/performance tools.

## 6. Checking Current JVM G1 NUMA Support

### 6.1. Verifying Version, Collector, and Effective Flag

~~~bash
java --version

# Check flags selected by the JVM on this run:
java -XX:+UseG1GC -XX:+PrintFlagsFinal -version 2>&1 |
  grep -E 'UseG1GC|UseNUMA|UseNUMAInterleaving'

# Try requesting NUMA awareness and check the final value:
java -XX:+UseG1GC -XX:+UseNUMA -XX:+PrintFlagsFinal -version 2>&1 |
  grep -E 'UseG1GC|UseNUMA|UseNUMAInterleaving'
~~~

The commands above are for **Bash/Linux**; on Windows PowerShell you can filter with `Select-String` instead of `grep`.

**Read the results very carefully:**

- `UseG1GC = true` confirms the collector selected in this test run.
- `UseNUMA = true` indicates the JVM actually enabled the flag in that environment, though evaluating locality still requires hardware/OS and workload checks.
- `UseNUMA = false` even when you pass `-XX:+UseNUMA` can happen when the JVM determines the platform/topology does not meet requirements. Without real NUMA optimization, there is no basis to claim benchmark gains from the flag.
- `UseNUMAInterleaving` is a **different flag**, related to interleaving policy, not proof that G1 achieved local allocation.
- The default of `UseNUMA` **depends on JDK/collector/platform**; Oracle JDK 25 explicitly states "default value depends on the garbage collector". Do not teach a single hardcoded default value for all JDKs.

**Limit verification example:** in the Windows/JDK 24 environment used to run this lesson's examples, the JVM **accepted** `-XX:+UseG1GC -XX:+UseNUMA` yet `PrintFlagsFinal` still reported `UseNUMA = false`. That does not prove JEP 345 is disabled on all JVMs or Linux; it simply emphasizes that **a flag appearing on the command line does not mean NUMA actually activated**.

### 6.2. Observing G1/NUMA Logs on Suitable Hardware

~~~bash
java -Xms128m -Xmx128m -XX:+UseG1GC -XX:+UseNUMA \
  -Xlog:gc=info,gc+heap+numa=debug \
  NumaAllocationDemo
~~~

`-Xlog:gc=info,gc+heap+numa=debug` is a **Unified JVM Logging** configuration understood by JVMs with the corresponding log tags; `gc+heap+numa` helps observe G1 per-NUMA statistics when the feature is active and has data to print.

**Note:** Not every JVM will print NUMA logs on every run. A single-node machine, a platform lacking support, too few GCs, or execution paths without statistics can yield short logs or no NUMA lines. Do not infer performance by counting `numa` lines. Check your actual version with `java -Xlog:help` to see the logging tags/levels supported by the running JDK.

When evaluating in production, save logs separately per configuration and record: JDK distribution/version, host OS, allowed NUMA nodes, CPU affinity, `-Xms/-Xmx`, collector, final `UseNUMA`, and workload.

## 7. Java 17+ Program Demonstrating Multi-Threaded Memory Allocation

The example below creates worker threads and many byte arrays to show how Java code **generates a memory allocation workload**. It does not attempt to directly manipulate NUMA placement and **is not a NUMA benchmark**. Its primary value is letting you run the **same program** under different JVM configurations and observe flags/GC logs.

**File: `NumaAllocationDemo.java`**

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicLong;

public class NumaAllocationDemo {
    public static void main(String[] args)
            throws InterruptedException {

        int workers = Math.min(
                4, Runtime.getRuntime().availableProcessors());

        CountDownLatch start = new CountDownLatch(1);
        CountDownLatch done = new CountDownLatch(workers);
        AtomicLong checksum = new AtomicLong();

        for (int i = 0; i < workers; i++) {
            final int workerId = i;

            Thread worker = new Thread(() -> {
                long local = 0;
                try {
                    start.await();

                    for (int round = 0; round < 160; round++) {
                        byte[] bytes = new byte[256 * 1024];

                        // Touch one byte every 4096-byte stride,
                        // without assuming the OS page size is always 4096.
                        for (int pos = 0; pos < bytes.length; pos += 4096) {
                            bytes[pos] = (byte) (workerId + round + 1);
                            local += bytes[pos] & 0xff;
                        }
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                } finally {
                    checksum.addAndGet(local);
                    done.countDown();
                }
            }, "allocator-" + i);

            worker.start();
        }

        start.countDown();
        done.await();

        System.out.println("workers=" + workers);
        System.out.println(
                "checksumPositive=" + (checksum.get() > 0));
        System.out.println("finished=true");
    }
}
~~~

Compile/run with JDK 17+:

~~~bash
javac --release 17 -encoding UTF-8 NumaAllocationDemo.java

java -Xms128m -Xmx128m -XX:+UseG1GC NumaAllocationDemo
~~~

**Verified stdout example on Windows/JDK 24:**

~~~text
workers=4
checksumPositive=true
finished=true
~~~

`workers` depends on the number of CPUs visible to the JVM; in other environments it may be 1, 2, or 3. The remaining two boolean lines held true in the example test run. **Do not print elapsed time and do not assert a fixed GC count**, because those numbers depend on the JVM/JIT/OS and scheduling.

### Why Does This Example Not Prove NUMA?

- It runs on machines **without multiple NUMA nodes**, so it only verifies Java code and the G1 runtime.
- `new byte[...]` does not request a specific node; the OS and G1 determine physical placement.
- Using 4096 bytes as the write stride generates workload, **not implying that every system's page size is 4096**.
- The program is short-lived and lacks a real business workload; threads may switch cores between rounds.
- Total allocation creates GC pressure but is insufficient to measure remote/local latency or the benefit of a system change.

Therefore, if the goal is to explore `-XX:+UseNUMA`, run the example on a **real multi-node NUMA Linux** system to inspect flags/logs. If the goal is to evaluate application performance, you need a longer benchmark while holding other factors constant.

## 8. Comparing Two Runs on Multi-Node NUMA Linux

After verifying the hardware and compiling the program in section 7, you can run two configurations **differing only in `UseNUMA`**:

~~~bash
# Baseline: same G1 and heap, NUMA awareness disabled.
java -Xms128m -Xmx128m -XX:+UseG1GC -XX:-UseNUMA \
  NumaAllocationDemo

# Experiment: same G1/heap, NUMA awareness requested.
java -Xms128m -Xmx128m -XX:+UseG1GC -XX:+UseNUMA \
  -Xlog:gc=info,gc+heap+numa=debug \
  NumaAllocationDemo
~~~

This is an example for **checking runnability and logs**, not a reliable performance measurement. Purpose:

1. Verify whether the JVM accepts the flags.
2. Verify the effective `UseNUMA` value via `-XX:+PrintFlagsFinal` or logs.
3. Observe whether application output remains unchanged and correct.
4. Separate API/lifecycle issues from NUMA performance issues.

**Do not claim:** running with `-XX:+UseNUMA` is guaranteed to be faster. Nor should you treat a single run's timing as a benchmark result, because GC warm-up, JIT compilation, OS page placement, and CPU frequency can introduce noise larger than the difference.

### Designing a Meaningful Benchmark

When conducting a real NUMA experiment on a multi-socket system:

- Choose the **same JDK/GC build and the same heap size** for A/B.
- Run long enough for JIT stabilization, perform warm-up, and take multiple measurements; randomize A/B order if appropriate.
- Hold constant or record CPU affinity, external load, container cpuset, memory policy, and free RAM per node.
- Keep a realistic workload: allocation rate, thread count, object lifetime, shared working set, request mix.
- Measure **throughput, p50/p95/p99 latency, GC pauses, CPU utilization, page faults, and NUMA placement**.
- Analyze statistically across multiple runs instead of cherry-picking a single best number.
- If the flag was requested but final `UseNUMA = false`, do not count that run as a NUMA-aware test.
- Report hardware conditions clearly; results from a single-node machine do not generalize to multi-socket systems.

### An Optimization May Harm Another Configuration

Changing CPU pinning, interleave policy, or placement can reduce remote accesses on one side while increasing pressure, imbalance, or memory contention on another. G1 prefers local when feasible, but must also maintain heap health and perform GC. Thus, the optimization may not improve tail latency for a service with heavily shared data.

## 9. Reading Operating System NUMA Statistics

On Linux, common tools include:

~~~bash
# Overview of nodes and distances:
numactl --hardware

# Overall NUMA statistics:
numastat

# For a running Java PID:
numastat -p PID

# Map of memory page distribution per node (with read permission):
cat /proc/PID/numa_maps
~~~

`PID` is a placeholder that must be **replaced with the actual process ID**; these are illustrative commands, do not copy "PID" literally and expect results. `numactl`/`numastat` may not be pre-installed; `/proc/PID/numa_maps` depends on Linux, the kernel, and permissions. `numastat` counters reflect page placement, hits/misses, and kernel-supported statistics; they are **not per-Java-object access latency**.

If you inspect a process after a short example finishes, the process may have already exited before `numastat -p` is invoked. For real applications, use a long-running process and the correct PID.

### CPU Binding and Memory Binding Are Related, but Require Caution

`numactl` supports policies such as:

- `--cpunodebind=<nodes>`: restricts the CPU nodes on which the process runs.
- `--membind=<nodes>`: restricts where the OS allocates memory.
- `--interleave=<nodes>`: requests interleaving pages across nodes according to OS policy.

**Enabling all of them simultaneously is not recommended**. When bound to a single node, measuring optimization benefits across multiple nodes is no longer comparable to the baseline; some G1 NUMA paths may be disabled by the JVM because multiple nodes are not allowed. Interleaving intentionally behaves differently from a local-preference strategy, so it can **cancel out or obscure** the benefit being tested. Use them only when you clearly understand the experimental goal and the impact on memory pressure.

In Kubernetes environments, CPU Manager/Topology Manager/cpuset can affect placement capabilities. Verify node affinity/memory restriction configuration rather than looking only at the host's node count.

## 10. What G1 NUMA-Aware Does Not Guarantee

| Misconception | Reality |
| --- | --- |
| "Enabling `-XX:+UseNUMA` puts every object in local RAM." | It is a preference policy, with fallback, GC relocation, OS page placement, and data sharing. |
| "A NUMA node is a CPU core." | A node can contain multiple cores, sometimes not aligned with socket boundaries. |
| "Remote memory cannot be accessed." | It can be accessed, though it may be more expensive than local memory. |
| "`availableProcessors()` reports the number of NUMA nodes." | It reports the number of processors visible to the JVM, not NUMA topology. |
| "G1 uses only a single contiguous heap region." | The heap is a virtual address range divided into **G1 regions**; physical pages can span multiple nodes. |
| "JEP 345 guarantees the entire heap is NUMA-optimized." | The initial improvement targets **Eden/young allocation**; it does not guarantee all generations/objects. |
| "If `java -version` runs, G1 NUMA is enabled." | You must verify the collector, effective `UseNUMA`, and topology. |
| "Java 17 requires `-XX:+UseNUMA` on every server." | Depends on hardware/OS/collector/workload; it may be disabled or unhelpful. |
| "A single node or single-node container still speeds up via NUMA." | There are no multiple local/remote domains to improve relative access; actual measurement is required. |
| "Using `numactl --interleave=all` definitely helps G1." | Interleave is a different OS policy and can conflict with locality goals. |
| "NUMA eliminates GC pauses." | NUMA is only one cost layer; pauses also depend on live set, allocation, GC algorithm, CPU, and pressure. |
| "Timing a small loop is enough to evaluate the benefit." | Short microbenchmarks are noisy; controlled workloads and measurements are required. |
| "NUMA changes the ordering of Java memory operations." | It does not replace or alter the synchronization rules of the Java Memory Model. |
| "A single `numa` log line proves latency improved." | Logs only show observation/status; results must be based on performance and workload metrics. |

## 11. Operational Checklist Before Enabling NUMA for G1

- [ ] The server has multiple NUMA nodes that the JVM is actually **permitted** to use.
- [ ] OS, CPU sockets, architecture, and topology are known from `lscpu`/`numactl`.
- [ ] `java --version` and the actual collector are confirmed; do not assume G1 if another collector is configured.
- [ ] Verified whether `-XX:+UseNUMA` is supported by the JVM and effective via `PrintFlagsFinal`.
- [ ] Do not treat Windows, single-node machines, or single-node-constrained containers as environments proving G1 NUMA benefits.
- [ ] Identified CPU affinity, memory policy, cgroups/cpuset, page placement, and RAM pressure.
- [ ] Used a representative workload while keeping heap, GC, JDK, threads, and load conditions equivalent.
- [ ] Collected GC logs and OS-level NUMA statistics when needed; do not rely on a single wall-clock timing.
- [ ] Measured throughput, p95/p99 latency, GC pauses, and resource usage across multiple runs.
- [ ] Considered the impact of GC relocation, shared objects, and thread migration.
- [ ] Did not bind all processes to a single node while expecting to utilize an entire multi-node system.
- [ ] Prepared a configuration rollback plan if actual results do not improve or tail latency worsens.
- [ ] Documented JDK, OS, topology, JVM flags, container limits, and test results.

## 12. Practice Exercises

1. Draw a diagram of two NUMA nodes, each with 4 CPU cores and local RAM. Suppose a thread running on node 0 accesses a page on node 1: is this local or remote? If the thread moves to node 1, how does the access classification change?
2. Explain why **"2 sockets" does not necessarily mean "2 NUMA nodes"**. Which Linux commands show nodes and CPUs?
3. Explain the difference between `-Xmx` and actual physical page placement. When can `first touch` affect placement?
4. State why the JVM cannot guarantee every G1 object always stays near the allocating thread: GC copying, sharing, thread migration, and fallback.
5. Run `NumaAllocationDemo.java` with `javac --release 17`, recording stdout and JVM information. Why does the `workers` value vary across environments?
6. On a real NUMA Linux machine, compare `java -XX:+UseG1GC -XX:-UseNUMA ...` against `-XX:+UseNUMA`. Verify the **final flag value** before interpreting measurements.
7. Use `numactl --hardware` to read the distance matrix; explain why the number 21 does not mean 21 ns.
8. For a JVM inside a container, inspect `/proc/self/status` and cpuset restrictions. Why is host topology insufficient?
9. An application exhibits high p99 latency when remote memory traffic increases. Design an A/B test keeping JDK/heap/workload/CPU restrictions constant and list the metrics to track.
10. Suppose `-XX:+UseNUMA` is enabled, yet `PrintFlagsFinal` reports `UseNUMA=false`. List at least three things to check before claiming the JVM is "NUMA-optimized": OS support, number of allowed nodes, GC/JDK version.
11. Distinguish the reason for using G1 GC from the reason for NUMA optimization: pause-time and reclamation goals differ from memory page locality.
12. A team wants to force all memory onto node 0 using `--membind=0` and then compare multi-node G1 NUMA. Analyze why this change makes results difficult to attribute to G1 alone.

## 13. Authoritative, Currently Applicable References

- [OpenJDK JEP 345 — NUMA-Aware Memory Allocation for G1](https://openjdk.org/jeps/345): G1's NUMA-aware enhancement introduced in JDK 14, and the mechanism for prioritizing allocation regions on an appropriate node.
- [Oracle Java SE 25 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html): region-based heap layout, Eden/Survivor/Old, collection, and copying objects.
- [Oracle Java SE 25 — Garbage-First GC Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html): balancing latency/throughput, G1 tuning, and GC logging.
- [Oracle Java SE 25 — java launcher and `-XX:+UseNUMA`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): NUMA flag definition and collector-dependent default.
- [OpenJDK HotSpot engineer — NUMA-Aware Memory Allocation for G1 GC](https://sangheon.github.io/2020/11/03/g1-numa.html): explains architecture, young-generation scope, log tags, and performance conditions; read as implementation explanation, not as a substitute for the running JDK version.
- [Linux manual — numactl(8)](https://man7.org/linux/man-pages/man8/numactl.8.html): topology, `--hardware`, and CPU/memory binding/interleaving policies.
- [Linux manual — numastat(8)](https://man7.org/linux/man-pages/man8/numastat.8.html): system-level and process-level NUMA memory allocation statistics.

**Key takeaway:** NUMA means **RAM access cost is non-uniform across CPU nodes**. G1 can leverage topology to **prefer Eden regions near the allocating thread** when supported by the JVM and OS. This optimization is **best-effort** and does not guarantee every object is local or every application is faster. To apply it in practice, you must **verify multiple NUMA nodes, the effective `UseNUMA` flag, CPU/memory policy, and workload**, then **run A/B measurements on the actual target machine**.