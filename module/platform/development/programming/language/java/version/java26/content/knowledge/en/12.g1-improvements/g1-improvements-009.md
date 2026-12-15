# Comparing Before and After on Identical Load Instead of Assuming Fixed Gains

JDK 26 improves G1 GC throughput by reducing synchronization between application threads and background threads processing the card table. This change is implemented in **JEP 522 — G1 GC: Improve Throughput by Reducing Synchronization**. It especially benefits workloads that frequently write references between objects; published tests report gains of about 5–15% on heavy reference-update workloads. That figure is the result of specific test workloads, not a guarantee that every application will be faster by the same percentage.

The right way to evaluate is to run the same application, same data, same load, and same G1 configuration on the JDK before and after the change, then compare throughput, latency, GC cost, and memory. If you change the JDK, collector, heap, CPU limits, or input data at the same time, you will not know whether the improvement comes from JEP 522 or from another factor.

## 1. What Does JEP 522 Change?

G1 divides the heap into regions. An object in one region can hold a reference to an object in another region. When an application writes a reference field, G1 needs to record the changed heap area so it can find cross-region references during garbage collection. G1 uses a **card table** and write barriers inserted by the JVM into compiled code to track those changes.

In workloads that frequently update references, having application threads and card-table optimization threads operate on a shared structure creates synchronization overhead. The write barrier and refinement process must coordinate more often; this cost can reduce application throughput and affect latency.

JEP 522 introduces a second card table to separate application thread activity from background optimization activity:

1. Application threads write to the **active card table** without synchronizing with optimization threads.
2. G1 threads process/refine the other card table independently in the background.
3. When G1 predicts that scanning the active table may exceed the pause-time goal, the JVM atomically swaps the two tables.
4. The table that just became inactive is processed while application threads continue writing to the new active table.

Conceptual model of the two card tables:

    Application threads
             |
             v
       Active card table
             |
       atomic table swap
             |
             v
       Inactive card table ------> G1 background refinement
             |
       processed and reused

This organization reduces contention between application threads and GC threads when tracking reference updates. JDK 26 does not change Java APIs and does not require modifying application code to enable JEP 522. When G1 is selected, the improvement is built into the runtime; there is no separate flag to enable JEP 522.

## 2. What Do the Published Improvement Figures Mean?

Tests published alongside JEP 522 show:

- Workloads with heavy object reference updates can increase throughput by about **5–15%**.
- Even workloads with light reference updates saw cases improving up to about **5%**.
- Pause times can decrease slightly.
- The write barrier on x64 is described as dropping from about 50 to about 12 instructions in analyzed cases.
- The additional card table has a native memory cost of approximately 2 MB per 1 GB of heap, equivalent to about 0.2% of heap capacity according to published estimates.

These figures come from tests by the JDK development team, not guaranteed performance thresholds for your application. Results depend on CPU architecture, JDK distribution, thread count, heap, reference update rate, live set, and workload allocation behavior.

For example, a service mainly waiting on a database or processing strings with few object graph changes may not receive the same increase as a service continuously updating a large graph. An application bottlenecked by business-logic CPU, application-owned locks, or I/O may also see no noticeable difference.

Do not use the 5–15% figure as an acceptance target. Measure your own application's baseline and verify whether the difference exceeds run-to-run variance.

## 3. Choosing the Right Version Pair to Compare

To measure JEP 522's impact specifically, the basic comparison pair is:

| Component | Before change | After change |
|---|---|---|
| Runtime | JDK 25 | JDK 26 |
| Garbage collector | G1 explicitly selected | G1 explicitly selected |
| JEP 522 | Not present | Integrated |
| Application code | Same artifact | Same artifact |
| Data and load | Same dataset, same scenario | Same dataset, same scenario |

You should compile the benchmark and application into a single artifact whose bytecode is compatible with both runtimes, if the application does not require new JDK 26 APIs. For example, compile with JDK 25 or use the **--release 25** option, then run that same artifact on both JDK 25 and JDK 26. This way, the comparison focuses on runtime differences rather than changing bytecode at the same time.

### Why Must G1 Be Selected Explicitly?

In JDK 26, HotSpot normally selects G1 via ergonomics, but in very resource-constrained environments (such as a single CPU or under 1792 MB of physical RAM), the JVM may select Serial GC. If JDK 25 runs G1 while JDK 26 runs Serial, or vice versa, the results no longer isolate JEP 522.

Use **-XX:+UseG1GC** on both versions to ensure the comparison is measuring G1. Verify the actual collector using GC initialization logs or JVM flags, rather than inferring solely from omitting collector options.

JDK 27 has a separate change under **JEP 523 — Make G1 the Default Garbage Collector in All Environments**: G1 becomes the default collector in all HotSpot environments unless the application chooses another collector or the distribution lacks G1. This default change is not JEP 522. When benchmarking JDK 27, still select G1 explicitly if the goal is to compare the same collector across releases.

## 4. Holding Measurement Conditions Constant

A meaningful before/after benchmark needs to hold at least the following factors constant:

| Factor | Keep identical |
|---|---|
| Hardware | Same machine, CPU, architecture, RAM, and storage device |
| Operating system | Same version, kernel, container runtime, and system settings |
| CPU | Same CPU quota, CPU affinity, available cores, and CPU provisioning mode |
| Memory | Same container limits, -Xms, -Xmx, and relevant native memory limits |
| Collector | Same G1; do not compare G1 against Serial or Parallel |
| JVM flags | Same GC flags, pause-time goal, heap, and JIT flags; differ only in release defaults if that is the subject of study |
| Application | Same artifact, dependencies, configuration, and logging |
| Data | Same dataset, random seed, input size, and live set |
| Load | Same worker count, concurrency, request rate, and request distribution |
| Warmup | Same startup time, warmup phase, and cache conditions |

Setting a fixed heap avoids cases where one run executes with a larger heap and fewer GCs. Example:

    -Xms4g -Xmx4g -XX:+UseG1GC

You do not have to set the exact heap value shown above for every application; pick a capacity suitable for production and use that exact value for both runtimes. If production uses a container memory limit, the benchmark must also run under the same limit, and verify the JVM recognizes the resource limit accurately.

Do not add new G1 tuning flags on only one side. If **-XX:MaxGCPauseMillis**, **-XX:G1HeapRegionSize**, or other flags are needed, keep identical values and document them clearly in the report. Avoid tweaking too many variables at once, as it makes identifying the cause of performance changes difficult.

## 5. Designing Workloads That Can Expose Benefits

JEP 522 targets the overhead of tracking reference changes. Therefore, the workload must represent the volume and cadence of the application's reference writes.

Useful workloads to test include:

- Continuously updating links in a live object graph.
- Updating collections or tree/graph structures with many long-retained objects.
- Maintaining references between objects distributed across multiple G1 regions.
- Running multiple application threads concurrently updating references while G1 performs refinement.
- Having an allocation rate and live set close to the real application, so GC behaves similarly to production.

Do not just create a loop repeatedly writing to the same field and conclude that is a complete G1 benchmark. A card may already be marked dirty, and a tiny loop does not necessarily trigger enough refinement or GC activity to reflect real costs. A sufficiently large graph, many write locations, and sufficient run duration are required.

A benchmark design can start with nodes containing reference fields:

    final class Node {
        final int id;
        Node next;

        Node(int id) {
            this.id = id;
        }
    }

    // Initialize a large graph, keeping nodes alive throughout the measurement.
    Node[] nodes = createGraph(nodeCount);

    // During the measurement phase, update reference fields across many nodes.
    for (int i = 0; i < updatesPerBatch; i++) {
        int sourceIndex = nextSourceIndex();
        int targetIndex = nextTargetIndex();

        nodes[sourceIndex].next = nodes[targetIndex];
    }

This is a model illustrating a reference-update workload, not a complete benchmark. When implementing with JMH, create the graph in **@Setup(Level.Trial)**, keep the graph alive across iterations, test multiple thread counts, return/consume results to avoid dead-code elimination, and run long enough for G1 to execute background work. Add allocation churn and live/dead object ratios matching the real application.

Use two layers of measurement:

1. **Microbenchmark:** isolates reference update operations to observe trends in write barriers and throughput.
2. **Macrobenchmark:** runs the entire service with production-like data and traffic to see whether improvements impact user KPIs.

Microbenchmarks can explain mechanisms; macrobenchmarks decide whether upgrading is worthwhile for the system.

## 6. Running JMH on JDK 25 and JDK 26

JMH helps manage warmup, measurement iterations, and JVM forks. Build a single benchmark JAR and run it sequentially with each runtime.

PowerShell example, replacing the JDK paths with actual installation directories:

    $jdk25Path = 'C:\Java\jdk-25'
    $jdk26Path = 'C:\Java\jdk-26'

Run on JDK 25:

    & "$jdk25Path\bin\java.exe" -jar target\benchmarks.jar '.*ReferenceWriteBenchmark.*' -bm thrpt -f 5 -wi 5 -i 8 -w 10s -r 15s -t 8 -jvmArgsAppend "-Xms4g -Xmx4g -XX:+UseG1GC" -rf json -rff results-jdk25.json

Run the exact same benchmark on JDK 26:

    & "$jdk26Path\bin\java.exe" -jar target\benchmarks.jar '.*ReferenceWriteBenchmark.*' -bm thrpt -f 5 -wi 5 -i 8 -w 10s -r 15s -t 8 -jvmArgsAppend "-Xms4g -Xmx4g -XX:+UseG1GC" -rf json -rff results-jdk26.json

In the example:

- **-bm thrpt**: measures throughput.
- **-f 5**: runs 5 independent JVM forks.
- **-wi 5**: 5 warmup iterations.
- **-i 8**: 8 measurement iterations.
- **-w 10s**, **-r 15s**: duration of each warmup and measurement iteration.
- **-t 8**: uses 8 benchmark threads.
- **-Xms4g -Xmx4g -XX:+UseG1GC**: fixes heap and collector for both versions.

Choose durations and thread counts appropriate for the workload. You do not need to use the exact example numbers if they do not represent production. Run JDK 25 and JDK 26 alternately or within the same testing window to reduce effects from machine load and environmental drift. Do not run both benchmarks concurrently on the same machine if they contend for CPU or RAM.

If using a service benchmark, run a separate test with a fixed request rate to compare latency and error rate; then run a saturation-point test to measure maximum throughput. Do not substitute results from these two load modes for one another.

## 7. Collecting GC Logs and Supplementary Metrics

Run a separate diagnostic pass to collect GC logs:

    -Xlog:gc*,safepoint:file=gc-%p.log:time,uptime,level,tags

Use the same logging configuration for both JDK 25 and JDK 26. Including PID in the filename allows forks to write to separate files. GC logging has overhead, so keep primary benchmark runs without heavy logging and diagnostic runs with logging to explain results.

You can enable JFR in a separate pass:

    -XX:StartFlightRecording:filename=run-%p.jfr,settings=profile,dumponexit=true

Use JFR and GC logs to examine:

- Frequency and duration of young/mixed/full GCs.
- p50, p95, p99, and longest pause times.
- Concurrent GC execution time and GC CPU usage.
- Allocation rate, promotion, and live set size.
- Application stop time at safepoints.
- Heap occupancy before/after collections and native memory usage.

If you need to confirm the active collector and JVM flags, check startup logs or run **jcmd <pid> VM.flags**. Check the heap with **jcmd <pid> GC.heap_info**. Do not rely only on the command-line configuration you wrote; verify the configuration the runtime actually received.

## 8. Choosing KPIs and Calculating Percentage Change

Do not look solely at GC pause times. JEP 522 targets application throughput by reducing synchronization overhead; an application can process more requests per second even if total pause time changes very little.

Record the following metric groups:

| Group | Metrics |
|---|---|
| Throughput | Operations/second, requests/second, completed tasks |
| Latency | p50, p95, p99, max latency |
| Stability | Error rate, timeouts, queue depth, run-to-run variance |
| CPU | CPU utilization, CPU time per request, GC CPU usage |
| GC | Collection count, total pause time, longest pause, concurrent phase duration |
| Memory | Heap occupancy, live set, allocation rate, promotion, RSS/native memory |

Calculate throughput percentage change:

    throughputGain =
        (throughputJdk26 / throughputJdk25 - 1) * 100%

Calculate p99 latency percentage change:

    p99Change =
        (p99Jdk26 / p99Jdk25 - 1) * 100%

For example, if JDK 25 reaches 20,000 requests/s and JDK 26 reaches 21,000 requests/s, throughput increases by 5%. If p99 drops from 80 ms to 76 ms, p99 decreases by 5%. These are purely calculation examples, not standard results of JEP 522.

Take the median or distribution across multiple forks, rather than picking the best run. If the difference between JDK 25 and JDK 26 is smaller than the natural variance of the measurement, increase duration, run count, or improve benchmark conditions before drawing conclusions.

## 9. Distinguishing JEP 522 from Other G1 Changes

JDK 26 has several other GC changes beyond JEP 522. If your workload uses special object types or enters severe heap exhaustion, those changes can affect before/after results.

| Change | Impact | How to separate from JEP 522 measurement |
|---|---|---|
| JEP 522 — reduce card-table synchronization | Reduces reference-update tracking overhead, aimed at throughput | Compare the same G1 on JDK 25 and 26 with the same reference-heavy workload |
| Eager reclamation of humongous objects with references (JDK-8048180) | Can eagerly reclaim unreachable humongous objects at a GC pause without waiting for whole-heap concurrent marking | If the workload uses objects larger than half a G1 region, separately measure count, reclamation timing, and heap occupancy |
| G1 supports **UseGCOverheadLimit** | May throw OutOfMemoryError when GC overhead and free heap exceed configured thresholds over consecutive collections | Keep flags and heap conditions identical; test near-heap-exhaustion scenarios separately |

In particular, if the workload creates many humongous objects containing references, do not lump heap-occupancy reductions from eager reclamation into conclusions about JEP 522 throughput. Explicitly note whether the workload has large objects and monitor heap after GC.

## 10. Interpreting Results

| Observed result | Interpretation |
|---|---|
| Throughput increases, latency stable or lower | Consistent with JEP 522's goal; also check CPU and memory to confirm cost was not shifted elsewhere |
| Throughput nearly unchanged | The workload may not be bottlenecked by reference-update synchronization; this is not proof G1 was not improved |
| Throughput rises but p99 worsens | Queueing, GC pause outliers, or CPU saturation may be occurring; inspect latency distribution and offered load rate |
| Pauses decrease but throughput is unchanged | GC pauses are not the workload's main bottleneck, or the improvement is not enough to impact total processing time |
| Heap/RSS increases | Check native memory, additional card table, heap sizing, and live set; do not look only at heap used |
| JDK 26 is faster but JDK 27 is slower | Check JEP 523 and actual collector, compact object headers, JDK updates, flags, and other runtime changes before blaming G1 |

A result with no throughput gain is still valuable: it tells you the workload does not significantly exercise this optimization. Do not alter object graph structures just to force benchmark gains if that change makes the application more complex or consumes more memory.

## 11. Mistakes That Invalidate Comparisons

- Comparing JDK 25 running Serial against JDK 26 running G1 and attributing the entire difference to JEP 522.
- Changing heap, CPU quota, thread count, or pause-time goal between runs.
- Using different datasets or changing the random seed.
- Measuring once and picking the best run.
- Running before/after benchmarks simultaneously on the same machine, causing both JVMs to contend for resources.
- Measuring only a very short loop without warmup or without generating sufficient GC activity.
- Measuring only GC pauses without measuring application throughput and latency.
- Enabling GC logging/JFR on one side but not the other.
- Using a workload that only allocates objects without reference updates, then concluding JEP 522 has no effect.
- Changing multiple GC flags simultaneously without saving the actual runtime configuration.

## 12. Recommended Practical Workflow

1. Choose a production workload with significant reference updates and capture traffic traces/datasets.
2. Build a shared benchmark artifact for JDK 25 and JDK 26.
3. Explicitly select G1 on both runtimes; keep heap, CPU, and JVM flags identical.
4. Confirm the actual collector and flags using startup logs or **jcmd**.
5. Run JMH with multiple forks or service load with identical concurrency and request rates.
6. Collect throughput, latency, CPU, GC pauses, concurrent phases, allocation, and memory.
7. Run a diagnostic pass with GC logs/JFR to explain differences.
8. Compute medians and variance; verify the difference exceeds noise.
9. If the workload has humongous objects, separate eager reclamation effects from JEP 522.
10. Repeat on JDK 27 if that is the target runtime; check JEP 523 and other release changes.
11. Only report conclusions when clearly stating JDK build, collector, machine, heap, workload, load, and flags.

## 13. Checklist Before Claiming G1 Is Faster

- [ ] Same application and benchmark artifact.
- [ ] Same data, seed, live set, and workload.
- [ ] Same hardware, CPU quota, RAM, and environment.
- [ ] Same G1 collector on both sides.
- [ ] Same **-Xms**, **-Xmx**, and relevant GC/JIT flags.
- [ ] Verified actual collector and JVM flags.
- [ ] Warmup, multiple forks, and multiple measurements included.
- [ ] Measured throughput alongside p50/p95/p99 latency.
- [ ] GC logs/JFR available to explain results.
- [ ] Checked allocation, live set, native memory, and humongous objects.
- [ ] Separated JEP 522 from JDK 27's default collector change.
- [ ] Conclusions based on median and variance, not promoted percentage figures.

JEP 522 is a runtime improvement integrated into G1 in JDK 26, not a preview or incubator feature, and requires no separate flag to enable. Actual gains can only be determined by measuring on your own workload. Treat the published 5–15% figures as reference data for forming a hypothesis, then use controlled before/after benchmarks to verify.

## Official References

- [JEP 522 — G1 GC: Improve Throughput by Reducing Synchronization](https://openjdk.org/jeps/522): goals, two-card-table design, and experimental results.
- [Oracle — Significant Changes in JDK 26 Release](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html): confirms G1 throughput improved by reducing synchronization between application threads and GC threads.
- [Inside Java — Performance Improvements in JDK 26](https://inside.java/2026/06/09/jdk-26-performance-improvements/): explains active/inactive card tables, atomic swap operation, throughput figures, and memory cost.
- [Oracle — Consolidated JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html): other G1 changes in JDK 26, including eager reclamation of humongous objects and GC overhead limit support.
- [JEP 523 — Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523): default collector change from JDK 27.
- [Inside Java — JDK 27: Default G1 in All Environments](https://inside.java/2026/07/20/quality-heads-up/): conditions for default G1 before JDK 27 and recommendation to benchmark collectors in constrained environments.
- [Oracle — Introduction to Garbage Collection Tuning](https://docs.oracle.com/en/java/javase/26/gctuning/introduction-garbage-collection-tuning.html): approach to choosing collectors, heap, and measuring performance.
- [OpenJDK JMH](https://github.com/openjdk/jmh): JVM benchmarking tool with warmup, forks, and measurement iterations.

Results and descriptions in this article are verified against current JDK 26/27 documentation as of 27-11-2026. JEP 522 is an integrated change in G1; throughput percentages are reference experimental results, not guarantees for every application.
