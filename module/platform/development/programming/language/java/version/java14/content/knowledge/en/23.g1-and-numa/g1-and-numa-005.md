# G1 and NUMA: Operating System, Hardware, and JVM Configuration Conditions

## 1. When Can G1 Benefit from NUMA?

**NUMA** (*Non-Uniform Memory Access*) is a memory architecture in which RAM access time can vary depending on where the CPU is running and where memory pages are placed. Typically, a CPU accesses **local memory** on the NUMA node it is using faster than **remote memory** on another node.

G1 (Garbage-First Garbage Collector) manages the Java heap in **heap regions**. Starting in JDK 14, JEP 345 added **NUMA-aware memory allocation for G1** to increase the likelihood of placing allocated memory close to the CPUs/threads that will use it, especially for **Eden and Survivor**. This feature remains relevant in modern HotSpot JDKs, though it **does not automatically deliver benefits on every machine**.

A G1 + NUMA measurement is only worth considering when all of these conditions hold simultaneously:

1. **The OS/JVM actually supports the NUMA-aware G1 implementation path.** The implementation introduced via JEP 345 targets **Linux**; do not infer that Windows/macOS also activate it merely because the `-XX:+UseNUMA` flag is accepted by the parser.
2. **The machine has multiple usable NUMA nodes** and a latency difference between local and remote accesses. A many-core machine with only **one usable node** is not a meaningful NUMA experiment case.
3. **Appropriate CPUs and memory nodes are permitted** for the Java process. Containers, CPU affinity, cgroup/cpuset, VMs, or `numactl` commands can cause the JVM to see only part of the topology.
4. **The JVM is using G1** and the NUMA mechanism is actually enabled, not merely present as an argument string in a startup script.
5. **The workload is large enough and sensitive to memory locality.** With small heaps or threads that rarely access remote memory, enabling NUMA may produce no measurable difference.

**Lesson goal:** accurately identify **operating system, hardware, and JVM configuration conditions**, know how to verify them, and avoid concluding "NUMA is active" or "NUMA definitely speeds things up" without evidence.

> **Versions:** JEP 345 was introduced in Java 14 and is a change inside HotSpot/G1, not new Java syntax. The application examples below compile with Java 17+, using flags and logging applicable on current JDKs. Do not use legacy GC logging flags or removed collectors.

## 2. Understanding Topology: Socket, CPU, NUMA Node, and Memory

A simple diagram:

```text
                NUMA node 0                 NUMA node 1
          +----------------------+    +----------------------+
          | CPU / CPU cores      |    | CPU / CPU cores      |
          | local RAM node 0     |    | local RAM node 1     |
          +-----------+----------+    +-----------+----------+
                      \                    /
                       \--- interconnect --/

Thread running on node 0:
  read RAM node 0  -> local access (typically faster)
  read RAM node 1  -> remote access (typically higher latency)
```

This is a **model**, not a mandatory description of every server:

- A two-socket server **often** has multiple nodes, but socket and node are **not identical concepts**: firmware, CPU architecture, and NUMA partitioning modes can put multiple nodes in one socket or combine how nodes are presented.
- A 32/64-core server **does not imply** 2/4 NUMA nodes. `Runtime.availableProcessors()` only reports the number of logical CPUs visible to the JVM in its runtime environment; it is not an API for determining NUMA topology.
- A virtual machine may expose only **one virtual node** even when the physical host has multiple sockets.
- A container may run on a multi-NUMA host yet be restricted by `cpuset.mems` or CPU affinity, preventing multiple useful nodes from being available simultaneously.
- The operating system owns memory page management; locality policies are optimization efforts, **not a guarantee that every page always stays on the desired node**.

### Where Are Benefits Expected?

When G1 allocates objects, reducing remote memory accesses can help **memory access latency**, effective bandwidth, or throughput. During processing of live young-generation regions, appropriate memory placement can also support the locality of GC work.

However, benefits depend on the local/remote access ratio, heap size, node count, thread activity, CPU scheduling, collector/runtime, and OS policies. If the main problem is slow database queries, network latency, or lock contention, enabling NUMA for G1 may **not address the root cause**.

## 3. Operating System Conditions: Focusing on Linux for the JEP 345 Mechanism

### 3.1. Why Must You Check the OS and Implementation?

NUMA-aware G1 was introduced into HotSpot by JEP 345 with Linux support. Implementation documentation describes using Linux's NUMA capabilities to choose allocation locations across active nodes. Consequently:

- **Linux + compatible HotSpot/JDK + real NUMA topology** is the appropriate environment to test this feature.
- **Windows/macOS:** do not assume by default that the G1 NUMA-aware mechanism from JEP 345 works like Linux. The JVM may recognize `-XX:+UseNUMA` yet **automatically disable it** depending on platform/GC/topology.
- **Different JVM vendors or builds:** may have distinct implementation details. Check documentation for your **exact running JDK/JVM**, JVM logs, and effective flags, rather than relying only on general Java descriptions.

**Verified example on Windows with OpenJDK 24:** the program runs when passed `-XX:+UseG1GC -XX:+UseNUMA`, yet the startup log reports:

```text
NUMA Support: Disabled
```

And `-XX:+PrintFlagsFinal` shows `UseG1GC = true` but **`UseNUMA = false`**. This is concrete evidence that **a passed flag does not mean the mechanism activated**.

**Test limitation:** the Windows example in this lesson verifies parser handling, effective flags, and application execution; it does **not** verify G1 NUMA-aware behavior on a multi-node Linux server. That is a test to perform in the target Linux environment.

### 3.2. Operating System Conditions on Linux

To test on Linux, confirm:

| Condition | Why It Matters | How to Check |
| --- | --- | --- |
| OS sees NUMA nodes | The JVM cannot choose across multiple nodes if the OS exposes only one node | `numactl --hardware`, `lscpu`, `/sys/devices/system/node/online` |
| CPUs and RAM are actually attached to nodes | There must be locality to exploit | Per-node CPU list, per-node memory size, and node distances |
| Process is permitted to use the nodes | `cpuset`/affinity can narrow active nodes | `/proc/PID/status`, cgroup, `numactl --show` |
| System NUMA support is available | HotSpot on Linux uses OS NUMA APIs and related libraries | Check runtime/`libnuma` if needed, alongside JVM logs |
| Sufficient RAM is available | When a node runs short of RAM, the OS may fall back to another node or fail allocation per policy | `numactl --hardware`, `numastat`, OS metrics |
| Workload is representative | A tiny test does not prove benefits on a large server | Benchmark with the same load/config and repeat |

Not every Linux distribution requires the `numactl` command to be installed for Java applications to run, though it is a useful tool for **observing topology and memory policies**. Some systems require installing the `numactl` package separately for inspection commands. The `libnuma` library and whether the JVM actually uses NUMA should also be verified per distribution.

## 4. Checking NUMA Hardware on Linux Before Enabling the Flag

The Linux commands below are **steps to run on the target Linux host/VM**, not measurements from a Windows machine:

```bash
# CPU and NUMA node information:
lscpu
lscpu -e=CPU,NODE

# List of nodes, CPUs and RAM per node, and inter-node distances:
numactl --hardware

# Nodes currently exposed by Linux:
cat /sys/devices/system/node/online

# Memory affinity policy of the current shell:
numactl --show
```

With `numactl --hardware`, inspect **node available**, **node size**, **node free**, and **node distances**. If only node 0 exists, testing multi-node benefits is generally meaningless. If the distance from node 0 to node 1 is greater than intra-node 0 access, that signals a locality difference worth examining.

**There is no fixed set of numbers for all machines.** Node IDs may be non-contiguous; CPU counts, RAM capacities, and distances depend on hardware and OS. Do not automatically deduce "node 1 is always faster/slower than node 0": local vs. remote also depends on which node the CPU/thread is running on.

### Actual Process Permissions

Once the Java process is running, check affinity by the PID of the **Java process itself**:

```bash
PID=12345    # Replace with the actual Java PID, do not use 12345 literally
grep -E 'Cpus_allowed_list|Mems_allowed_list' /proc/"$PID"/status
numastat -p "$PID"
```

- `Cpus_allowed_list` shows the set of CPUs the kernel allows the process to use.
- `Mems_allowed_list` shows the set of memory nodes the process is permitted to use.
- `numastat -p PID` lets you observe memory distribution by NUMA node at the OS level; it does **not** replace measuring local/remote accesses or the cause of throughput increases/decreases.

In containers/cgroup v2, you may need to inspect `cpuset.cpus.effective` and `cpuset.mems.effective` in the corresponding cgroup. On cgroup v1 or differently configured systems, file paths and limit mechanisms may differ. Do not read an arbitrary cgroup file and assume it is the Java process's configuration without identifying the right cgroup.

### Situations Without Multiple Effective Nodes

- BIOS/firmware or hypervisor does not expose NUMA topology.
- VM is assigned only one virtual NUMA node.
- Container is granted CPUs or memory from only one node.
- Process is restricted by `numactl --membind=0` or cpuset to use only node 0 memory.
- JVM detects insufficient conditions and disables the NUMA optimization.
- Heap is too small or the workload does not span the remaining nodes.

**Technical conclusion:** having **two physical sockets** is not enough to claim the JVM is using **two NUMA nodes**. You must check the OS, process affinity, and JVM logs.

## 5. JVM Conditions: G1 and `UseNUMA` Are Two Separate Things

### 5.1. Selecting the Right Collector

`-XX:+UseG1GC` requests **Garbage-First GC**. G1 is the default collector in many current HotSpot JDKs, but when benchmarking you should enable it explicitly so both runs are guaranteed to use the same collector.

```bash
java -XX:+UseG1GC -version
```

You can further confirm via logs:

```bash
java -XX:+UseG1GC -Xlog:gc+init=info -version
```

For long-running applications, use JFR/GC logs or `jcmd` to verify the actual collector and heap. **Do not confuse** G1 with other collectors: `UseNUMA` has policies/support levels that depend on the GC and JVM; merely setting `UseNUMA` does not switch the collector to G1.

### 5.2. Requesting NUMA Optimization

```bash
java -XX:+UseG1GC -XX:+UseNUMA -jar app.jar
```

This is a **command template**; `app.jar` must be an actually existing JAR. Passing `-XX:+UseNUMA` asks the JVM to use NUMA optimizations if the platform and GC support them. It **does not force** Linux to place every Java object in local memory, **does not override** cgroup/OS policies, and **does not guarantee throughput gains**.

Current documentation for the `UseNUMA` option states that its default value **depends on the collector**. Therefore, in any serious comparison, **explicitly** set `-XX:-UseNUMA` in the baseline and `-XX:+UseNUMA` in the variant, then verify the **effective value** and logs in both runs.

### 5.3. Check the Effective Flag, Not Just the Startup Command Line

```bash
java -XX:+UseG1GC -XX:+UseNUMA -XX:+PrintFlagsFinal -version 2>&1 \
  | grep -E 'UseG1GC|UseNUMA'
```

The `{command line}` annotation or flag name only indicates the configuration source; the **final Boolean value is what matters**. On unsupported environments, there are cases where `UseNUMA` is reset to `false` even when the command contains `+UseNUMA`.

In some JVM builds, NUMA support also depends on runtime conditions not fully reflected by a single flag. Hence you need **both G1/NUMA initialization logs**, Linux topology, and benchmark evidence.

## 6. Enabling Logging to Diagnose G1/NUMA

Modern HotSpot uses **Unified JVM Logging** with `-Xlog`. For NUMA, `numa` is a useful tag; for GC initialization, use `gc+init`.

Example:

```bash
java -XX:+UseG1GC -XX:+UseNUMA \
  -Xms4g -Xmx4g \
  -Xlog:gc+init=info,numa*=debug \
  -jar app.jar
```

**This is a template for a Linux host with sufficient RAM**, not a configuration to copy verbatim onto a laptop. The `-Xms4g` and `-Xmx4g` values only illustrate a fixed 4 GiB heap; choose values matching your application's requirements and actual environment resources.

Points to look for in the log:

- Actual collector is **G1**.
- **NUMA Support: Enabled/Disabled** message or the corresponding NUMA notice for that JDK.
- Number of NUMA nodes the JVM actually treats as **active** and allocation policies if logged by the runtime.
- G1 region/heap size information and memory conditions.
- Warnings regarding policy/topology, if any.

**No single verbatim log line is guaranteed to appear across every JDK.** On an unsupported JVM, NUMA logs may not appear; some messages may be suppressed by log level. Check available tag syntax with:

```bash
java -Xlog:help
```

On production Linux, you can configure log rotation so stdout/disk does not fill up:

```bash
java -XX:+UseG1GC -XX:+UseNUMA -Xms4g -Xmx4g \
  -Xlog:gc*=info,numa*=debug:file=gc-numa.log:uptime,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

If option syntax or logging tags differ in a specific JDK/vendor, verify with `java -Xlog:help` and that runtime's documentation. Do not revert to legacy GC logging flags replaced by Unified Logging in modern Java.

### `AlwaysPreTouch` and Fixed Heap

Some systems intentionally set `-Xms` equal to `-Xmx` and use `-XX:+AlwaysPreTouch` to touch heap pages at startup. This can significantly affect **startup time, committed memory, and OS placement policies**, especially on NUMA.

```bash
java -XX:+UseG1GC -XX:+UseNUMA \
  -Xms4g -Xmx4g -XX:+AlwaysPreTouch \
  -jar app.jar
```

Do not enable `AlwaysPreTouch` by default just because you want to test NUMA; it alters an additional measurement variable. If you want to compare `UseNUMA` on vs. off, keep **all other options identical**, including `AlwaysPreTouch`, heap size, large pages, and CPU affinity.

## 7. Runnable Java 17+ Example: Confirming G1 and Running a Small Workload

The following program uses Java SE to check **whether the G1 collector is active**, whether the JVM-visible CPU count is valid, and allocates a few MiB of memory. This is a **runtime smoke test**, not a NUMA benchmark.

**File `Main.java`:**

```java
import java.lang.management.ManagementFactory;

public class Main {
    public static void main(String[] args) {
        boolean g1 = ManagementFactory.getGarbageCollectorMXBeans()
                .stream().anyMatch(gc -> gc.getName().startsWith("G1 "));

        byte[][] blocks = new byte[64][];
        long checksum = 0;
        for (int i = 0; i < blocks.length; i++) {
            blocks[i] = new byte[128 * 1024];
            blocks[i][0] = (byte) (i + 1);
            blocks[i][blocks[i].length - 1] = 1;
            checksum += (blocks[i][0] & 0xff)
                    + (blocks[i][blocks[i].length - 1] & 0xff);
        }

        System.out.println("G1_ACTIVE=" + g1);
        System.out.println("CPU_COUNT_POSITIVE="
                + (Runtime.getRuntime().availableProcessors() > 0));
        System.out.println("BLOCKS=" + blocks.length);
        System.out.println("CHECKSUM=" + checksum);
        System.out.println("JAVA_17_PLUS=" +
                (Runtime.version().feature() >= 17));
    }
}
```

Compile:

```bash
javac --release 17 -encoding UTF-8 Main.java
```

Baseline run on HotSpot:

```bash
java -XX:+UseG1GC -XX:-UseNUMA -Xms128m -Xmx128m Main
```

**Verified exact stdout:**

```text
G1_ACTIVE=true
CPU_COUNT_POSITIVE=true
BLOCKS=64
CHECKSUM=2144
JAVA_17_PLUS=true
```

What these results mean:

- `G1_ACTIVE=true` is deduced from GC MXBean names starting with `"G1 "`; consistent with HotSpot G1 in the test run.
- `CPU_COUNT_POSITIVE=true` only states `availableProcessors() > 0`, **not how many NUMA nodes exist**.
- `BLOCKS=64` and `CHECKSUM=2144` confirm the data was allocated and accessed properly by the program.
- `JAVA_17_PLUS=true` confirms the runtime feature version is at least 17.

**No line proves NUMA-aware placement is active.** The `ManagementFactory` API is used in this example only to verify the collector and runtime info, not as a substitute for `numactl`, NUMA telemetry, or JVM logs.

### Running the Same Code with `+UseNUMA`

```bash
java -XX:+UseG1GC -XX:+UseNUMA -Xms128m -Xmx128m \
  -Xlog:gc+init=info,numa*=debug Main
```

With **OpenJDK 24 on Windows** in the test, the program still prints the exact five lines above; **additional log output** includes:

```text
NUMA Support: Disabled
```

And checking final flags shows `UseNUMA=false`. Thus, this only proves **the Windows JVM in the test did not activate NUMA support**, not that NUMA works or that NUMA is always slower/faster.

On **multi-node Linux**, you need to run the command and analyze **actual logs on that machine** to see whether `UseNUMA` was used or disabled. Do not copy Windows log lines as expected Linux output.

## 8. Which Parts of the Heap Does G1 NUMA-Aware Handle?

This is a common point of confusion: "G1 supports NUMA" does not mean **every object across the entire heap is permanently pinned to the node of the thread that created it**.

Under the initial JEP 345 design:

1. G1 divides the heap into many **regions**, configured to associate with active NUMA nodes.
2. When allocating in **Eden**, G1 can select an allocation region matching the executing thread's NUMA node.
3. During **young GC**, survivor allocations also consider an appropriate node.
4. The **Old generation** in the initial design was not handled with the same per-object node-binding policy. You should not infer that all Old regions always maintain optimal locality.
5. Actual memory pages are allocated and placed by the **OS**; when a node runs low on RAM or threads migrate across nodes, remote accesses or unexpected placement can still occur.

G1 can relocate objects during GC, threads can be moved across CPUs by the scheduler, and data can be shared by threads on different nodes. Therefore, NUMA optimization **improves the probability of locality**, not an absolute guarantee.

A machine with **one node**, a small heap, or a workload operating mostly on data within one node may not see noticeable gains.

## 9. Containers, cgroups, CPU Affinity, and `numactl`

On a multi-NUMA server, OS configuration can cause two processes running the same JVM/GC to see different topologies.

Examples of influencing mechanisms:

- **`taskset` / CPU affinity:** restricts the CPU set, making it harder for threads to spread across nodes.
- **`numactl --cpunodebind`:** specifies CPU nodes for a process.
- **`numactl --membind`:** restricts which nodes are used for memory allocation.
- **Cgroup/cpuset in containers:** restricts both CPUs and memory nodes that a process is allowed to use.
- **VM vNUMA:** the hypervisor determines the topology exposed to the guest.

Illustrative commands **for observation only**; do not apply blindly in production:

```bash
numactl --show
numactl --hardware

PID=12345
grep -E 'Cpus_allowed_list|Mems_allowed_list' /proc/"$PID"/status
numastat -p "$PID"
```

**Do not carelessly set `numactl --membind=0`** and expect G1 to leverage two nodes: when memory is restricted to one node, multi-node optimization opportunities largely vanish, and the JVM may disable NUMA-aware mode. Likewise, changing `taskset`/cpuset between baseline and NUMA runs makes the comparison unfair.

**In Kubernetes:** inspect CPU Manager, container NUMA-aware/topology-aware placement, memory limits/cpuset, and actual node policies. Do not treat a pod having "many CPUs" as proof it has permission to use multiple NUMA memory nodes. Check the topology inside the JVM's environment and compare with the host OS.

## 10. Controlled Performance Testing

Enabling `UseNUMA` is an **optimization hypothesis**; it must be proven by measurements on a real workload.

### Two Configurations Differing Only in NUMA

On a **multi-node Linux host** with sufficient memory, you can test with the same heap and application:

**A — baseline with NUMA off:**

```bash
java -XX:+UseG1GC -XX:-UseNUMA \
  -Xms4g -Xmx4g \
  -Xlog:gc*:file=baseline-gc.log:uptime,level,tags \
  -jar app.jar
```

**B — requesting G1 NUMA-aware:**

```bash
java -XX:+UseG1GC -XX:+UseNUMA \
  -Xms4g -Xmx4g \
  -Xlog:gc*=info,numa*=debug:file=numa-gc.log:uptime,level,tags \
  -jar app.jar
```

These are **command templates for designing measurements**, not Linux execution results. Do not use a 4 GiB size if the host/cluster lacks RAM, and verify `+UseNUMA` is actually **effective** before comparing.

Hold constant:

- Same JDK vendor/version, OS, CPU/NUMA topology, and heap parameters.
- Same load level, request mix, thread count, dataset, cache/warm-up, and measurement duration.
- Same container/cgroup limits, CPU/memory affinity, page size, and background load.
- Same appropriate logging/profiling settings; extra verbose logging adds overhead, so separate the **activation diagnostics** step from the **performance benchmark** step.
- Repeat multiple trials, check natural variance, and avoid deciding from a single short sample.

### What Should You Measure?

| Metric | Meaning |
| --- | --- |
| Throughput (requests/s, jobs/s) | Is more work completed under the same load? |
| Latency p50/p95/p99 | Did response times improve or worsen, especially tail latency? |
| CPU utilization by node/thread | Did CPU usage distribution across nodes change? |
| GC pause, GC frequency, allocation rate | Are there side effects on the collector? |
| Node-local / remote accesses if counters exist | Did cross-node memory accesses actually drop? |
| `numastat -p PID`, page faults, memory placement | How did the OS place memory across nodes? |
| Memory pressure and node free memory | Did imbalance cause a node to run low on RAM? |

Do not turn `numastat` into the sole **latency** metric: it reflects per-node memory/page distribution rather than directly measuring request p99. Nor should fewer GCs automatically be treated as better performance if application throughput or latency worsens.

### When Might Results Fail to Improve?

- The JVM detects only **one NUMA node**.
- Heap and data are too small compared to RAM on a single node.
- The workload is CPU-bound, network-bound, or lock-bound rather than memory-bandwidth/latency-bound.
- Threads continuously migrate between nodes, eroding expected locality.
- Cgroup/numactl/cpuset inadvertently permits only one node.
- Activation is disabled by the JVM despite `-XX:+UseNUMA` on the startup command.
- Pre-touch, huge pages, page placement, or cache policies cause results to differ from expectations.

The goal is not to prove JEP 345 is always better, but to determine **whether, on the specific system under investigation and under specific conditions, it improves target metrics**.

## 11. Decision Matrix: Which Environments Should You Test?

| Environment | Recommended Action |
| --- | --- |
| Linux, compatible HotSpot, 2+ active nodes, large heap and load | Justified to test G1 `+UseNUMA`; check flags/logs then run A/B benchmark |
| Linux with only 1 active node | Do not expect multi-node locality gains; prioritize other optimizations |
| 2+ node Linux host, container with only 1 memory node | Check cgroup/affinity; do not infer from host topology |
| Windows where JVM returns `NUMA Support: Disabled` | Treat feature as inactive in that test; do not conclude "enabled" |
| macOS, ordinary laptops, or machines without suitable topology | Verify actual support; do not assume NUMA-aware G1 takes effect |
| Multi-node Linux with very small heap and light load | Can test if desired, though measurement cost may exceed expected gains |
| JVM using a collector other than G1 | Read that collector's NUMA policy; do not apply JEP 345 guidelines directly |
| Docker/Kubernetes with complex CPU/memory placement | Verify topology **inside the process** and node/container policies first |

## 12. Common Mistakes and Fixes

| Mistake | Problem | Fix |
| --- | --- | --- |
| Seeing `-XX:+UseNUMA` on command line and concluding it is enabled | JVM may disable it based on platform/GC/nodes | Check `PrintFlagsFinal` and `gc+init`/`numa` logs |
| Inferring NUMA node count from core count | Cores and nodes are not synonymous | `numactl --hardware`, `lscpu -e` |
| Using Windows results to prove G1 NUMA on Linux | Implementation paths/platform support differ | Test on target Linux |
| Checking only physical topology, ignoring containers | Cgroup may restrict nodes | Inspect memory/CPU affinity of the Java process |
| Forcing memory onto node 0 then enabling `UseNUMA` | Loses multi-node allocation opportunities | Check `numactl`/cpuset policy |
| Using a toy 128 MiB heap as a performance benchmark | Workload too small to observe NUMA | Use representative workload/heap and real load |
| Comparing two runs with different `Xmx` or CPU affinity | Multiple variables changed at once | A/B test holding other factors constant |
| Enabling `AlwaysPreTouch` only in the NUMA run | Alters startup/placement and overhead | Keep configurations identical or isolate measurements |
| Thinking G1 NUMA pins every object to a node | G1/OS/thread scheduling give no absolute guarantee | Measure real locality; understand Eden/Survivor scope |
| Jumping to conclusions from one benchmark run | Noise, warm-up, OS pressure | Repeat, inspect latency/throughput distributions |
| Using outdated legacy GC logging flags | Missing modern logs or removed/obsolete flags | Use `-Xlog` and `java -Xlog:help` |
| Tuning only the JVM when the issue is I/O or locks | Addressing the wrong cause | Identify bottlenecks using GC logs/JFR/OS metrics |

## 13. Pre-Deployment Checklist

1. **OS:** does your actual JVM build support NUMA-aware G1 on this OS?
2. **JDK:** which JDK/vendor/version is running? Is G1 actually selected?
3. **Hardware:** are there **multiple active NUMA nodes** with appropriate RAM and CPUs?
4. **Access rights:** is the process allowed to use those CPUs and memory nodes?
5. **Configuration:** was `-XX:+UseNUMA` requested and **effective**, or did the JVM disable it?
6. **Logging:** have you observed GC/NUMA initialization and node policy with `-Xlog`?
7. **Workload:** are heap/load/target latency representative enough to observe locality?
8. **Control:** have you run `-XX:-UseNUMA` under identical conditions as a baseline?
9. **Results:** did throughput, p95/p99, GC pauses, and memory locality improve clearly and repeatably?
10. **Operations:** are container placement, affinity, memory limits, and startup policies preserved on deploy?

**Key takeaway:** G1 NUMA awareness **is not just a flag**. Real results require **OS/JVM support + multiple useful NUMA nodes + process permission to use them + G1 + effective `UseNUMA` + an appropriate workload**. This Java 14 feature remains relevant to modern systems, but should only remain in configuration when measurements on **real machines and loads** prove it delivers value.

### References

- [JEP 345 — NUMA-Aware Memory Allocation for G1](https://openjdk.org/jeps/345) — goals and scope of changes since Java 14.
- [Oracle JDK 25 — Java Command / `-XX:+UseNUMA` and `-Xlog`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — current options and logging.
- [Oracle JDK 25 — Garbage-First GC Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html) — G1 tuning methodology and heap notes.
- [OpenJDK G1 NUMA implementation notes — Sangheon Kim](https://sangheon.github.io/2020/11/03/g1-numa.html) — NUMA nodes, young regions, and logging in the JEP 345 design.
- [Linux numactl project](https://github.com/numactl/numactl) — Linux tools for inspecting topology and policies.