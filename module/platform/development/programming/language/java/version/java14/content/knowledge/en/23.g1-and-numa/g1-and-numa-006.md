# `-XX:+UseNUMA` with G1 and How to Verify Whether NUMA Is Actually Effective (Java 14+)

> **Goal:** understand the `-XX:+UseNUMA` flag in HotSpot/G1 and distinguish three levels: **requested flag**, **flag value after JVM initialization**, and **NUMA locality optimization actually active on the system**. This lesson shows how to verify via `-XX:+PrintFlagsFinal`, Unified Logging `-Xlog:gc+init=info`, `gc+heap+numa` logs, the `HotSpotDiagnosticMXBean` API, and OS topology information. NUMA-aware memory allocation for G1 was added by **JEP 345 in Java 14** and remains part of modern Java; examples run with JDK 17+ without obsolete GC logging flags.

## 1. What Is NUMA and Why Does G1 Care?

**NUMA (Non-Uniform Memory Access)** is a computer architecture with multiple memory areas attached to different CPU nodes. A thread running on a CPU belonging to node A typically accesses node A's **local physical memory** with lower latency than memory belonging to node B. Actual latency depends on machine architecture, cache state, interconnect, OS policies, and where the thread is scheduled by the operating system.

Illustrative example:

```text
NUMA node 0                        NUMA node 1
+----------------------+           +----------------------+
| CPU cores / sockets  |           | CPU cores / sockets  |
| Local memory bank    |           | Local memory bank    |
+-----------+----------+           +-----------+----------+
            \_____________________/
              Inter-node interconnect

Thread running on node 0:
  - Reading RAM on node 0: typically faster
  - Reading RAM on node 1: may incur extra latency/traffic
```

Not every multi-core machine has **multiple usable NUMA nodes**. A multi-core laptop may report only **one node**; a multi-socket server may also expose only part of its topology to a VM/container. The number of **hardware** nodes, **OS-provided** nodes, and nodes **usable by the Java process** do not have to be identical.

**G1 (Garbage-First Garbage Collector)** divides the Java heap into many **heap regions**, where the young generation has **Eden** and **Survivor** regions. JEP 345 added a mechanism to arrange suitable memory regions by NUMA node to reduce remote access rates in appropriate workloads.

**Important scope limitation:** JEP 345 initially focused on **NUMA-aware allocation for the young generation, specifically Eden/Survivor**. Do not infer that `-XX:+UseNUMA` guarantees **every object on the heap**, the Old generation, metaspace, direct memory, native stacks, or every GC operation is bound to the local node. Effectiveness also depends on workload and OS/JVM capabilities.

## 2. What Does `UseNUMA` Request?

On current HotSpot/JDK, the JVM flags are:

```bash
-XX:+UseNUMA    # Request enabling NUMA optimization
-XX:-UseNUMA    # Request not using NUMA optimization
```

For this lesson, explicitly select the collector:

```bash
java -XX:+UseG1GC -XX:+UseNUMA -version
```

`-XX:+UseG1GC` requests G1; `-XX:+UseNUMA` asks the JVM to try using NUMA mechanisms. These are **JVM startup flags**; they must appear before the main class name, `-jar`, or module main. `UseNUMA` is not a `main(String[] args)` parameter or a system property like `-DUseNUMA=true`.

According to current Oracle JDK documentation, **the default value of `UseNUMA` depends on the garbage collector**. Therefore, do not teach an absolute rule that every JDK/every GC shares the same default; check the **value on the actual JVM**.

**Core condition:** passing `-XX:+UseNUMA` successfully **is not enough to claim** the JVM has detected multiple nodes and NUMA optimization is running. During initialization, the JVM may disable or skip NUMA mechanisms due to platform limitations, single-node topology, process affinity, kernel state, container constraints, collector characteristics, or system configuration.

Since Java 14, G1 gained NUMA support via JEP 345, initially targeting suitable Linux environments. **Do not turn "the machine has many CPUs" into the conclusion "NUMA is active"**; you must verify on the actual JDK and OS.

## 3. Three Verification Layers: Requested, Final Value, Actual Effectiveness

| Layer | Question to Answer | Evidence | What Cannot Yet Be Concluded |
|---|---|---|---|
| 1. **Requested** | Does the command line/process include `-XX:+UseNUMA`? | Startup script, container JVM args, `jcmd <pid> VM.command_line` | Whether the JVM actually enabled NUMA |
| 2. **Flag after init** | Is final `UseNUMA` `true` or `false`? Is G1 in use? | `-XX:+PrintFlagsFinal`; `HotSpotDiagnosticMXBean`; `jcmd <pid> VM.flags -all` | Whether allocation hits the local node or performance improved |
| 3. **Runtime support/effect** | What NUMA Support does the JVM report, are multiple nodes seen, and how is memory distributed? | `-Xlog:gc+init=info`, `gc+heap+numa=debug`, OS topology, benchmarks | Cannot prove effectiveness from a single log line |

**Distinguish a flag's `origin` from its value:** in the flag table or `VMOption.getOrigin()`, a `command line`/`VM_CREATION` label indicates the flag was **supplied via the launch command**. It **does not** mean `UseNUMA` is currently guaranteed to be `true`. Always check both the **value** and context.

Verified example on a Windows OpenJDK 24 machine: the command line contained `-XX:+UseNUMA`, yet `-XX:+PrintFlagsFinal` printed **`UseNUMA = false {command line}`** and the GC init log reported `NUMA Support: Disabled`. This is a valid case showing a request did not become effective support.

## 4. Checking Configuration with `-XX:+PrintFlagsFinal`

A quick way without writing Java code:

```bash
# View default values on the current JVM:
java -XX:+PrintFlagsFinal -version

# Force G1 and request NUMA, then check post-init values:
java -XX:+UseG1GC -XX:+UseNUMA -XX:+PrintFlagsFinal -version

# Compare baseline without requesting NUMA:
java -XX:+UseG1GC -XX:-UseNUMA -XX:+PrintFlagsFinal -version
```

`PrintFlagsFinal` output is long; filter only the lines with `UseG1GC` and `UseNUMA`. On Linux/Bash:

```bash
java -XX:+UseG1GC -XX:+UseNUMA -XX:+PrintFlagsFinal -version 2>&1 \
  | grep -E '[[:space:]](UseG1GC|UseNUMA)[[:space:]]'
```

On Windows PowerShell:

```powershell
java -XX:+UseG1GC -XX:+UseNUMA -XX:+PrintFlagsFinal -version 2>&1 |
    Select-String -Pattern 'UseG1GC|UseNUMA'
```

Note that filtering for `UseNUMA` may also match `UseNUMAInterleaving`; read the **full flag name** so you do not confuse them. An example output from a test machine:

```text
bool UseG1GC = true  {product} {command line}
bool UseNUMA = false  {product} {command line}
```

**Meaning:** G1 was selected; NUMA was requested on the command line, but after initialization `UseNUMA=false`. Actual output spacing and origin labels vary across JDKs, so the table summarizes meaning **rather than a fixed column layout to parse positionally**.

If `UseG1GC=false`, first check which collector the JVM selected. Do not evaluate NUMA-aware G1 when the application is actually running another collector. Running `-XX:+PrintFlagsFinal -version` shows startup flags of a **new JVM**, **not a running production Java process**; to inspect an actual production process, use `jcmd`/JMX where permitted.

### `-XX:+PrintCommandLineFlags` Has a Different Role

`-XX:+PrintCommandLineFlags` can show the selected startup flags, but **does not** replace checking post-init state. For example, an accepted startup flag when NUMA is unavailable can still result in `UseNUMA=false` after the JVM evaluates the environment.

## 5. Checking with Unified Logging: `gc+init` and `gc+heap+numa`

To see how G1 actually perceives the environment, enable Unified Logging:

```bash
java -XX:+UseG1GC -XX:+UseNUMA \
  -Xlog:gc+init=info,gc+heap+numa=debug \
  -version
```

The command above is **Bash**; on Windows PowerShell you can write it on a single line:

```powershell
java -XX:+UseG1GC -XX:+UseNUMA "-Xlog:gc+init=info,gc+heap+numa=debug" -version
```

The two log groups serve different purposes:

- `gc+init=info`: **GC initialization** information, including GC type, CPU count, heap region size, and in supporting HotSpot builds the line **`NUMA Support: Enabled`** or **`NUMA Support: Disabled`**.
- `gc+heap+numa=debug`: **G1 NUMA-related details** when the mechanism is active and has appropriate log data. Some builds/conditions require actual GCs or higher log verbosity to emit corresponding lines.

**Do not treat the absence of `gc+heap+numa` logs in a `-version` run as an error.** `-version` starts the JVM and exits immediately without generating allocations or GC cycles; detailed NUMA logs may not appear. For real applications, run a workload with GC and log to a file for comparison:

```bash
java -XX:+UseG1GC -XX:+UseNUMA \
  -Xlog:gc+init=info,gc+heap+numa=debug:file=g1-numa.log:time,uptime,level,tags \
  -jar app.jar
```

`app.jar` is a **placeholder name for your own application JAR**, not an artifact built in this lesson; replace it with an actual JAR before running. Log files contain environment/GC information and require write permissions and suitable retention/cleanup policies.

**How to read logs properly:**

1. Check for `NUMA Support: Enabled/Disabled` in the init log and record the JDK, OS, and collector.
2. When `Enabled` and the system has multiple usable nodes, look for per-node `gc,heap,numa` statistics if emitted by your JVM version.
3. If `Disabled`, `UseNUMA` may be false; before claiming a Java bug, inspect NUMA topology, affinity, container/VM limits, and OS support.
4. If details are missing, use `java -Xlog:help` to check the tags/tag combinations supported by the JVM; temporarily raise log verbosity in test environments if needed. Do not enable heavy trace logging in production without evaluating overhead.

The log line `NUMA Support: Enabled` proves **the JVM's NUMA component was enabled**; it **is not** a metric proving better p95 latency or throughput.

## 6. Java 17+ Example Reading `UseG1GC` and `UseNUMA` from the Running JVM

`com.sun.management.HotSpotDiagnosticMXBean` and `VMOption` are HotSpot management APIs in modern JDKs. They let you read flag values of the **exact JVM running the code** along with their configuration source (`VMOption.Origin`). This gives a **more direct** view than inspecting the output of a separate Java process running `-version`.

Create file **`G1NumaInspector.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.List;
import com.sun.management.HotSpotDiagnosticMXBean;
import com.sun.management.VMOption;

public class G1NumaInspector {
    static void printOption(HotSpotDiagnosticMXBean mx, String name) {
        VMOption option = mx.getVMOption(name);
        System.out.println(name + "=" + option.getValue()
            + " origin=" + option.getOrigin());
    }

    public static void main(String[] args) {
        HotSpotDiagnosticMXBean mx =
            ManagementFactory.getPlatformMXBean(HotSpotDiagnosticMXBean.class);

        printOption(mx, "UseG1GC");
        printOption(mx, "UseNUMA");

        List<String> gcNames = ManagementFactory.getGarbageCollectorMXBeans()
            .stream().map(GarbageCollectorMXBean::getName)
            .sorted().toList();
        System.out.println("gcNames=" + gcNames);
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 G1NumaInspector.java

# Baseline:
java G1NumaInspector

# Request G1 + NUMA; also display init logs:
java -XX:+UseG1GC -XX:+UseNUMA -Xlog:gc+init=info G1NumaInspector

# Control without NUMA:
java -XX:+UseG1GC -XX:-UseNUMA -Xlog:gc+init=info G1NumaInspector
```

**Verified output on Windows OpenJDK 24 (Java stdout only, excluding GC log lines)**:

```text
# Default run:
UseG1GC=true origin=ERGONOMIC
UseNUMA=false origin=DEFAULT
gcNames=[G1 Concurrent GC, G1 Old Generation, G1 Young Generation]

# Run requesting -XX:+UseG1GC -XX:+UseNUMA:
UseG1GC=true origin=VM_CREATION
UseNUMA=false origin=VM_CREATION
gcNames=[G1 Concurrent GC, G1 Old Generation, G1 Young Generation]

# Control run -XX:+UseG1GC -XX:-UseNUMA:
UseG1GC=true origin=VM_CREATION
UseNUMA=false origin=VM_CREATION
gcNames=[G1 Concurrent GC, G1 Old Generation, G1 Young Generation]
```

In the second run, Unified Logging additionally printed **`NUMA Support: Disabled`** in the `gc,init` output on the test machine. This line is a real observation for **this Windows JDK 24 machine**, **not** a rule that `-XX:+UseNUMA` never works on any machine.

**Detailed explanation:**

- `UseG1GC=true`: the JVM uses G1. The `gcNames` list contains G1-named `GarbageCollectorMXBean` instances, providing additional evidence of the active collector.
- `UseNUMA=false`: the flag in the running JVM **was not enabled after init**, so there is no basis to claim G1 NUMA optimization is active.
- `origin=VM_CREATION`: indicates the choice was supplied at launch; it **does not** negate the final `false` value.
- `origin=ERGONOMIC`, `DEFAULT`: values chosen by JVM ergonomics or defaults when no flag was specified.
- `gcNames` and `Origin` details are **JVM-version dependent**; do not hardcode them as strict test assertions across all JDK vendors.
- `HotSpotDiagnosticMXBean` is for **HotSpot-compatible JVMs**. Do not assume every non-HotSpot JVM implements this bean completely or uses identical flag names.

This is a standalone Java program that compiles and runs, yet **does not by itself prove multiple NUMA nodes exist**. To conclude NUMA optimization is truly active, still cross-check `gc+init` logs, topology, and—when it matters—allocation/benchmark statistics.

## 7. Inspecting Configuration of a **Running Process** with `jcmd`

In service operations, `java -version` or `java -XX:+PrintFlagsFinal -version` only inspects **a separate test process**. To know which flags a production service actually runs with, you can use `jcmd` on a host/JVM where you have appropriate permissions:

```bash
# List JVM processes visible to the tool:
jcmd -l

# Show the actual JVM command line:
jcmd <pid> VM.command_line

# Show VM flags of the target JVM:
jcmd <pid> VM.flags

# When you need all flags and computed values:
jcmd <pid> VM.flags -all
```

`<pid>` is a **placeholder to replace with the numeric process ID**, without typing the angle brackets. Attach permissions, container namespaces, and JVM security settings can restrict `jcmd`. If the JVM runs in a container, execute inside the same namespace or via a supported inspection method; do not assume `jcmd -l` on the host always sees all PIDs.

How to read:

- `VM.command_line` verifies whether `-XX:+UseNUMA` was actually passed in the service's launch command.
- `VM.flags -all` checks the **final values** of `UseNUMA` and `UseG1GC`; output format/detail may vary across JDKs.
- The `gc+init` log of **that exact service** determines `NUMA Support`, rather than relying on logs from another test process.
- Verify how many nodes the OS/VM/container exposes. The goal is to **correlate the same deployment**, not combine flags from host A with benchmarks from host B.

If the tool reports `unknown diagnostic command` or attach is refused, check `jcmd <pid> help` and environment policies before modifying scripts. Some environments intentionally disable the attach mechanism for security reasons.

## 8. OS, Topology, and Container Conditions That Disable `UseNUMA`

### On Linux: Verify NUMA Topology in the Actual Runtime Environment

Several **diagnostic** commands, not necessarily present in every container:

```bash
# NUMA nodes exposed by the OS (if sysfs is available):
cat /sys/devices/system/node/online

# If numactl is installed:
numactl --hardware

# While the app is running and numastat is available:
numastat -p <pid>

# Check CPU/NUMA affinity limits of the process:
taskset -pc <pid>
```

- `/sys/devices/system/node/online` displays the **kernel's** online nodes, which does not guarantee all of them are usable by the process.
- `numactl --hardware` describes NUMA nodes, CPUs, and memory distances as seen by the OS; it does not confirm G1 is using NUMA.
- `numastat -p` shows process memory usage statistics per node; a different distribution does not by itself prove G1 achieved optimal placement or that all objects sit on desired nodes.
- `taskset` checks CPU affinity; combine with checking cgroup `cpuset.cpus.effective` and `cpuset.mems.effective` when in a container.
- A container restricted in CPU/memory to a subset of nodes, or an OS configured with special NUMA interleaving/affinity, can cause the JVM to see a different topology than the physical host.

**If only one NUMA node is active/available**, running `-XX:+UseNUMA` generally provides no inter-node locality benefit. The JVM may disable support; this is reasonable behavior, not necessarily a configuration error.

### On Windows and Other JVMs

G1's NUMA feature in JEP 345 initially targeted Linux; effectiveness and support on Windows or other environments **must be verified via logs/flags of the exact JDK**. That HotSpot lets you pass `-XX:+UseNUMA` on Windows does not guarantee multi-node operation.

In our test on Windows OpenJDK 24, `-XX:+UseNUMA` was accepted by the parser, yet GC init logged `NUMA Support: Disabled` and `UseNUMA=false`. Thus, do not give a rule like "if it is on the command line, NUMA is enabled" for every OS.

VMs or containers can hide the host's topology. If you genuinely need to evaluate NUMA benefits, test on a multi-node host **actually usable by the process**, with a representative workload and heap rather than a single-node desktop/laptop.

## 9. When Is `UseNUMA=true` Still Insufficient to Prove Improvement?

Suppose in the target JVM, both `UseG1GC=true` and `UseNUMA=true`; the init log reports `NUMA Support: Enabled`. This proves the feature can operate. However, **performance** still depends on:

- **Heap size and live set:** a heap very small compared to one node's RAM may already have good locality; multi-node distribution brings little benefit.
- **Memory access paths:** an application reading only local data, or conversely heavily sharing objects across threads, can yield very different outcomes.
- **Scheduling and CPU affinity:** threads migrating across nodes change local/remote memory accesses.
- **Allocation and GC frequency:** allocation/evacuation-heavy workloads behave differently from services that barely allocate.
- **Node count and interconnect:** node count, topology, bandwidth, latency, and actual memory bandwidth influence results.
- **Container limits/THP/large pages/OS policies:** can make per-node placement differ from expectations.
- **Other JVM flags:** `-Xms`, `-Xmx`, GC selection, page size, and thread policies affect the workload.

Therefore, you must **measure in the actual environment** with at least two comparative configurations:

```text
A: -XX:+UseG1GC -XX:-UseNUMA    (baseline)
B: -XX:+UseG1GC -XX:+UseNUMA    (candidate)

Hold constant: JDK/build, hardware, container/affinity,
               -Xms/-Xmx, traffic, dataset, measurement duration.

Track: throughput, p95/p99 latency, CPU, GC pauses,
       GC frequency, memory usage, and NUMA stats (if available).
```

Run multiple trials with sufficient warm-up, balance A/B order, and compare statistically instead of relying on a single measurement. Do not enable `UseNUMA` in production solely because an older benchmark on a different topology reported gains.

**Specifically:** NUMA placement can improve some workloads but also carries overhead/side effects. JVM configuration is not "the more optimization flags, the faster it runs."

## 10. Common Confusions and How to Fix Them

| Confusion/Symptom | Cause | Proper Check |
|---|---|---|
| `-XX:+UseNUMA` is in startup args, so assumed active | JVM can disable the feature during initialization | Check post-init `UseNUMA` and `NUMA Support` in `gc+init` |
| `UseNUMA=false {command line}` seen as a contradiction | `origin` is the **request source**, not a guarantee of final value | Check `value=false` and environmental reasons |
| Running `-XX:+PrintFlagsFinal -version` and inferring about the production service | That is a **separate process** | Use `jcmd <pid>` and the service's own logs |
| `UseG1GC=false` yet continuing to analyze G1 NUMA | The actual collector is not G1 | Check `UseG1GC` and GC names |
| No `gc+heap+numa` seen with `-version` alone | No suitable workload/GC cycles | Run a real app with sufficient log level and inspect |
| 2 physical sockets yet only 1 node visible | OS/VM/container/affinity may limit topology | Check online nodes and nodes usable by the process |
| Seeing `NUMA Support: Enabled` and claiming higher throughput | Enabled is not a benchmark | Run A/B tests with identical workload/hardware |
| Enabling `UseNUMA` means all Java memory is local | JEP 345 targets G1 allocation mechanisms, not all memory | Do not equate with pinning the entire heap / OS affinity |
| Using legacy GC log flag `PrintGCDetails` instead of `-Xlog` | Outdated documentation | Prefer current Unified Logging |
| Using `-DUseNUMA=true` | System property is not a HotSpot tuning flag | Use `-XX:+UseNUMA` before the main class |
| Testing on Windows and claiming Linux is identical | NUMA support depends on OS and topology | Test on the deployment platform |
| Using different JDKs/GCs in A and B | Benchmark results are incomparable | Keep other factors fixed |
| Seeing lots of RAM used on node 1 and judging "right/wrong" immediately | Node statistics do not capture full G1 behavior | Combine logs, latency, and workload |

## 11. Checklist to Finalize G1 NUMA Configuration

1. Record **JDK vendor/version/build**, OS, container topology, heap size, and performance goals.
2. Check NUMA nodes **actually usable by the process**, not just hardware socket count.
3. Use `-XX:+UseG1GC` if evaluating G1, and request `-XX:+UseNUMA`.
4. Read `-XX:+PrintFlagsFinal` / `HotSpotDiagnosticMXBean` / `jcmd VM.flags -all` to verify **final values** of `UseG1GC` and `UseNUMA`.
5. Use `-Xlog:gc+init=info` to inspect `NUMA Support`; do not rely on the command line alone.
6. When appropriate, enable `-Xlog:gc+heap+numa=debug` under a workload with GC; inspect per-node logs and logging overhead.
7. If disabled, verify OS/JVM support, affinity, cpuset, node count, and VM/container limits before treating it as a code bug.
8. If enabled, run an **A/B benchmark** against baseline `-XX:-UseNUMA` with the same representative workload.
9. Track throughput, p95/p99, CPU, memory locality, GC pauses, and regressions.
10. Do not rely on `UseNUMAInterleaving` or legacy GC flags from old articles to replace verifying G1's `UseNUMA`.
11. Do not hardcode log wording/format, GC MXBean names, or origins as application contracts; use them for **diagnostics**, not business logic.
12. Deploy only when measurements prove benefit and a clear rollback plan is in place.

## Official References

- OpenJDK, **JEP 345 — NUMA-Aware Memory Allocation for G1**, integrated in Java 14: https://openjdk.org/jeps/345
- Oracle Java SE 25, **The java Command**, `-XX:+UseNUMA`, `-XX:+UseG1GC`, `-XX:+PrintFlagsFinal`, and `-Xlog`: https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- Oracle Java SE 25, **Garbage-First (G1) Garbage Collector**, collector and heap regions overview: https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html
- Oracle Java SE 25, **G1 Tuning Guide**, recommending defaults and measuring before tuning: https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html
- Oracle Java SE 25, **jcmd Command**, `VM.command_line` and `VM.flags`: https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html
- Oracle Java SE 25 API, **HotSpotDiagnosticMXBean**: https://docs.oracle.com/en/java/javase/25/docs/api/jdk.management/com/sun/management/HotSpotDiagnosticMXBean.html
- Oracle Java SE 25 API, **VMOption** and `getOrigin()`: https://docs.oracle.com/en/java/javase/25/docs/api/jdk.management/com/sun/management/VMOption.html