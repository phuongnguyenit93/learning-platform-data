# Pause-Time Goals and the Limits of Collector Guarantees

When configuring a Garbage Collector (GC), operators often set a goal such as "pause no longer than 200 ms" or choose a low-latency collector to protect request p99. However, a collector's **pause-time goal** is not a hard real-time guarantee. It is a signal for the collector to adjust how it works within the limits of the heap, CPU, allocation rate, live set, and workload.

For example, `-XX:MaxGCPauseMillis=200` in HotSpot is a soft target that some collectors like G1 use to balance collection set size and collection frequency. It does not guarantee every GC pause will be under 200 ms. A Full GC, evacuation failure, heap pressure, or another VM operation can still produce pauses longer than the goal.

To evaluate a collector accurately, distinguish:

- **Pause-time goal:** the collector's tuning target.
- **Observed pause:** the actual stop duration recorded in GC logs.
- **Application latency:** the request/job duration observed by users.
- **SLA/SLO:** the service objective defined by the system, typically covering percentiles, error rate, and measurement windows.
- **Hard real-time guarantee:** a provable time bound across all scenarios within a defined operating model.

General-purpose JVM collectors balance throughput, latency, or footprint through trade-offs; a single GC flag does not turn a Java application into a hard real-time system.

## 1. What Is a Pause-Time Goal?

A pause-time goal is a stop-duration target that the collector uses as input to its heuristics or collection scheduling policy. The collector tries to organize its work so pauses align with the target, while still having to reclaim enough memory and preserve correctness.

For some collectors, a pause goal can influence:

- Young generation or collection set size.
- Number of regions selected in a single pause.
- Degree of parallelism in GC work.
- When to start a collection or concurrent cycle.
- Trade-off between pause frequency and duration per pause.

This target is a **heuristic target**, not a guaranteed deadline. If live data is too large, allocation rate is too high, CPU is insufficient, or the heap is nearly exhausted, the collector may miss the goal.

### 1.1. Example of a Soft Goal

Launching HotSpot with G1 and setting a pause goal:

~~~bash
java -XX:+UseG1GC -XX:MaxGCPauseMillis=200 -jar app.jar
~~~

What this means:

- Selects G1 on HotSpot JDKs that support this option.
- Provides a 200 ms pause target to G1's policy.
- G1 may adjust the amount of work in the collection set to aim for the target.

What this does not mean:

- Every pause is capped at 200 ms.
- Request p99 is guaranteed to stay under 200 ms.
- GC will never run a Full GC.
- Total GC time in one minute is bounded.
- Every VM operation or safepoint is bounded to 200 ms.

### 1.2. Goal vs. Guarantee

| Concept | Meaning | Example |
|---|---|---|
| Goal/target | Target for an algorithm to optimize or steer toward | G1 attempts to steer pauses toward 200 ms |
| Measurement | Actual measured value in an executed workload | Largest pause in the recording was 310 ms |
| SLO | Service objective under a defined measurement method | 99% of requests complete under 250 ms over a 30-day window |
| Hard guarantee | Provable bound under system assumptions and model | A task must complete before its deadline in every considered case |

An application's SLO can be affected by GC, but it is not identical to GC pause time. Requests can be slow due to DBs, locks, queues, schedulers, or the network even without GC pauses. Conversely, a GC pause may affect zero requests if the system has sufficient queues/buffers and latency budget.

## 2. GC Pause and Application Latency Are Not the Same Metric

**GC pause** measures the duration application threads are stopped for a specific GC phase or VM operation. **Application latency** measures how long a request or business operation takes to complete.

The two metrics are related but do not map one-to-one:

- A stop-the-world pause can extend in-flight requests.
- Requests arriving during a pause may wait at a load balancer, socket, or queue.
- One request may span multiple pauses or wait further after a pause ends.
- High latency can stem from I/O or contention unrelated to GC.
- Concurrent GC can consume CPU and memory bandwidth while the application keeps running, slowing requests without a corresponding pause.

~~~mermaid
flowchart TD
    A["GC activity"] --> B["Stop-the-world pause"]
    A --> C["Concurrent GC work"]
    B --> D["Application threads pause"]
    C --> E["CPU / memory bandwidth contention"]
    D --> F["Can increase request latency"]
    E --> F
    G["DB / network / lock / queue"] --> F
    F --> H["Measure p50 / p95 / p99 latency"]
~~~

To conclude that GC affects requests, correlate timestamps between GC logs/JFR and request tracing or latency histograms.

### 2.1. An Example

Suppose the GC log records an 80 ms pause. During that same interval:

- Request A actively running on CPU may be paused and finish roughly the pause duration later.
- Request B, which has not reached the server yet, may only experience delay when sending or receiving the response.
- Request C waiting on a DB may not suffer the full 80 ms if DB wait dominates and timelines differ.

Therefore, do not mechanically add every pause to every request. Examine request timelines, thread states, and timestamps.

## 3. Collectors Optimize Pauses Differently

Collectors differ in algorithms, degree of concurrency, heap layout, and trade-offs. The label "low latency" does not mean every operation is pause-free.

| Collector | General Approach | Trade-offs to Note |
|---|---|---|
| Serial GC | GC runs mainly on a single thread; stops the application during phases | Simple, low footprint; pauses can be long with large heaps |
| Parallel GC | Uses multiple GC threads for throughput | Improves throughput, though pauses can be long |
| G1 | Region-based, collection sets and evacuation; combines concurrent marking with pauses | Aims for a pause goal without guaranteeing a hard bound |
| ZGC | Concurrent marking/relocation with barriers; pauses are typically very short in suitable workloads | Needs CPU and memory headroom; still has limits and stop phases |
| Shenandoah | Concurrent marking/evacuation with barriers | Reduces relocation pauses under suitable conditions; incurs concurrent overhead |

Details, capabilities, and support status depend on JDK, vendor, platform, and collector version. Before selecting, verify the collector is available and supported in the exact deployment runtime.

### 3.1. Throughput Collectors vs. Low-Latency Collectors

A throughput collector aims to complete as much application work as possible over total runtime. It may accept longer pauses in exchange for dedicating most CPU time to the application.

A latency-oriented collector aims to bound pauses or shift more GC work into concurrent phases. That typically requires:

- Sufficient CPU for GC and the application to run concurrently.
- Enough memory bandwidth.
- Heap headroom to allocate while GC is processing.
- Barriers when the application reads/writes references.
- More complex coordination policies.

Low latency is typically a trade-off, not a "free pause reduction".

## 4. G1 and MaxGCPauseMillis

G1 splits the heap into regions and picks a set of regions to collect in each collection pause. For young or mixed collections, G1 estimates the work required and can adjust the collection set to steer toward the pause goal.

`-XX:MaxGCPauseMillis` is a soft target for G1. A smaller value can cause G1 to choose smaller collection sets or alter collection cadence, but consequences can include:

- A smaller young generation.
- More frequent GCs.
- Higher proportion of time spent in GC.
- Lower throughput if collections become too frequent.
- Still missing the goal when live data is large or conditions are unfavorable.

Example:

~~~bash
java -XX:+UseG1GC -XX:MaxGCPauseMillis=100 -Xms2g -Xmx2g -jar app.jar
~~~

This is only an experimental configuration. You cannot conclude 100 ms is better than 200 ms without measuring pause distribution, throughput, heap occupancy, and CPU.

### 4.1. G1 Cannot Always Split Pauses to Hit the Target

G1 has to balance:

- Copying/evacuating live objects.
- Number of regions to process.
- Cost of scanning roots and remembered sets.
- Volume of objects allocated while the application runs.
- Destination space capacity for evacuation.

If selected regions contain too many live objects or large remembered sets, pauses can exceed the goal. If collection sets stay small to try to reduce pauses, the heap may not be reclaimed fast enough and the next collection arrives sooner.

### 4.2. Young, Mixed, and Full GC

In G1 logs, you may encounter collection types such as:

- **Pause Young (Normal):** collects young regions.
- **Pause Young (Concurrent Start):** young pause that also starts a concurrent marking cycle.
- **Pause Young (Mixed):** collects young regions plus selected old regions.
- **Pause Full (G1 Compaction Pause):** full collection/compaction when handling more severe conditions.

Log labels can vary across JDKs. A Full GC or evacuation failure can create pauses much longer than everyday targets.

## 5. ZGC and Low-Latency Goals

ZGC is designed to perform most marking and relocation work concurrently with application threads, keeping pauses typically very short in suitable workloads.

This does not mean ZGC provides a hard guarantee that pauses always remain below an arbitrary number. The runtime still needs brief coordination phases, and the application can still be slowed down by:

- Insufficient CPU for both the application and concurrent GC.
- Allocation rate exceeding reclamation capacity.
- Insufficient heap headroom.
- Allocation stalls or allocation pressure.
- Page faults, memory pressure, or container limits.
- Workloads with large live sets or hard-to-process object graphs.

Some ZGC versions support configuring a soft maximum heap size, for example:

~~~bash
java -XX:+UseZGC -Xms4g -Xmx8g -XX:SoftMaxHeapSize=6g -jar app.jar
~~~

The semantics and support of this option depend on the JDK version. Soft max is a heap management target, not a hard limit replacing `-Xmx`. Always verify with `java -XX:+PrintFlagsFinal -version` or the exact JDK documentation.

### 5.1. Concurrent Work Still Consumes Resources

When ZGC shifts work into concurrent phases, application threads can keep running while competing for:

- CPU cycles.
- Memory bandwidth.
- Cache hierarchy.
- Allocation capacity.

Therefore, a CPU-bound workload can lose throughput when concurrent GC works heavily, even if stop-the-world pauses are tiny. Evaluating a low-latency collector requires measuring pauses, request latency, CPU, and throughput together.

## 6. Shenandoah and Concurrent Collectors

Shenandoah uses concurrent marking and evacuation/compaction with barriers to reduce the relocation work performed during pauses. This design helps aim for short pauses even on relatively large heaps, though it still needs resources for concurrent GC work.

Do not infer that:

- All phases are concurrent.
- Pauses never exceed a threshold.
- The heap can be arbitrarily small.
- CPU available to the application is unaffected.

Each collector balances pause, throughput, footprint, and ability to handle allocation pressure differently. Rely on version-specific documentation and real workloads.

## 7. Reasons Pauses Exceed the Goal

A pause can exceed its goal due to many factors:

| Cause | Potential Impact |
|---|---|
| Large live set | Many live objects to scan/copy/evacuate |
| High allocation rate | Heap fills rapidly; collections must run frequently or urgently |
| Reference-heavy object graph | Increases cost of scanning and updating remembered sets |
| Evacuation failure | Collector lacks destination space and needs fallback handling |
| Full GC | Full-heap/compaction work can be lengthy |
| Low CPU quota or throttling | GC threads do not receive enough CPU to finish on schedule |
| Too many threads/roots | Increases root scanning and synchronization cost |
| JNI/native transitions | Can delay some threads reaching a safepoint |
| Slow safepoint rendezvous | Time waiting for threads to reach a safe state increases |
| Improper heap/region sizing | Collection set or GC cadence does not fit the workload |

A pause exceeding the goal does not automatically prove a collector bug. Identify which phase the pause belongs to, how much time went to reaching safepoint vs. GC work, and the heap/CPU conditions at that moment.

## 8. Safepoint Time and GC Pauses

A GC pause normally includes the time the VM stops application threads to run a GC phase, though logs can separate:

- **Time to safepoint (TTSP):** time from requesting a safepoint until required threads reach a safe state.
- **Time at safepoint:** time spent executing the VM operation while threads are stopped.

Hypothetical log example:

~~~text
Safepoint "G1CollectFull"
  Reaching safepoint: 75 ms
  At safepoint:       240 ms
~~~

In the example, 75 ms is rendezvous time; 240 ms is VM operation time at the safepoint. Looking only at total pause without separating the two parts can lead to optimizing the wrong thing.

GC logs and safepoint logs:

~~~bash
java -Xlog:gc*,safepoint:file=gc-safepoint.log:time,uptime,level,tags -jar app.jar
~~~

If reaching safepoint is high, look for late threads or JNI/native paths. If at-safepoint is high, analyze the corresponding GC phase or VM operation.

## 9. Pause Goals Do Not Control All Types of Pauses

A long pause may not be the kind of pause the pause goal tunes:

- Full GC or fallback collection.
- VM operations related to class unloading or deoptimization.
- Safepoints serving other runtime operations.
- Explicit GC requests if not disabled/adjusted.
- Slow thread rendezvous before GC begins.

Therefore, when a pause exceeds the target, first identify the event type and cause. Do not reflexively enlarge the heap or lower the pause goal.

### 9.1. Explicit GC

`System.gc()` can request the JVM to run GC per runtime policy. The impact of this call depends on the collector and flags such as `-XX:+DisableExplicitGC`; it is not an API for scheduling deadline-bound pauses.

Do not call `System.gc()` periodically to "keep the heap clean". Doing so can trigger unnecessary pauses or concurrent work while masking allocation/retention issues.

## 10. Pause Goals and Latency/Throughput/Footprint Trade-offs

A GC configuration must balance at least three objectives:

- **Latency:** pauses and impact on request tail latency.
- **Throughput:** remaining resources for application work after subtracting GC overhead.
- **Footprint:** amount of heap/native memory to retain and process/container RAM limits.

~~~mermaid
flowchart TD
    A["Collector configuration"] --> B["Latency"]
    A --> C["Throughput"]
    A --> D["Memory footprint"]
    B --> E["Trade-off by workload and SLA"]
    C --> E
    D --> E
~~~

Examples:

- Lowering the pause target can make GC collect more frequently, raising GC overhead.
- Using a concurrent collector can reduce pauses while consuming more CPU and memory bandwidth.
- Growing the heap can provide headroom and lower collection frequency, but increases footprint and can lengthen certain processing phases.
- Shrinking the heap can reduce footprint but cause frequent GC or allocation failures.

There is no optimal pause goal independent of workload and resources.

## 11. Heap Sizing Affects Ability to Meet Goals

A heap too small for the allocation rate and live set can force GC to run continuously. A heap too large can increase footprint and certain management/scanning costs depending on the collector.

Core parameters:

- `-Xms`: initial/minimum heap per JVM configuration.
- `-Xmx`: maximum heap limit.
- `-XX:MaxGCPauseMillis`: pause goal for collectors supporting the option.

Example:

~~~bash
java -Xms4g -Xmx4g -XX:+UseG1GC -XX:MaxGCPauseMillis=200 -jar app.jar
~~~

Setting `-Xms` equal to `-Xmx` can avoid some heap resizing in certain environments, while keeping a larger footprint from the start. In containers, you must account for native memory, metaspace, thread stacks, direct buffers, and memory allocated by native libraries.

### 11.1. Live Set Matters More Than Single Heap Occupancy

Heap occupancy is the amount of heap in use at measurement time. Live set is the amount of data kept alive after GC completes according to the corresponding measurement/collector.

If the live set occupies most of the heap, the collector has little space to absorb new allocations and must process large amounts of live data. Growing the heap can provide headroom, but it does not fix memory leaks or unbounded caches.

Inspect post-GC heap and multi-cycle trends instead of looking only at one heap-used snapshot.

## 12. Allocation Rate and Interval Between GCs

A high allocation rate exhausts allocation regions faster. If the collector cannot reclaim fast enough or lacks headroom, pauses can occur more densely or the application can hit allocation stalls.

A simple model:

~~~text
Time until allocation region exhaustion
  ≈ usable free space / allocation rate
~~~

This is only an intuitive estimate; collectors have multiple regions, TLABs, promotions, and concurrent allocations. Still, it shows the same pause goal is easier to meet at low allocation rates than at very high allocation rates.

Example:

| Hypothetical Headroom | Allocation Rate | Time to Consume Headroom |
|---:|---:|---:|
| 512 MiB | 64 MiB/s | about 8 s |
| 512 MiB | 256 MiB/s | about 2 s |
| 1 GiB | 256 MiB/s | about 4 s |

Figures are illustrative only. Headroom is not all free heap, and collectors can reclaim while allocation continues.

## 13. CPU Quotas and Container Limits

Collectors need CPU to run GC threads. In a container with a CPU quota, GC threads can be throttled when the process exhausts its quota. This can cause:

- Extended concurrent marking/relocation.
- Evacuation failing to keep pace with allocations.
- Slower pause work completion.
- CPU contention between application threads and GC threads.

If a container has 2 CPUs while configurations/observations were based on a many-core host, GC thread counts and effective throughput may be unsuitable. Check the JDK's cgroup/container awareness and actual CPU quota.

Inspection commands:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
~~~

Cross-check CPU usage, container throttling metrics, and GC logs. Do not simply raise `ParallelGCThreads` or `ConcGCThreads` if quota is insufficient; adding threads can worsen contention.

## 14. Reading GC Logs to Evaluate Pause Goals

On HotSpot, enable unified logging:

~~~bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

When reading logs, note:

1. Collector and JDK version.
2. Collection type: young, mixed, concurrent cycle, full.
3. Pause duration per event.
4. Pre-/post-GC heap used and live data after collection.
5. Evacuation/compaction outcome.
6. Safepoint reaching time and at-safepoint time if available.
7. Concurrent cycle duration and CPU.
8. Signs of allocation failure, evacuation failure, or Full GC.

Do not take only the maximum pause value. Compute distribution and frequency:

- p50/p95/p99 pause.
- Maximum pause in the window.
- Total pause time in the window.
- Pauses per minute.
- Intervals between pauses.

Hypothetical example:

| Metric over 10 Minutes | Collector A | Collector B |
|---|---:|---:|
| p95 pause | 85 ms | 28 ms |
| p99 pause | 170 ms | 55 ms |
| Max pause | 420 ms | 130 ms |
| Total pause | 3.2 s | 5.8 s |
| Throughput | 12,000 req/s | 11,300 req/s |

Collector B has lower pauses, yet total GC time and throughput differ. Selection depends on latency SLAs and throughput capacity, not a single column.

## 15. Measuring Application Latency Alongside GC

To determine whether pauses affect SLOs, collect:

- Request latency histograms p50/p95/p99/p99.9 if sample count suffices.
- Request rate, completed throughput, and error rate.
- GC pause timeline.
- CPU usage and throttling.
- Thread pool queues, monitor contention, and downstream latency.

If p99 spikes in the exact windows with large pauses, GC may be part of the cause. If p99 spikes while GC pauses are unchanged, investigate queueing, I/O, locks, or CPU contention.

### 15.1. Percentiles Require Sufficient Samples

Percentiles are statistics over a sample set. p99 of 100 requests essentially reflects just the last few samples and is noisy. Ensure enough requests and a measurement window matching real traffic.

Do not compare p99 across two collectors if:

- Offered load differs.
- One test has significantly fewer requests.
- Warm-up or cache state differs.
- Downstream services are in different states.
- Tests run under different CPU quotas or memory limits.

## 16. JFR to Correlate GC with Runtime

Java Flight Recorder can record GC events, heap summaries, allocations, CPU samples, thread states, and other runtime events depending on JDK/settings.

Start a recording:

~~~bash
jcmd <pid> JFR.start name=gc-analysis settings=profile duration=180s filename=gc-analysis.jfr
~~~

Inspect summary:

~~~bash
jfr summary gc-analysis.jfr
~~~

In Java Mission Control, examine:

- Garbage Collections and pause phases.
- Heap after GC and allocation rate.
- CPU load and execution samples.
- Thread park/monitor contention.
- Compilation or safepoint events if present in the recording.

JFR helps correlate events along a timeline. Available events and granularity depend on JDK version and recording configuration.

## 17. Methodically Tuning Pause Goals

Do not keep lowering the pause goal until logs show the numbers you want to see. A safer process:

### Step 1: Define Realistic SLOs

For example:

- Request p99 under 250 ms.
- Error rate below a defined threshold.
- Minimum throughput of 8,000 requests/s.
- Memory footprint within container limits.

The pause budget is only part of the latency budget. Do not set the GC pause target equal to the entire request latency SLO.

### Step 2: Capture a Baseline

Run a representative workload and record GC logs, JFR, latency histograms, CPU, and memory. Keep configuration, data, and offered load fixed.

### Step 3: Categorize Pauses

Separate young/mixed/full GC, safepoint rendezvous, and other VM operations. Determine whether long pauses come from large live data, evacuation failures, CPU throttling, or threads reaching safepoints late.

### Step 4: Change One Variable

For example, change the pause goal from 200 ms to 150 ms while keeping other factors fixed. Do not simultaneously change heap, collector, thread count, and workload.

### Step 5: Measure Trade-offs

Compare p95/p99/max pause, total GC time, throughput, CPU, allocation stalls, heap occupancy, and error rate.

### Step 6: Verify Across Multiple Runs

Repeat in fresh processes, across multiple load windows and cache states. Check both peak load and normal workload.

### Step 7: Controlled Rollout

Test on a canary or small group of instances. Monitor SLOs and have a rollback ready if throughput/error rate or memory pressure worsens.

## 18. Tuning Interpretation Example

Suppose a service using G1 is configured with:

~~~bash
-XX:+UseG1GC
-XX:MaxGCPauseMillis=200
-Xms4g
-Xmx4g
~~~

GC logs show p99 pause of 260 ms, with some pauses at 450 ms. Before lowering the target, ask:

1. Are the 450 ms pauses young/mixed or Full GC?
2. Are there evacuation failures?
3. How much time is spent reaching safepoint?
4. Are live set and post-GC heap trending upward?
5. Did allocation rate spike?
6. Is the container experiencing CPU throttling?
7. Did request p99 spike at the same timestamps?

If long pauses stem from Full GC after evacuation failure, lowering the target from 200 to 100 ms does not address the root cause. Examine headroom, live set, region availability, and allocation pressure.

If young pauses regularly exceed the goal due to large collection sets, adjusting the target can alter collection set size and collection frequency. Still, measure throughput and total GC time because smaller pauses can trade off for more frequent GCs.

## 19. Limits of Hard Real-Time on General-Purpose JVMs

Hard real-time requires deadlines provable under a deterministic system model. A collector with a pause goal is not enough to prove that.

Beyond GC, Java process latency is also affected by:

- JIT compilation and deoptimization.
- Class loading/initialization.
- Safepoints and VM operations.
- OS scheduling and CPU throttling.
- Page faults, memory pressure, and swap.
- Lock contention and thread scheduling.
- Native code, JNI, and drivers.
- Network, storage, and downstream dependencies.

Even if a collector achieves very low pauses in a benchmark, that does not prove the whole application has hard deadlines.

### 19.1. Soft Real-Time vs. Hard Real-Time

- **Soft real-time:** deadlines matter, yet occasional delays remain tolerable; service quality degrades when delayed.
- **Hard real-time:** missing a deadline is considered a system failure; provable time bounds are required.

Many web services, APIs, and batch jobs fall into latency-sensitive or soft real-time rather than hard real-time.

If hard real-time is required, specialized architecture, runtime, OS, and verification processes are needed; guarantees cannot be achieved merely by setting `MaxGCPauseMillis=1`.

## 20. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `MaxGCPauseMillis=200` guarantees every pause is under 200 ms | It is a soft pause goal for supporting collectors, not a hard cap |
| GC pause equals request latency | Request latency also includes queueing, CPU, I/O, locks, and downstream |
| Low-latency collectors have zero pauses | They still have synchronization phases and limits under adverse conditions |
| Lowering the pause goal always improves the application | It can increase GC frequency, overhead, and reduce throughput |
| G1 always meets the pause target | Heuristics can fall short when live set, allocation, or CPU are unfavorable |
| Full GC is also bounded by the pause goal | Full GC/fallback can exceed the target significantly |
| ZGC uses no CPU while the application runs | Concurrent GC consumes CPU and memory bandwidth |
| Increasing the heap always reduces pauses | It can increase footprint and does not fix live set/leaks |
| Low total pause means good p99 | You must correlate pauses with request latency and distributions |
| Safepoint reaching time is GC work | TTSP is rendezvous time; at-safepoint is VM operation time |
| A benchmark proves hard real-time | Benchmarks only describe observed runs, not all cases |
| No long pauses in GC logs means no tail latency | Tail latency can come from I/O, queues, locks, or CPU |

## Key Takeaways

A pause-time goal is a soft target for the collector to steer its work, not a guarantee that every pause or every request stays below a limit. G1's `-XX:MaxGCPauseMillis` guides heuristics toward the desired pause; it does not prevent Full GCs, evacuation failures, slow safepoint rendezvous, or other VM operations from exceeding the target.

Evaluating GC must combine pause distribution, total GC time, application latency percentiles, throughput, CPU, allocation rate, live set, and memory footprint. Concurrent collectors can shorten pauses while consuming CPU/bandwidth and still retaining stop phases. When tuning, define SLOs, classify pauses, capture a baseline, change one variable at a time, and validate on a representative workload. A pause goal does not create a hard real-time guarantee for the JVM or the application as a whole.
