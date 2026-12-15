# CPU Cost of Background Collection Work in Low-Latency GC (Java 15+)

> **Parent topic: Low-latency GC.** A garbage collector (GC) that prioritizes **short pauses** typically moves substantial collection work into **concurrent** phases: GC threads run **concurrently with application threads** (*mutators*). This reduces the time the application must pause for collection, yet does not make GC "free": GC still consumes **CPU-seconds, memory/cache bandwidth, heap headroom, and barrier overhead on mutators**. When CPU is constrained by containers/quotas or the workload allocates rapidly, background GC can contend for CPU with request threads, reduce throughput, and increase end-to-end latency; if GC falls behind, it can also trigger allocation stalls or memory pressure.

This lesson focuses on knowledge **still applicable to modern JVMs**. We analyze **G1, ZGC, and Shenandoah**, understand their trade-off mechanics, use JVM Unified Logging, Java Management APIs, and JFR, and practice with real compiled/runnable **Java 17+** programs. We avoid GC flags removed in newer JDKs and do not claim one collector is always faster than another across all applications.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **STW pause time**, **concurrent GC elapsed time**, **GC CPU time**, **total process CPU time**, **application throughput**, and **request tail latency**.
2. Explain why pausing the JVM less often generally means spending additional CPU while the application keeps running.
3. Identify the cost sources of concurrent GC: marking, scanning, relocation/evacuation, remembered-set/refinement, read/write barriers, scheduling, and memory bandwidth.
4. Understand the trade-offs of increasing/decreasing **concurrent GC worker threads**, and why "reducing threads to save CPU" can prevent GC from keeping up with the allocation rate.
5. Correctly interpret `-Xlog:gc*`, `-Xlog:gc+cpu`, `-XX:ConcGCThreads`, `-Xmx`, `-XX:SoftMaxHeapSize`, GC MXBeans, and JFR events.
6. Measure **process CPU-seconds vs wall-clock time** and recognize that this result **does not automatically separate GC CPU from application CPU**.
7. Correlate GC phases with CPU load using JFR without **treating total concurrent phase wall-time as GC CPU**.
8. Design a benchmark comparing G1/ZGC/Shenandoah while controlling CPU quota, heap, live set, allocation rate, warmup, and tail latency.
9. Recognize current version recommendations: from **JDK 24, ZGC is generational-only**, and generational Shenandoah is available in **JDK 25 on supporting builds**.
10. Propose data-driven tuning steps instead of unconditionally lowering `ConcGCThreads` or raising `-Xmx`.

## 2. Low-Latency GC Does Not Mean Low CPU

### 2.1. Two Ways to Schedule Collection Work

Conceptual example, **not a timing diagram of a specific collector**:

~~~text
Mostly stop-the-world GC (illustrative):
Time ----------> 
Application: [ run  ] [ STOP ] [ run  ] [ STOP ] [ run  ]
GC:                   [  GC  ]          [  GC  ]

GC with many concurrent phases (illustrative):
Application: [ run ----- run ----- run ----- run ----- ]
Background GC:     [ mark ---- relocate ---- cleanup ]
STW:               [pause]            [pause]

Reduction target: duration of each STW pause.
Price paid: CPU/cache/memory bandwidth are shared
            while the application also needs those resources.
~~~

GC must determine which objects remain reachable, manage object relocation/references if applicable, and reclaim memory. Rather than concentrating most work inside one pause, a concurrent collector spreads significant work across background GC workers. Total work still exists and can grow due to tracking/barriers/coordination. **Very short pause times do not prove low CPU consumption.**

### 2.2. "Concurrent" Does Not Mean "Runs Only When CPU Is Idle"

GC threads execute on the CPU. If a JVM is constrained to **2 effective CPU cores**, and during peak load:
- The application wants to use all 2 cores.
- Concurrent GC workers also need CPU.
- JVM/JIT, kernel, logging, and other threads have overhead.

Then the OS scheduler must time-slice CPU among tasks. Consequences can include:
- CPU utilization hitting near quota.
- Request threads getting less CPU -> lower throughput or higher p95/p99 latency.
- GC finishing faster if given more worker CPU, at the expense of competing with mutators.
- If **GC does not get enough CPU**, garbage accumulates, heap headroom shrinks, and the application waits on the allocation slow path.

Thus, the claim that "concurrent GC only uses idle CPU and never affects the application" is **false**. Heuristics may adapt GC workers dynamically, but they do not eliminate resource cost.

### 2.3. Different Performance Targets

| Metric | Question | Can It Be Inferred from Low GC Pause? |
| --- | --- | --- |
| **STW pause** | How long does each GC pause stop mutators? | This is the pause metric itself, but not total latency |
| **Concurrent cycle elapsed time** | How long does a concurrent phase last by wall clock? | Not GC CPU time |
| **GC worker CPU time** | How many CPU-seconds do native GC threads actually consume? | **No**; proper attribution measurement is required |
| **Mutator barrier overhead** | How much do read/write/reference barriers slow the application? | **No**; cost appears directly on mutator threads |
| **Process CPU time** | How much CPU do all threads in the JVM consume? | **No**; does not separate GC vs application automatically |
| **Throughput** | How many requests/events are processed per second? | **No**; lower pauses can coincide with lower throughput |
| **Request tail latency** | What are end-to-end p95/p99/p99.9 of requests? | **No**; CPU contention still slows requests |
| **Allocation stall** | Do allocating threads wait for GC to free heap space? | Cannot be concluded from average pause alone |
| **Headroom / memory footprint** | How much free heap is available for allocation while GC runs? | Cannot be concluded from pauses alone |
| **CPU throttling** | How much is the process/container throttled by quota? | No; cgroup/OS metrics are required |

**Request latency** is also shaped by business logic, locks, scheduling, I/O, network, CPU quotas, page faults, and JIT warmup. Never treat a clean GC pause chart as direct proof that every API meets its SLO.

## 3. Where Is CPU Spent in Concurrent GC?

### 3.1. Concurrent Marking and Scanning

To locate live objects, GC must traverse the object graph:
1. Identify roots / potentially reachable starting points.
2. Scan references to mark reachable objects.
3. Handle mutators continuing to mutate the graph while GC runs.
4. Prepare reclaimable regions and update required metadata.

When the graph is large with many references, marking/scanning can consume substantial CPU/cache bandwidth. **A large total heap does not always imply high CPU:** live set, object graph structure, allocation rate, fragmentation, and access patterns can drive cost more strongly than maximum heap size.

### 3.2. Concurrent Relocation / Evacuation

Collectors like ZGC and Shenandoah have mechanisms to move/evacuate objects to minimize pauses. Moving data can cost:
- CPU cycles to copy objects and maintain metadata.
- Memory bandwidth for memory reads/writes.
- Cache misses, TLB effects, page faults, or NUMA traffic.
- Barriers/coordination so mutators reference the right object locations.

Even when GC workers run on "other" cores, they still share **memory bandwidth and shared caches** with the application. Therefore, mutator CPU may look below 100% while throughput still drops.

### 3.3. Barriers on Application Threads

Collectors use **read barriers, write barriers, load/store barriers, remembered sets, and card marking** to track the object graph while the application keeps running. These mechanisms typically have fast paths, yet they:
- Add instructions/branches or metadata accesses to the mutator execution path.
- Can cause cache traffic and interact with memory fences/atomic operations.
- Have workload-dependent costs: object churn, pointer updates, reference-heavy algorithms.

**This is GC overhead, yet it is accounted against the application threads' own CPU.** Consequently, even summing CPU across native GC worker threads **still excludes a portion of total GC overhead**.

### 3.4. Coordination, Scheduling, and Background Services

There are also costs for:
- Starting/ending GC cycles, brief handshakes/safepoints.
- Distributing work among worker threads.
- Concurrent refinement, reference processing, cleanup, and heap management.
- Handling allocation requests when free heap runs low, urgent collections, or waiting for capacity recovery.
- CPU scheduling when runnable threads exceed actual capacity.

Not all GC phases are concurrent; collectors still have some pauses. Conversely, a long concurrent duration **does not mean the application was paused for that duration**.

## 4. Modern Collector Landscape

### 4.1. G1: Balancing Latency and Throughput

G1 is the **HotSpot server-class default** in many configurations, performing part of its work in parallel during **stop-the-world pauses** and part **concurrently** (especially marking and remembered-set refinement). Oracle describes G1 as aiming to balance relatively short pauses with good throughput without overly complex tuning.

- **Common strengths:** good throughput with reasonable pause goals; generational collector with adaptive heuristics.
- **Background cost:** concurrent marking/refinement runs alongside the application.
- **Pause cost:** young/mixed collections still have stop-the-world phases.
- **Consequence:** reducing concurrent CPU does not erase total cost: work may shift into pauses, lengthening them.
- **`-XX:MaxGCPauseMillis`:** a **goal/heuristic**, not a hard real-time commitment.

G1 fits well when SLOs allow moderate pauses and balancing throughput/resources matters more than minimizing every pause. Do not assume G1 is inferior to ZGC/Shenandoah across all workloads.

### 4.2. ZGC: Low-Latency GC with Heavy Concurrent Work

ZGC is designed for **very short pauses**, moving expensive phases to run concurrently with the application; the cost is CPU, memory bandwidth, barriers, and heap headroom. The Oracle GC tuning guide advises focusing on:
- **`-Xmx`:** the heap must hold the live set **plus headroom for the application to keep allocating while GC works**.
- **`-XX:ConcGCThreads`:** the JVM has heuristics to pick concurrent GC worker counts; setting it too high competes with the app for CPU, while setting it too low leaves GC unable to keep up with the allocation rate.
- **`-XX:SoftMaxHeapSize`:** a **soft** heap limit for ZGC; it may exceed it up to `-Xmx` to reduce application stalls.
- ZGC has adaptive heuristics and mechanisms for returning unused memory; monitor CPU and latency when tuning memory policies.

**Critical version note:** Starting in **JDK 24**, ZGC is **generational-only**; **non-generational ZGC mode has been removed** (JEP 490). Therefore, **do not** recommend `-XX:+ZGenerational` or `-XX:-ZGenerational` on JDK 24+; those instructions are obsolete. Select ZGC with:

~~~bash
java -XX:+UseZGC -Xms128m -Xmx256m -version
~~~

In JDK 15, ZGC became a production feature under JEP 377; later releases evolved further. When reading Java 15 material, distinguish **when the feature appeared** from **the behavior of the modern JDK being deployed**.

### 4.3. Shenandoah: Concurrent GC and Build-Dependent Availability

Shenandoah also uses concurrent work to avoid long pauses. Check build/JDK/vendor:
- JEP 379 promoted Shenandoah to production status in **JDK 15**.
- **Generational Shenandoah** became a production feature in **JDK 25 (JEP 521)** on builds that support it, selectable via `-XX:ShenandoahGCMode=generational`.
- Shenandoah's default mode in JDK 25 may still differ from generational, and not every Java distribution bundles Shenandoah. Do not claim it is always present or generational by default.
- Inspect JVM options/GC initialization logs and benchmark with your workload before deciding.

Example **for JDK 25+ with generational Shenandoah support only**, not plain Java 17 on arbitrary vendors:

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -version
~~~

If it reports **Unrecognized VM option** or the collector is missing, that is a version/build limitation. Do not force a JVM to run unsupported flags.

### 4.4. Comparing by CPU Cost, Not by Name

| Collector | Typical Concurrent Work | Pauses | CPU Costs to Watch |
| --- | --- | --- | --- |
| **G1** | Concurrent marking, refinement, and supporting background tasks | Still has young/mixed STW pauses | Concurrent marking/refinement + STW workers; pause/throughput trade-off |
| **ZGC (JDK24+)** | Generational concurrent marking, relocation/reclamation | Designed to prioritize short pauses | Workers/barriers + headroom; insufficient CPU can trigger allocation stalls |
| **Shenandoah** | Concurrent marking/evacuation/updates depending on mode | Designed to prioritize short pauses | Workers/barriers/pacing; generational mode (JDK25+) has a different profile than traditional mode |

**You cannot conclude from the table that ZGC always "costs X% more CPU than G1".** Depending on JDK, settings, OS, CPU quota, allocation rate, live set, generational mix, and payloads, the same collector can win on one metric and lose on another.

## 5. Quantifying CPU and CPU Budget for GC Work

### 5.1. Wall-Clock Time and CPU Time

Suppose we observe a **2-second** window on a machine/quota giving the application the equivalent of **4 cores**:
- Theoretical maximum CPU capacity: `4 × 2 = 8 core-seconds`.
- Mutators execute for `5.0 CPU-seconds`.
- Native GC workers execute for `1.8 CPU-seconds`.
- Other runtime/OS threads in the process execute for `0.4 CPU-seconds`.
- Total process CPU: `7.2 CPU-seconds`.

These are **hypothetical numbers for learning the calculation**, not real measurements from an application. Real CPU analysis requires a profiler categorizing thread roles and controlling quotas.

~~~text
Effective CPU cores: 4
Measurement wall-time: 2 s
Capacity: 4 × 2 = 8 CPU-seconds

Application work:   5.0 CPU-seconds
GC worker work:     1.8 CPU-seconds
Other process work: 0.4 CPU-seconds
                   ----------------
Process total:      7.2 CPU-seconds

Average process cores used = 7.2 / 2 = 3.6 cores
Process CPU / capacity      = 7.2 / 8 = 90.0%
GC CPU / capacity           = 1.8 / 8 = 22.5%
GC CPU / process CPU        = 1.8 / 7.2 = 25.0%
~~~

**Watch the denominator:** "GC uses 25% of process CPU" and "GC takes 22.5% of allocated CPU capacity" are two distinct metrics. If a benchmark reports "CPU increased by 20%" without stating CPU-seconds, core count/quota, and time window, it is easy to misinterpret.

### 5.2. Java 17+ CPU Budget Arithmetic Example

**File `GcCpuBudgetExample.java` — standalone:**

~~~java
import java.util.Locale;

public class GcCpuBudgetExample {
    public static void main(String[] args) {
        double effectiveCpuCores = 4.0;
        double wallSeconds = 2.0;
        double appCpuSeconds = 5.0;
        double gcWorkerCpuSeconds = 1.8;
        double otherCpuSeconds = 0.4;

        double capacity = effectiveCpuCores * wallSeconds;
        double processCpu = appCpuSeconds
                + gcWorkerCpuSeconds + otherCpuSeconds;

        System.out.printf(Locale.ROOT,
                "capacityCoreSeconds=%.1f%n", capacity);
        System.out.printf(Locale.ROOT,
                "processCpuSeconds=%.1f%n", processCpu);
        System.out.printf(Locale.ROOT,
                "avgProcessCores=%.1f%n",
                processCpu / wallSeconds);
        System.out.printf(Locale.ROOT,
                "processCpuOfCapacityPct=%.1f%%%n",
                100.0 * processCpu / capacity);
        System.out.printf(Locale.ROOT,
                "gcOfCapacityPct=%.1f%%%n",
                100.0 * gcWorkerCpuSeconds / capacity);
        System.out.printf(Locale.ROOT,
                "gcOfProcessCpuPct=%.1f%%%n",
                100.0 * gcWorkerCpuSeconds / processCpu);
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 GcCpuBudgetExample.java
java GcCpuBudgetExample
~~~

**Exact** stdout:

~~~text
capacityCoreSeconds=8.0
processCpuSeconds=7.2
avgProcessCores=3.6
processCpuOfCapacityPct=90.0%
gcOfCapacityPct=22.5%
gcOfProcessCpuPct=25.0%
~~~

### 5.3. Why Is GC CPU Hard to Measure?

An aggregate OS/process CPU counter combines application + GC + JIT + other runtime CPU. Estimating **GC worker CPU** requires native thread tracking / a CPU profiler or appropriate instrumentation. Even then, **mutator barrier overhead lives inside application threads**, and cannot be cleanly isolated by summing threads named `GC`.

**Do not use `ThreadMXBean.getThreadCpuTime()` as a complete measurement of GC CPU**: that API primarily observes Java platform threads, whereas HotSpot uses native GC worker threads that are not fully represented like ordinary Java threads. GC thread names are also implementation details, not a stable API.

### 5.4. Two Pitfalls with CPU Percentages

**Pitfall 1 — Process CPU exceeds elapsed time.** If a process uses an average of 3 cores over one second, `processCpuTimeDelta=3s` while `wall=1s` is completely normal. Do not declare the measurement "wrong" because CPU seconds exceed elapsed seconds.

**Pitfall 2 — Container quota differs from host cores.** A container limited to 2 cores on a 32-core host may show:
- High JVM process CPU time relative to wall-clock time.
- Low overall host CPU utilization because the host still has many free cores.
- Container CPU throttling and rising request latency.

Hence, **low host CPU % does not prove the JVM has enough CPU**. Check effective CPU quota/period, cgroup throttling, node pressure, vCPU steal, and `Runtime.availableProcessors()` under the actual environment.

## 6. Practical Example 1 — Measuring Process CPU, Wall Time, and GC Activity in Java 17+

We create a workload allocating a total of **1,536 MiB** of `byte[]`, retaining up to **1,024 blocks × 64 KiB ≈ 64 MiB** in a ring buffer. The goal is not to prove one collector is better, but to generate repeatable GC pressure to compare:

- **Process CPU time** via `com.sun.management.OperatingSystemMXBean.getProcessCpuTime()` — total process CPU, combining GC + mutators + runtime.
- **Wall time** via `System.nanoTime()`.
- **GC events and reported collection time** via `GarbageCollectorMXBean` — collector/implementation-dependent counters; **not GC worker CPU**.
- **GC phases and pauses** via Unified Logging run alongside the program.

`com.sun.management.OperatingSystemMXBean` is an extended management API provided by common JDK/HotSpot builds via module `jdk.management`, suitable for Java 17+ exercises. On other JVMs or where OS counters are unavailable, verify support; do not treat extension APIs as standard Java SE present on every minimal runtime.

### 6.1. Complete Code — `ConcurrentGcCpuProbe.java`

~~~java
import com.sun.management.OperatingSystemMXBean;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.List;
import java.util.Locale;

public class ConcurrentGcCpuProbe {
    static long count(List<GarbageCollectorMXBean> beans) {
        long total = 0;
        for (GarbageCollectorMXBean bean : beans) {
            long n = bean.getCollectionCount();
            if (n >= 0) total += n;
        }
        return total;
    }

    static long timeMs(List<GarbageCollectorMXBean> beans) {
        long total = 0;
        for (GarbageCollectorMXBean bean : beans) {
            long n = bean.getCollectionTime();
            if (n >= 0) total += n;
        }
        return total;
    }

    public static void main(String[] args) {
        List<GarbageCollectorMXBean> beans =
                ManagementFactory.getGarbageCollectorMXBeans();
        OperatingSystemMXBean os = (OperatingSystemMXBean)
                ManagementFactory.getOperatingSystemMXBean();

        long beforeCounts = count(beans);
        long beforeTimes = timeMs(beans);
        long wallBefore = System.nanoTime();
        long cpuBefore = os.getProcessCpuTime();

        final int blockBytes = 64 * 1024;
        final int iterations = 24_576;
        byte[][] retained = new byte[1_024][];
        long fingerprint = 0;

        for (int i = 0; i < iterations; i++) {
            byte[] b = new byte[blockBytes];
            b[0] = (byte) (i & 255);
            b[blockBytes - 1] = (byte) (i >>> 8);
            retained[i & (retained.length - 1)] = b;
            fingerprint += b[0];
        }
        for (byte[] b : retained) {
            fingerprint += b[blockBytes - 1];
        }

        long cpuDelta = os.getProcessCpuTime() - cpuBefore;
        long wallDelta = System.nanoTime() - wallBefore;
        long gcCountDelta = count(beans) - beforeCounts;
        long gcTimeDelta = timeMs(beans) - beforeTimes;
        double avgCores = cpuDelta / (double) wallDelta;

        System.out.println("allocatedMiB=" +
                ((long) iterations * blockBytes / 1024 / 1024));
        System.out.println("retainedSlots=" + retained.length);
        System.out.println("gcNames=" + beans.stream()
                .map(GarbageCollectorMXBean::getName).toList());
        System.out.println("gcEventCountDelta=" + gcCountDelta);
        System.out.println("gcReportedTimeMsDelta=" + gcTimeDelta);
        System.out.printf(Locale.ROOT, "wallSeconds=%.3f%n",
                wallDelta / 1e9);
        System.out.printf(Locale.ROOT,
                "processCpuSeconds=%.3f%n", cpuDelta / 1e9);
        System.out.printf(Locale.ROOT, "avgProcessCores=%.2f%n",
                avgCores);
        System.out.println("fingerprint=" + fingerprint);
    }
}
~~~

**Run with JDK 17+ / HotSpot**, from the directory containing the file:

~~~bash
javac --release 17 -encoding UTF-8 ConcurrentGcCpuProbe.java

# G1: log GC phases and pauses to a separate file
java -XX:+UseG1GC -Xms128m -Xmx256m \
  -XX:ActiveProcessorCount=2 \
  -Xlog:gc*=info:file=g1-gc.log:uptime,level,tags \
  ConcurrentGcCpuProbe

# ZGC (generational on JDK 24+)
java -XX:+UseZGC -Xms128m -Xmx256m \
  -XX:ActiveProcessorCount=2 \
  -Xlog:gc*=info:file=zgc-gc.log:uptime,level,tags \
  ConcurrentGcCpuProbe
~~~

In PowerShell, place each `java` command on **one line**, or use PowerShell's line-continuation character `\u0060`; the `\` in the example is Unix/Bash line continuation.

**Example actual run on JDK 24, Windows, `ActiveProcessorCount=2`:**

~~~text
G1:
allocatedMiB=1536
retainedSlots=1024
gcNames=[G1 Young Generation, G1 Concurrent GC, G1 Old Generation]
gcEventCountDelta=106
gcReportedTimeMsDelta=365
wallSeconds=0.484
processCpuSeconds=0.922
avgProcessCores=1.90
fingerprint=83456

ZGC:
allocatedMiB=1536
retainedSlots=1024
gcNames=[ZGC Minor Cycles, ZGC Minor Pauses, ZGC Major Cycles, ZGC Major Pauses]
gcEventCountDelta=52
gcReportedTimeMsDelta=398
wallSeconds=0.355
processCpuSeconds=0.531
avgProcessCores=1.50
fingerprint=83456
~~~

**These are two separate short samples, not proof that ZGC is always faster than G1.** They include startup, JVM warmup, logging overhead, collector-specific MXBean definitions, and system noise. A real benchmark requires many repetitions and statistical analysis.

### 6.2. Explaining the Metrics Without Over-Interpreting

- `allocatedMiB=1536` is **total bytes allocated by the loop**, not 1,536 MiB live heap. Older ring blocks are overwritten and become eligible for collection.
- `retainedSlots=1024` is the slot count; roughly 64 MiB maximum payload remains retained by the ring. Object headers, array references, and runtime metadata add overhead.
- `gcNames` lists available MXBeans. **Bean counts and names depend on collector/JDK**.
- `gcEventCountDelta` is the sum of collection-count values reported by those beans. **Do not compare G1 count=106 with ZGC count=52 as identical event types**; collectors expose different beans/semantics and can double-count certain activities depending on structure.
- `gcReportedTimeMsDelta` is the increase in time reported by MXBeans. For some collectors, these are pause/cycle metrics with specific semantics; **it is not total GC worker CPU** and not necessarily total STW pause.
- `wallSeconds` measures loop wall-clock time; `processCpuSeconds` measures total process CPU over the same interval; `avgProcessCores` is their ratio.
- `avgProcessCores=1.90` does not mean 1.90 cores for GC alone; it is the **sum** of mutators+GC+JIT+runtime.
- `fingerprint=83456` is the workload checksum, verifying the program actually uses the data rather than optimizing it away.
- `-XX:ActiveProcessorCount=2` adjusts the processor count the JVM sees for ergonomics; **it does not enforce an actual OS cgroup CPU quota/cpuset**.

**To compute GC CPU percentage:** use an appropriate profiler / native-thread CPU accounting (keeping barrier overhead in mind); do not use `gcReportedTimeMsDelta / wallSeconds` as GC utilization.

### 6.3. Reading G1 and ZGC Logs

With `-Xlog:gc*=info`, G1 logs may contain:

~~~text
[...][info][gc          ] GC(4) Concurrent Mark Cycle
[...][info][gc,marking  ] GC(4) Concurrent Scan Root Regions ...
[...][info][gc,cpu      ] GC(3) User=0.00s Sys=0.00s Real=0.00s
~~~

ZGC logs may contain:

~~~text
[...][info][gc,phases] GC(0) Y: Concurrent Mark ...
[...][info][gc,phases] GC(0) Y: Concurrent Relocate ...
[...][info][gc,alloc ] GC(0) Y: Allocation Stalls: ...
~~~

These are **abbreviated snippets**; `...` denotes fields/timestamps that vary by runtime. In real logs, match `GC(id)` and timestamps to distinguish cycles and phases.

**Specifically:** G1's `User/Sys/Real` in `[gc,cpu]` lines typically describes CPU/wall time for a reported step/pause; **it does not replace measuring total native concurrent GC CPU across the whole workload**. Likewise, ZGC's `Concurrent Mark 2.0ms` is **phase duration**, not "GC used 2.0 CPU-ms".

### 6.4. Limitations of This Microbenchmark

This example intentionally generates faster allocation pressure than most services over a few hundred milliseconds. It demonstrates **measurement tools**, and cannot be used to choose a production collector because:
- JVM JIT has not warmed up adequately.
- The workload is trivial, lacking I/O or request mixes.
- The duration is too short to separate OS scheduling effects.
- Running collectors sequentially may encounter differing background system conditions.
- A `256 MiB` heap does not represent multi-gigabyte real live sets.
- `ActiveProcessorCount` is a hint for processor ergonomics, not an exact reproduction of container throttling.
- Neither request p99 latency nor tail degradation is measured.

Do not write a report claiming "ZGC is 26.7% better than G1" from those two example `wallSeconds` lines.

## 7. Practical Example 2 — JFR Recording Concurrent Phases and CPU Load

JDK Flight Recorder (JFR) lets you observe VM events over a time window. This example uses:

| JFR Event | Observation | Limitation |
| --- | --- | --- |
| `jdk.GCPhaseConcurrent` | Concurrent GC phase name, GC ID, **elapsed duration** | Duration is not GC worker CPU time |
| `jdk.GarbageCollection` | A GC collection event per JFR | Does not share identical semantics with every MXBean collection count |
| `jdk.CPULoad` | Sampled `jvmUser`, `jvmSystem`, `machineTotal` ratios | Overall load; **does not** separate GC vs mutators |
| `jdk.GCPhasePause` | When present/enabled: pause phases | Pause-only; does not capture full GC overhead |

JFR has small but non-zero measurement overhead; sampling resolution and event availability depend on JDK/provider. The exercise explicitly enables specific events before running the workload rather than assuming a default recording enables them.

### 7.1. Complete Code — `GcConcurrentJfrProbe.java`

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class GcConcurrentJfrProbe {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile(
                "gc-concurrent-", ".jfr");

        try {
            try (Recording recording = new Recording()) {
                recording.enable("jdk.CPULoad")
                        .withPeriod(Duration.ofMillis(100));
                recording.enable("jdk.GCPhaseConcurrent")
                        .withThreshold(Duration.ZERO);
                recording.enable("jdk.GarbageCollection");
                recording.start();

                byte[][] live = new byte[512][];
                for (int i = 0; i < 12_288; i++) {
                    byte[] block = new byte[64 * 1024];
                    block[0] = 1;
                    live[i % live.length] = block;
                }
                Thread.sleep(1_600);

                recording.stop();
                recording.dump(file);
            }

            long concurrentEvents = 0;
            long phaseDurationMs = 0;
            long gcEvents = 0;
            long samples = 0;
            double sumJvm = 0.0;
            double sumMachine = 0.0;
            Set<String> phaseNames = new HashSet<>();

            for (RecordedEvent event :
                    RecordingFile.readAllEvents(file)) {
                switch (event.getEventType().getName()) {
                    case "jdk.GCPhaseConcurrent" -> {
                        concurrentEvents++;
                        phaseDurationMs +=
                                event.getDuration().toMillis();
                        phaseNames.add(event.getString("name"));
                    }
                    case "jdk.GarbageCollection" -> gcEvents++;
                    case "jdk.CPULoad" -> {
                        samples++;
                        sumJvm += event.getFloat("jvmUser")
                                + event.getFloat("jvmSystem");
                        sumMachine += event.getFloat("machineTotal");
                    }
                    default -> { }
                }
            }

            System.out.println("gcEvents=" + gcEvents);
            System.out.println("concurrentPhaseEvents=" +
                    concurrentEvents);
            System.out.println("distinctConcurrentPhases=" +
                    phaseNames.size());
            System.out.println("concurrentPhaseDurationMsSum=" +
                    phaseDurationMs);
            System.out.println("cpuLoadSamples=" + samples);

            if (samples > 0) {
                System.out.printf(Locale.ROOT,
                        "avgJvmLoadPct=%.2f%n",
                        100.0 * sumJvm / samples);
                System.out.printf(Locale.ROOT,
                        "avgMachineLoadPct=%.2f%n",
                        100.0 * sumMachine / samples);
            }

            System.out.println(
                    "concurrentDurationsAreCpuTime=false");
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Run with JDK 17+ containing module `jdk.jfr`:

~~~bash
javac --release 17 -encoding UTF-8 GcConcurrentJfrProbe.java

java -XX:+UseG1GC -Xms128m -Xmx256m \
  -XX:ActiveProcessorCount=2 GcConcurrentJfrProbe

java -XX:+UseZGC -Xms128m -Xmx256m \
  -XX:ActiveProcessorCount=2 GcConcurrentJfrProbe
~~~

**Two real output examples on JDK 24/Windows** (numbers will vary per run):

~~~text
G1:
gcEvents=58
concurrentPhaseEvents=22
distinctConcurrentPhases=6
concurrentPhaseDurationMsSum=162
cpuLoadSamples=7
avgJvmLoadPct=2.27
avgMachineLoadPct=82.70
concurrentDurationsAreCpuTime=false

ZGC:
gcEvents=9
concurrentPhaseEvents=59
distinctConcurrentPhases=7
concurrentPhaseDurationMsSum=248
cpuLoadSamples=7
avgJvmLoadPct=2.43
avgMachineLoadPct=63.98
concurrentDurationsAreCpuTime=false
~~~

**Correct interpretation:**
- `concurrentPhaseEvents` proves the JVM recorded concurrent phases into JFR during this window.
- `concurrentPhaseDurationMsSum` is the sum of event **elapsed durations**. Phases may overlap in time, nest, or represent different activities. **Do not** read that sum as "GC used N milliseconds of CPU" or "GC % = total duration / wall".
- `cpuLoadSamples` is the number of samples JFR produced. A very short window may yield zero samples even when enabled; in that case the code skips printing the averages.
- `avgJvmLoadPct` averages `jvmUser+jvmSystem` reported by JFR, normalized per event/platform rules; it is neither % of a single core nor GC-only CPU.
- `avgMachineLoadPct` is the machine-wide CPU sample, which can include other processes.
- G1 `GC events` differ in definition and count from ZGC events; do not treat fewer events as meaning a better collector.
- **Takeaway:** JFR helps correlate **timing of GC phases** with **CPU/load trends**, while accurate GC CPU attribution requires an OS/native-thread profiler or specialized analysis.

### 7.2. Using JFR Files in Longer Experiments

In a real application, you can record via JVM flags/tools instead of code:

~~~bash
java -XX:+UseZGC -Xmx2g \
  -XX:StartFlightRecording=filename=gc-study.jfr,dumponexit=true \
  -jar app.jar

# Inspect recorded events offline:
jfr print --events jdk.GCPhaseConcurrent,jdk.GarbageCollection,jdk.CPULoad \
  gc-study.jfr
~~~

**Note:** Depending on recording settings, `jdk.GCPhaseConcurrent` or `jdk.CPULoad` may not be enabled. When a metric is required, use `.jfc` / `jdk.jfr.Recording.enable(...)` and verify the events are actually recorded. `app.jar` is an example of **your own application**, not a file from this exercise.

## 8. Reading GC Logs and Metrics in Their Proper Roles

### 8.1. Unified Logging

Modern HotSpot supports `-Xlog`. Useful configurations:

~~~bash
# Overview of GC events:
java -XX:+UseZGC -Xlog:gc -jar app.jar

# Detailed phases, heap, CPU reporting, and init:
java -XX:+UseZGC -Xlog:gc*=info:file=gc.log:uptime,level,tags \
  -jar app.jar

# G1: monitor GC and safepoints at an appropriate level:
java -XX:+UseG1GC -Xlog:gc*,safepoint=info:file=g1.log:uptime,level,tags \
  -jar app.jar
~~~

Use tag names supported by your runtime (check `java -Xlog:help`). Keep logging parameters consistent across benchmarks; overly verbose logging like `trace` on extreme workloads can itself add CPU/I/O overhead.

**What is in the log?**
- GC cycle start/end, triggers, and allocation pressure.
- Pause durations/phases.
- Concurrent phases and long-running background work.
- Heap occupancy/capacity before and after.
- Allocation stalls or reclamation-rate/capacity messages by collector/version.
- GC CPU lines `User/Sys/Real` on certain events.

**What is NOT automatically provided?** Total GC worker CPU without attribution; total mutator barrier cost; request p99; container throttling. Those require additional sources.

### 8.2. GC MXBeans

`java.lang.management.ManagementFactory.getGarbageCollectorMXBeans()` returns JVM-provided beans. `getCollectionCount()` and `getCollectionTime()` can supply summary statistics, but:
- Bean names are not standardized identically across collectors.
- `getCollectionTime()` is in **milliseconds**, yet the semantics of reported time vary by collector.
- Some beans may return `-1` if the metric is unsupported.
- Multiple beans may exist (e.g., ZGC minor/major cycles/pauses) covering different activity groups.
- **Do not sum every MXBean time and claim it is total GC CPU**; in Example 1 we summed them only to illustrate why the figure must be read carefully.

For rigorous reporting, define metrics per **specific collector/JDK**, verify their semantics, and apply the same methodology across all trials.

### 8.3. JFR and Native Profiling

JFR is useful for:
- Inspecting concurrent phases, pauses, CPU load samples, and allocation pressure.
- Correlating GC with slow requests, thread scheduling, and JVM runtime events.
- Analyzing application profiles over time rather than reading a single log line.

To separate **GC worker CPU** from **mutator CPU**, use a process/native-thread profiler or OS observability tool capable of classifying GC threads. On Linux, profiler/perf/eBPF ecosystems can be used with appropriate permissions and setup; on Windows, use equivalent tooling. Account for profiler overhead and required privileges.

**Do not confuse:** JFR `jdk.GCPhaseConcurrent.duration` measures elapsed time; JFR `jdk.CPULoad` measures JVM/host load; GC CPU thread attribution is a **different problem**.

## 9. When Background GC CPU Becomes a Bottleneck

### 9.1. Low CPU Quota, High Load

Suppose a service has 2 effective CPU cores and request load already uses nearly the whole quota. If concurrent GC marking/relocation runs at the same time:
- Runtime threads must share CPU.
- Scheduler latency increases.
- GC progress slows if mutators consume most CPU.
- Request p99 can rise even with very short GC STW pauses.

**What to measure:** CPU quota/throttling (not just host usage), request p95/p99, GC phases/triggers, allocation stalls, throughput, and native GC CPU thread profiles.

### 9.2. Spiking Allocation Rate

An application can generate garbage faster than concurrent GC reclaims it. If free heap headroom is small:
- GC cycles start more frequently.
- Workers do more work and contend harder for CPU.
- Allocation stalls, collector-specific pacing, or out-of-memory conditions may occur.
- Raising `ConcGCThreads` sometimes helps GC keep up, but starves the application of CPU.
- Increasing heap headroom can relieve pressure without adding GC worker threads.

**There is no universal `-XX:ConcGCThreads=2` right for every app.** It depends on CPU quota, live set, allocation rate, and GC heuristics.

### 9.3. Large Live Set or Complex Object Graph

A large live set forces GC to track many objects and references. Two apps with the same 4 GiB heap:
- App A has 100 MiB long-lived data, with most objects dying quickly.
- App B has 3 GiB live data holding a complex object graph.

They can have vastly different GC costs despite identical `-Xmx`. **Heap max is not live set.** In benchmarks, measure post-GC occupancy and lifetime distributions.

### 9.4. Memory Bandwidth / Cache Saturation

Scan/relocate phases consume memory bandwidth and cache. When GC runs concurrently with a memory-bound application (traversing large arrays/graphs):
- Both contend for shared caches, memory buses, and NUMA interconnects.
- App IPC (instructions per cycle) can drop even if CPU utilization stays below 100%.
- Adding GC worker threads may not speed up collection linearly.
- The fix may lie in heap locality, allocation patterns, or NUMA/deployment rather than CPU flags alone.

## 10. Safe Tuning Order

### Step 1 — Establish SLOs and Baseline

Before touching flags:
- Define target p95/p99/p99.9 request latency and throughput.
- Record JDK distribution/version, GC, architecture, OS, cgroup quota, and `-Xms`/`-Xmx`.
- Collect allocation rate, live set, GC cycle frequencies, pauses, CPU/process usage, and OS throttling.
- Run a sufficiently long post-warmup workload with production-like traffic patterns.
- Compare every experiment against the baseline; do not change multiple flags and code simultaneously.

### Step 2 — Audit What the Application Allocates

Reducing allocation rate often pays off more than any collector tuning:
- Avoid creating unnecessary temporary objects on hot paths.
- Inspect serialization/deserialization, byte buffers, and stream transformations.
- Review caches/lifetimes retaining objects too long.
- Do not blindly optimize by pooling everything: improper pooling can increase live set, contention, and memory retention.
- Use Java profilers/JFR allocation events within acceptable overhead limits.

**Reducing allocations does not always reduce total CPU** if replaced by more complex logic; re-measure.

### Step 3 — Ensure Heap Headroom

With concurrent ZGC, if live set and allocation rate are high, insufficient free headroom forces mutators to wait on GC. Consider raising `-Xmx` within the host/container memory budget. For ZGC, `-XX:SoftMaxHeapSize` is a soft limit that can be exceeded to prevent stalls; do not treat it as a hard ceiling.

**Changing heap size also has costs:** RAM, RSS/container limits, commit/uncommit overhead, host memory pressure, and GC cycle durations can shift. Do not push `-Xmx` right against the memory limit and trigger OOMKill.

### Step 4 — Let Heuristics Tune First

Modern HotSpot/JDK releases include adaptive GC heuristics. Generally:
1. Run the collector at default settings with a suitable heap.
2. Measure tail latency, throughput, GC progress, and CPU throttling.
3. Adjust `-XX:ConcGCThreads` or detailed options only when evidence points to a bottleneck.
4. Change **one variable at a time** with enough repetitions; revert to defaults if gains are unclear.

Illustrative option to experiment with (not a "recommended config for every service"):

~~~bash
java -XX:+UseZGC -Xmx2g -XX:ConcGCThreads=2 -jar app.jar
~~~

Adding workers may finish GC faster while starving the app of CPU; reducing workers may slow GC down and cause stalls. The relationship is usually **non-linear**.

### Step 5 — Adjust the G1 Pause Goal When Appropriate

If G1 is used and latency needs improvement, `-XX:MaxGCPauseMillis=N` can be tested as a **target**, not a guarantee.

~~~bash
java -XX:+UseG1GC -Xmx2g -XX:MaxGCPauseMillis=100 -jar app.jar
~~~

An overly aggressive pause target can increase GC frequency/overhead or lower throughput. G1 also has concurrent refinement options, yet pushing concurrent work back into pauses **is not a free way to save CPU**; it can lengthen pauses.

### Step 6 — Test Container Quotas and Overload

Use actual production CPU quotas:
- Monitor CPU throttling, cgroup usage, and run queues.
- Measure p99 as throughput approaches saturation, not only at idle load.
- Inspect runnable GC workers vs competing mutators.
- Verify SLOs hold under burst traffic, memory pressure, and GC under load.
- Keep a safe rollback plan if new flags worsen latency/throughput.

## 11. Scenario and Decision Matrix

| Observation | Likely Hypothesis | What to Try Next? |
| --- | --- | --- |
| Very small GC pauses, yet high request p99 | CPU contention, cgroup throttling, or non-GC cause | Correlate p99 with process CPU, quotas, and JFR concurrent GC windows |
| ZGC experiences allocation stalls | GC cannot keep up with allocation or lacks headroom | Measure live set/allocation rate, heap max, CPU quota, concurrent workers |
| Back-to-back concurrent phases | High allocation/live-set pressure | Analyze GC logs/JFR, cut allocations, inspect heap headroom |
| High process CPU, sparse GC logs | Workload CPU/JIT or barrier overhead / non-GC CPU | Native profiler + allocation profiling; do not blame GC without evidence |
| Process CPU-seconds > wall-seconds | Multiple cores running in parallel | Convert to avg cores = CPU/wall; do not treat as a measurement bug |
| Host CPU only 20%, yet container is throttled | Container quota is smaller than host capacity | Check cgroup quota/throttling; increase capacity or shed load |
| Lowering `ConcGCThreads` drops throughput | GC progresses slowly, frequent cycles, or stalls | Restore default; inspect GC backlog and allocation stalls |
| Raising `ConcGCThreads` raises p99 | GC competes for CPU/bandwidth with app | Check native worker CPU, scheduler; try a lower setting |
| Lowering G1 pause goal triggers more GCs | Trade-off between pauses and throughput | Adjust target to SLO; monitor throughput and total CPU |
| JFR `concurrentPhaseDuration` increases | Phase lasts longer due to contention/workload | Do not call it GC CPU; correlate with CPU profile and memory |
| Performance shifts after switching collectors | JVM/compiler/heap/warmup/collector differences | Repeated A/B tests with identical JDK/config and traffic |
| RSS does not drop immediately after GC | JVM retains reserved/committed memory | Distinguish heap occupancy, committed, RSS, and OS policy |

## 12. When to Choose Which Collector?

**G1** is usually a strong starting point when high throughput is needed and target pauses are not ultra-tiny; HotSpot support is broad and ergonomics are mature. **ZGC** fits when very short pauses are critical and the CPU/headroom trade-offs are acceptable, especially on modern JDKs. **Shenandoah** is also a low-latency option on supporting JDK builds; verify mode/build/version.

The final choice must answer:
- What is the **tail latency SLO** during peaks and at p99.9?
- What CPU quota and infrastructure budget are available for concurrent GC?
- What are live set, allocation rate, and object churn?
- Does G1 actually violate the pause SLO?
- Do ZGC/Shenandoah reduce STW pauses at the expense of unacceptable CPU contention?
- Which collector modes does the exact JVM version support?
- Under overload, does the collector degrade gracefully or trigger allocation stalls / throughput collapse?

**There is no "fastest collector" independent of workload and SLO.** Use end-to-end metrics rather than choosing from a GC pause chart alone.

## 13. Standard Experiment to Compare GC CPU and Request Latency

A useful runbook:

1. **Fix the environment:** identical machine/VM, CPU quota, governor, RAM, OS/JDK version, networking, and traffic profile. Document uncontrolled factors.
2. **Identical application logic:** do not compare collector A on one build against collector B on another.
3. **Warmup:** let JIT/C2, class loading, caches, and connection pools reach steady operating state.
4. **Sufficient duration:** each run spans multiple GC cycles, ample request samples, and both burst/steady phases.
5. **GC log/JFR:** enable matching detail/recording overhead across runs.
6. **Process CPU:** measure CPU-seconds and convert to average cores over the window; avoid ambiguous "100% CPU" figures.
7. **GC CPU attribution:** if needed, use a native thread profiler; remember barrier overhead sits on mutator threads.
8. **User-facing latency:** p50/p95/p99/p99.9, timeout/error rate, and throughput req/s.
9. **Memory:** live set, allocation rate, headroom, major/minor cycles, allocation stalls.
10. **Overload test:** ramp load in a controlled way, tracking quota throttling and recovery.
11. **Repeat multiple times:** compare distributions, confidence intervals, and outliers; never decide from one run.
12. **Change one factor at a time:** `collector`, `-Xmx`, `ConcGCThreads`, or allocation patterns—avoid mixing changes.
13. **Record cost:** actual CPU-hours and memory cost at the achieved throughput/latency, rather than comparing isolated optimal values.

A reporting template you can use:

~~~text
JDK/build: ...
OS/container quota: ...
Collector/mode: ...
Heap Xms/Xmx: ...
Workload: ... requests/s, allocation MiB/s, live-set MiB

Request p99/p99.9: ...
Throughput successful requests/s: ...
Process CPU-seconds / observation wall-time: ...
Native GC worker CPU-seconds (if available): ...
Container CPU throttled time: ...
STW pause max/p99: ...
Concurrent phase durations: ...
Allocation stalls / OOM / Full GC: ...
Decision relative to SLO and infrastructure cost: ...
~~~

The `...` entries in this template are **fields to fill with experimental results**, not measured numbers or program stdout.

## 14. Common Mistakes

| Mistake | Why Is It Wrong? | Fix |
| --- | --- | --- |
| "Concurrent GC uses no application CPU" | GC workers compete for scheduling and bandwidth | Measure process/thread CPU, p99, and quotas in the same window |
| "A 1 ms pause means GC costs only 1 CPU-ms" | Concurrent work and barriers occur outside pauses | Separate pauses, concurrent elapsed time, native GC CPU, and mutator overhead |
| Summing `GCPhaseConcurrent` durations = GC CPU | Durations are wall-clock time; phases can overlap | Use proper CPU profiling/attribution |
| Treating `GarbageCollectorMXBean.collectionTime` as GC worker CPU | Semantics/beans depend on the collector | Read as a JVM-reported metric; do not convert directly to CPU |
| Reading only host CPU % | Containers can be throttled by CPU quota | Inspect cgroup metrics and effective cores |
| Seeing process CPU-seconds > wall and reporting a "bug" | Multiple threads run across multiple cores | Convert to avg cores = CPU/wall |
| Lowering `ConcGCThreads` as much as possible | GC may fall behind allocations | Start with default heuristics; watch stalls/headroom |
| Raising workers as high as possible | Contends for CPU/cache/bandwidth and coordination overhead | Tune by SLO, workload, and actual core count |
| Increasing heap indefinitely to avoid GC | Wastes RAM/cost; risks memory pressure/OOMKill | Measure live set and balance headroom |
| Using `-XX:+ZGenerational` on JDK 24+ | Option was removed; ZGC is generational-only | Use `-XX:+UseZGC` and version-appropriate docs |
| Assuming generational Shenandoah is default on every JDK | Mode/build support varies | Check JEPs, JVM flags, and build GC init logs |
| Measuring only a short allocation loop | Wrong warmup/allocation pattern vs reality | Benchmark repeatedly with production-like traffic |
| Assuming high GC CPU is immediately an app bug | Could stem from live set, collector, memory bandwidth, or quota | Investigate with allocation and native profiling |
| Minimizing STW pause while ignoring throughput/cost | Tail p99 and CPU cost can degrade | Set multi-objective SLO + throughput + resource targets |
| Claiming ZGC is always faster than G1 from one sample | System/JVM/workload vary | Controlled A/B testing with repetitions and error bars |
| Using `System.gc()` to benchmark production GC | Distorts workload; behavior depends on JVM flags | Generate natural allocation load and measure under real traffic |
| Ranking collectors by GC event counts | Event taxonomies differ across collectors/JDKs | Compare end-to-end metrics and corresponding GC progress |
| Reading JFR `CPULoad` as "GC CPU %" | Event reports JVM/host CPU samples | Requires native GC thread attribution and barrier analysis |

## 15. Self-Check Exercises (with Answers)

**Question 1.** A JVM has p99 STW pause of only 2 ms, yet request p99 rises when the CPU quota is nearly full. Can you rule out GC as a suspect?

**Answer:** No. Concurrent GC workers and barriers still consume CPU, cache, and memory bandwidth. Correlate GC phases with process CPU, cgroup throttling, request latency, and native thread classification.

**Question 2.** `jdk.GCPhaseConcurrent` reports a 200 ms phase. Can you claim GC consumed 200 CPU-ms?

**Answer:** No. 200 ms is elapsed duration; multiple GC threads may work in parallel, get preempted by the scheduler, or wait. CPU consumed requires separate CPU-time attribution data.

**Question 3.** A process uses 3 CPU-seconds during a 1-second wall-clock window. Is this a metric bug?

**Answer:** No. On a multi-core system, a process can concurrently use roughly 3 cores. `avgProcessCores=3/1=3`.

**Question 4.** Native GC workers consume 1.8 CPU-seconds over 2 seconds on 4 effective cores. What is the GC / capacity ratio?

**Answer:** Capacity = `4×2=8 core-seconds`, GC share = `1.8/8=22.5%`. State the 4 effective cores and 2-second window explicitly.

**Question 5.** Lowering `-XX:ConcGCThreads` from 4 to 1 reduces process CPU, yet allocation stalls rise. Is this a good optimization?

**Answer:** Not yet. The CPU saved may come at the cost of worse latency and GC falling behind allocations. Evaluate overall SLO/throughput and headroom, and revert to heuristics if needed.

**Question 6.** Why can raising `-Xmx` reduce allocation stalls with ZGC?

**Answer:** Larger heap headroom lets the app keep allocating while concurrent GC works. However, weigh RAM cost, live set, and container memory limits.

**Question 7.** Should you pass `-XX:+ZGenerational` on JDK 24 or JDK 25 to enable generational ZGC?

**Answer:** **No.** JDK 24 removed non-generational ZGC and dropped the `ZGenerational` option. Use `-XX:+UseZGC`.

**Question 8.** G1 reports less concurrent CPU after a configuration change, yet STW pauses grow. Why?

**Answer:** Previously concurrent work may have shifted into pauses; lowering concurrent CPU can lengthen pauses. Compare end-to-end latency and throughput.

**Question 9.** Why shouldn't you use `ThreadMXBean.getThreadCpuTime()` to measure total GC CPU?

**Answer:** The JVM has native GC worker threads that do not appear fully under Java thread MXBeans, and barrier overhead executes on mutator threads. Use OS/native thread profiling.

**Question 10.** Two JVMs share the same 4 GiB max heap yet have very different GC overhead. Does that make sense?

**Answer:** Yes. Different live sets, allocation rates, object graphs, and memory locality strongly affect GC work, not just `-Xmx`.

**Question 11.** Host CPU is low, yet container request latency rises and cgroup throttled time is high. What should you inspect first?

**Answer:** Effective quota, throttling, and runnable demand inside the container; average host CPU does not reflect the resources allocated to the app.

**Question 12.** One microbenchmark shows shorter wall-time for ZGC than G1. Should you switch production immediately?

**Answer:** No. Run repeated production-like A/B tests with warmup, checking p99/p99.9, throughput, CPU/memory cost, allocation stalls, and stability before deciding.

## 16. Final Takeaways

- **Background GC consumes real CPU.** Moving work out of STW pauses trades latency for resources rather than eliminating cost.
- **Do not equate** concurrent elapsed time, STW pauses, process CPU time, and GC worker CPU-seconds.
- **CPU contention and mutator barriers** can raise request p99 even when GC pauses are tiny.
- **Too few workers** can prevent GC from keeping up with allocations; **too many workers** can contend for CPU/cache/memory bandwidth with the app.
- **Heap headroom** plays a critical role in concurrent GC; `-Xmx` and `-XX:SoftMaxHeapSize` must be understood with exact semantics.
- **G1, ZGC, and Shenandoah have distinct trade-offs**; choose based on SLOs, workload, CPU quota, and benchmarks, not the "low-latency" label.
- **JDK 24+: ZGC is generational-only**; omit legacy `ZGenerational` flags. **JDK 25:** generational Shenandoah is available under JEP 521 on supporting builds.
- **Observe multiple sources:** JVM GC logs, JFR, process CPU, native profiling, container metrics, allocation/live set, and tail latency.
- **Measure in a production-like environment** and change one variable at a time to reach trustworthy conclusions.

## 17. Current Reference Documentation

- [Oracle Java SE 25 — HotSpot GC Tuning Guide](https://docs.oracle.com/en/java/javase/25/gctuning/index.html)
- [Oracle Java SE 25 — Garbage-First (G1) Collector](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html)
- [Oracle Java SE 25 — G1 GC Tuning and concurrent refinement](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html)
- [Oracle Java SE 25 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/z-garbage-collector.html)
- [Oracle Java SE 25 — java command, `-Xlog`, `-XX:ConcGCThreads` and GC flags](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [Oracle Java SE 25 — `GarbageCollectorMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html)
- [Oracle Java SE 25 — `com.sun.management.OperatingSystemMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html)
- [Oracle Java SE 25 — JFR `Recording`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html)
- [Oracle Java SE 25 — JFR `RecordingFile` and `RecordedEvent`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html)
- [OpenJDK JEP 377 — ZGC: Production (Java 15)](https://openjdk.org/jeps/377)
- [OpenJDK JEP 379 — Shenandoah: Production (Java 15)](https://openjdk.org/jeps/379)
- [OpenJDK JEP 490 — ZGC: Remove the Non-Generational Mode (JDK 24)](https://openjdk.org/jeps/490)
- [OpenJDK JEP 521 — Generational Shenandoah (JDK 25)](https://openjdk.org/jeps/521)