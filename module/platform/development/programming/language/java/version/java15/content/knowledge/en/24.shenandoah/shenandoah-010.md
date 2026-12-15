# Shenandoah: Verification with Logs, Representative Load, and Resource Limits in Java

> **Context:** This lesson belongs to the **Shenandoah** group in the **Java 15** module, focusing on how to **prove whether the collector meets latency and memory goals** using hard data: GC logs, JFR, representative workloads, heap/CPU/RAM limits, and controlled comparison workflows. This is knowledge **that still applies to modern JDKs**, not a bag of obsolete tuning flags. Examples use **Java 17+** and HotSpot/OpenJDK **builds with Shenandoah**. In particular, **Generational Shenandoah was finalized in JDK 25 (JEP 521)** and can be selected with `-XX:ShenandoahGCMode=generational` on supporting builds; **do not assume every Java distribution includes Shenandoah or selects generational mode automatically**.

## 1. “Shenandoah enabled” is not proof of meeting SLOs

Shenandoah is a garbage collector with multiple **concurrent** phases: the JVM performs most tracing, reclamation, or object relocation while Java threads keep running. That can cut long GC-induced application pauses.

However, a successful startup command:

```bash
java -XX:+UseShenandoahGC -Xms256m -Xmx2g MyApp
```

only proves the runtime **accepted the flags** and started the collector; it **does not** prove:

- Request p99/p99.9 meets the SLO.
- There is no **allocation pacing**, **degenerated GC**, or **Full GC**.
- The JVM has enough CPU for the collector to keep up with allocations.
- `-Xmx2g` suffices for the live set and bursts.
- The container avoids RAM/CPU throttling or OOMKilled.
- Every single request responds fast.
- The same configuration works equally well across all hardware/JDKs.

A valid verification must combine **four layers of evidence**:

```text
                Result to prove
           SLO p95/p99/p99.9, throughput
                       |
    +------------------+-------------------+
    |                  |                   |
    v                  v                   v
GC runtime          Workload            OS/container
GC logs/JFR         real load           CPU + RSS + cgroup
pause/pacing        steady + burst      CPU throttling
degen/full          retention           memory/OOM kill
    |                  |                   |
    +------------------+-------------------+
                       |
             Conditional conclusion
      (JDK, mode, heap, CPU, load, duration)
```

**Core principle:** validate GC via **end-to-end application latency** alongside **collector traces**, never merely via a “Using Shenandoah” line or a standalone pause-time chart.

## 2. Verify that the JDK and Shenandoah are actually available

Shenandoah is built into supporting OpenJDK releases, yet **not every JDK vendor/build/platform ships or enables this collector**. Therefore, the first step of any experiment is verifying the exact JVM that will run the workload.

```bash
java -version
java -XX:+UseShenandoahGC -Xms128m -Xmx256m -Xlog:gc=info -version
```

These are standalone check commands needing no application class. On a supporting HotSpot/OpenJDK compatible with the flags, the GC log normally reports Shenandoah was selected. If the JVM reports **unrecognized VM option** or **support for Shenandoah not included in this VM**, that is a **runtime constraint**, not an excuse to use old Shenandoah flags or pretend the test ran.

Read the effective configuration:

```bash
java -XX:+UseShenandoahGC -XX:+PrintFlagsFinal -version
```

In the long output, locate:

```text
UseShenandoahGC
ShenandoahGCMode
ShenandoahGCHeuristics
InitialHeapSize
MaxHeapSize
ConcGCThreads
ParallelGCThreads
ActiveProcessorCount
```

Do not copy **default values** from one machine and assume another machine matches. Values depend on JDK build, OS, CPU, container, RAM, and deployed flags.

### Select mode matching the exact version

| Environment | Current-knowledge recommendation |
| --- | --- |
| JDK 17/21 with Shenandoah | Check which collector modes the build supports; do not pass `generational` flags from newer JDKs if unsupported by runtime |
| JDK 24 with Generational Shenandoah | That was a **historical experimental milestone** prior to JDK 25; for new deployments, prefer a supported JDK and finalized mode |
| JDK 25+ with Shenandoah | Can select **`-XX:ShenandoahGCMode=generational`** per JEP 521, or `satb` mode when appropriate; state mode explicitly in test results |
| Build omitting Shenandoah | Shenandoah testing is **unavailable**; choose an organization-approved JDK with the collector instead of ignoring errors |

**Generational Shenandoah is not automatically default on every JDK.** In modern Java launcher docs, `ShenandoahGCMode=satb` remains documented as the default in relevant builds; `generational` must be verified against the exact runtime. JDK 25 finalized generational mode, yet it **did not make every other JDK build uniform**.

On **supporting JDK 25+**, a sample command:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms256m -Xmx2g MyApp
```

`MyApp` is your application's class name. **This command is not promised to work on every JDK 17/21 or every vendor**; never add old JDK experimental flags into JDK 25+ production configs.

## 3. Define PASS/FAIL criteria before running tests

Do not run a load test first and then cherry-pick the nicest metric to declare victory. Write down explicit criteria:

| Category | Required metrics | Verification question |
| --- | --- | --- |
| Experience | p50, p95, **p99**, p99.9 response latency | Does it meet the **signed SLO** during normal load, bursts, and recovery? |
| Throughput | throughput/RPS, error rate, timeouts | Did gains/losses come from GC or app/load generation? |
| GC | STW pauses, concurrent cycles, degenerated/full GC | Does Shenandoah mostly run on the concurrent path? |
| Allocation pressure | allocation rate, retained/live data, GC pacing | Are app threads stalling on allocation because GC fell behind? |
| Memory | heap used, committed, `-Xmx`, process RSS | Are heap headroom and process RAM sufficient? |
| CPU | process CPU, GC CPU, cgroup throttling, run queue | Does concurrent GC starve the app of CPU? |
| Stability | OOME, OOMKilled, restarts, GC failure | Do resources hold up across the whole test duration? |

**Example criteria (illustrative, NOT a universal standard):**

```text
Workload: 800 RPS steady; burst to 1,600 RPS for 30s.
Service target: p99 < 150 ms; error rate < 0.5%.
Safety: zero OOME/OOMKilled, zero Full GC under target load.
GC: observe and classify every pacing/degenerated event.
Resource cap: 2 vCPU and 2 GiB container memory.
```

These numbers are **purely a hypothetical test contract**. Every service needs business-appropriate SLOs. Never cite these illustrative numbers to claim Shenandoah “guarantees 150 ms p99.”

When analyzing **p99**, document sample size and aggregation window (per-minute windows, whole test, or per endpoint). A whole-test p99 can mask a short burst spike if diluted by millions of steady-state requests.

## 4. Reading GC logs accurately: pauses, concurrent work, and failures under scarce headroom

Unified logging `-Xlog` is supported across modern HotSpot JVMs. Try:

```bash
java -XX:+UseShenandoahGC \
     -Xms256m -Xmx2g \
     -Xlog:gc*,safepoint:file=shenandoah-gc.log:time,uptime,level,tags \
     MyApp
```

Meaning:

- `gc*`: log lines carrying tags starting with `gc` and GC tag combinations, per enabled level.
- `safepoint`: JVM safepoint/synchronization events, helping isolate other pause sources.
- `file=shenandoah-gc.log`: write logs to a file; path needs permissions, disk space, and retention policy.
- `time,uptime,level,tags`: metadata for aligning with application timelines.

Multi-line syntax is **Bash**-style. On Windows PowerShell/CMD, put `java` flags on **one line**.

**Do not hard-code log wording** for a single release: tags, phase names, counters, and Shenandoah formatting can change across JDK 17/21/25 and between `satb`/`generational` modes. Consult docs for the **exact runtime**, and run `java -Xlog:help` when adjusting levels/tags.

### Event categories to distinguish

**Concurrent cycle:** Shenandoah performs GC work alongside application threads. Concurrent lines do not mean the JVM “stopped the entire app” for that duration.

**Pause / STW:** a phase pausing mutators; measure **actual pause duration**. A 200 ms concurrent cycle **does not mean** a 200 ms pause.

**Allocation pacing:** Shenandoah can make allocating threads **wait briefly** so the collector can catch up. Pacing affects **request latency** without necessarily showing up as a long STW GC pause.

**Degenerated GC:** when allocation pressure blocks concurrent progress along the normal path, Shenandoah can transition remaining work to **stop-the-world** to finish the cycle. This signals pressure and normally needs investigation.

**Full GC:** a stronger fallback when normal paths fail to reclaim enough; capable of causing very long pauses relative to low-latency goals. Classify the cause rather than assuming all Full GCs share one trigger.

### Degradation path under allocation pressure

```text
Normal concurrent collection
           |
           | Allocation rises fast, headroom narrows
           v
Allocation pacing (Java threads delayed on allocation path)
           |
           | GC still cannot keep up
           v
Degenerated GC (STW to continue/finish partial work)
           |
           | Still insufficient reclamation or hard condition hit
           v
Full GC (last resort, larger STW possible)
           |
           v
May still fail if heap/resources genuinely fall short
```

This is a **diagnostic model** of Shenandoah mechanisms, not a claim that **every** incident traverses all four steps or has fixed durations. Pacing can push application latency up invisibly to a dashboard counting only `GC pause`.

**Correlate logs with request traces:** inspect p99 spikes alongside timestamps of pacing, degenerated/full events, GC CPU, allocation rate, and saturation. If p99 climbs while GC logs stay clean, investigate locks, database, I/O, network, scheduler, or thread pools.

## 5. Enabling useful log detail without overloading the system

A common setup for deeper GC log research:

```bash
java -XX:+UseShenandoahGC \
     -Xms256m -Xmx2g \
     -Xlog:gc*=debug,safepoint=info:file=shenandoah-debug.log:time,uptime,level,tags \
     MyApp
```

**Cost consideration:** debug/trace logs can grow huge and affect CPU/I/O, especially with frequent GC events. Never enable broadly in production without size caps and log rotation.

For file rotation using HotSpot `-Xlog` syntax:

```bash
java -XX:+UseShenandoahGC -Xmx2g \
     -Xlog:gc*:file=gc-rotating.log:time,uptime,level,tags:filecount=5,filesize=20M \
     MyApp
```

This is a complete illustrative command; replace `MyApp` with your real app. It rotates log files per configuration so a long run does not fill the disk.

### What to extract from logs?

- JVM confirmation of active **collector/mode**.
- Each **cycle** with timestamp, cycle type, duration, and phases (as logged by runtime).
- Total duration of **STW pauses**, percentiles or max, placed alongside request latency.
- Signs of **pacing**, **allocation failure**, **degenerated GC**, and **Full GC**.
- Heap occupancy/capacity, regions, and reclaimed bytes where logged.
- GC cost under high load and consecutive concurrent cycles.
- Whether the collector gets breathing room between cycles or runs back-to-back.

**Do not build dashboards around one brittle regex** assuming every JDK prints `"Degenerated GC"` verbatim. Wording and tags can shift. Inspect sample logs from your actual JDK before building parsers.

## 6. Live set, allocation rate, and headroom: why GC logs alone aren't enough

A concurrent GC needs **time + CPU + memory** to keep pace with the application. Three quantities matter greatly:

1. **Live set:** objects **still reachable**, which GC must retain. An unbounded cache can push the live set up hour by hour.
2. **Allocation rate:** new object bytes allocated on the heap per second, which can spike sharply during bursts. It is **not** `ΔheapUsed/Δt` because GC reclaims memory during the window.
3. **Headroom:** usable heap capacity left for new allocations/GC before hitting hard max; it is not merely `-Xmx - liveSet` due to unreclaimed garbage, overhead, and collector state.

An initial mental **heuristic**:

```text
H_estimate ≳ L_peak + A_peak × T_gc_concurrent + S

H_estimate        = heap size to test
L_peak            = live set at peak load
A_peak            = burst allocation rate
T_gc_concurrent   = time GC needs to catch up
S                 = safety margin for measurement/overhead/bursts
```

**Not a guaranteed formula.** GC continuously reclaims data and collector throughput depends on CPU/regions/object shapes/generations. The multiplication simply reminds you that **allocation keeps happening while the collector works**; never confuse `T_gc_concurrent` with an STW pause.

### Budget example

Suppose:

```text
L_peak             = 2.50 GiB
A_peak             = 0.75 GiB/s
T_gc_concurrent    = 2.00 s
S                  = 1.00 GiB

H_estimate ≈ 2.50 + 0.75 × 2.00 + 1.00
           ≈ 5.00 GiB
```

Picking `-Xmx5g` to **test** is a hypothesis; do not conclude 5 GiB is guaranteed sufficient. Inside a container limited to 5 GiB total memory, setting `-Xmx5g` is **unsafe** because the process also uses non-heap memory. Evaluate process/container memory limits separately.

### High allocation pressure does not imply a memory leak

A service can allocate gigabytes of temporary objects per second while post-GC live set stays flat. That is **allocation churn** pressuring the concurrent collector, not proof of a leak.

Conversely, if `heap used` after appropriate GC cycles rises steadily while queues/caches retain references, a **retention leak** may exist even at moderate average allocation rates. Raising `-Xmx` cannot permanently fix a leak.

## 7. Designing representative workloads: avoid testing just an allocation loop

Shenandoah should be tested under workloads **matching the real production system's traffic**, not solely an array-allocation loop measuring pauses.

A useful workload needs:

- **Request mix:** reads, updates, writes, batches, cache hits/misses, large/small payloads in realistic ratios.
- **Concurrency:** active requests, OS threads/virtual threads, thread pools, connection pools.
- **Allocation shape:** short-lived small objects, large objects, long-lived data, buffers, sessions, queues, and object graph depth.
- **Backpressure:** bounded queues/bulkheads or growing backlogs?
- **Live set:** warmed caches, session/retained data near production volume.
- **Network/DB I/O:** external dependency latency that can mask GC impacts.
- **Traffic phases:** warmup, steady, ramp, burst, cooldown/idle, re-burst.
- **OS conditions:** CPU quota, memory limit, heap size, replica count, background load.

Example experiment schedule:

```text
T0-T1  Warmup      : class loading, JIT warmup, cache warmup
T1-T2  Steady      : hold 60% of expected peak load
T2-T3  Ramp        : step load upward gradually
T3-T4  Peak/Burst  : hold peak long enough to span multiple GC cycles
T4-T5  Recovery    : drop load, watch backlog and latency recovery
T5-T6  Idle        : inspect heap footprint and committed/RSS
T6-T7  Re-burst    : test latency when load jumps suddenly after idle
```

These ratios/durations are **design examples**, not universal load templates. What matters is testing **sustained steady load** alongside **realistic spikes**, rather than running for 10 seconds before JIT/cache warm-up finishes.

### Do not let the load generator become the bottleneck

If the load generator runs out of CPU, suffers client timeouts, or fails to sustain target throughput, results cannot evaluate server GC. Measure **achieved RPS, client latency, server-side latency, error rate**, and connection counts, with clocks synchronized across hosts.

If benchmarks involve sensitive data/state, use staging environments and authorized datasets; never send synthetic test traffic into production without operational approval.

## 8. Measuring with JFR and JVM tools beyond GC logs

GC logs reveal much about collector activity, yet cannot identify **which application code allocates heavily** or **which requests experienced latency**.

### 8.1. JFR: measuring GC, allocations, and thread states

Enable Java Flight Recorder on modern HotSpot:

```bash
java -XX:+UseShenandoahGC -Xmx2g \
     -XX:StartFlightRecording=filename=shenandoah.jfr,settings=profile,dumponexit=true \
     MyApp
```

Or attach to a running process:

```bash
jcmd 12345 JFR.start name=shenandoah-study settings=profile duration=60s filename=sh-study.jfr
```

`12345` is purely an **illustrative PID**, not a literal PID to reuse. Valid attach permissions, JFR support, and profiling policy approval are required. Recordings can contain sensitive classes/methods/stack traces, so safeguard and bound retention.

Commonly useful events:

- `jdk.GarbageCollection`: collections at the level recorded by JFR.
- `jdk.GCHeapSummary`: heap snapshots around GC.
- `jdk.ObjectAllocationSample`: **samples** of object allocation sites; not exact total allocated bytes.
- `jdk.CPULoad` or other CPU metrics if enabled by settings.
- Thread/monitor events and stack samples to diagnose lock contention and thread scheduling.

Inspect via:

```bash
jfr summary sh-study.jfr
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary,jdk.ObjectAllocationSample sh-study.jfr
```

**Note:** event presence and frequency depend on JDK/JFR settings/collector. Absence of allocation samples **does not mean** the app allocates nothing. Never sum bytes across a few `ObjectAllocationSample` events and call that “exact JVM allocation rate”; use weighted sampling methods or proper allocated-byte counters.

### 8.2. `jcmd` and JMX

Diagnostic commands:

```bash
jcmd 12345 VM.flags
jcmd 12345 GC.heap_info
jcmd 12345 Thread.print
```

These report config/heap/thread state as supported by the runtime. `VM.native_memory summary` is meaningful only when **Native Memory Tracking** is enabled:

```bash
java -XX:NativeMemoryTracking=summary -XX:+UseShenandoahGC MyApp
jcmd 12345 VM.native_memory summary
```

This is an illustrative two-step workflow; substitute the real PID and account for overhead. **Do not automatically turn on profiling or NMT on every production service** without measuring cost.

### 8.3. `MemoryMXBean` does not measure “exact live set”

```java
java.lang.management.MemoryUsage usage =
        java.lang.management.ManagementFactory
                .getMemoryMXBean().getHeapMemoryUsage();

long used = usage.getUsed();
long committed = usage.getCommitted();
long max = usage.getMax();
```

This snippet belongs inside a valid Java method, not standalone. `used`, `committed`, and `max` are **distinct** metrics. `used` can include unreachable objects not yet reclaimed; it is not the exact whole-heap live set at every instant.

In generational Shenandoah, inspecting a single young-collection event also does not confirm liveness across all old-generation objects. Gather data across **appropriate cycles** and inspect retained objects when suspecting leaks.

## 9. Runnable Java example: checking GC MXBeans and JVM-visible resources

Create **`ShenandoahEnvironmentDemo.java`**. The program inspects **GC MXBeans** and heap/CPU info exposed by the JVM; it avoids hard-coding exact bean names because JDKs vary. Uses only Java SE `java.lang.management`, with zero external dependencies.

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.util.List;
import java.util.Locale;

public class ShenandoahEnvironmentDemo {
    public static void main(String[] args) {
        List<GarbageCollectorMXBean> collectors =
                ManagementFactory.getGarbageCollectorMXBeans();

        boolean shenandoah = collectors.stream()
                .anyMatch(bean -> bean.getName()
                        .toLowerCase(Locale.ROOT)
                        .contains("shenandoah"));

        MemoryUsage heap = ManagementFactory.getMemoryMXBean()
                .getHeapMemoryUsage();

        System.out.println("gc.beans.present="
                + !collectors.isEmpty());
        System.out.println("shenandoah.mxbean=" + shenandoah);
        System.out.println("cpu.count.positive="
                + (Runtime.getRuntime().availableProcessors() > 0));
        System.out.println("heap.max.positive="
                + (heap.getMax() > 0));
        System.out.println("heap.usedLEcommitted="
                + (heap.getUsed() <= heap.getCommitted()));
        System.out.println("heap.committedLEmax="
                + (heap.getCommitted() <= heap.getMax()));

        // Exact GC bean names and CPU count depend on the runtime.
        for (GarbageCollectorMXBean bean : collectors) {
            System.out.println("collector.name=" + bean.getName());
        }
    }
}
```

Compile and run on **JDK 17+ with Shenandoah**, e.g. with a small heap:

```bash
javac -encoding UTF-8 ShenandoahEnvironmentDemo.java
java -XX:+UseShenandoahGC -Xms64m -Xmx256m ShenandoahEnvironmentDemo
```

**Deterministic stdout lines on compatible HotSpot/OpenJDK:**

```text
gc.beans.present=true
shenandoah.mxbean=true
cpu.count.positive=true
heap.max.positive=true
heap.usedLEcommitted=true
heap.committedLEmax=true
```

The program also prints `collector.name=...` lines; **exact bean names depend on JVM/mode**, so no fixed expected output is claimed for those lines.

**Verified on Zulu OpenJDK 24.0.2** with Shenandoah: all boolean assertions above held true; collector beans were named per the runtime release. Future JDK releases may alter metric layout, so the code avoids matching full exact names.

### Significance

- `shenandoah.mxbean=true` is a **signal** that the runtime exposes a collector named Shenandoah; also check startup GC logs/flags to confirm the active mode.
- `availableProcessors()>0` only confirms the JVM detects a positive CPU count; it **does not** prove the container is free of CPU throttling.
- `heap.getMax()>0` reflects a bounded max heap configured in this example.
- `used <= committed <= max` are memory-management invariants checked in a snapshot; they do not prove the app has sufficient burst headroom.
- A dashboard displaying only MXBeans **does not replace** measuring request latency or allocation-failure logs.

## 10. Runnable Java example: generating a workload with retained data and allocation churn

Create **`ShenandoahLoadDemo.java`**. This sample is intentionally simple to **produce observable GC logs** and illustrate the difference between **long-retained objects** and **temporary objects**. It is a **synthetic workload**, not a substitute for real service load tests.

### 10.1. Source code

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

public class ShenandoahLoadDemo {
    private static final int MIB = 1024 * 1024;
    private static volatile byte[] escape;

    private static void phase(
            String label, int count, int bytesPerObject) {
        long start = System.nanoTime();
        long totalBytes = 0;

        for (int i = 0; i < count; i++) {
            byte[] temporary = new byte[bytesPerObject];
            temporary[0] = (byte) i;
            temporary[temporary.length - 1] = (byte) (i >>> 8);

            // Publish the object so the JIT does not simply treat
            // all allocations as unobserved results.
            escape = temporary;
            totalBytes += temporary.length;
        }

        long elapsedNanos = System.nanoTime() - start;
        System.out.println(label + ".requestedMiB="
                + totalBytes / MIB);
        System.out.println(label + ".durationMs="
                + TimeUnit.NANOSECONDS.toMillis(elapsedNanos));
    }

    public static void main(String[] args) {
        List<byte[]> retained = new ArrayList<>();

        // 16 retained arrays, 16 MiB logical payload.
        for (int i = 0; i < 16; i++) {
            retained.add(new byte[MIB]);
        }
        System.out.println("retained.payloadMiB=" + retained.size());

        // 4,096 × 16 KiB = 64 MiB requested allocations.
        phase("steady", 4096, 16 * 1024);

        // 16,384 × 16 KiB = 256 MiB requested allocations.
        phase("burst", 16384, 16 * 1024);

        retained.clear();
        System.out.println("retained.afterClear=" + retained.size());
    }
}
```

### 10.2. Compile/run

```bash
javac -encoding UTF-8 ShenandoahLoadDemo.java

java -XX:+UseShenandoahGC \
     -Xms64m -Xmx256m \
     -Xlog:gc*,safepoint:file=sh-load-256m.log:time,uptime,level,tags \
     ShenandoahLoadDemo
```

**Deterministic stdout lines on successful execution:**

```text
retained.payloadMiB=16
steady.requestedMiB=64
burst.requestedMiB=256
retained.afterClear=0
```

Between those deterministic lines, the program also prints `steady.durationMs=<measured value>` and `burst.durationMs=<measured value>`. **There is no universal millisecond value across machines**; it depends on JIT, CPU, heap, OS, and GC. Never treat these numbers as service response-time SLOs.

The byte-count statements and allocation behavior were verified on **OpenJDK 24.0.2 with Shenandoah**. Because this demo uses one thread and simple arrays, it **does not represent** production request mixes, thread counts, network I/O, or live sets.

### 10.3. Reading the experiment's log

Open `sh-load-256m.log` and inspect:

1. Did Shenandoah launch in the mode announced by the JVM?
2. How many concurrent GC cycles ran, and how long did they take?
3. Were there pacing, degenerated, or full GCs?
4. How did heap occupancy/committed and free regions change?
5. When changing `-Xmx256m` to `-Xmx512m`, did logs and total time shift in the expected direction?

**Do not require the program to print a fixed number of GC cycles.** GC decides collection timing dynamically based on JIT, platform, and memory pressure. If the demo allocates too little to show differences, scale workload in an **authorized test environment**, never trying to induce OOME in production.

**`requestedMiB` is the payload bytes requested by the loop**, not a profiler-measured MiB/s allocation rate. True rates require timing intervals and actual allocations (measured identically across runs); `durationMs` is only a **coarse timing of the loop itself**, not end-to-end latency.

## 11. Controlled comparison: A/B testing Shenandoah across heaps and modes

A trustworthy test holds all other variables fixed while changing **one** factor.

### Step A — baseline

Using the same JDK/build, same class, same CPU/OS:

```bash
java -XX:+UseShenandoahGC \
     -Xms64m -Xmx256m \
     -Xlog:gc*:file=sh-256m.log:time,uptime,level,tags \
     ShenandoahLoadDemo
```

### Step B — raise only the hard max heap

```bash
java -XX:+UseShenandoahGC \
     -Xms64m -Xmx512m \
     -Xlog:gc*:file=sh-512m.log:time,uptime,level,tags \
     ShenandoahLoadDemo
```

Change only `-Xmx`, keeping code and `-Xms` constant. Compare GC cycles, degenerated/full events, memory occupancy, run time, and (on real workloads) request p99. Larger heaps can provide headroom yet carry memory cost and do not fix leaks.

### Step C — compare modes on JDK 25+ when both are supported

For example, explicitly testing **generational**:

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xms64m -Xmx512m \
     -Xlog:gc*:file=sh-gen-512m.log:time,uptime,level,tags \
     ShenandoahLoadDemo
```

To compare against `satb`, run a **separate** job explicitly configured with `-XX:ShenandoahGCMode=satb` if supported by that runtime. Comparing modes **is not the same as** comparing two different Java versions or two different traffic loads.

**Do not pass the `generational` flag on JDK 17/21 simply because you saw it in JDK 25 guides.** Nor should you copy JDK 24 experimental flags into JDK 25 production without checking official docs.

### Suggested experiment matrix

| Run | JDK/build | Mode | `-Xmx` | CPU quota | Load |
| --- | --- | --- | --- | --- | --- |
| A | Same single JDK | verified mode | 256 MiB | Fixed | Same workload |
| B | Same as A | same as A | 512 MiB | Fixed | Same workload |
| C | Supporting JDK 25+ | generational | 512 MiB | Fixed | Same workload |
| D | Supporting JDK 25+ | satb | 512 MiB | Fixed | Same workload |

Rows A/B/C/D form a **test plan**, not measured evidence. On a real system, run multiple trials with proper warm-up and collect medians and tail latencies to reduce noise.

**Critical condition:** there is no valid comparison if one run sustains 1,000 RPS while the other drops to 700 RPS due to client or server overload. Record **achieved throughput** in every run.

## 12. RAM limits: `-Xmx` is not the maximum for the entire process

In containers, the memory limit covers more than the Java heap:

```text
Container memory budget
+-----------------------------------------------------+
| Java heap (-Xmx caps only this portion)             |
| Metaspace + class metadata                          |
| JIT/code cache                                      |
| Thread stacks                                       |
| Direct ByteBuffers, JNI/native libraries            |
| GC/JVM runtime metadata                             |
| Other OS/cgroup accounting charges                  |
+-----------------------------------------------------+
```

Setting a **2 GiB** container memory limit with `-Xmx2g` is usually dangerous because zero room remains for non-heap/native memory. The container can get **OOMKilled** even before the Java heap is completely full.

### Different kinds of memory exhaustion

| Scenario | Symptoms | What to check |
| --- | --- | --- |
| **Java heap exhausted** | Allocation failure, pacing, degenerated/full GC; possible `OutOfMemoryError: Java heap space` | Live set, allocation rate, `-Xmx`, GC logs |
| **Container/process out of RAM** | OS/cgroup OOM kill, exit code unlike normal Java exception | RSS/cgroup memory, direct/native allocations, limit |
| **Host swapping / page faults** | Latency surges, collector slows down, abnormal CPU/IO | Swap, major page faults, RSS, memory pressure |
| **Native/off-heap leak** | RSS climbs while heap used stays fairly flat | NMT, direct buffers, native libraries, threads |

Thus **increasing heap** helps only when the process/container has spare RAM. Raising `-Xmx` inside a container already near its limit can get the whole process killed sooner.

### Heap floor and footprint

A high `-Xms` can raise initial footprint and restrict returning committed pages depending on collector/config. A lower `-Xms` offers memory flexibility at the potential cost of commit work as load returns. Balance footprint, latency, and SLOs; do not assume every Shenandoah release applies an identical uncommit policy.

## 13. CPU limits and CPU throttling: enemy of concurrent GC

Shenandoah performs most GC while the app runs, so **concurrent GC threads must share CPU** with request handlers, JIT, OS, and co-located processes.

If a container is CPU-constrained:

- Application threads keep allocating while serving requests.
- GC needs CPU to trace and reclaim objects.
- When CPU quota runs dry or cgroups throttle heavily, GC finishes slower.
- Allocations continue eating away headroom.
- Shenandoah may increase pacing or fall back to costlier collection modes; request p99 suffers.

**Do not read “100% CPU usage” in only one way.** Process CPU, per-core CPU, CPU quota, and the CPU count visible to the JVM have distinct meanings. Inspect **cgroup throttled time/periods**, process CPU, thread run queues, JVM-visible CPUs, and load-generator CPU.

### `-XX:ActiveProcessorCount` is not an OS CPU limit

The HotSpot flag:

```bash
java -XX:+UseShenandoahGC \
     -XX:ActiveProcessorCount=2 \
     -Xms256m -Xmx2g MyApp
```

lets the JVM **perceive a configured CPU count** when sizing heuristics and thread pools. It **does not enforce a real cgroup/OS CPU quota or throttle**. To test the effect of 2 real vCPUs, set the CPU limit at the **container/host** layer and verify OS counters.

### Should you increase `ConcGCThreads`?

`-XX:ConcGCThreads` is a HotSpot option setting concurrent GC worker count; raising GC threads:

- Can help the collector finish faster when CPU **genuinely has spare capacity**.
- Can steal CPU from the application, worsening throughput or p99.
- Cannot fix **a container given too little real CPU** or suffering chronic throttling.

**Sensible sequence:** keep default ergonomics and measure first; then if data shows GC falling behind while CPU headroom exists, test changing **one parameter**. Never pick GC thread counts from a blind formula ignoring workload.

## 14. Pacing, Degenerated GC, Full GC: find the root cause before fixing

Practical diagnostic table:

| Observed signal | What to investigate | Next step |
| --- | --- | --- |
| Back-to-back concurrent cycles | High allocation pressure or insufficient free heap for collector idle time | Check allocation rate/live set and heap headroom |
| Pacing rises with traffic | Mutators allocate faster than GC keeps pace | Correlate request latency, CPU, and allocation rate |
| Degenerated GC appears | Concurrent cycle failed to make progress under allocation pressure | Check `-Xmx`, CPU, live set, and bursts |
| Full GC appears | Insufficient reclamation via normal paths or special trigger | Identify cause in logs; prioritize investigation |
| Low pauses yet high p99 | Possible pacing, CPU contention, locks/I/O, or scheduler | Combine request traces, JFR, and logs |
| Flat heap used yet frequent GC | Small live set with high object churn | Cut allocations per request; batching |
| Post-cycle heap climbs steadily | Retained data/cache/queue growing | Check ownership/eviction; plan heap dump |
| RSS near limit while heap used is low | Native/direct/non-heap or cgroup pressure | JCMD/NMT/OS metrics and limits |
| Frequent CPU quota throttling | Mutators and GC contending for CPU time | Increase CPU or reduce contention/workload |

### Recommended decision order

1. Verify **actual running collector/mode/version**.
2. Align **p99 spike** timelines with `gc`/`safepoint` logs and other metrics.
3. Check whether **live set/retained data** fills most of the hard heap.
4. Check whether **allocation rate bursts** exceed steady rates by multiples.
5. Check **CPU quota/throttling**: GC runs concurrently, yet is real CPU sufficient?
6. Check **heap headroom** before altering heuristic/pacing flags.
7. When testing larger heap/CPU or lower allocation, **hold everything else constant**.
8. Re-run across the same workload shape and decide by p99, errors, RSS, and GC events.

**Reflexively “increasing pacing delay” is not recommended.** Pacing can avert some GC failures while still making requests wait; relying solely on GC pause metrics hides the user-facing latency hit.

## 15. Do not turn benchmarks into unsafe experiments

When stress-testing heap/GC limits:

- Never intentionally trigger OOME on a customer-facing production service.
- Run in staging or isolated environments with RAM/CPU caps and rollback.
- Ramp load in steps with stop conditions on error rate, p99, and memory pressure.
- Do not spawn thousands of unbounded threads just for a “stress test.”
- Do not disable safety mechanisms like pacing or degenerated GC without understanding consequences and formal approval.
- When taking heap dumps, remember they can contain **sensitive data** and consume large disk space; enable only per policy.
- When running JFR/NMT/GC debug logs, measure instrumentation overhead.

### Variables to keep constant when comparing

```text
JDK vendor/build
OS/kernel/container image
Collector & mode
Heap parameters other than the tested variable
CPU quota and RAM limit
Warmup duration
Traffic shape / request mix
Input data distribution
Thread pools / queue limits
External dependencies
JFR/GC log level (matching overhead)
Run count and metric aggregation method
```

If comparing multiple JDKs or Shenandoah against another collector, design a **separate deliberate experiment** rather than drawing conclusions from two runs where JDK, heap, and load all changed together.

## 16. Case analysis: identical low GC pauses, different results due to CPU

Suppose a service runs twice:

| Attribute | Run A | Run B |
| --- | --- | --- |
| Same JDK/Shenandoah mode | Yes | Yes |
| Heap hard max | 4 GiB | 4 GiB |
| Live set | ~2 GiB | ~2 GiB |
| Burst allocation rate | 800 MiB/s | 800 MiB/s |
| CPU quota | 4 vCPU | 1 vCPU |
| GC concurrent cycles | Complete steadily | May stretch longer |
| Pacing/degenerated | Rare/none | May appear |
| Request p99 | Can meet SLO | Can worsen |

**This is a hypothetical reasoning scenario**, not benchmarked Shenandoah numbers from a specific machine.

Cutting the CPU quota leaves both collector and app with less CPU; you cannot blame all poor p99 purely on GC. Compare:

- Process CPU and quota usage.
- cgroup throttled periods/duration.
- GC cycle duration and allocation-pacing indicators.
- Request-side CPU time / blocked time / DB latency.
- Actual throughput.

A test showing **identical GC pause p99** yet **different request p99** proves GC metrics alone never represent the whole system.

## 17. Execution runbook: from preparation to PASS/FAIL verdict

### Phase A — pre-experiment

1. Record JDK version, vendor, Shenandoah mode, and actual flags.
2. Verify the collector operates via startup logs and `ShenandoahEnvironmentDemo`.
3. Lock down request SLOs and organization-approved stop conditions.
4. Pick representative data/load and the warmup → steady → burst → recovery schedule.
5. Enable GC logs/JFR/OS metrics sufficiently while avoiding excessive overhead.
6. Verify `-Xmx` **plus non-heap** stays safely below container memory limits.

### Phase B — execution

1. Warm up long enough for caches/JIT to stabilize.
2. Run steady state and record throughput, errors, and p99.
3. Step load upward; mark phase-transition timestamps.
4. Hold burst long enough to span multiple GC cycles if the workload triggers them.
5. Lower load and observe whether backlog/p99 recover.
6. Repeat runs identically to assess variance.
7. If OOMKilled/OOME or unsafe resource exhaustion occurs, **abort the test** per plan.

### Phase C — analysis

1. Align timestamps across request metrics, GC logs, JFR, and OS metrics.
2. Extract STW pauses, pacing/degenerated/full events, and heap occupancy.
3. Cross-check allocation rate/bursts and retained live data.
4. Inspect CPU quotas, throttling, and RSS/cgroup limits.
5. Classify p99 causes: GC, allocation, CPU, locks, I/O, network, DB, or combined.
6. Build an A/B table documenting **variance and environmental conditions**.

### Phase D — decision

**PASS** when all predefined criteria succeed: SLOs, error rate, throughput, memory/process safety, stability across steady and burst load, and the collector demonstrably ran in the stated mode.

**FAIL** when stop-condition failures occur or metrics miss acceptance bars: p99 breaches SLO, errors exceed cap, OOME/OOMKilled occurs, quotas are breached, or disallowed GC failures appear.

**INCONCLUSIVE** when evidence is lacking: target load was not achieved, the generator bottlenecked, logs/JFR were incomplete, test duration was too short, the JDK lacked Shenandoah, or runs were non-comparable.

**Never turn INCONCLUSIVE into PASS.** Use the honest verdict to fix the workload, monitoring, or JDK build.

## 18. Common mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Seeing `Using Shenandoah` and claiming great p99 | Workload and end-to-end latency haven't been measured | Measure request p99, errors, throughput, and GC logs |
| Following outdated docs for generational mode | Flags/modes vary across JDKs | Record JDK; use JEP 521 and build-appropriate docs |
| Assuming every JDK 25 includes Shenandoah | Builds/vendors may omit the GC | Test JVM startup and inspect flags |
| Passing `ShenandoahGCMode=generational` on old JDKs | Runtime may lack support | Use only on supporting JDK 25+ for current setups |
| Treating concurrent cycle time as STW pause | Two distinct quantities | Separate via phase/pause tags and timelines |
| Ignoring pacing | Pacing stalls Java threads without necessarily logging a long STW | Inspect collector logs and request latency |
| Ignoring degenerated/full because average is low | Tail latency can still suffer badly | Investigate causes instead of hiding spikes |
| Using `ΔheapUsed/Δt` as allocation rate | GC reclaims concurrently | Use proper allocation metrics/profiling |
| Treating heap after young GC as full-heap live set | Old objects may not have been collected | Check appropriate cycles and retention |
| Setting `-Xmx` equal to the live set | Zero headroom for allocations/GC | Provision live set + bursts + safety per data |
| Setting `-Xmx` equal to container memory limit | Ignores non-heap/native memory | Reserve RAM for the entire process |
| Treating `ActiveProcessorCount=2` as a real 2-vCPU limit | JVM flag imposes no OS throttle | Configure real CPU quotas and read cgroup stats |
| Immediately adding GC threads as heap nears max | Can starve mutators of CPU | Measure CPU and GC progress first |
| Testing only idle or steady load | Misses bursts, backlogs, and recovery | Test warmup, ramp, burst, and cooldown |
| Concluding production behavior from synthetic loops | Object shape, I/O, and concurrency differ | Test the real service under representative traffic |
| Changing heap, JDK, GC mode, and payload together | Cannot isolate which variable mattered | Use A/B tests changing one variable at a time |
| Comparing A/B runs with different achieved load | Unfair p99 comparison | Record achieved throughput and control generator |
| Summing JFR samples as exact total bytes | Sampling does not count every allocation | Use profiler weighting or true counters |
| Turning on unchecked GC debug/trace logging | Log overhead distorts workload | Enable only needed tags and use rotation |
| Failing to sync client/server clocks | Cannot align p99 spikes with GC events | Sync clocks and mark uptime/timestamps |
| Blaming high p99 solely on GC | Locks/I/O/DB/scheduler also matter | Correlate tracing/JFR/OS metrics |
| Running OOM stress tests in production | Risks service outages | Use staging with load caps and stop conditions |

## 19. Self-check exercises with answers

**Exercise 1.** A JVM runs `-XX:+UseShenandoahGC` and prints “Using Shenandoah”. Is that enough to conclude the system meets p99 under 100 ms?

**Answer:** No. That only proves the collector was selected; measure end-to-end request latency under a representative workload.

**Exercise 2.** A concurrent GC cycle lasts 220 ms, yet total pause time in the cycle is tiny. Can you report “GC paused the app for 220 ms”?

**Answer:** No. Concurrent cycles run alongside mutators; isolate STW pauses.

**Exercise 3.** Why is allocation pacing risky if you only watch an STW dashboard?

**Answer:** Pacing can stall Java threads on allocation and raise request latency without showing up as a long STW pause.

**Exercise 4.** If logs show frequent Degenerated GCs during traffic bursts, what should you inspect first?

**Answer:** Live set, allocation bursts, hard heap headroom, CPU quota/throttling, and GC's ability to keep up—before tuning collector flags.

**Exercise 5.** Is `-Xmx4g` inside a 4 GiB container memory limit completely safe?

**Answer:** No. The process also uses non-heap/native memory; the container may get OOMKilled.

**Exercise 6.** JDK 25 supports Generational Shenandoah, yet the runtime prints `ShenandoahGCMode=satb`. Is there a contradiction?

**Answer:** No. Supporting a new mode does not make it the default. To test generational, pass its flag on a supporting build and confirm the effective mode.

**Exercise 7.** A `-Xmx512m` benchmark beats `-Xmx256m`, yet the first ran on 8 CPUs and the second on 1 CPU. Can you conclude larger heap was the sole cause?

**Answer:** No. Differing CPU is a confounder. Hold CPU constant and re-measure.

**Exercise 8.** `MemoryMXBean.getHeapMemoryUsage().getUsed()` drops sharply after GC. Can you conclude the allocation rate is 0?

**Answer:** No. The app may have allocated heavily before GC reclaimed it; `heap used` is a snapshot, not cumulative allocation.

**Exercise 9.** Why warm up before measuring GC/latency?

**Answer:** Class loading, JIT compilation, and cache/connection warm-up make initial phases behave differently from steady operation.

**Exercise 10.** A 10-second test has zero Full GCs. Does that guarantee the workload survives a 30-minute burst?

**Answer:** No. Test long enough with representative traffic and live sets; no events in a short run do not prove long-term safety.

**Exercise 11.** Does `ActiveProcessorCount=2` physically restrict the process to 2 vCPUs?

**Answer:** No. It alters the CPU count the JVM **perceives** for ergonomics; real CPU quotas must be enforced by the OS/container.

**Exercise 12.** A host shows tiny GC pauses yet p99 rises during high CPU throttling. Could GC still be involved?

**Answer:** Yes. CPU-starved concurrent GC slows down and can induce pacing, though request CPU, locks, and I/O must also be inspected.

**Exercise 13.** In `ShenandoahLoadDemo`, are `burst.requestedMiB=256` exact throughput or allocation rate?

**Answer:** No. That is **total logical payload allocated** by the loop, excluding time, overhead, and JIT effects. Measuring allocation rate requires valid timed metrics/profiling.

**Exercise 14.** Why can't `jfr ObjectAllocationSample` values simply be summed for exact total allocated bytes?

**Answer:** It is sampled and captures only a subset of events. Proper weighted estimators or counters are needed.

**Exercise 15.** `heap used` stays low while RSS approaches the container limit. Why?

**Answer:** The process also uses metaspace, stacks, direct/native allocations, and OS charges. Measure process/cgroup-level memory.

**Exercise 16.** A run achieves great p99 yet has a 20% error rate because requests are rejected. Is that a PASS?

**Answer:** No. Latency, achieved throughput, and error SLOs must all pass; dropping requests can artificially make latency look good.

**Exercise 17.** If two runs use JDK 21 and JDK 25 with different GC modes, should all differences be attributed to “heap size”?

**Answer:** No. JDK, mode, and other JVM optimizations are all varying factors. Use a controlled test design.

**Exercise 18.** Should you always increase `-Xmx` whenever seeing a few “Full GC” lines?

**Answer:** Not immediately. Check triggers and memory/CPU conditions first. Unbounded live sets or tight container RAM can make raising heap backfire.

**Exercise 19.** What should you do if a JDK build omits Shenandoah?

**Answer:** Explicitly record **this collector experiment cannot be performed**; switch to a supported runtime with Shenandoah or formally revise comparison targets instead of reporting PASS.

**Exercise 20.** When should a comparison be marked INCONCLUSIVE?

**Answer:** When data is missing, logs are incomplete, traffic is non-equivalent, the load generator bottlenecked, or the runtime lacks the required collector/mode.

### Pre-conclusion checklist

- [ ] I verified the **exact JDK vendor/build**, `UseShenandoahGC`, and mode.
- [ ] I did not assume JDK 25 always defaults to generational Shenandoah.
- [ ] I defined **SLO/throughput/error criteria** before measuring.
- [ ] I collected timestamped GC logs and separated concurrent work from STW.
- [ ] I distinguished pacing, degenerated GC, Full GC, and OOME.
- [ ] I recognize good GC pauses **are insufficient** if request p99 suffers from pacing or CPU contention.
- [ ] I have live-set/retention and burst allocation-rate metrics.
- [ ] I did not use heap-used delta as allocation rate.
- [ ] I accounted for RSS/non-heap and container memory limits.
- [ ] I inspected CPU quotas/throttling rather than relying solely on `availableProcessors()`.
- [ ] I included warmup, steady, ramp, burst, and recovery phases.
- [ ] I held A/B conditions identical and varied one parameter at a time.
- [ ] I understand the limits of JFR allocation sampling.
- [ ] I avoided forcing OOM or excessive logging in production.
- [ ] I clearly distinguish PASS, FAIL, and INCONCLUSIVE verdicts.
- [ ] I can compile and run both Java 17+ examples and explain which outputs are deterministic.

## 20. Still-applicable official documentation

1. [OpenJDK JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521): finalized Generational Shenandoah in **JDK 25**, explaining motivation and mode differences.
2. [OpenJDK JEP 404 — Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): historical context of the experimental phase; **do not use old experimental activation requirements as JDK 25+ production guides**.
3. [OpenJDK — Shenandoah Wiki](https://wiki.openjdk.org/display/shenandoah/Main): terminology, measuring GC, pacing, Degenerated/Full GC, headroom decisions, and allocation pressure; check flag compatibility per version.
4. [OpenJDK — Java launcher documentation](https://github.com/openjdk/jdk/blob/master/src/java.base/share/man/java.md): `UseShenandoahGC`, `ShenandoahGCMode`, and `ShenandoahGCHeuristics` in current mainline JDK.
5. [Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-Xmx`, `-Xms`, `-Xlog`, `-XX:ActiveProcessorCount`, JFR startup, and general VM options.
6. [Java SE 25 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): MXBean information for garbage collectors.
7. [Java SE 25 — MemoryMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html) and [MemoryUsage](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryUsage.html): heap `used`, `committed`, and `max` snapshots.
8. [Java SE 25 — jcmd](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html) and [jfr](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): JVM diagnostics, JFR recording, and event inspection.
9. [Red Hat Build of OpenJDK 25 — Generational Shenandoah](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_red_hat_build_of_openjdk_25.0.1/openjdk25-features): example runtime supporting generational mode in JDK 25.

**Summary:** To prove Shenandoah meets **low-latency GC** goals, measure **request p99/p99.9 under representative load**, alongside **GC logs/JFR** (concurrent pauses, pacing, Degenerated/Full GC) and **real resource bounds** (heap headroom, allocation rate, CPU throttling, RSS/cgroup). Each test run should cover warmup–steady–burst–recovery while keeping JDK/collector mode and experiment conditions consistent. Shenandoah is enabled with `-XX:+UseShenandoahGC` when supported by the build; on JDK 25+ you can test `ShenandoahGCMode=generational` per JEP 521. **Declare PASS only when the application meets SLOs without failures and with complete measurements**, never simply because logs print “Using Shenandoah.”