# GC Ergonomics and Parameters Better Left to the JVM

## Lesson Objectives

After this lesson, you will be able to:

- Explain GC ergonomics as how the JVM selects initial configurations and tunes certain parameters based on resources, workload, and collector.
- Distinguish default values, ergonomic values computed by the JVM, and values overridden by the operator.
- Understand how the JVM considers memory limits, CPU availability, heap size, and collector type.
- Identify parameters usually best left for the JVM to tune automatically, such as GC worker counts, region size, young-generation sizing, and adaptive thresholds.
- Determine when explicit bounds are needed for heap, pause targets, or CPU count.
- Avoid sizing the heap beyond the process memory budget when Metaspace, thread stacks, direct buffers, code cache, and native memory must also fit.
- Inspect effective configuration using `VM.flags`, `GC.heap_info`, GC logs, safepoint logs, and JFR.
- Build a tuning workflow grounded in latency/throughput goals and before/after measurements rather than copying a flag list.

## 1. What Is GC Ergonomics?

GC ergonomics is the set of JVM policies used to select and adjust runtime configuration based on environment information. Instead of requiring operators to specify every parameter manually, the JVM can estimate:

- Maximum and initial heap sizes suited to the memory the process is allowed to use.
- Default collector suited to the runtime type and general goals.
- Number of GC workers based on the CPU count visible to the JVM.
- Region size, young-generation sizing, and internal collector thresholds.
- When to start certain GC cycles and how to distribute work across phases.

These values can vary by JDK version, vendor build, OS, architecture, container limits, command-line flags, and runtime state. Thus, there is no single set of default values right for every Java application.

An **ergonomic value** is a value computed or chosen automatically by the JVM. An **explicit value** is a value set by the operator via command-line flags or equivalent configuration mechanisms. Setting a specific flag can disable part of the adaptive behavior the JVM would otherwise provide.

The goal of this lesson is to know which parts to leave to the JVM, which parts to constrain per operational budgets, and how to verify what values the JVM is actually using.

## 2. What Does the JVM Base Its Configuration On?

### 2.1. Platform and Runtime Type

At startup, the JVM gathers information about:

- OS, CPU architecture, and hardware features.
- Number of usable processors.
- Physical memory or memory limits visible to the JVM.
- JDK version, vendor build, and passed-in options.
- Runtime mode, such as server-class machine detection or container configuration.

This information affects default collector selection, heap sizing, and worker counts. The same application can receive different ergonomic settings when running on a laptop, a large server, or a small-quota container.

### 2.2. Workload and Runtime State

Some policies are not calculated only at startup. G1 can adjust the threshold to initiate concurrent marking based on runtime data; collectors can alter young-generation sizing or worker activity based on pauses, allocations, and heap occupancy.

Therefore, distinguish:

- **Startup ergonomics:** decisions made when the JVM starts.
- **Adaptive ergonomics:** policies that continue adjusting while the application runs.
- **Explicit override:** values fixed or bounded by operator flags.

Setting a flag does not necessarily strip the entire collector of adaptivity. Some flags only supply a soft goal; some lock a parameter; some alter the algorithm entirely. Read the semantics of each flag on the running JDK.

## 3. Heap Sizing and Process Memory Budget

### 3.1. Heap Is Not All of JVM Memory

`-Xmx` sets the maximum Java heap limit, yet the JVM process also uses native memory for:

- Metaspace and class metadata.
- Thread stacks of platform threads.
- Direct byte buffers and off-heap regions.
- JIT code cache.
- GC structures, compiler, symbol tables, and runtime data.
- JNI/native libraries, allocators, and OS thread structures.

Therefore, setting `-Xmx` equal to the container memory limit is risky. The process can be terminated by the OOM killer/container runtime even before the Java heap reaches `Xmx`, because native memory and other components need their own room.

### 3.2. Budget Before Choosing `-Xmx`

Illustrative example: a container has a 4 GiB limit. The application needs to budget for the heap, native memory, thread stacks, direct buffers, Metaspace, code cache, and headroom to avoid hitting the cgroup limit.

```text
Container memory limit
  = Java heap budget
  + Metaspace / code cache
  + thread stacks
  + direct / off-heap buffers
  + JNI / native libraries / GC structures
  + process and container headroom
```

Suppose observations show off-heap components need around 1.1 GiB and operations wants to keep an extra 0.5 GiB of headroom. A max heap around 2.4 GiB might be considered in this example. This is only a hypothetical budget calculation; real figures must come from profiling and representative load, not a generic rule-of-thumb ratio.

### 3.3. `-Xms` and `-Xmx`

- `-Xms` sets the initial heap size.
- `-Xmx` sets the maximum heap size.

Example:

```bash
java -Xms512m -Xmx2g -jar application.jar
```

The JVM can grow the heap from the initial level up to the maximum limit as needed. Setting `-Xms` equal to `-Xmx` can make heap capacity steadier and reduce heap resizing in some environments, but it can also commit/retain memory earlier depending on the collector, OS, and other options.

Do not set `-Xms = -Xmx` out of habit. Consider startup time, container memory, page commitment, memory pressure, and instance scaling needs.

### 3.4. Container-Aware Memory Ergonomics

Modern HotSpot JDKs can detect container memory limits on supported platforms. This enables the JVM to compute heap and limits based on memory the container is permitted to use, rather than always using total host RAM.

Related options include:

| Option | General Role |
|---|---|
| `-XX:+UseContainerSupport` | Enables container limit detection on supported platforms/JDKs; enabled by default in many modern releases |
| `-XX:MaxRAM` | Limits the RAM amount the JVM uses as the basis for ergonomic memory calculations |
| `-XX:MaxRAMPercentage` | Percentage of base memory allocated to heap max via ergonomics |
| `-XX:InitialRAMPercentage` | Percentage of base memory used to compute initial heap |
| `-XX:MinRAMPercentage` | Parameter related to heap sizing in very small memory environments; check specific semantics per JDK |

Names, defaults, and exact formulas can change across JDKs/vendors. Do not rely on a default percentage remembered from another version. Check effective flags and compare against the memory limit reported by the container runtime.

## 4. CPU Ergonomics and GC Worker Counts

### 4.1. The JVM Needs to Know Usable CPUs

GC workers compete for CPU with application threads. The JVM typically chooses worker counts based on the processor count visible to the runtime and collector policy.

In containers, the CPU count seen on the host can differ from the assigned CPU quota/cpuset. Modern JDKs support container-aware CPU detection, though environment, version, and configuration can affect results.

### 4.2. `-XX:ActiveProcessorCount`

If the JVM detects a CPU count mismatched with the operational quota, `-XX:ActiveProcessorCount=N` can bound the processor count the JVM uses for ergonomic decisions.

Example:

```bash
java -XX:ActiveProcessorCount=2 -jar application.jar
```

Set this flag only after verifying the JVM sees a CPU count incompatible with the actual limit. If set too low, GC and application thread pools may underutilize CPU; if set too high, worker threads can contend for CPU and increase throttling.

### 4.3. Worker Flags Usually Best Left to the JVM

Several flags can influence worker counts:

- `-XX:ParallelGCThreads`: number of workers for parallel GC phases.
- `-XX:ConcGCThreads`: number of workers for certain concurrent GC phases.
- Other collector-specific options controlling workers or refinement threads.

The JVM can compute these values from CPU count, collector, and configuration. Do not hard-code them just because a test machine has a different core count than production. When container CPU quotas vary across deployments, auto-calculated values typically adapt better if the JVM detects the quota accurately.

## 5. Choosing a Collector: Start from the Default

The default collector is a major ergonomic decision, depending on JDK, vendor, OS, architecture, and runtime mode. On many modern HotSpot server builds, G1 is a common default; however, verify rather than assuming all JDKs match.

| Collector | General Goal | When Worth Evaluating |
|---|---|---|
| Serial GC | Simple, few workers, low footprint | Small heaps, low CPU, or simple environments |
| Parallel GC | High throughput, uses multiple workers during STW phases | Batches/jobs prioritizing total completed work |
| G1 | Balances throughput and pause times | General-purpose server workloads, medium/large heaps |
| ZGC | Targets low pauses with heavy concurrent work | Latency-sensitive applications with suitable memory/CPU headroom |
| Shenandoah | Concurrent evacuation/compaction targeting low pauses | When supported by JDK/vendor and workload needs low latency |

Do not switch collectors over a single isolated pause. Measure pause distribution, throughput, CPU, allocation rate, live set, and memory headroom on a representative workload.

## 6. Which Parameters Should Usually Be Left to the JVM?

The parameters below typically have adaptive or ergonomic policies. By default, let the JVM choose them unless data points to a specific limit needing adjustment.

### 6.1. GC Worker Counts

Letting the JVM pick `ParallelGCThreads`, `ConcGCThreads`, and similar workers helps adapt to CPU count. Override only when:

- The JVM does not detect container quotas accurately.
- GC workers consume too much CPU relative to the application budget.
- Concurrent phases fall behind due to insufficient worker CPU, confirmed by measurement.
- Benchmark/production evidence shows a specific value improves operational goals.

### 6.2. Young Generation and Survivor Sizing

Flags such as `-XX:NewRatio`, `-XX:SurvivorRatio`, `-XX:MaxTenuringThreshold`, and `-XX:TargetSurvivorRatio` can influence young generation allocation, survivor spaces, and promotion.

With modern collectors, the JVM usually tunes sizing based on allocation rate, object survival, pause targets, and heap pressure. Hard-coding ratios from an older workload can prevent the collector from adapting when request mixes change.

Tune only when GC logs reveal a specific issue such as promotion pressure, survivor overflow, or abnormal pause patterns, and verify the flag is still supported/applicable to the current collector.

### 6.3. G1 Region Size and Adaptive IHOP

G1 can automatically select region size based on heap size and adjust the concurrent marking initiation threshold via adaptive IHOP.

Related flags:

- `-XX:G1HeapRegionSize`: region size.
- `-XX:InitiatingHeapOccupancyPercent`: occupancy threshold related to starting marking; adaptive IHOP can tune the runtime threshold.
- `-XX:G1MixedGCCountTarget`, `-XX:G1HeapWastePercent`, and mixed collection flags: affect mixed pause selection/sequence policies.

Normally, let G1 choose region size and adaptive IHOP automatically. Hard-code these values only after analyzing logs, understanding trade-offs, and having a clear reason.

### 6.4. GC Worker/Collector Internal Thresholds

Flags named `G1*`, `Z*`, `Shenandoah*`, or `Use*` can be policy controls, diagnostic flags, or experimental flags. Do not copy a long flag list from a blog post or another cluster. A flag may have changed semantics, been deprecated, or no longer exist on the current JDK.

## 7. Parameters That May Need Explicit Setting

Letting the JVM tune itself does not mean never setting flags. Certain bounds are operational contracts an application needs to declare.

| Parameter | When to Set | Approach |
|---|---|---|
| `-Xmx` or `MaxRAMPercentage` | Need to ensure heap stays within container/host memory budget | Budget the entire process first, then set a limit with headroom |
| `-Xms` | Need to control initial/startup heap or reduce heap resizing | Choose based on startup profile and memory commitment |
| Collector flags like `UseG1GC`/`UseZGC` | Have measured latency/throughput requirements and need to pin collector | Select only after benchmarking on the production JDK |
| `MaxGCPauseMillis` | Need to pass a soft pause goal to G1 | Set a realistic target; do not treat as a hard SLA |
| `ActiveProcessorCount` | CPU quota/cpuset is misdetected by the JVM | Set per actual allocated CPU and verify worker count |
| `-Xss` | Evidence of stack overflow or native thread memory budget needs control | Measure call depth and platform thread count before changing |

The objective is to set **operationally meaningful bounds**, while letting the collector choose internal details within those bounds.

## 8. Pause Targets and Throughput Goals Are Targets, Not Guarantees

### 8.1. `-XX:MaxGCPauseMillis`

With G1, `-XX:MaxGCPauseMillis` supplies a soft pause-time target for the collector to use when predicting and selecting collection sets. Example:

```bash
java -XX:MaxGCPauseMillis=200 -jar application.jar
```

The 200 ms figure is an illustrative configuration target. It does not guarantee every pause stays at or below 200 ms. Under unfavorable heap pressure, live data, remembered sets, or CPU scheduling, pauses can still exceed the goal.

Setting the target too low can make G1 pick less work per pause, leading to more pauses or prolonged mixed collections. Setting it too high can allow larger CSets and longer pauses. Measure pause distributions and throughput.

### 8.2. Throughput Goal

Some collectors/policies have parameters governing GC time relative to application time, such as `-XX:GCTimeRatio` in Parallel GC configurations. This is a target/policy input to ergonomics, not a guarantee that the application will always achieve a fixed throughput.

Reducing GC time by collecting less often may require a larger heap; increasing workers may let GC use more CPU during collections. Weigh memory budget and latency alongside throughput.

## 9. How to Inspect What Values the JVM Actually Uses

Do not rely on memory of defaults. Inspect the actual runtime.

### 9.1. `PrintFlagsFinal`

```bash
java -XX:+PrintFlagsFinal -version
```

The output lists many JVM flags, values, and value-origin information depending on the JDK. You can filter relevant flags using PowerShell or an appropriate shell:

```powershell
java -XX:+PrintFlagsFinal -version 2>&1 | Select-String 'UseG1GC|UseParallelGC|MaxHeapSize|InitialHeapSize|MaxRAMPercentage|ParallelGCThreads|ConcGCThreads|MaxGCPauseMillis'
```

`PrintFlagsFinal` is useful for seeing final values after the JVM applies defaults and overrides. For a running process, query that process directly because a test command line may differ.

### 9.2. `jcmd` on a Running Process

```bash
jcmd <pid> VM.flags
jcmd <pid> VM.info
jcmd <pid> GC.heap_info
```

- `VM.flags` shows the process flags.
- `VM.info` provides runtime/build details and environment data reported by the JVM.
- `GC.heap_info` shows the heap state at query time.

Commands and detail level vary by JDK. Use `jcmd <pid> help` to see commands supported by the runtime.

### 9.3. Recording Collector and Heap Startup

Unified GC logging:

```bash
java -Xlog:gc*,gc+ergo=debug,gc+heap=info:file=gc-ergonomics.log:time,uptime,level,tags -jar application.jar
```

Logs can show heap capacity, region size, collection cause, adaptive policies, and phase details depending on collector/JDK. Enabling debug level can generate large log volumes; use over targeted intervals and manage disk space.

### 9.4. Container Diagnostics

On JDKs supporting container logging, you can inspect container detection info with the corresponding unified logging tag, for example:

```bash
java -Xlog:os+container=trace -version
```

Tag names and support depend on JDK/build. Compare JVM-reported values against cgroup memory/CPU limits and orchestrator configuration. If the JVM sees all host CPUs while the pod only gets a small quota, consider `ActiveProcessorCount` or updating to a suitable JDK.

## 10. GC Ergonomics Across Collectors

### 10.1. G1

G1 automatically tunes region sizing, young-generation sizing, adaptive IHOP, and collection sets based on pause target, heap occupancy, and workload history. Let these policies operate before intervening.

Override only when GC logs indicate a specific problem and you understand the impact on pauses, concurrent cycles, free-region reserves, and promotion.

### 10.2. Parallel GC

Parallel GC usually prioritizes throughput. The JVM can select parallel worker counts based on CPU count and tune generation sizing by policy. Leave worker counts and generation sizing ergonomic initially.

If the workload has a clear throughput goal, evaluate `GCTimeRatio` and heap sizing together. Increasing workers does not automatically improve application throughput if CPU quota or memory bandwidth is already saturated.

### 10.3. ZGC and Shenandoah

ZGC and Shenandoah use many concurrent phases and dedicated barrier mechanisms to aim for low pauses. They still need CPU and memory headroom for concurrent work. Do not set internal worker/phase flags without evidence from JFR, GC logs, and exact JDK documentation.

Features, generational modes, and support status for ZGC/Shenandoah vary by JDK and vendor. Verify the exact version before using flags or comparing metrics.

## 11. Cases Where JVM Ergonomics Needs Careful Inspection

### 11.1. Small Container Memory Limits

If a container has a small memory limit, default heap percentages may or may not leave enough headroom depending on native workload. Check RSS/working set, heap occupancy, Metaspace, thread counts, direct buffers, and native memory.

If the heap stays low yet the process is OOM-killed, the problem may lie outside the heap. Increasing `-Xmx` usually makes things worse.

### 11.2. Low CPU Quota or Throttling

Concurrent GC needs CPU while the application runs. If the container is throttled, marking cycles can stretch and GC falls behind allocations. Auto-computed worker counts from CPU are unhelpful if the JVM misreads the quota.

Cross-check `ActiveProcessorCount`, worker counts, CPU throttling metrics, and JFR thread CPU load.

### 11.3. Sharply Shifting Workloads

A service may shift from small requests to large batches, or cache hit/miss ratios may change. Ergonomic/adaptive values may take time to react; a fixed flag set tuned to an older workload may no longer fit.

Re-measure on the current workload before locking generation ratios, workers, or pause settings.

### 11.4. Large Heap When Live Set Is Also Large

Increasing `-Xmx` can reduce GC frequency when heap headroom is tight, but it does not fix memory leaks or unnecessary retained object graphs. Heap dumps and MAT help determine live set/retained size; JFR allocation profiling helps pinpoint allocation churn.

## 12. A Controlled Starting Configuration

For example, a service running in a container with a known memory limit, using the runtime's default G1 and setting heap bounds to preserve native headroom:

```bash
java \
  -Xms512m \
  -Xmx2g \
  -XX:MaxGCPauseMillis=200 \
  -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags \
  -jar application.jar
```

This is a syntax illustration, not a universal recommended config. `-Xms`, `-Xmx`, and pause target must be computed from container budget, latency SLO, live set, and workload. If pinning the collector is unnecessary, leave the deployed JDK's default collector.

Do not immediately add `ParallelGCThreads`, `ConcGCThreads`, `NewRatio`, `SurvivorRatio`, `G1HeapRegionSize`, or a pile of collector-specific flags. First measure what the JVM chooses automatically and verify whether it actually causes any problem.

## 13. GC Ergonomics Tuning Workflow

1. **Document the runtime:** JDK vendor/version, OS, architecture, collector, container limits, and command line.
2. **Verify CPU/memory detection:** compare JVM-reported values with cgroup/orchestrator limits.
3. **Define targets:** p95/p99 latency, throughput, memory ceiling, and allowable GC CPU share.
4. **Capture a baseline:** GC logs, safepoint logs, JFR, heap occupancy, allocation rate, live set, and process RSS.
5. **Read effective flags:** `VM.flags`, `PrintFlagsFinal`, `VM.info`, and heap information.
6. **Keep ergonomic defaults:** identify parameters the JVM tunes automatically and do not override without evidence.
7. **Pinpoint a specific issue:** long pauses, high GC CPU, marking falling behind, heap/native memory pressure, or allocation churn.
8. **Form one hypothesis:** e.g., CPU count is misdetected, heap max sits too close to container limit, or pause target is unsuitable.
9. **Change one factor:** alter only one flag or one bound per experiment.
10. **Re-measure:** run the same workload, comparing latency, throughput, GC pauses, concurrent CPU, live set, and RSS.
11. **Record results:** keep the flag only when benefits are proven and trade-offs stay within budget.

## 14. Common Mistakes

| Mistake | Consequence | Better Approach |
|---|---|---|
| Setting `-Xmx` equal to container memory limit | No room left for native memory and headroom | Budget the whole process first |
| Copying flags from another machine | CPU, memory, JDK, and workload differ | Verify runtime and measure in the target environment |
| Hard-coding all worker counts | Loses adaptability when CPU quota changes | Let the JVM choose if CPU detection is accurate |
| Hard-coding `NewRatio`/`SurvivorRatio` early | Interferes with adaptive sizing and promotion behavior | Read GC logs before overriding |
| Treating `MaxGCPauseMillis` as a hard SLA | Actual pauses can still exceed the target | Evaluate pause distribution and tail latency |
| Increasing workers when GC is slow without checking CPU quota | Increases contention/throttling | Measure CPU, worker utilization, and quota |
| Disabling adaptive IHOP or locking thresholds right away | Marking may start too early or too late as load shifts | Keep adaptive policy until evidence says otherwise |
| Looking only at heap usage | Misses native memory and retained object graphs | Combine heap, NMT, RSS, threads, and direct buffers |
| Using a large heap to mask a memory leak | Holds unnecessary objects longer | Analyze heap dumps/GC roots/retained sizes |
| Leaving many diagnostic flags enabled permanently | Increases log volume or overhead | Enable with targeted scope and bounded duration |

## 15. Post-Lesson Self-Check

1. What is GC ergonomics? Distinguish startup ergonomics, adaptive ergonomics, and explicit overrides.
2. Why can `-Xmx` never equal the entire container memory limit in all scenarios?
3. Which decisions do `MaxRAMPercentage` and `InitialRAMPercentage` affect?
4. Why does the JVM need to detect the CPU quota accurately before picking GC worker counts?
5. When can `ActiveProcessorCount` be useful, and what is the risk of setting it too low?
6. Why should `ParallelGCThreads` and `ConcGCThreads` be left ergonomic initially?
7. Is `MaxGCPauseMillis` a hard upper bound? Explain the trade-off when setting it too low.
8. Why should G1 choose region size and adaptive IHOP automatically in an initial configuration?
9. How do you use `VM.flags`, `VM.info`, and `GC.heap_info` to verify effective configuration?
10. When a process is OOM-killed even though the heap is not full, which memory regions should be checked?
11. How should a prolonged concurrent marking cycle in a CPU-throttled container be analyzed?
12. Why should each tuning iteration change only one factor and re-measure on an equivalent workload?

## Key Takeaways

GC ergonomics helps the JVM automatically select heap sizing, collector, worker counts, region size, and many adaptive policies based on JDK, OS, CPU, memory limits, and workload. Start with the deployed JDK's defaults and explicitly set only operational bounds such as heap budget, CPU visibility, or soft pause targets when justified. `-Xmx` is not total process memory; reserve room for Metaspace, thread stacks, direct buffers, code cache, JNI/native memory, and headroom. Parameters like GC worker counts, generation ratios, G1 region size, and adaptive IHOP should normally be left to the JVM until GC logs/JFR prove a specific issue. Verify effective values with `VM.flags`, `VM.info`, `GC.heap_info`, and logs; change one factor at a time, run the same workload, and compare latency, throughput, pauses, CPU, live set, and RSS before keeping a new configuration.
