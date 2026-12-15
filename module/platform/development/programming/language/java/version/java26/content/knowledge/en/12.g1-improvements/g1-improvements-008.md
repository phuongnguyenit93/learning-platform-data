# Correlating GC Logs, CPU, and Pause Times

GC logs tell us when the JVM collects memory, which collection type occurs, how the heap changes, and how long the application is paused. However, pause time does not reflect the full cost of G1. G1 performs significant work concurrently with the application, so an application with short pauses can still consume considerable CPU for GC and reduce the CPU left for business processing.

Java 26 improves G1 via JEP 522 by reducing synchronization between application threads and GC refinement threads. In the same release, HotSpot adds more complete GC CPU time accounting via `-Xlog:cpu` and `MemoryMXBean.getTotalGcCpuTime()`. To evaluate effectiveness properly, place three sets of data side by side: **GC logs and phases**, **GC CPU versus process CPU**, and **pause times that the application actually has to wait through**.

## Learning Objectives

After this lesson, you will be able to:

- Explain how JEP 522 changes G1's card table and write barrier.
- Distinguish GC cycle duration, stop-the-world pause, GC CPU time, and request processing time.
- Enable appropriate unified GC logging on JDK 26/27 and read `Pause`, `gc,cpu`, heap summary, and phase summary lines.
- Use `-Xlog:cpu` or `MemoryMXBean.getTotalGcCpuTime()` to estimate the CPU share consumed by GC.
- Use JFR to compute total pauses and locate phases causing long stops.
- Recognize cases of short pauses with high GC CPU, long pauses due to GC phases or environment, and Full GCs due to insufficient reclamation capacity.
- Compare JDK 25, 26, and 27 without mistaking CPU accounting changes for actual performance changes.

## 1. Notable G1 Improvements in Java 26 and Current Status

### JEP 522 — Reducing Synchronization in G1

G1 divides the heap into regions and uses remembered sets to know which other regions hold references pointing into a region being collected. When the application modifies an object reference, a write barrier inserted into machine code marks the corresponding card in the card table. GC refinement threads process these cards while the application continues running, classifying references and updating remembered sets to reduce work needed in the next pause.

In the design prior to JEP 522, application threads and refinement threads could concurrently update or clear a card's state. To avoid losing reference marks, the write barrier had to perform fine-grained memory synchronization. It also had to store card locations in refinement buffers for GC threads to process later. This code made the write barrier large and CPU-intensive, especially in applications that frequently change references between objects.

JEP 522 introduces **two card tables**:

1. Application threads write cards into the application's active table.
2. Refinement threads process the other table, independent of the application writing its own table.
3. When heuristics predict that unprocessed cards may exceed the work budget fitting the pause-time goal, G1 atomically swaps the two tables.
4. The application continues writing to the new table; refinement threads scan the newly handed-over table.

This design eliminates most fine-grained synchronization in the write barrier and removes the need for refinement buffers to store individual card locations. The write barrier is shorter, interferes less with JIT optimizations, and refinement work is easier to scan sequentially across memory areas.

**Conceptual diagram:**

```text
Before JEP 522
Application threads ──┐
                      ├── single card table + fine-grained sync
Refinement threads ───┘    + refinement buffers

From JDK 26
Application threads ─────> Application card table
                                  │
                         atomic table swap
                                  │
Refinement threads ──────> Refinement card table
```

According to results published in the JEP and articles from the G1 development team, throughput increases by about 5–15% on heavy reference-update workloads; some light reference-update workloads can also gain up to about 5%. Pause times typically stay the same or decrease slightly. In return, the additional card table incurs a native memory cost of approximately 0.2% of heap capacity, about 2 MB per 1 GB of heap; part of the cost may be offset by removing refinement buffers and reducing auxiliary remembered-set structures.

These numbers are benchmark results on specific workloads, not guarantees that every application will be faster by the same percentage. JEP 522 is a finalized change in JDK 26, not a preview, requires no flag to enable, and remains G1's foundation in JDK 27.

### Adjusting G1's GC CPU Target

JDK 26 changes G1's default `-XX:GCTimeRatio` from `12` to `24`:

| JDK | Default value | Target ratio by formula `1 / (1 + GCTimeRatio)` |
|---|---:|---:|
| JDK 25 | 12 | About 7.7%, often rounded to 8% |
| JDK 26 and JDK 27 | 24 | 4% |

This is the target used by G1's heap management heuristics to balance CPU spent on GC with CPU spent on the application. When GC consumes a higher CPU ratio than the target over a period, G1 can expand the heap to reduce collection frequency or cost; when GC activity is low, G1 can shrink the heap. This is **not a hard limit** guaranteeing GC always consumes at most 4% CPU. If `-Xmx` or container memory limits prevent heap expansion, G1 cannot use additional heap to meet the target.

When comparing JDK 25 with JDK 26, note this default change. If you want to isolate JEP 522's impact, run a controlled measurement with the same `-XX:GCTimeRatio` and identical heap limits on both JDKs; then run another measurement with defaults to reflect real deployment behavior.

### Additional Relevant Changes in JDK 27

JDK 27 retains the JEP 522 improvement and has two changes worth knowing when comparing logs in current environments:

- Through JEP 523, G1 becomes the default collector in all HotSpot environments if no collector is specified. JDK 26 may choose Serial GC in very constrained environments; JDK 27 chooses G1 even in small containers or single-CPU machines. Serial GC can still be chosen explicitly with `-XX:+UseSerialGC`.
- G1's default `-XX:MinHeapFreeRatio` and `-XX:MaxHeapFreeRatio` changed from `40`/`70` to `0`/`100`, so heap shrinking/growing heuristics do not conflict with GC CPU-based heap sizing. If an application sets these flags explicitly, the application's values are preserved.

Therefore, before analyzing performance, verify the actual collector in logs. Do not assume the same application automatically uses the same collector when running JDK 25, 26, and 27 on containers with varying CPU/RAM configurations.

## 2. Four Types of Time Not to Conflate

| Metric | What does it measure? | Where to read it? |
|---|---|---|
| GC cycle elapsed time | Time from when a GC cycle begins until it ends; may include multiple concurrent phases and multiple pauses | Cycle/phase lines in GC logs |
| Stop-the-world pause time | Duration during which application threads are stopped for the JVM to perform a GC operation at a safepoint | `Pause ...` lines in GC logs; JFR `jdk.GCPhasePause` |
| GC CPU time | Total CPU time consumed by GC threads/work; multiple threads can accumulate CPU time in parallel | JDK 26 `-Xlog:cpu`, `MemoryMXBean.getTotalGcCpuTime()` |
| Request/operation latency | Time users or business tasks wait to complete | APM, application metrics, load tests, or tracing |

G1 performs concurrent marking and remembered-set refinement while the application continues running. Those phases can consume CPU without stopping the application for their entirety. Thus:

- Short pauses do not prove GC is cheap in CPU.
- GC CPU time exceeding pause time is normal when a collector runs in parallel or concurrently.
- A long GC cycle does not mean the application was stopped for the entire cycle.
- Request latency does not equal a single pause. A long request may be interrupted by several short pauses and is also affected by CPU contention, locks, I/O, or network.

When evaluating impact on an application, observe the longest individual pause, pause percentiles, total pause over the measurement interval, and p95/p99 request latency.

## 3. Enabling Unified GC Logging on JDK 26/27

Current JDKs use Unified Logging with `-Xlog`. A diagnostic configuration can start as follows:

```bash
java \
  -Xms4g -Xmx4g \
  -Xlog:gc*=info,gc+phases=debug,gc+cpu=info,cpu=info,safepoint=info:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

Meaning of key parts:

- `gc*=info`: logs GC messages at info level, including collection type, cause, heap before/after, and major phases.
- `gc+phases=debug`: logs detailed timing of phases such as `Merge Heap Roots`, `Scan Heap Roots`, `Object Copy`, and `Reference Processing`.
- `gc+cpu=info`: logs User/Sys/Real time associated with GC pauses.
- `cpu=info`: on JDK 26, prints the process and GC CPU summary table when the JVM exits.
- `safepoint=info`: helps correlate timing and activities bringing threads to safepoints.
- `filecount=5,filesize=20M`: rotates logs to cap file size.

`-Xms4g -Xmx4g` is only an illustrative configuration for a fixed-heap measurement; do not copy these values if workload or container limits differ. In production, consider log rotation and disk capacity. Start at `info` level, then enable `debug` phases only for targeted diagnostics because verbose logs increase I/O and write volume.

If you only want to check the selected collector, run:

```bash
java -Xlog:gc+init=info -version
```

Check the GC initialization line and early application log lines to verify you are observing G1. When needing more log tags, run `java -Xlog:help` on the target JDK itself to inspect supported tags and syntax.

Do not use legacy GC logging flags such as `-XX:+PrintGCDetails`, `-XX:+PrintGCDateStamps`, or `-Xloggc`; use Unified Logging. Writing `-Xlog:gc*` is the current syntax for collecting detailed GC logs.

## 4. Reading a Pause Line and Its Corresponding CPU Line

The condensed example below is an illustrative log:

```text
[120.000s][info][gc] GC(42) Pause Young (Normal) (G1 Evacuation Pause) 1G->600M(4G) 18.2ms
[120.000s][info][gc,cpu] GC(42) User=0.12s Sys=0.01s Real=0.02s
```

Reading the first line:

- `GC(42)` is the identifier for matching lines belonging to the same collection.
- `Pause Young` is a young-region collection pause; `G1 Evacuation Pause` describes the evacuation operation.
- `1G->600M` is used heap before and after the pause.
- `(4G)` is the heap capacity at that time, not necessarily `-Xmx` in all configurations.
- `18.2ms` is wall-clock pause duration.

Reading the second line:

- `User=0.12s` is CPU time spent in user mode during the pause.
- `Sys=0.01s` is CPU time in system mode.
- `Real=0.02s` is real elapsed wall-clock time.

User + Sys is approximately 0.13 CPU seconds while wall-clock time is only 0.02 seconds. That corresponds to an average of about 6.5 CPU cores working during this pause. CPU time is summed across threads; therefore total CPU time can exceed real time. It does not mean the application stopped for 130 ms. The application stopped for about 20 ms per the pause line.

If `Real` is much larger than `User + Sys`, the JVM may not have been allocated enough CPU or was delayed by the OS, hypervisor, container quota, page faults, or I/O. If `Sys` is unusually high, check kernel activity, OS memory allocation/reclamation, Transparent Huge Pages, and log-writing I/O. Correlate simultaneously with CPU throttling and host load before blaming G1.

## 5. Reading JDK 26's CPU Summary Table

JDK 26 adds `-Xlog:cpu`, printing a summary table when the JVM exits. Example excerpt from the JDK 26 Release Notes:

```text
[info][cpu] === CPU time Statistics =============================================
[info][cpu] Process
[info][cpu]   Total                 410.2789  100.00  6.5
[info][cpu]   Garbage Collection    124.8134   30.42  2.0
[info][cpu]     GC Threads          124.5082   30.35  2.0
[info][cpu]     VM Thread             0.3052    0.07  0.0
[info][cpu] =====================================================================
```

The columns are CPU seconds, percentage of process CPU time, and average CPU cores used, respectively. In the example:

- The process consumed about 410.3 CPU seconds, averaging 6.5 cores over the measurement period.
- GC accounted for about 124.8 CPU seconds, or 30.42% of total process CPU time.
- GC Threads accounted for most of the GC cost; VM Thread had a smaller share.

The 30.42% figure is the share of process CPU time, not 30.42% wall-clock pause and not 30.42% of total host CPU. A process can use multiple cores concurrently, so process CPU seconds can exceed wall-clock seconds.

JDK 26 improves GC CPU accounting across the entire collector. This includes CPU time during pauses, concurrent work such as marking/refinement, and related work such as string deduplication. Therefore, total GC CPU in JDK 26 may appear higher than measurements from older tools or previous JDKs that did not fully count concurrent work. Do not automatically conclude JDK 26 is slower just because the new GC CPU figure is higher; compare using the same measurement method and correlate with throughput, latency, heap, and pauses.

## 6. Measuring GC CPU in an Application with MemoryMXBean

Java 26 adds `MemoryMXBean.getTotalGcCpuTime()`, returning total CPU nanoseconds accounted for GC. You can take a delta before and after a workload interval and compare it against process CPU time:

```java
import com.sun.management.OperatingSystemMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;

public class GcCpuMeasurement {
    public static void main(String[] args) {
        MemoryMXBean memoryBean = ManagementFactory.getMemoryMXBean();
        OperatingSystemMXBean osBean = ManagementFactory.getPlatformMXBean(
                OperatingSystemMXBean.class);

        if (osBean == null) {
            throw new IllegalStateException(
                    "Process CPU time is not supported on this runtime");
        }

        // Run warm-up first, then measure a sufficiently long workload interval.
        runWorkload();

        long gcStart = memoryBean.getTotalGcCpuTime();
        long processStart = osBean.getProcessCpuTime();
        long wallStart = System.nanoTime();

        runMeasuredWorkload();

        long wallElapsed = System.nanoTime() - wallStart;
        long processElapsed = osBean.getProcessCpuTime() - processStart;
        long gcElapsed = memoryBean.getTotalGcCpuTime() - gcStart;

        if (gcStart < 0 || processStart < 0
                || gcElapsed < 0 || processElapsed <= 0 || wallElapsed <= 0) {
            throw new IllegalStateException("Insufficient CPU time data to compute");
        }

        double gcCpuShare = 100.0 * gcElapsed / processElapsed;
        double gcCoresAverage = (double) gcElapsed / wallElapsed;

        System.out.printf("GC / process CPU: %.2f%%%n", gcCpuShare);
        System.out.printf("Average CPU cores used by GC: %.2f%n", gcCoresAverage);
    }

    private static void runWorkload() {
        // Replace with real workload; do not use System.gc() to generate measurements.
    }

    private static void runMeasuredWorkload() {
        // Run long enough and with data representative of the application.
    }
}
```

`getTotalGcCpuTime()` returns approximate accumulated nanoseconds and may include GC overhead, so the value can sometimes exceed 0 even if no collection pause has occurred. The API returns `-1` if the runtime does not support it or data is unavailable. In HotSpot, the measurement includes GC components such as driver threads, worker threads, VM operations, and string deduplication if enabled. `OperatingSystemMXBean.getProcessCpuTime()` belongs to package `com.sun.management` in module `jdk.management`; for applications using the module path, declare `requires jdk.management;` if needed.

The two ratios in the example answer two different questions:

- `gcElapsed / processElapsed`: percentage of process CPU time accounted for GC.
- `gcElapsed / wallElapsed`: average number of cores consumed by GC during the measurement interval.

Measuring too short an interval is easily skewed by startup, JIT warm-up, and OS timer resolution. Warm up, measure across multiple sufficiently long iterations, use the same workload, and do not call `System.gc()` to force GC because that alters the very behavior you want to observe.

## 7. Measuring Total Pauses with JFR

GC logs are suitable for reading causes and phases. Java Flight Recorder (JFR) adds event data with timestamps and durations to calculate total application stop time. Oracle recommends using the `jdk.GCPhasePause` event to compute:

- Total pauses across the entire recording.
- Maximum pause.
- Average pause and distribution by GC ID or pause type.
- Ratio of total pause over wall-clock duration of the measurement interval.

Start the application with a profiling recording:

```bash
java \
  -XX:StartFlightRecording:filename=gc-profile.jfr,settings=profile,dumponexit=true \
  -jar app.jar
```

After the JVM exits, print the pause events:

```bash
jfr print --events jdk.GCPhasePause gc-profile.jfr
```

You can open the file in JDK Mission Control to view GC pause graphs, sum of pauses, allocation pressure, and related events. Do not enable Heap Statistics in regular latency benchmark recordings: that option can trigger old GCs at the start and end of the recording, altering the very pauses being measured. For performance profiling, use the standard profile recording first, and only enable heap statistics data when investigating memory leaks or live set.

Sum of pauses is a good metric for how much an application is stopped by GC. However, it does not measure concurrent GC CPU. Place JFR results next to `-Xlog:cpu` or `getTotalGcCpuTime()` so background costs are not overlooked.

## 8. Correlating Heap, Phases, and CPU to Find Causes

When a pause spike occurs, group lines sharing the same GC ID and inspect metrics in order:

1. **Collection type and cause:** `Pause Young`, `Pause Mixed`, `Pause Remark`, `Pause Cleanup`, or `Pause Full`; check causes such as allocation failure or explicit GC.
2. **Heap before/after:** usage before and after collection, heap capacity, Eden/Survivor/Old regions, and Humongous regions.
3. **Time-consuming phases:** `Merge Heap Roots`, `Scan Heap Roots`, `Object Copy`, `Reference Processing`, `Other`, or marking phases.
4. **CPU during pause:** User, Sys, and Real to know whether the pause consumed CPU or was delayed by the environment.
5. **Total GC CPU:** compared against process CPU to see how much resource concurrent GC uses outside pauses.
6. **Business impact:** throughput, request p95/p99, error rate, and CPU throttling in the same time window.

Common symptoms:

| Symptom | Interpretation | Investigation direction |
|---|---|---|
| Short pauses, high GC CPU share | Significant GC work runs concurrently; pauses do not represent total cost | Check concurrent marking/refinement, allocation rate, heap headroom, and CPU quota |
| Long pauses, high GC CPU, large `Object Copy` | Many live objects must be moved in the collection set | Inspect live set, young generation size, survivor/promotion, and survival rate |
| `Merge Heap Roots` or `Scan Heap Roots` takes significant time | Heavy remembered-set/card-scan work | Enable `gc+phases=debug`, check pending/scanned cards and reference graph characteristics |
| Prolonged `Reference Processing` | Many soft/weak/phantom references or costly reference handling | Inspect application's Reference API usage and number of references processed |
| Pause Real much longer than User + Sys | JVM waited for CPU or was delayed by the OS | Check CPU throttling, host oversubscription, page faults, THP, and I/O |
| Many small pauses close together | High GC frequency; total interruption can be large even with short individual pauses | Compute sum of pauses, allocation rate, heap size, and inter-pause intervals |
| Repeated `Pause Full`, heap still high after GC | Large live set, insufficient heap headroom, marking falling behind, or memory leak | Check old occupancy, evacuation failure, humongous regions, `System.gc()`, and retained objects |
| High process CPU but low GC CPU, low pauses | CPU dominated by application, JIT, or other work | Use JFR/CPU profiler to find hot methods, locks, and I/O |

G1 can execute several phases concurrently while the application runs. Do not sum durations of all concurrent phases and call that pause time. Use `Pause` lines or `jdk.GCPhasePause` to calculate stop time; use CPU accounting to calculate CPU cost.

### Example: Low Pauses Do Not Mean Free GC

Suppose over a 60-second run, logs and CPU accounting show:

| Metric | Illustrative value |
|---|---:|
| Total GC pause | 0.8 seconds |
| Max pause | 24 ms |
| GC CPU time | 18 seconds |
| Process CPU time | 50 seconds |
| GC CPU share | 36% |

The application was only stopped for a total of about 0.8 seconds, yet GC used 18 CPU seconds out of the process's 50 CPU seconds. Most GC work occurred outside pauses. If the server is CPU-constrained, that concurrent work can directly contend with request threads and degrade throughput or request latency even when pause dashboards look clean.

### Example: Long Pauses Without Heavy G1 CPU Usage

If a pause reports `Real=250ms` while `User=35ms` and `Sys=5ms`, the roughly 210ms gap may be CPU scheduling wait time or an OS delay. Inspect host/container metrics and safepoint logs. Do not simply expand the heap or switch collectors before determining where that time was actually spent.

## 9. Using Phase Logs to Isolate G1 Issues

When pauses are long, `-Xlog:gc+phases=debug` helps identify the specific piece of work. Key phases to know:

- `Merge Heap Roots`: merges remembered sets to prepare scanning references entering the collection set.
- `Scan Heap Roots`: scans cards and roots to find references to objects to be evacuated.
- `Object Copy`: copies live objects out of collected regions and updates references.
- `Reference Processing`: processes `java.lang.ref.Reference` by reference type and corresponding policy.
- `Concurrent Mark`: marks live objects in the old generation; most of this work runs concurrently with the application, though Remark/Cleanup pauses finish and update metadata.

If `Merge Heap Roots` and `Scan Heap Roots` dominate pauses, inspect `gc+ergo+cset=debug` and phase logs to understand collection sets, predicted times, pending cards, and scanned cards. The Oracle G1 tuning guide suggests reviewing region size and remembered-set granularity when these two phases account for a very high share; changing those flags carries trade-offs in copied object volume and native memory, so test only with evidence from logs.

If `Object Copy` consumes significant time, check the volume of live objects in the collection set and young generation sizing. If `Reference Processing` takes long, check creation and retention of `SoftReference`, `WeakReference`, or `PhantomReference`. If a pause is a Full GC, look for its preceding trigger: evacuation failure, allocation failure, humongous allocation, explicit `System.gc()`, or heap too small for the live set.

## 10. Evaluating JEP 522 Effectiveness with Controlled Measurements

To compare JDK 25 with JDK 26/27, do not compare a single pause line alone. Run the same workload and record conditions:

- Identical hardware or identical container CPU/RAM limits.
- Identical application, dependencies, input data, and concurrency.
- Identical explicitly selected collector; for G1 tests, use `-XX:+UseG1GC` to prevent JDK 25 from selecting Serial in small environments.
- Identical heap size, `-Xms`, `-Xmx`, and other tuning flags in the isolated test.
- Warm up JIT before capturing data; measure multiple times and compare distributions rather than a single run.
- Record throughput, request p95/p99, GC CPU share, average GC cores, total pause, pause p99/max, GC count, and heap after GC.

Two comparison groups should be run:

1. **Controlled comparison:** fix `GCTimeRatio`, heap, collector, and other flags across JDKs to minimize default-change effects when evaluating JEP 522.
2. **Default configuration comparison:** run JDK 26/27 with their respective defaults to observe actual upgrade results, including the GC CPU target change and G1 becoming the default collector in all environments in JDK 27.

JDK 26 performs more complete GC CPU accounting than previous JDKs. Thus, if GC CPU share rises after upgrading while pauses and throughput do not degrade, check whether the new measurement simply counts additional concurrent GC work. Do not treat CPU metrics from JDK 25 and JDK 26 as completely identical measurements if accounting differs.

JEP 522 targets reducing G1 overhead, especially on workloads that update many object references. A benchmark creating many primitive arrays or a workload without heavy reference writes may not clearly show benefits. Choose workloads representative of real application behavior, especially operations updating object graphs, collections, caches, and reference-rich data structures.

## 11. Tuning G1 After Identifying Root Causes

Prefer keeping G1 default settings, then change parameters only when logs and benchmarks point to a specific problem. Key principles:

- `-XX:MaxGCPauseMillis` is an advisory goal, not an SLA or a guarantee that every pause stays below that value.
- If throughput matters more than pauses, you can relax the pause-time goal or provide more heap headroom; in return, pauses may be longer.
- Avoid fixing the young generation using `-Xmn`, `-XX:NewRatio`, or equivalent settings when you want G1 to auto-tune for the pause-time goal. Fixing the young generation can disable G1's pause control.
- Do not disable concurrent refinement just because GC CPU is high. Disabling refinement can shift substantial work into pauses and sharply raise latency.
- When GC CPU share is high, check allocation rate, heap headroom, and live set before increasing GC threads or switching collectors.
- When Full GC occurs, check its cause and heap after GC. If heap after GC remains nearly full, address live set, leaks, or heap limits instead of merely tweaking the pause-time goal.
- In containers, verify the JVM sees the correct CPU quota and memory limit. A GC thread pool too large for allocated CPU can cause contention even when the host has spare total CPU.

Do not copy flags from old articles or from other collectors. Use the G1 tuning documentation for the deployed JDK and verify effective values with `java -XX:+PrintFlagsFinal -version` or corresponding startup logs when needed.

## 12. Practice Exercise

A Java service processes many object references in a cache. After upgrading from JDK 25 to JDK 26, dashboards show total pauses nearly unchanged while process CPU increased. The team needs to determine whether this change comes from JEP 522, the new CPU measurement method, or the workload.

**Tasks:**

1. Run the application on JDK 26 with G1 and enable GC logs including `gc*=info`, `gc+phases=debug`, `gc+cpu=info`, `cpu=info`, and `safepoint=info`.
2. Record `Pause Young`, `Pause Mixed`, `Pause Remark`, `Pause Cleanup`, and `Pause Full` lines; calculate total pause and max pause.
3. Read `User`, `Sys`, and `Real` for several pauses; explain why `User + Sys` can exceed `Real`.
4. Read the `-Xlog:cpu` table at process exit; compute GC CPU percentage of process CPU and average GC cores.
5. Use `MemoryMXBean.getTotalGcCpuTime()` and `OperatingSystemMXBean.getProcessCpuTime()` to measure CPU deltas over a sufficiently long workload interval.
6. Capture a JFR recording and use `jfr print --events jdk.GCPhasePause` to confirm total pauses independently of GC logs.
7. Repeat on JDK 25 and JDK 27 with the same collector, heap, and workload; note the `GCTimeRatio` default difference and JDK 27 using G1 as default in all environments.
8. Explain why more complete GC CPU time accounting in JDK 26 can increase compared to JDK 25 measurements even when pauses are unchanged.
9. Propose changes only when phase logs, CPU metrics, and request latency point together to a concrete cause.

**Expected outcomes:**

- Learners can distinguish GC cycles, stop-the-world pauses, GC CPU time, and request latency.
- Can compute total pause, max pause, GC CPU share, and average GC cores.
- Recognize that concurrent GC work can produce high GC CPU while pauses remain low.
- Know how to use `gc+phases=debug` to find pause-causing phases and `gc+cpu` to analyze User/Sys/Real.
- Can explain how JEP 522 reduces synchronization via two card tables and understand benchmark gains are not guaranteed for every workload.
- Compare JDK 25/26/27 under controlled conditions without mistaking CPU accounting changes for performance regressions.

## References

- [JEP 522: G1 GC: Improve Throughput by Reducing Synchronization](https://openjdk.org/jeps/522): two-card-table design and G1 synchronization-reduction goals in JDK 26.
- [New Write Barriers for G1 — Thomas Schatzl](https://tschatzl.github.io/2025/02/21/new-write-barriers.html): explains card marking, write barriers, refinement, and throughput/pause/native memory impact.
- [JDK 26 G1/Parallel/Serial GC changes — Thomas Schatzl](https://tschatzl.github.io/2026/02/26/jdk26-g1-serial-parallel-gc-changes.html): GC changes in JDK 26, including GC CPU accounting, G1 CPU target, and JEP 522.
- [JDK 26 Release Notes — New CPU Time Logging](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): format of the `-Xlog:cpu` table printed on JVM exit.
- [MemoryMXBean — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryMXBean.html): contract and limitations of `getTotalGcCpuTime()`.
- [Garbage-First Garbage Collector Tuning — Java SE 26](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html): diagnosing Full GC, phase timing, User/Sys/Real, throughput, and heap sizing.
- [Troubleshoot Performance Issues Using Flight Recorder — Java SE 26](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshoot-performance-issues-using-jfr.html): analyzing GC pauses, sum of pauses, and allocation pressure with JFR.
- [JDK 27 G1/Parallel/Serial GC changes — Thomas Schatzl](https://tschatzl.github.io/2026/08/10/jdk27-g1-serial-parallel-gc-changes.html): G1 updates in JDK 27.
- [JEP 523: Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523): default collector change from JDK 27.
- [Garbage-First Garbage Collector Tuning — Java SE 27](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html): confirms G1 defaults, `GCTimeRatio=24`, and current tuning recommendations.
