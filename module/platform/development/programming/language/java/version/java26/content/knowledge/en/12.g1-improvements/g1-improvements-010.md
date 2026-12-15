# Choosing Evidence-Based Heap Settings and Latency Targets

## 1. Objectives and Version Context

G1 is designed to balance garbage collection (GC) pause times, throughput, and memory utilization. To configure G1 properly, you must first determine the process's memory budget, the amount of live data the application must retain, the object allocation rate, and the level of latency the system can tolerate.

This lesson uses JDK 27 as the current baseline while noting relevant differences when running JDK 26:

- JDK 26 uses G1 by default in server-class environments. In resource-constrained environments, the JVM may choose Serial GC if no collector is specified.
- JDK 27 makes G1 the default collector in all environments under JEP 523. Serial GC still exists and can be selected explicitly if benchmarks prove it more suitable.
- G1 defaults to a pause target of `-XX:MaxGCPauseMillis=200` ms. This is a soft goal, not a guarantee that every pause is under 200 ms.
- JDK 27 changes G1's specific default `MinHeapFreeRatio` and `MaxHeapFreeRatio` from 40/70 to 0/100. This prevents these free-space thresholds from resizing the heap after Full GCs and avoids unnecessary heap expansions/shrinks.
- G1 continues to automatically size the heap and young generation based on application behavior, unless manual settings restrict those heuristics.

The objective of this lesson is to choose `-Xms`, `-Xmx`, `MaxRAMPercentage`, and `MaxGCPauseMillis` based on measurements, know when to keep defaults, and know how to diagnose issues before changing advanced options.

## 2. G1 Balances Three Goals

### 2.1. Heap, Pause Time, and Throughput Are Interrelated

The three goals to balance:

- **Heap footprint:** the amount of RAM the process uses for the Java heap.
- **Pause time:** the duration GC stops application threads to collect and move objects.
- **Throughput:** the percentage of CPU time spent on application work rather than GC.

Too small a heap can cause GC to occur frequently, prevent concurrent marking from finishing in time, and risk evacuation failures or Full GCs. Too large a heap can cause the process to occupy excessive RAM, increase pressure on the container/host, and lengthen certain processing phases when large amounts of live data exist.

The lower the pause target, the smaller the collection sets G1 must typically collect or the more frequently GC must run. This can shorten individual pauses while increasing total GC overhead and reducing throughput. Relaxing the pause target can reduce collection frequency, in exchange for potentially longer individual pauses.

### 2.2. G1 Is Not a Real-Time Collector

G1 uses data from prior GCs to predict how much work can be completed within a pause. It tries to meet the goal with high probability over the long run, but does not guarantee hard limits for every individual pause.

Therefore:

- Do not set `MaxGCPauseMillis` equal to the entire request SLA.
- If an API has a 200 ms p99 latency target, GC pauses should occupy only a small slice of that budget because requests are also affected by CPU scheduling, locks, I/O, network, and other safepoints.
- Do not use G1 as a hard real-time guarantee solution.
- Monitor application p95/p99 alongside GC pauses; the two metrics are related but not identical.

## 3. Understanding Heap and GC Defaults on JDK 27

### 3.1. G1 Is Default in All Environments

Starting with JDK 27, if no garbage collector is specified, HotSpot selects G1 regardless of CPU count and available RAM. Previously, some resource-constrained environments could use Serial GC via ergonomics.

Example specifying G1 explicitly:

~~~bash
java -XX:+UseG1GC -jar app.jar
~~~

In JDK 27, this flag is usually unnecessary because G1 is already the default. However, it makes deployment configurations state intent clearly and maintains consistent behavior if the runtime changes environments. Before choosing G1 in a very small container, benchmark against Serial GC if the application has an ultra-low footprint requirement.

### 3.2. Key Defaults

| Option | JDK 27 default | Meaning |
|---|---:|---|
| `-XX:MaxGCPauseMillis` | 200 ms | G1's soft pause target |
| `-XX:GCTimeRatio` | 24 | Target GC time ratio of about 1/25, or 4% |
| `-XX:MaxRAMPercentage` | 25% | Maximum heap limit as a percentage of memory visible to the JVM |
| `-XX:+G1UseAdaptiveIHOP` | Enabled | Automatically predicts threshold to start concurrent marking |
| `-XX:G1IHOP` | 45% in initial cycles | Initial threshold before Adaptive IHOP has enough data |
| `-XX:G1NewSizePercent` | 5% | Lower bound of young generation (experimental) |
| `-XX:G1MaxNewSizePercent` | 60% | Upper bound of young generation (experimental) |
| `-XX:G1HeapRegionSize` | Auto-selected | G1 chooses region size to get ~2,048 regions, up to 32 MB by ergonomics |
| `-XX:G1ReservePercent` | 10% | Reserved heap portion to reduce risk of running out of space during promotion/evacuation |

These are reference defaults; some values are chosen by the JVM based on CPU, heap, and environment. You do not need to re-specify all these values on the command line. Start with default ergonomics, and adjust only one parameter when logs and benchmarks point to a specific issue.

`G1NewSizePercent` and `G1MaxNewSizePercent` are HotSpot experimental options, not a starting point for production configurations. If you must test them, check the documentation for the exact JDK running, unlock experimental options as required by the JVM, and evaluate in a test environment first.

## 4. Sizing the Heap Based on the Process Budget

### 4.1. Distinguishing Java Heap from Process RAM

`-Xmx` only limits the Java heap. Total process RAM also includes:

- Metaspace holding class metadata.
- Code cache for JIT-compiled code.
- Thread stacks for platform threads and virtual thread carrier threads.
- Direct buffers, native memory, and JNI libraries.
- Internal JVM and GC structures.
- Memory-mapped regions or other native resources.

In a container, the memory limit applies to the entire process and components charged to the cgroup, not just the heap. If `-Xmx` is set close to the memory limit, the process can be OOMKilled even when the heap is not full.

Allocate separate budget for native memory, metaspace, direct buffers, stacks, code cache, GC metadata, sidecars if any, and headroom for load spikes.

### 4.2. Container-Aware JVM

On Linux, `UseContainerSupport` is enabled by default. The JVM reads container CPU and memory limits to compute available resources. You can inspect container detection details with:

~~~bash
java -Xlog:os+container=trace -version
~~~

When running in Kubernetes or Docker, verify the JVM sees the correct memory limit and CPU quota. Do not assume the JVM always uses the host's physical RAM as the basis for heap sizing.

### 4.3. -Xms and -Xmx

- `-Xms`: initial heap size and also the minimum heap limit.
- `-Xmx`: maximum heap size.
- When `-Xms` is smaller than `-Xmx`, the heap can grow gradually as needed.
- When `-Xms` equals `-Xmx`, the JVM does not need to grow or shrink heap capacity within that range.

Example:

~~~bash
java -Xms1g -Xmx3g -jar app.jar
~~~

The heap starts at 1 GB and can grow up to 3 GB. This is an illustrative configuration; real values must be based on post-GC live set, allocation rate, concurrent requests, and environmental RAM limits.

Do not set `-Xms` equal to `-Xmx` by default for every application. A fixed heap reduces resize work and can make pauses more stable, but commits more RAM up front and takes away the JVM's ability to shrink its footprint when load drops.

### 4.4. Using MaxRAMPercentage in Containers

`-XX:MaxRAMPercentage` sets the maximum heap limit as a percentage of memory visible to the JVM. The default is 25%.

Example container with a 4 GiB memory limit where the JVM sees that limit accurately:

~~~bash
java -XX:MaxRAMPercentage=55 -XX:InitialRAMPercentage=20 -jar app.jar
~~~

In this example, the maximum heap is around 2.2 GiB; the remaining roughly 1.8 GiB is reserved for native memory, metaspace, thread stacks, direct buffers, code cache, and headroom. The 55% figure is just an illustration to explain the calculation, not a recommended value for every container.

Choose percentages based on the application's RSS and native memory metrics. If the process is frequently OOMKilled while the heap still has free space, investigate native memory and reduce the heap budget or cap direct buffers appropriately.

### 4.5. When to Set Xms Equal to Xmx and AlwaysPreTouch?

You can set a fixed heap when:

- The application runs continuously under stable load.
- Initialization latency or heap resizing during peak hours needs to be minimized.
- The machine/container has enough RAM to hold the entire committed heap.
- Benchmarks have confirmed it does not cause memory pressure on the node.

Example:

~~~bash
java -Xms3g -Xmx3g -XX:+AlwaysPreTouch -jar app.jar
~~~

`AlwaysPreTouch` tells the JVM to touch heap pages before allocating them to the application, shifting part of memory allocation and mapping work to startup time. In return, startup time may be longer and memory is touched earlier. Enable only when stability is required and sufficient memory budget is reserved.

## 5. Choosing Evidence-Based Pause Targets

### 5.1. MaxGCPauseMillis Is a Soft Goal

`-XX:MaxGCPauseMillis` is a hint to G1 regarding the desired pause duration. The default is 200 ms. The JVM tracks a weighted average and variance of pauses; if it predicts the goal will not be met, it adjusts collection set and young generation sizes.

Example:

~~~bash
java -XX:MaxGCPauseMillis=150 -jar app.jar
~~~

The 150 ms value is only a goal. An individual pause can still be longer due to object copying, humongous allocations, reference processing, the OS, CPU throttling, or memory pressure.

### 5.2. Choosing Values Based on SLA

Start with the default 200 ms, then adjust according to the latency budget:

| Operational goal | Approach |
|---|---|
| Batch application prioritizing throughput | Can keep default or relax pause target after measuring |
| Interactive API needing shorter pauses | Try lowering target in small steps and measure p95/p99 |
| System with back-to-back pauses | Check GC frequency, allocation rate, and pause intervals before changing target |
| Very low SLA or hard real-time | G1 may not meet it; benchmark other collectors and evaluate architecture |

Do not set an ultra-low target from the start. If the heap is small or the allocation rate is high, G1 may have to collect continuously, causing the application to lose throughput and not have enough time to run between pauses.

### 5.3. Trade-Offs When Lowering or Raising the Pause Target

| Change | Potential impact |
|---|---|
| Lower `MaxGCPauseMillis` | Smaller collection sets, shorter target pauses; GC may run more frequently and throughput may drop |
| Raise `MaxGCPauseMillis` | Larger collection sets, potentially lower GC frequency and higher throughput, but individual pauses may be longer |
| Raise maximum heap | Creates more space for allocation and marking, potentially lowering GC frequency; consumes more RAM |
| Lower maximum heap | Reduces footprint, but may increase GC frequency, marking pressure, and Full GC risk |

The pause target should be smaller than the portion of the SLA budget reserved for GC, not equal to the entire request latency goal.

## 6. G1 Auto-Tunes Young Generation and IHOP

### 6.1. Do Not Hard-Lock Young Generation Size

G1 adjusts the young generation to balance the pause target against collection frequency. A larger young generation usually holds more allocations between two GCs, but can also increase the volume of live objects needing to be copied during a pause.

Avoid setting a fixed young generation size with `-Xmn`, `-XX:NewRatio`, or configuring `NewSize`/`MaxNewSize` in ways that prevent G1 from auto-tuning. Locking the young generation can destroy G1's ability to meet the pause-time goal.

If logs show the `Object Copy` phase of young collections dominating pauses, first check live object counts, allocation rate, and object structures. Only consider advanced young-generation bounds after clearly identifying trade-offs and testing on real workloads.

### 6.2. Adaptive IHOP

IHOP (Initiating Heap Occupancy Percent) is the old-generation occupancy threshold at which G1 starts concurrent marking. G1 enables Adaptive IHOP by default, observing marking duration and the amount of data allocated during marking to predict the right time to start.

In early cycles before enough data exists, `-XX:G1IHOP` defaults to 45% of the old generation. Once enough samples are gathered, G1 recalculates the threshold automatically.

Do not set `G1IHOP` manually unless there are signs that marking starts too late or the workload changes sharply. If concurrent marking does not complete before the old generation runs out of space, check allocation rate, marking duration, heap headroom, and humongous objects first.

In JDK 27, the current option name is `-XX:G1IHOP`. The alias `-XX:InitiatingHeapOccupancyPercent` is deprecated; new configurations should use the current name.

## 7. Reading GC Logs Before Changing Parameters

### 7.1. Enabling Unified Logging

Start with logs capturing collection, heap, CPU, and safepoint details:

~~~bash
java -Xlog:gc*=info,gc+heap=info,gc+cpu=info,safepoint=info:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

When deeper analysis is needed:

~~~bash
java -Xlog:gc*=debug,gc+ergo+cset=debug:file=gc-debug.log:time,uptime,level,tags -jar app.jar
~~~

Commonly used tags:

| Logging selector | Information |
|---|---|
| `gc` | GC type, pause, heap before and after collection |
| `gc+heap=info` | Heap regions, Eden/Survivor/Old, and humongous regions |
| `gc+cpu=info` | User, system, and real time of pauses |
| `gc+phases=debug` | Duration of each phase such as Merge Heap Roots, Scan Heap Roots, Object Copy |
| `gc+ergo+cset=debug` | Collection set prediction and selection |
| `safepoint` | Safepoint-related timing and causes |

### 7.2. Metrics to Collect

Do not look solely at average pause time. Collect:

- p50, p95, p99, and maximum GC pause.
- Number of GCs per minute and total stop time.
- Percentage of CPU time spent on GC.
- Post-GC heap occupancy and stable live set.
- Allocation rate and promotion rate.
- Concurrent marking duration.
- Number of Full GCs and evacuation failures.
- Number of humongous regions before/after collection.
- Process RSS, native memory, container memory, and CPU throttling.
- Request p95/p99 latency and business throughput.

If GC pauses are short while request latency remains high, the bottleneck may lie in CPU throttling, locks, I/O, network, queues, or other safepoints.

### 7.3. Recognizing Common Symptoms

| Log symptom | Meaning to investigate |
|---|---|
| `Pause Full (G1 Compaction Pause)` | Full heap collection; usually very time-consuming |
| `Evacuation Failure: Allocation` | Insufficient target regions to move objects |
| `Humongous regions: X->Y` | Number of regions for large objects; check large objects and fragmentation |
| Prolonged `Object Copy` | Many live objects need copying in the collection set |
| Prolonged `Merge Heap Roots` or `Scan Heap Roots` | High remembered-set and cross-region reference overhead |
| Concurrent marking fails to finish in time | Check allocation rate, marking duration, and IHOP |
| `Real` much larger than `User + Sys` | Process may be starved of CPU or delayed by the OS |

## 8. Tuning by Symptom

### 8.1. Prolonged Young Pauses

Inspect the `Object Copy` phase, live object count, and young generation size. If most of the pause is due to copying objects, reducing live object counts or reducing allocation/retention may be more effective than arbitrarily shrinking the heap.

G1 has advanced options to bound the young generation, but they can reduce throughput or cause GC to run more frequently. Do not lock the young generation to a fixed value when the goal is letting G1 meet the pause target automatically.

### 8.2. Prolonged Mixed Collections

Mixed collections collect both young and some old regions. Use `gc+ergo+cset=debug` to view predicted times for young regions and old regions.

If old regions dominate pauses, old-generation reclamation work can be spread across more collections. However, reducing the number of old regions collected each time may cause G1 not to reclaim enough space in one cycle. Monitor old-generation occupancy and Full GC risk after tuning.

### 8.3. Concurrent Marking Falling Behind

If the old generation grows rapidly and marking does not finish before running out of free regions:

1. Measure allocation/promotion rate and concurrent marking duration.
2. Determine whether the heap has sufficient headroom.
3. Check humongous object count and occupied regions.
4. If memory budget allows, increase `-Xmx`.
5. If the workload changed, check whether Adaptive IHOP has gathered enough new samples.
6. Only tune `G1ReservePercent`, `ConcGCThreads`, or `G1IHOP` after logs point to a specific cause.

Do not set an arbitrarily low IHOP threshold; marking too early can increase concurrent CPU and reduce resources available to the application.

### 8.4. Many Humongous Objects

G1 treats objects sized at half a region or larger as humongous objects. These objects occupy a contiguous sequence of regions, and free space in the last region may not be usable for other allocations.

If logs show many humongous regions:

- Check whether the application creates very large byte arrays or buffers.
- Consider streaming/chunking instead of retaining many large objects simultaneously.
- Evaluate large object lifetimes and buffer reuse possibilities.
- Only try increasing `G1HeapRegionSize` when data proves fragmentation or humongous allocation is an issue; larger regions can also increase the volume of objects that must be copied in a pause.

### 8.5. Pauses Affected by the Operating System

In `gc+cpu=info`, compare `User`, `Sys`, and `Real`:

- High `Sys` may relate to OS memory allocation/reclamation or I/O activity.
- `Real` much higher than `User + Sys` can indicate the process is not receiving enough CPU.
- Writing logs to a busy I/O device can cause unusual delays.
- On Linux, Transparent Huge Pages can cause stalls due to OS page compaction.

In some environments needing stable pauses, setting `-Xms` equal to `-Xmx` and using `-XX:+AlwaysPreTouch` can shift memory-touching cost to startup. Measure impact on startup time and RSS before applying.

## 9. Example Configurations by Goal

The examples below are starting points for benchmarking. They are not universal profiles for every service.

### 9.1. Balanced Configuration

Keep the default 200 ms pause target, bound the heap according to budget, and enable logging:

~~~bash
java -XX:+UseG1GC -Xms1g -Xmx3g -Xlog:gc*=info,gc+heap=info,gc+cpu=info:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Use when you want to cap maximum heap while still letting G1 automatically size the young generation and remaining heuristics.

### 9.2. Latency-Prioritized Experiment

~~~bash
java -XX:+UseG1GC -Xms1g -Xmx3g -XX:MaxGCPauseMillis=150 -Xlog:gc*=info,gc+phases=debug,gc+cpu=info:file=gc-latency.log:time,uptime,level,tags -jar app.jar
~~~

Compare with the baseline under identical load. Only keep the 150 ms target if p95/p99 request latency improves while throughput, CPU, and GC frequency remain within limits.

### 9.3. Throughput-Prioritized Experiment

~~~bash
java -XX:+UseG1GC -Xms2g -Xmx4g -XX:MaxGCPauseMillis=300 -Xlog:gc*=info,gc+heap=info:file=gc-throughput.log:time,uptime,level,tags -jar app.jar
~~~

A wider target can help reduce GC frequency and raise throughput, but check whether maximum pauses exceed the budget. Only increase heap if the host/container has enough RAM for native memory and other processes.

### 9.4. Memory-Constrained Container

~~~bash
java -XX:+UseG1GC -XX:MaxRAMPercentage=55 -XX:InitialRAMPercentage=20 -XX:MaxGCPauseMillis=200 -Xlog:os+container=info,gc*=info:file=gc-container.log:time,uptime,level,tags -jar app.jar
~~~

This example assumes the JVM sees the container's memory limit accurately. Measure RSS, committed heap, metaspace, direct buffers, and thread counts in the real environment. If the process still approaches the cgroup limit, reduce the heap budget or locate unexpected native memory growth.

## 10. A Repeatable Tuning Workflow

1. **State clear goals.** Define minimum throughput, p95/p99 latency, pause budget, memory limit, and CPU limits.
2. **Run a baseline.** Use G1 default settings, bounding `-Xmx` only when needed; enable GC logs and application metrics.
3. **Measure live set.** Observe post-GC heap at normal and peak load; distinguish live data from temporary allocations.
4. **Verify memory budget.** Sum heap, metaspace, direct memory, thread stacks, code cache, and native RSS within the cgroup.
5. **Tune heap first.** If heap max is hit and GC time is high, try raising heap if RAM permits; if the process has large headroom, there is no need to keep maximum heap overly high.
6. **Tune pause target second.** If GC pauses are the main latency driver, lower the target step by step; if throughput suffers and pauses still have budget headroom, relax the target.
7. **Read GC phases.** Determine whether pauses come from `Object Copy`, `Merge`/`Scan Heap Roots`, `Reference Processing`, mixed collections, or OS issues.
8. **Change one parameter at a time.** Save results so you know which change produced the effect.
9. **Re-run representative load.** Include warmup, sufficient duration, identical data, and identical CPU/RAM limits.
10. **Record the final configuration.** Save JDK build, container limits, JVM flags, GC logs, throughput, and p95/p99 latency.

Do not conclude from a single run. Multiple measurements are needed to separate real effects from noise caused by JIT warmup, CPU scheduling, caches, and background load.

## 11. Notable Heap Differences When Upgrading from JDK 26 to 27

| Item | JDK 26 | JDK 27 |
|---|---|---|
| Default collector in constrained environments | May select Serial GC via ergonomics | G1 is default in all environments if no collector is specified |
| G1 `MinHeapFreeRatio` | 40 | 0 |
| G1 `MaxHeapFreeRatio` | 70 | 100 |
| Marking initiation threshold name | `G1IHOP` already available | `G1IHOP` is the current name; old alias is deprecated |
| Default G1 pause target | 200 ms | 200 ms |
| Adaptive IHOP | Enabled by default | Enabled by default |

JDK 27 changes default collector selection in small environments and how Full GCs affect heap sizing through free-space ratios. When upgrading, check:

- Whether the application previously inadvertently used Serial GC in small containers.
- Whether containers have sufficient CPU and memory for G1 concurrent work.
- Whether JVM options use the deprecated old IHOP alias.
- Whether deployment scripts explicitly set `Min`/`MaxHeapFreeRatio`.
- Whether p95/p99, throughput, and RSS changed after switching JDKs.

If you want to keep Serial GC in small environments because benchmarks prove it suitable, you can select it explicitly with `-XX:+UseSerialGC`. JDK 27 still provides Serial GC; JEP 523's change does not remove this collector.

## 12. Configurations Not to Apply Out of Old Habit

- Do not fix the young generation with `-Xmn` or `NewRatio` when you want G1 to auto-tune pauses.
- Do not set `Xms = Xmx` merely assuming a fixed heap is always faster; consider memory budget and fluctuating load.
- Do not set an ultra-low `MaxGCPauseMillis` without measuring allocation rate and heap responsiveness.
- Do not change `G1IHOP` manually before checking Adaptive IHOP, marking duration, and old-gen allocation.
- Do not increase `G1HeapRegionSize` merely because humongous objects appear; measure region count and fragmentation first.
- Do not treat average GC log pauses as representative of tail latency.
- Do not use deprecated aliases or legacy GC options simply because they are temporarily accepted.
- Do not assume setting `-Xmx` equal to the container memory limit is safe.

## 13. Conclusion

Evidence-based G1 configuration starts from the memory budget and SLA, then tunes the pause target. On JDK 27, G1 is the default collector in all environments; ergonomic default max heap is typically based on 25% of memory visible to the JVM. G1 uses Adaptive IHOP and automatically sizes the young generation to balance pauses, throughput, and footprint.

Key principles:

- Set `-Xmx` based on live set and total process memory budget, not mechanically from host total RAM.
- Leave room for native memory, metaspace, direct buffers, thread stacks, and container headroom.
- Start with the default 200 ms pause target; decrease or increase only when data proves it necessary.
- Treat the pause target as a soft goal, not a hard SLA.
- Keep young generation and Adaptive IHOP in auto-tuning mode unless GC logs indicate a specific problem.
- Measure p95/p99, throughput, GC pauses, heap occupancy, Full GC, native RSS, and CPU throttling together.
- When upgrading from JDK 26 to JDK 27, note that G1 becomes default in small environments and free-ratio defaults change to 0/100.

A good configuration is one that meets the SLA with an appropriate footprint and operational cost on the actual production workload, not the configuration with the most JVM flags.

## Official References

- [Garbage-First Garbage Collector Tuning — Java SE 27](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html)
- [Garbage-First (G1) Garbage Collector — Java SE 27](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html)
- [Ergonomics — Java SE 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/ergonomics.html)
- [Factors Affecting Garbage Collection Performance — Java SE 27](https://docs.oracle.com/en/java/javase/27/gctuning/factors-affecting-garbage-collection-performance.html)
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [JEP 523 — Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523)
- [JDK 27 Release Notes — G1 defaults and heap free ratios](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [JDK 27: Default G1 in All Environments — Inside Java](https://inside.java/2026/07/20/quality-heads-up/)
