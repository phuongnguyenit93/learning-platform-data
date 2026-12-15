# Comparing ZGC and G1 Under the Same Workload

No garbage collector is the fastest for every application. G1 generally targets a balance between throughput and relatively consistent pauses; Generational ZGC prioritizes very short pauses by executing most collection work concurrently with application threads. To know which collector fits, you must run **the exact same workload on the same JDK, same heap, and same machine resources**, then measure latency, throughput, CPU, and memory together.

A fair comparison must keep data, request send rate, allocation rate, live set, shared JVM flags, warmup, and measurement duration identical. Change only the collector in the baseline run. Once you have a baseline, you can conduct a separate tuning pass for each collector against the same SLA goal and same resource budget.

## 1. Status of G1 and Generational ZGC on Current JDKs

G1 and ZGC are both production collectors in HotSpot. G1 is the default collector; ZGC is enabled explicitly when an application needs to prioritize very low latency.

| Collector | How to Enable on JDK 27 | Key Characteristics |
| --- | --- | --- |
| G1 | Default or `-XX:+UseG1GC` | Generational, incremental, parallel, mostly concurrent; still has stop-the-world pauses to evacuate and reclaim regions |
| Generational ZGC | `-XX:+UseZGC` | Generational collection; most heavy work runs concurrently, targeting very short pauses and potentially needing more CPU/heap headroom |

Generational ZGC was introduced in JDK 21 per JEP 439. JDK 23 made generational mode default per JEP 474. JDK 24 removed non-generational mode per JEP 490. Therefore, on JDK 27 you should only benchmark current ZGC via `-XX:+UseZGC`; do not put old non-generational configurations in the comparison matrix and do not use removed `ZGenerational` options.

G1 is also a generational collector. The difference to measure is collection strategy and how work is divided between pauses and concurrent phases, not comparing a generational collector against a non-generational one.

## 2. Differences in Collection Approach

### G1

G1 divides the heap into regions assigned to the young or old generation. Young collections and mixed collections select a collection set and evacuate live objects to other regions. Evacuation takes place during stop-the-world pauses, typically using multiple GC workers in parallel. G1 performs marking and certain other tasks concurrently with the application, then reclaims old regions incrementally.

G1 uses application history and prior pause times to predict how much work fits into the next pause. The default goal is relatively uniform pauses with high throughput; G1 is not a real-time collector and does not guarantee every pause stays below a fixed threshold. The default pause-time goal `-XX:MaxGCPauseMillis=200` is a soft hint, not a hard limit.

### Generational ZGC

ZGC separates objects into young and old generations, focusing on collecting young objects more frequently because many short-lived objects die early. Most expensive work is performed concurrently with application threads. Short pauses still exist, though ZGC's design keeps them very small and largely independent of the heap capacity in use.

In return, concurrent work uses CPU while the application is running. ZGC also requires enough heap headroom to serve allocations while GC works. If the live set is large or the allocation rate surges while little free heap remains, the application may wait on GC or encounter allocation issues. Increasing `-Xmx` is typically ZGC's most important knob, but in a same-heap comparison you must hold that limit equal for both collectors.

| Aspect | G1 | Generational ZGC |
| --- | --- | --- |
| Design priority | Balance pauses and throughput | Very short pauses |
| Collection work | Partially concurrent; region evacuation and reclamation during STW pauses | Most heavy work concurrent; short pauses still remain |
| Pauses | Generally longer than ZGC and can vary with live objects needing evacuation | Typically very short; documented numbers should not be treated as a guaranteed SLA |
| CPU | Uses CPU for concurrent work and workers during pauses | Uses CPU for concurrent GC while application runs; can reduce CPU left for application |
| Heap | Region-based; can face evacuation failure or humongous fragmentation in some workloads | Needs enough room for live set and allocations while GC runs; heap headroom has major impact |
| Typical target | Good throughput with relatively predictable pauses | Applications sensitive to tail latency and pauses |

These points describe design characteristics, not benchmark results substituting for a specific application. A workload with low allocations, ample heap, and low pause sensitivity may run better on G1; a workload with tight p99/p99.9 demands may benefit from ZGC even at lower overall throughput.

## 3. Define Benchmark Questions Before Running

Before choosing flags, identify which questions the system needs to answer:

- At the same heap and same load, which collector achieves higher throughput?
- Which collector keeps p99 or p99.9 latency lower?
- How much extra CPU is needed to reach the same throughput?
- How do heap used, heap committed, and process RSS differ?
- When increasing allocation rate or live set, which collector becomes unstable first?
- Which collector meets the SLA at lower resource cost?

Do not ask solely which collector has lower average pauses. GC pauses are one component of end-to-end latency; requests can still be slow due to CPU saturation, lock contention, queueing, I/O, or scheduling.

## 4. Hold Variables Constant in the Baseline Run

The baseline matrix changes only the collector choice. The following variables must be identical:

| Variable | How to Control |
| --- | --- |
| JDK | Same JDK 27 release, same vendor, build, and patch level |
| Application | Same artifact, config, dependencies, data, and business logic |
| Workload | Same request mix, payload, dataset, concurrency or arrival rate, and duration |
| Allocation | Same object-creation code paths, allocation rate, survival ratio, and target live set |
| Heap | Same `-Xms` and `-Xmx` in the fixed-heap run; do not raise heap exclusively for ZGC |
| CPU | Same machine, CPU model, core quota, affinity, NUMA, and container limits |
| Memory | Same memory limit, swap policy, and container limits |
| JVM | Same common flags, JIT compiler, heap options, and logging |
| OS | Same kernel, filesystem, page size, and Transparent Huge Pages/large pages config |
| Warmup | Same warmup rules and steady-state criteria |
| Measurement | Same measurement duration, load generator, histograms, logging, and monitoring tools |

Do not force identical `ParallelGCThreads` or `ConcGCThreads` values in the baseline merely so both collectors have equal thread counts. The two collectors partition work differently and have different ergonomics. First let the JDK choose thread counts from the same CPU limit; if thread control is needed, perform a separate tuning pass and document every change.

## 5. Choosing Equal Heaps

### Pass A: Fixed Heap to Compare Latency and Throughput

Choose an `-Xmx` large enough for the workload to finish stably with both collectors. Use the same `-Xms` and `-Xmx`; to reduce noise from memory commits and page faults, you can set `-Xms` equal to `-Xmx` and enable `-XX:+AlwaysPreTouch` for **both** runs.

The 8 GB heap example is illustrative only; pick a size suited to the live set and memory budget of your real environment:

```text
-Xms8g -Xmx8g
```

When `-Xms` equals `-Xmx`, ZGC cannot uncommit heap below the minimum heap level. Thus a fixed-heap run is suitable for isolating GC behavior at equal capacity, though it should not be used to conclude which collector returns memory to the OS better.

If ZGC hits allocation stalls or cannot sustain the workload within the heap limit, record that as the outcome of the equal-heap test. Do not silently raise `-Xmx` for ZGC alone and compare directly against G1. You may run an additional pragmatic pass with tuned configurations, provided it is clearly documented as a separate comparison.

### Pass B: Memory Footprint Under Equal Heap Limits

To evaluate memory footprint and returning memory to the OS, keep the same initial `-Xms` and maximum `-Xmx` while allowing the heap to resize. Do not set `-Xms` equal to `-Xmx` and do not use `AlwaysPreTouch` in this pass if the goal is measuring resizing and uncommit behavior.

By default, ZGC uncommits unused heap regions and returns memory to the OS. That shrinks footprint, though runtime commits/uncommits can affect latency. G1 also has its own heap-sizing mechanism based on application behavior. Therefore, measure over time rather than taking a single point-in-time heap snapshot.

## 6. Using the Same Meaningful Workload

A good benchmark workload must represent how the real application uses the heap. Replicate:

- **Allocation rate:** bytes or objects allocated per second.
- **Object lifetime:** ratio of objects dying early, surviving multiple GC cycles, and becoming long-lived.
- **Live set:** data retained after GC reclaims garbage.
- **Object graph:** number of references, collection structures, graph traversals, and object interconnectedness.
- **Object size:** ratio of small objects, large objects, and humongous objects for G1.
- **Burstiness:** sudden allocation or traffic surges.
- **Concurrency:** concurrent requests, thread count, and load generation method.
- **Idle periods:** low-load intervals if production experiences quiet periods.

Run the same dataset or replay the same request traces. Running simple random-object allocation loops may not represent real applications with caches, sessions, queues, or real object graphs.

### Use Open-Loop or Closed-Loop Consistently

For request/response services, an open-loop load generator dispatches requests at a predetermined arrival rate. This reveals latency rising when the system bottlenecks. A closed-loop generator waits for a response before sending the next request; when the server slows down, the generator throttles itself and can hide tail latency (*coordinated omission*).

Pick the model resembling production and use the same model for both G1 and ZGC. If evaluating SLOs under a fixed arrival rate, open-loop is usually more appropriate. Use histograms capable of recording latency corrected for expected intervals when supported by the tool.

## 7. Warmup, Measurement Duration, and Repetitions

Each run should launch a fresh JVM so heap, JIT, or GC state does not carry over from one run to the next. Perform warmup separately for each collector before beginning measurement.

Do not pick a warmup merely because a few seconds have elapsed. Wait until:

1. JIT compilation and application profiles reach near-steady state.
2. Application caches and connection pools reach production-like states.
3. The collector has executed enough cycles to observe young collections and old generation activity.
4. Allocation rate, throughput, CPU, and latency no longer shift drastically simply due to startup.

Exact warmup duration depends on the workload. In applications with large old generations or long collection cycles, an overly short warmup may measure only young GCs without seeing G1 mixed collections or ZGC old-generation activity.

After warmup, measure long enough to observe many GC cycles as well as high-traffic bursts. Run multiple independent trials, typically at least 5 if cost allows. Alternate G1/ZGC run order across trials (e.g., G1–ZGC then ZGC–G1) to reduce effects from CPU thermals, background processes, and environment drift.

Do not include warmup in measurement results. Save per-trial results to inspect variance rather than reporting only a single mean.

## 8. Baseline Run Configurations on JDK 27

Use the same application, same heap, same logging, and same common JVM options. Change only the collector flag and log filename.

G1:

```bash
java \
  -Xms8g -Xmx8g \
  -XX:+UseG1GC \
  -Xlog:gc*=info,safepoint=info:file=gc-g1.log:time,uptime,level,tags \
  -jar application.jar
```

Generational ZGC:

```bash
java \
  -Xms8g -Xmx8g \
  -XX:+UseZGC \
  -Xlog:gc*=info,safepoint=info:file=gc-zgc.log:time,uptime,level,tags \
  -jar application.jar
```

Replace `8g` with the heap capacity selected for the workload. `-XX:+UseZGC` on JDK 27 uses Generational ZGC; you should neither add nor need flags switching to non-generational mode.

In the baseline, do not add `-XX:MaxGCPauseMillis` or `-XX:SoftMaxHeapSize` individually. Let default settings show each collector's initial behavior. G1 has a default pause-time goal of 200 ms; that is G1's soft hint, not an equivalent target to ZGC's pause behavior.

## 9. Collecting GC Logs and JFR

JDK 27 uses Unified JVM Logging. Use the same `-Xlog` configuration for both collectors to gather GC timestamps, collection types, heap occupancy, phase durations, CPU time, and safepoints:

```bash
-Xlog:gc*=info,safepoint=info:file=gc.log:time,uptime,level,tags
```

In a deeper diagnostic pass, you can raise log levels on relevant tags like `gc+heap`, `gc+phases`, `gc+cpu`, or `gc+ergo`. More verbose logs can generate heavy I/O and affect results, so keep log levels equal between both collectors and consider a separate main benchmark run without verbose logging to verify overhead.

JFR can be recorded to inspect CPU, allocations, memory, and GC events:

```bash
-XX:StartFlightRecording=filename=run-g1.jfr,settings=default,dumponexit=true
```

Use an equivalent JFR configuration for ZGC and keep the same recording template. `default.jfc` generally has lower overhead than the detailed profile configuration. When precise throughput comparison is needed, perform the primary measurement run with minimal logging, then use JFR/GC logs in a diagnostic pass to identify causes of differences.

Do not use legacy GC logging options such as `-Xloggc`, `-XX:+PrintGCDetails`, or `-XX:+PrintGC` for new benchmarks. Use `-Xlog` with Unified Logging.

## 10. Metrics to Measure

Do not measure collector pause times alone. Record both application behavior and the resources consumed by GC.

| Category | Metric | How to Interpret |
| --- | --- | --- |
| Application latency | p50, p95, p99, p99.9, max | Shows typical experience and tail latency; use client-side or application histograms |
| Application throughput | successfully completed requests/second or operations/second | Measures work actually completed, not just requests sent |
| SLO | Deadline-exceeding requests, timeouts, and error rate | A collector with short pauses yet low throughput can still fail SLAs |
| GC pauses | Pause count, p50/p95/p99/max, and total pause time | Distinguishes pause frequency, worst pause, and total application stop time |
| GC CPU | GC CPU time, process user/system CPU, and CPU-seconds per 1,000 requests | Shows CPU GC takes from the application and cost to sustain throughput |
| Heap | Used, committed, peak occupancy, and post-GC live set | Shows how the collector uses capacity and how much headroom remains |
| Process memory | RSS, cgroup memory, native memory if needed | `-Xmx` is not total process footprint; there are also metaspace, code cache, thread stacks, direct memory, and GC metadata |
| Allocation | Bytes/second, object count, survival/promotion rate | Helps explain why collectors produce different results |
| Stability | Allocation stalls, Full GCs, evacuation failures, OOMs, and stall durations | Reveals when a collector cannot sustain the workload within current heap or CPU budgets |

For latency, report percentiles and SLO violation rates rather than just averages. For CPU, report both CPU percentage and CPU time per unit of work; lower throughput can make CPU percentage look lower even though CPU cost per request is higher.

For memory, distinguish heap used, heap committed, heap max, and process RSS. A collector with lower heap used does not necessarily have lower RSS because the process also holds off-heap memory regions.

## 11. Interpreting Results and Explaining Trade-offs

### When ZGC Lowers p99/p99.9 Yet Throughput Is Lower

This is a plausible trade-off consistent with ZGC's design goals. Concurrent GC work consumes CPU while the application runs, so the application may receive less CPU. If the main requirement is low tail response time, the throughput cost may be acceptable; if maximum throughput on constrained CPU is required, G1 may fit better.

Inspect CPU saturation and CPU-seconds/request before concluding. If ZGC lowers p99 while raising CPU substantially, more cores or a lower allocation rate may be needed.

### When G1 Has Higher Throughput Yet Longer Pauses

G1 performs evacuation during stop-the-world pauses and uses concurrent work at other stages. On workloads with many short-lived objects, moderate live sets, and ample heaps, G1 can achieve strong throughput with relatively consistent pauses. If application p99 still meets the SLA, switching to ZGC solely because ZGC pauses are shorter is unnecessary.

Inspect `-XX:MaxGCPauseMillis` as a soft goal. G1 may miss the goal when many live objects need evacuation, allocation bursts happen, or CPU is constrained.

### When ZGC Shows High Heap Occupancy or Allocation Stalls

ZGC needs enough headroom both to contain the live set and to satisfy allocations while concurrent GC runs. If the heap is too tight, raising `-Xmx` can help, though it must not be changed in the equal-heap baseline run. Record the observation and run a separate capacity/tuning pass if determining required heap size.

### When G1 Exhibits Full GCs or Evacuation Failures

Inspect `Pause Full` logs, evacuation failures, whether concurrent marking finishes in time, live object ratios, and humongous region counts. Humongous allocations and fragmentation can pressure G1 even when total free space appears generous. Do not merely raise the pause goal to treat an issue caused by heap pressure or allocation patterns.

### When Memory Footprints Differ

Compare over time and under identical load states. By default, ZGC can uncommit unused memory; that can reduce RSS while potentially impacting latency upon recommit. G1 has its own sizing mechanism. Inspect committed heap, RSS, and container memory limits together, and verify both runs used identical `-Xms`, `-Xmx`, and pre-touch policies.

## 12. Baseline and Tuning Passes Are Different Questions

After running the baseline, each collector can be tuned to meet the same application target. That compares best configurations within a resource budget, and is no longer a single-flag test.

| Collector | Common Tuning Directions to Consider | What to Record |
| --- | --- | --- |
| G1 | Adjust pause-time goal if SLA requires; inspect GC logs for young/mixed pauses, remembered sets, humongous objects, and Full GCs | Every change to `MaxGCPauseMillis`, heap, and G1 flags; record how throughput/pauses changed |
| ZGC | Ensure `-Xmx` covers live set and headroom; evaluate `SoftMaxHeapSize` if a soft ceiling is needed; inspect allocation rate and concurrent GC CPU | Heap headroom, soft limit, CPU, allocation stalls, and RSS |

Oracle recommends starting with default G1 and setting pause goals or heap sizes only when needed. Avoid fixing the young generation with `-Xmn` or similar options because that interferes with G1's ability to tune pauses adaptively. With ZGC, raising heap can improve allocation responsiveness while increasing memory budget. Never apply tuning flags from one collector to the other.

When comparing within the same machine budget, hold container CPU quota and memory limit constant. You may allow each collector a different heap size in a separate experiment to find the best configuration inside the same memory budget; clearly state that heaps are no longer equal and do not mix those results with the equal-heap baseline.

## 13. Benchmark Results Recording Table

Do not fill in fabricated numbers. Use the following table to record each trial and summarize after running in the target environment:

| Metric | G1 | Generational ZGC | Difference / Notes |
| --- | ---: | ---: | --- |
| Throughput (req/s) | — | — | — |
| Latency p50 | — | — | — |
| Latency p95 | — | — | — |
| Latency p99 | — | — | — |
| Latency p99.9 | — | — | — |
| SLO violations (%) | — | — | — |
| GC pause p99 | — | — | — |
| Max GC pause | — | — | — |
| Total STW pause / measurement duration | — | — | — |
| GC CPU time | — | — | — |
| Process CPU time / 1,000 requests | — | — | — |
| Peak heap used | — | — | — |
| Peak heap committed | — | — | — |
| Peak process RSS | — | — | — |
| Allocation rate | — | — | — |
| Full GC / allocation stall / OOM | — | — | — |

Also record JDK build, OS/kernel, CPU, container quota, `-Xms`, `-Xmx`, JVM flags, workload version, load profile, warmup duration, measurement duration, and trial count. Without recording these details, results are hard to reproduce and insufficient to justify choosing a collector.

## 14. Mistakes That Make Comparisons Unfair

- **Using different JDKs:** compiler, runtime, and GC implementation differences can be mistaken for collector differences.
- **Unequal heaps:** the collector granted a larger heap can gain a clear advantage in GC frequency and headroom.
- **Pre-tuning one side:** comparing a tuned G1 against default ZGC (or vice versa) is not a baseline.
- **Warmup too short:** misses JIT steady state, mixed collections, or old-generation activity.
- **Measuring only average latency:** tail latency and SLO violations can be poor despite a good average.
- **Using closed-loop load for an open-loop SLA:** the generator throttles itself when the server slows down and hides tail latency.
- **Not measuring CPU:** ZGC can reduce pauses while consuming additional concurrent CPU.
- **Looking only at heap used:** ignores committed memory, RSS, native memory, and cgroup limits.
- **Running only a single trial:** misses variance from JIT, OS scheduling, CPU frequency, and background workloads.
- **Using different GC logging:** uneven log levels and I/O can affect latency and throughput.
- **Comparing old non-generational ZGC:** that mode was removed in JDK 24; it is not an option on JDK 27.
- **Treating pause goal as a hard limit:** G1 only tries to meet the pause-time hint; it does not guarantee all pauses stay below it.
- **Turning microbenchmark numbers into production conclusions:** small workloads cannot represent real applications' allocations, live sets, bursts, and I/O.

## 15. Execution Workflow

1. Choose the exact JDK 27 build and a machine/container environment representative of production.
2. Create a fixed workload, saving datasets and load generator configurations.
3. Choose identical `-Xms` and `-Xmx`; verify the heap suffices for the expected live set.
4. Run G1 and Generational ZGC with identical shared JVM options, changing only the collector flag.
5. Warm up each JVM to steady state and observe multiple GC cycles.
6. Measure for equal durations under the same load profile; repeat across multiple trials and alternate run order.
7. Collect application latency/throughput, GC pauses, CPU, heap, RSS, and errors.
8. Compare percentiles, SLOs, CPU cost, and memory footprint; identify trade-offs matching requirements.
9. Run a separate tuning pass if the baseline misses SLAs; hold CPU/memory budgets equal and record all modified flags.
10. Verify results on a production-like workload before deciding to switch collectors.

G1 is a sensible starting point for many applications because it balances throughput and pauses by default. Generational ZGC is worth testing when tail latency is a priority and the application has sufficient CPU and heap headroom. Sound conclusions must rely on the same workload, same JDK, same heap, and repeatable metrics; the lowest pause time alone is not enough to prove one collector is more suitable.

## References

- [Available Collectors — Java SE 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html) — default G1, goals, and collector selection guidance.
- [G1 Garbage Collector — Java SE 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html) — regions, young/mixed collections, pauses, and evacuation mechanisms.
- [G1 Garbage Collector Tuning — Java SE 27](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html) — baselines, pause goals, throughput, Full GCs, and logging.
- [The Z Garbage Collector — Java SE 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html) — current Generational ZGC, heap headroom, `SoftMaxHeapSize`, and uncommit.
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XX:+UseG1GC`, `-XX:+UseZGC`, pause goals, and Unified Logging.
- [Diagnostic Tools — Java SE 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html) — JFR, JDK Mission Control, CPU, memory, and GC diagnostics.
- [JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — introduces Generational ZGC in JDK 21.
- [JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — makes generational mode default in JDK 23.
- [JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — removes non-generational mode in JDK 24.
- [JMH — Java Microbenchmark Harness](https://openjdk.org/projects/code-tools/jmh/) — JVM benchmarking framework; suitable for microbenchmarks, while application GC benchmarks need representative workloads and sufficient duration.