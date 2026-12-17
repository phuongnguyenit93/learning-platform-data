# Parallel GC and Prioritizing Throughput

Parallel GC is a HotSpot garbage collector focused on **application throughput**. It uses multiple GC worker threads to perform stop-the-world collection phases, leveraging multiple CPU cores to shorten the time spent on a GC cycle compared to single-threaded execution on suitable workloads.

In HotSpot, Parallel GC typically combines Parallel Scavenge for the young generation and Parallel Old for the old generation. Both use multiple workers and have stop-the-world phases. This collector suits CPU-intensive or batch workloads where total processing time matters more than keeping every pause very short. In return, a collection can produce long pauses, especially when the heap is large or there are many live objects.

Prioritizing throughput does not mean Parallel GC ignores latency. HotSpot provides targets such as maximum pause time and GC time ratio, and can resize heap areas to balance goals. These targets act as guidelines for adaptive policies rather than hard real-time guarantees.

This lesson belongs to the Garbage Collectors section of the `RUNTIME_JVM_RUNTIME` module. It focuses on Parallel GC architecture, young/old generation collection, the meaning of throughput and pause goals, HotSpot configuration, reading GC logs, and evaluating the collector on real workloads.

## Objectives

After this lesson, you will be able to:

- Explain Parallel GC and its throughput-optimization goal.
- Distinguish the roles of Parallel Scavenge and Parallel Old.
- Describe the main phases of young GC and old/full GC.
- Understand why Parallel GC stops application threads and uses multiple GC workers.
- Explain `MaxGCPauseMillis`, `GCTimeRatio`, and adaptive sizing goals.
- Configure Parallel GC with common HotSpot flags.
- Read GC logs to assess pauses, throughput, heap occupancy, and promotion.
- Choose suitable workloads and tune the collector based on metrics.

## 1. What Is Parallel GC?

Parallel GC is a generational HotSpot collector that uses multiple GC threads to carry out collection work. It is designed to achieve high application throughput by reducing the total time the application spends in GC while utilizing multiple CPU cores during collection phases.

Application throughput can be broadly understood as the fraction of time the process spends executing application work rather than GC:

\[
\text{Throughput} =
\frac{\text{Application time}}
{\text{Application time} + \text{GC time}}
\]

For example, if over an observation interval the application runs useful work for 99 seconds and spends 1 second in GC, throughput by this definition is approximately 99%. This is an aggregate view; it does not describe individual request latency or individual pause durations.

### 1.1. Parallel GC and Stop-the-World

The main collection phases of Parallel GC are stop-the-world (STW). When an STW phase begins:

1. The JVM brings application threads (mutator threads) to the required safepoint state.
2. Application threads pause execution of Java code.
3. GC worker threads perform collection work in parallel.
4. Once the GC phase completes, the JVM resumes application threads.

Using multiple workers can make a collection phase finish faster on multi-CPU machines. However, during the pause, the application cannot process new requests on the paused threads. A long pause can still elevate p99/p999 latency or cause client timeouts.

### 1.2. Parallel GC Is Not Concurrent GC

The word "Parallel" refers to multiple GC workers executing work together. It does not mean GC runs concurrently with the application.

| Term | Meaning |
|---|---|
| Parallel GC work | Multiple GC workers collaborate on a collection phase |
| Stop-the-world | Application threads are paused during that phase |
| Concurrent GC work | GC workers run concurrently with application threads during certain phases |

Parallel GC primarily uses STW phases. Therefore, do not confuse Parallel GC with collectors that perform extensive concurrent phases such as G1, ZGC, or Shenandoah.

## 2. Two Core Components: Parallel Scavenge and Parallel Old

Parallel GC in HotSpot uses generational collection:

- **Parallel Scavenge** collects the young generation using multiple workers.
- **Parallel Old** collects the old generation using a parallel mark-compact algorithm.

The young generation typically consists of Eden and two survivor spaces. New objects are usually allocated in Eden. Objects surviving one or more young GCs can be moved to a survivor space or promoted to the old generation.

The old generation holds longer-lived objects. When the old generation comes under pressure or a full-heap collection is needed, Parallel Old can perform collection and compaction to create contiguous free space.

High-level diagram:

~~~text
Java heap
  |
  +-- Young generation
  |      |
  |      +-- Eden
  |      +-- Survivor 0
  |      +-- Survivor 1
  |              |
  |              +--> Young GC: Parallel Scavenge
  |                         |
  |                         +--> surviving objects to survivor
  |                         +--> aged objects promoted
  |
  +-- Old generation
         |
         +--> Old/Full GC: Parallel Old
                    |
                    +--> mark live objects
                    +--> compact and reclaim free space
~~~

This diagram illustrates logical structure only. Region sizes and adjustment policies can vary by heap, JVM flags, and adaptive behavior.

## 3. Young GC with Parallel Scavenge

Young GC typically occurs when Eden lacks enough space for an allocation request. Parallel Scavenge uses multiple workers to identify live objects in the young generation and relocate them.

### 3.1. High-Level Steps

A young collection usually performs the following tasks:

1. Pause application threads at a safepoint.
2. Identify roots and references from the old generation pointing into the young generation.
3. Traverse live objects in Eden and survivor spaces.
4. Copy live objects to the target survivor space or promote them to the old generation.
5. Update references to relocated objects.
6. Reclaim Eden and the source survivor space.
7. Resume application threads.

Parallel Scavenge distributes work across multiple workers. Workers can process different object areas, utilizing CPU during the pause.

### 3.2. Survivor and Object Age

Objects surviving young GC can be copied to a survivor space. The JVM tracks object age across survivals. When an object reaches an appropriate age threshold or when survivor space runs short, it can be promoted to the old generation.

Factors influencing promotion include:

- Object age.
- Size and volume of surviving objects.
- Capacity of survivor spaces.
- Tenuring threshold adjusted by the JVM.
- Memory pressure in the old generation.

Do not assume every object surviving a single young GC enters the old generation. Many objects may stay in survivor spaces for multiple cycles.

### 3.3. Promotion and Old-Generation Pressure

If many objects live long or survivor space is insufficient, the volume of promoted objects can increase. This fills the old generation faster and can trigger more frequent old/full GCs.

During investigation, inspect all of the following:

- Eden and survivor capacity before/after GC.
- Volume of surviving objects.
- Promoted volume.
- Old generation occupancy.
- Frequency and duration of old/full GCs.

Looking solely at young GC count is insufficient to conclude whether the collector is performing well or poorly.

## 4. Old GC with Parallel Old

Parallel Old is the old-generation collector, using multiple workers and a mark-compact algorithm. Old-generation collection can occur when the old generation faces allocation pressure, when promotion runs out of space, or when the JVM needs to run a Full GC.

### 4.1. Mark

GC identifies live objects by traversing from roots and reference relationships. Objects no longer reachable can be reclaimed.

### 4.2. Compact

After identifying live objects, Parallel Old can relocate them to form contiguous free space. Compaction reduces fragmentation and facilitates larger allocations in the old generation.

Relocating objects requires updating references. This part of the work can be time-consuming when there are many live objects or a large reference graph.

### 4.3. Why Can Old/Full GC Have Long Pauses?

The old generation usually contains longer-lived objects and many data structures retained by the application. When live data volume is large, GC must mark, process references, and compact more data.

Pauses can grow when:

- The heap is large and old generation occupancy is high.
- Many objects remain live.
- The reference graph is complex.
- Many references must be processed.
- Promotion fails or a Full GC is needed.
- CPU is constrained or GC workers contend with other workloads.

Increasing GC worker count does not always reduce pauses linearly. Memory bandwidth, internal synchronization, CPU caches, and sequential portions of work still bound speed.

## 5. Why Does Parallel GC Target Throughput?

Parallel GC fits when the primary goal is completing as much useful work as possible over total runtime. Examples:

- Batch processing.
- ETL jobs or batch data pipelines.
- Command-line tools running to completion.
- Internal services that can tolerate relatively long pauses.
- Workloads with ample CPU that do not require ultra-low per-request latency.

In these workloads, stopping the application briefly so GC can use multiple CPUs can be a sensible trade-off. If the collector reduces total time spent in GC and the application finishes more work, throughput can improve even if some pauses are long.

### 5.1. High Throughput Does Not Mean Low Latency

The two metrics answer different questions:

- Throughput: how much work does the system complete in a second or a minute?
- Latency: how long must a specific request wait to receive a result?

Parallel GC can deliver strong throughput while producing STW pauses long enough to degrade p99 latency. For latency-sensitive interactive systems, inspect pause distributions and tail latency, not total GC time alone.

### 5.2. Trade-offs Among Pause, Throughput, and Footprint

When tuning heap and GC, you usually balance:

1. Pause goal: limiting how long a single application stop lasts.
2. Throughput goal: limiting the percentage of time spent in GC.
3. Footprint goal: keeping heap and resource usage reasonable.

A tighter goal can force the JVM to enlarge allocation spaces, collect more often, or consume more CPU. No single configuration optimizes all three goals simultaneously for every workload.

## 6. Parallel GC Adaptive Sizing

Parallel Scavenge includes an adaptive sizing policy to adjust the sizes of Eden, survivor spaces, and generations based on allocation behavior and performance goals. Rather than fixing every heap region size, the JVM observes GC durations, live object volume, and allocation behavior to tune sizes.

Common goals/flags:

| Flag | Meaning |
|---|---|
| `-XX:MaxGCPauseMillis=N` | Maximum pause target in milliseconds |
| `-XX:GCTimeRatio=N` | Target ratio of GC time to application time |
| `-XX:+UseAdaptiveSizePolicy` | Enables adaptive sizing policy; typically enabled by default with Parallel GC on HotSpot |
| `-Xms<size>` | Configured initial/minimum heap size |
| `-Xmx<size>` | Maximum heap limit |

Flags and default values depend on the HotSpot version. Check on your actual JDK using `java -XX:+PrintFlagsFinal -version` or `jcmd <pid> VM.flags`.

### 6.1. MaxGCPauseMillis

Example:

~~~bash
-XX:MaxGCPauseMillis=200
~~~

This is a pause goal, not a hard limit guaranteeing every pause stays below 200 ms. The JVM may adjust young generation size or related parameters to try to meet the goal.

Setting the pause target too low may cause:

- A smaller young generation.
- More frequent GCs.
- Higher total time spent in GC.
- Lower throughput.

If the workload has many live objects or heavy old collections, the pause goal may not be met even after heap adjustments.

### 6.2. GCTimeRatio

`GCTimeRatio` sets a target ratio for GC time relative to application execution time. The conceptual formula for the target fraction is:

\[
\text{GC time fraction} \approx \frac{1}{1 + \text{GCTimeRatio}}
\]

For example, `GCTimeRatio` of 99 corresponds to a target of GC taking roughly 1% of total time in this ratio model:

\[
\frac{1}{1+99} = 0.01
\]

This is an adaptive goal rather than a hard cap. Setting a higher `GCTimeRatio` asks the JVM to aim for a lower GC time share, which may require a larger heap or adjusted allocation policies.

### 6.3. Heap Size and Adaptive Sizing

`Xms` and `Xmx` define the heap range the JVM is allowed to use. A heap that is too small can trigger frequent young/full GCs. A heap that is too large can inflate footprint and cause certain collections to process more data.

Setting `Xms` equal to `Xmx` can reduce heap resizing in some environments, but also makes the JVM commit more memory upfront. Account for container memory limits and other processes on the machine.

Do not increase `Xmx` as a first reflex when GC runs frequently. First determine allocation rate, live set, promotion rate, heap occupancy, and Full GC causes.

## 7. Configuring Parallel GC on HotSpot

To select Parallel GC, use:

~~~bash
java -XX:+UseParallelGC -jar application.jar
~~~

An example configuration for a batch workload:

~~~bash
java -XX:+UseParallelGC -Xms4g -Xmx4g -XX:MaxGCPauseMillis=500 -XX:GCTimeRatio=99 -XX:ParallelGCThreads=8 -jar batch-job.jar
~~~

This is an illustrative configuration only, not a default recommendation. Choose heap, pause goal, throughput goal, and GC worker count based on workload, CPU quota, memory limit, and measurements.

### 7.1. ParallelGCThreads

`ParallelGCThreads` sets the number of parallel workers HotSpot uses for certain GC phases. If the worker count is too low, GC may underutilize CPU. If too high:

- GC workers compete for CPU with the application and other processes.
- Marginal gains diminish due to memory bandwidth limits.
- Context switching and synchronization overhead increase.
- In containers with low CPU quotas, overly high settings can cause throttling.

The JVM usually selects an ergonomic value based on available CPUs and runtime settings. Override only when measurements show the default choice is unsuitable.

### 7.2. Confirm Which Collector Is Actually Used

Do not rely solely on the command line. Check flags and startup logs:

~~~bash
java -XX:+PrintCommandLineFlags -XX:+UseParallelGC -version
~~~

For a running process:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.info
~~~

Printed flag names and details depend on the version. The goal is to confirm the runtime is using the intended collector and parameters.

### 7.3. Do Not Assume Parallel GC Is the Default Collector

The default collector can change by JDK, machine class, and HotSpot ergonomic policies. Many modern HotSpot builds select G1 in typical server configurations, though you should not assume this across every distribution or environment.

To evaluate Parallel GC, specify `UseParallelGC` explicitly in your test and record the JDK version and actual flags.

## 8. Reading Parallel GC Logs

GC logs show when collections happen, collection types, pause times, heap occupancy before/after, and sub-phases recorded by the JVM.

On HotSpot JDK 9 and later, unified logging can be enabled with:

~~~bash
java -XX:+UseParallelGC -Xlog:gc*,gc+heap=info,gc+ergo=debug:file=gc.log:time,uptime,level,tags -jar application.jar
~~~

To see available tags and log levels on your runtime, check the unified logging help for that JDK. Debug-level logging can produce large volumes of data; enable only when needed and watch overhead.

### 8.1. What Information to Read

When inspecting GC logs, focus on:

- Collection type: young, full, or corresponding Parallel GC event.
- Start and end timestamps.
- Pause duration.
- Heap occupancy before and after GC.
- Eden/survivor/old generation before and after.
- Promoted object volume.
- Worker count or parallel phase info if logged.
- Collection reason or allocation failure if recorded.

Do not judge from a single log line. Inspect a sequence of GCs to see trends.

### 8.2. Illustrative Log Example

A log line may look broadly like:

~~~text
[...][info][gc] GC(12) Pause Young (Allocation Failure) 1024M->256M(4096M) 45.2ms
~~~

Illustrative meaning:

- `GC(12)`: event ID for the 12th GC in the process.
- `Pause Young`: an STW young collection.
- `Allocation Failure`: Eden or the young allocation space lacked room for the next request.
- `1024M->256M`: heap occupancy before and after collection in the active log format.
- `(4096M)`: current/reported heap capacity in the log line.
- `45.2ms`: pause duration.

Exact formatting varies by JDK and log level. Do not assume every Parallel GC build prints this exact string.

### 8.3. Identifying Issues Across a GC Sequence

| Symptom | Possibilities to Check |
|---|---|
| Continuous Young GC | High allocation rate, small Eden, or workload creating many short-lived objects |
| Old generation growing after every young GC | High promotion rate or large live set |
| Frequent Full GC | Old generation short on space, promotion failure, explicit GC, or other runtime causes |
| Gradually increasing young pauses | Rising surviving object volume, larger young area, or higher scan/copy cost |
| Very long old/full pauses | Large live data, expensive compaction, constrained CPU, or large heap |
| High GC time ratio | Unsuitable heap sizing, allocation, retention, or worker settings |
| High heap after Full GC | Large live set, retention, or memory leak needing investigation |

These are directional indicators, not final diagnoses. Cross-check with heap dumps, allocation profiles, request rates, and CPU.

## 9. Measuring Throughput and Latency

Because Parallel GC prioritizes throughput, evaluation must measure both useful work and pauses.

### 9.1. Metrics to Collect

- Throughput: requests/second, records/second, or job completion time.
- GC time: total time and percentage of time spent in GC.
- Pause distribution: p50, p95, p99, and longest pause.
- Young/full GC frequency.
- Heap occupancy before and after collection.
- Promotion rate and old generation occupancy.
- CPU usage of application and GC workers.
- Container throttling or CPU quota.
- Allocation rate and live set.

### 9.2. Measure on a Representative Workload

Do not conclude Parallel GC is better from a short run alone. Always:

1. Use the same JDK, heap size, and input data across runs.
2. Keep load, concurrency, and run duration equivalent.
3. Separate warm-up from the measurement window if the app has JIT warm-up.
4. Run multiple iterations to reduce system noise effects.
5. Capture GC logs and application metrics over the same period.
6. Compare throughput alongside pause distribution, not a single metric.

For batch jobs, total completion time for the entire workload may be the primary metric. For interactive services, also examine tail latency and timeouts.

## 10. When Should You Choose Parallel GC?

Parallel GC is often worth testing when:

- The workload favors throughput over low latency.
- The machine has multiple CPUs and GC can use multiple workers.
- The application can tolerate relatively long STW pauses.
- It is a batch or run-to-completion job rather than serving requests with strict latency SLAs.
- Live set and allocation patterns fit generational collection.

The following workloads need careful evaluation:

- API servers with very low p99 SLAs.
- Real-time or near-real-time applications.
- Systems with high request concurrency that cannot tolerate long STW pauses.
- Workloads with very large live sets where old/full GC becomes expensive.
- Containers with tight CPU quotas where many GC workers contend with application threads.

In latency-sensitive cases, compare against G1, ZGC, or Shenandoah if supported by the JDK. Collector selection must rely on workload metrics rather than names or general assumptions.

## 11. Common Tuning Scenarios

### 11.1. Young GC Too Frequent

Check allocation rate, Eden size, and object lifetimes. If the app creates many short-lived objects, frequent young GC can be normal. If total pause or GC time is too high, check whether unnecessary allocations can be reduced or the heap adjusted.

Do not enlarge the young generation indefinitely. A larger young generation can reduce collection frequency, but lengthens individual pauses and leaves less room for the old generation.

### 11.2. High Promotion Rate

Inspect long-lived objects, survivor occupancy, tenuring threshold, and old generation. High promotion may indicate the workload retains objects longer, caches are growing, or data is being retained unexpectedly.

If retention is suspected, use a heap dump and dominator tree to find what holds the live set.

### 11.3. Frequent Full GC

Find the exact cause in logs:

- Old generation nearly full.
- Insufficient room for promotion.
- Explicit GC from application or libraries.
- Allocation patterns creating many long-lived objects.
- Heap too small for the live set.

Do not just increase `Xmx`. If the live set truly grows continuously, a larger heap may only delay Full GC without resolving retention.

### 11.4. Long Pauses

Check collection type and live object volume. Young pauses can grow when the volume of objects to copy is large. Old/full pauses can grow when many objects must be marked and compacted.

If the pause goal was set too low, try adjusting the target to match the actual SLA and compare throughput. If very short pauses are required, consider another collector after measuring.

### 11.5. GC Consuming Too Much CPU

Check GC worker count, available CPUs, container quota, and CPU contention with the application. Lowering `ParallelGCThreads` can reduce contention, but also stretches GC duration. Change only after measuring both pauses and throughput.

## 12. Parallel GC Tuning Workflow

A controlled process:

1. **Record baseline:** JDK, JVM, collector, heap, CPU, container limits, and command line.
2. **Measure workload:** throughput, latency, allocation rate, GC time, and pause distribution.
3. **Read logs:** classify young/full GC, promotion, occupancy, and collection causes.
4. **Identify bottlenecks:** allocation, live set, heap sizing, CPU workers, or downstream.
5. **Choose one change:** e.g., heap size, pause goal, `GCTimeRatio`, or `ParallelGCThreads`.
6. **Re-run the same workload:** keep all other conditions as identical as possible.
7. **Compare results:** throughput, tail latency, GC time, heap footprint, and CPU.
8. **Verify stability:** run long enough to observe GC cycles and live set fluctuations.
9. **Document configuration:** save JVM flags and metrics for reproducibility.

Do not change multiple flags at once. If throughput improves while p99 latency breaks the SLA, that configuration does not fit service requirements.

## 13. Deployment and Analysis Example

Suppose a batch job processes 20 million records. Each record creates some temporary objects, most of which do not survive a single young GC. The job runs on a 16-CPU machine and can tolerate pauses of a few hundred milliseconds.

A test configuration might start with:

~~~bash
java -XX:+UseParallelGC -Xms4g -Xmx4g -XX:ParallelGCThreads=8 -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar batch-job.jar
~~~

After running, collect:

- Total job completion time.
- Count of young GCs and Full GCs.
- Total GC time.
- Longest pause and pause percentiles.
- Heap occupancy after collections.
- CPU usage and throttling levels.

If logs show frequent young GCs with short pauses, a stable old generation, and low total GC time, tuning may be unnecessary. If Full GCs repeat and post-GC old generation still occupies most of the heap, investigate live set or retention before enlarging the heap.

This example illustrates the workflow only; 4g and 8 workers are not standard settings for every batch job.

## 14. Comparing Parallel GC with Other Collectors

| Criterion | Parallel GC | G1 | ZGC/Shenandoah |
|---|---|---|---|
| Primary goal | Throughput | Balance throughput and pauses | Low pauses |
| Collection | Generational, main phases STW | Region-based, concurrent and STW phases | Extensive concurrent work, short STW phases |
| Pauses | Can grow with large heap/live set | Pause goal, not hard real-time | Designed to minimize pauses, varies by version/config |
| CPU | Can use multiple workers during pauses | Uses CPU for concurrent and STW work | Uses CPU for concurrent work |
| Best suited for | Batch, throughput-oriented | General-purpose server workloads | Latency-sensitive workloads or large heaps |

This is a directional comparison. Exact capabilities and behavior vary by JDK, collector version, platform, and configuration. Benchmark on the same workload rather than choosing from a table alone.

## 15. Common Misconceptions

1. **"Parallel GC runs concurrently with the application."** False. Parallel refers to multiple GC workers; main collection phases are stop-the-world.
2. **"Parallel GC is always faster than other collectors."** False. It targets throughput and fits specific workloads, CPUs, and heaps.
3. **"High throughput means low latency."** False. STW pauses can inflate tail latency even when total GC time is low.
4. **"Every object surviving young GC is promoted."** False. Objects can be copied to survivor spaces and live through multiple cycles.
5. **"Increasing `ParallelGCThreads` always shortens pauses."** False. CPU quotas, memory bandwidth, and contention limit gains.
6. **"`MaxGCPauseMillis` is a hard limit."** False. It is a target for the adaptive sizing policy.
7. **"`GCTimeRatio=99` guarantees GC always takes exactly 1%."** False. It is a ratio goal, not a guarantee.
8. **"Frequent Full GC just requires increasing `Xmx`."** False. Distinguish a small heap from a growing live set, promotion failures, or explicit GC.
9. **"A larger heap is always better."** False. A larger heap increases footprint and can make some collection phases process more data.
10. **"Parallel GC is the default collector on every JDK."** False. Defaults depend on version, platform, and ergonomics; verify the active collector.

## 16. Production Readiness Checklist for Parallel GC

- Verified JDK, JVM vendor/version, and actual collector.
- Measured a representative workload, not just a brief test run.
- Recorded throughput and latency, including p95/p99 for services.
- Checked young/full GC frequency and pause distribution.
- Inspected promotion rate and old generation occupancy.
- Checked CPU quota, GC worker count, and CPU contention.
- Verified `Xms`, `Xmx`, `MaxGCPauseMillis`, and `GCTimeRatio`.
- Confirmed container or machine memory limits accommodate heap plus native memory.
- Saved GC logs and configuration for reproducibility.
- Prepared a rollback plan to the prior configuration if SLA or throughput degrades.

## Conclusion

Parallel GC is a throughput-oriented generational collector in HotSpot. Parallel Scavenge collects the young generation and Parallel Old collects the old generation using multiple workers. Its primary collection phases are stop-the-world; using multiple workers leverages CPU to finish GC faster, but does not eliminate pauses for the application.

Goals like `MaxGCPauseMillis` and `GCTimeRatio` guide adaptive sizing, but are not hard real-time guarantees. Effective tuning requires measuring throughput, pause distribution, allocation, promotion, live set, CPU, and heap occupancy on a representative workload. Parallel GC typically fits batch jobs or systems prioritizing total work completed; for latency-sensitive applications, compare additional collectors and confirm with data before deploying.
