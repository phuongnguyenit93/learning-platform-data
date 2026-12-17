# Choosing a Collector by JDK, Workload, and Operational Goals

The garbage collector (GC) directly affects the latency, throughput, CPU, and memory that a Java application requires. One collector may keep pauses short while using additional CPU for concurrent work; another collector may achieve high throughput while pausing application threads longer during collection cycles. Therefore, there is no single best collector for every application. Selection must be based on the JDK version and distribution in use, workload characteristics, latency/throughput goals, and the CPU/memory budget of the JVM or container.

Collector selection is a verifiable operational decision. First, measure allocation rate, live set, heap size, object lifetimes, CPU quota, memory limit, and p95/p99 latency. Next, select an appropriate collector as a baseline, run the same workload across available options, and compare the results. A collector's name or an isolated pause metric cannot substitute for measurement in the actual deployment environment.

## 1. How does GC impact the runtime?

The Java heap holds most objects created by the application. When objects are no longer reachable from GC roots, the GC can reclaim their memory regions. Depending on the algorithm, a collector may mark live objects, copy/move objects, compact memory, or perform part of its work concurrently with application threads.

Two key concepts when choosing a GC:

- **Stop-the-world (STW):** certain GC phases pause application threads. During a pause, in-flight requests cannot progress; long or frequent pauses affect latency.
- **Concurrent GC:** the collector performs part of its work while application threads continue running. This can reduce pause duration, but GC threads compete with the application for CPU and memory bandwidth.

A collector may combine both. "Concurrent" does not mean zero pauses; "low pause" does not mean zero CPU consumption. When evaluating, inspect at least:

- Pause duration and pause frequency.
- Total GC CPU time or CPU share.
- Throughput and CPU time per request/job.
- Allocation rate, live set, and post-GC heap occupancy.
- RSS/container memory, direct memory, and native headroom.
- Timeout rate, p95/p99 latency, and behavior under increasing load.

## 2. Factors to identify before selecting

### 2.1. JDK version and distribution

Available collectors depend on the JDK, vendor, operating system, architecture, and how the JVM was built. Do not take a JVM command from a development machine and assume every production image supports the same collector.

Before testing, record:

- Full runtime version, e.g., output of `java -version`.
- JDK vendor and build type.
- Operating system, CPU architecture, and execution environment (bare metal, VM, container).
- Current JVM options, especially `-Xms`, `-Xmx`, and GC flags.
- The collector actually initialized by the JVM after ergonomics and configuration are applied.

In common HotSpot builds, G1 is the default collector for server configurations starting from JDK 9. However, the actual default depends on ergonomics, configuration, version, and distribution. Do not infer the active collector solely from the absence of GC flags passed to the application.

Serial, Parallel, and G1 are present in common HotSpot builds. ZGC became a production feature in JDK 15; Generational ZGC was added in JDK 21, and selection/default modes evolved in subsequent JDK releases. Shenandoah is included in certain builds/vendors but is not uniformly provided across all JDKs. Always verify documentation for the exact runtime being deployed.

### 2.2. Workload characteristics

Measure a representative workload before selecting:

| Characteristic | Question to answer |
|---|---|
| Allocation rate | How many MiB of objects does the application create per second? Are there bursts? |
| Live set | After appropriate GC cycles, how many objects remain retained? |
| Object lifetime | Do most objects die quickly or survive long-term? |
| Object size | Are there many large arrays/objects or special allocations? |
| Heap size | What are the actual heap size and planned `-Xmx`? |
| Concurrency | How many requests, workers, or consumers are active concurrently? |
| Workload pattern | Is load relatively steady, bursty, batch, streaming, or peak-hour driven? |
| Latency | What are the p95/p99 targets and maximum acceptable pause? |
| Throughput | How many requests/jobs per second must be achieved? |

### 2.3. CPU and memory limits

Concurrent collectors may need extra CPU to mark, relocate, or compact objects while the application is running. If a container has few vCPUs or experiences frequent throttling, CPU consumed by GC can compete directly with requests. Conversely, a throughput-oriented collector may use many GC workers during STW phases and produce CPU bursts.

Memory limits also matter. Some collectors require additional memory regions or metadata to perform concurrent work; the amount of native memory and headroom varies by collector, heap, JDK, and workload. If `-Xmx` already occupies nearly the entire memory limit, the process can be OOM-killed even before the heap fills up.

## 3. Comparing common collectors

| Collector | Primary focus | Pause characteristics | Considerations |
|---|---|---|---|
| Serial GC | Simplicity, small workloads or low CPU | GC runs primarily on a single thread; pauses can grow long as heap/dataset grows | Low background overhead, but struggles with large heaps or strict latency |
| Parallel GC | Throughput | Major collection phases are STW but use multiple GC workers in parallel | Can achieve high throughput; pauses and latency variance can be large |
| G1 GC | Balancing throughput and pauses on medium/large heaps | Combines concurrent marking with STW evacuation phases | Still has pauses; pause target is a soft goal and requires tuning per workload |
| ZGC | Low latency, large heaps, or very short pause requirements | Most major work happens concurrently; pauses are typically very short | May require extra CPU and memory headroom; verify build/JDK |
| Shenandoah | Low latency with concurrent compaction | Most reclamation/compaction work runs concurrently, though some pauses remain | Availability and support depend on build/vendor; requires benchmarking |

The descriptions above are general guidance, not performance guarantees. Results depend on JDK, collector mode, heap, live set, allocation pattern, CPU quota, and specific configuration.

### 3.1. Serial GC

Serial GC performs GC work primarily using a single thread. This reduces overhead from managing multiple GC workers and can suit small applications, small heaps, processes running on a single CPU, or short-lived programs.

Common advantages:

- Simple structure, low footprint and background activity.
- Reasonable for command-line tools or very small services with constrained heaps.
- Easy to use as a baseline for resource-constrained environments.

Limitations:

- GC does not leverage multiple cores for parallel processing.
- When heap or live set is large, pauses can become long.
- Generally unsuitable for high-throughput services or strict latency requirements.

Example collector selection:

```bash
java -XX:+UseSerialGC -Xms128m -Xmx512m -jar small-tool.jar
```

The heap values only illustrate syntax. Measure the actual application and verify memory limits before using.

### 3.2. Parallel GC

Parallel GC (also called the throughput collector) uses multiple GC workers to perform major collection phases. It typically fits workloads that prioritize total work completed per unit of time, such as batch jobs, background processing, or services with wider pause tolerance.

Advantages:

- Utilizes multiple cores during parallel GC phases.
- Can achieve good throughput when sufficient CPU capacity is available.
- Worth benchmarking for batch or data-intensive workloads.

Limitations:

- Major GC phases are STW, so requests can be paused during collection.
- Pauses can grow when heap/live set is large or during allocation bursts.
- If CPU quota is low, GC workers and application threads can contend for CPU capacity.

Example:

```bash
java -XX:+UseParallelGC -Xms2g -Xmx2g -jar batch-worker.jar
```

Do not choose Parallel simply to "use all CPU." Verify that throughput improves and pauses stay within acceptable bounds.

### 3.3. G1 GC

G1 (Garbage-First) divides the heap into regions and prioritizes collecting regions that yield the most reclaimable memory at reasonable cost. G1 combines concurrent marking phases with STW evacuation phases. It is designed to balance throughput and pauses, especially on medium and large heaps.

Advantages:

- Can collect subsets of regions rather than compacting the entire heap every cycle.
- Supports a pause target so the JVM can adjust the amount of work in certain cycles.
- A common baseline for many HotSpot server applications.

Limitations and areas to monitor:

- Pauses still occur; `MaxGCPauseMillis` is a soft goal, not an SLA or hard limit.
- Setting the pause target too low can force G1 into more frequent/smaller collections, hurting throughput or altering occupancy.
- Very large objects may be handled via humongous regions; continuous large allocations can pressure region placement.
- Inspect evacuation failures, humongous allocations, mixed GCs, and old-generation occupancy trends in logs when anomalies appear.

Example:

```bash
java -XX:+UseG1GC -Xms2g -Xmx2g -XX:MaxGCPauseMillis=200 -jar service.jar
```

`200` ms is only an illustrative pause target value, not a guarantee that every pause will be under 200 ms. Choose targets based on SLOs and load test results.

### 3.4. ZGC

ZGC is a collector geared toward low latency, performing most heavy work such as marking and relocation concurrently with application threads. STW phases are kept very short by the collector's design. ZGC is often worth testing when an application has a large heap or p99 latency requirements sensitive to GC pauses.

Advantages:

- Pauses are typically very short compared to traditional STW collectors.
- Can handle large heaps while keeping stop times low.
- Generational ZGC leverages object lifetime differences to handle young and long-lived objects more efficiently in suitable workloads.

Considerations:

- Concurrent work uses CPU while the application runs; a low CPU quota can reduce capacity available for business logic.
- Requires adequate memory headroom for collector operations and native/runtime needs.
- Effectiveness depends on allocation rate, live set, heap size, JDK, and the active ZGC mode.
- Generational and non-generational modes have different support histories across JDKs; do not copy flags from guides targeting other versions.

Example selecting ZGC on a supporting runtime:

```bash
java -XX:+UseZGC -Xms4g -Xmx4g -jar latency-sensitive-service.jar
```

Before deploying, confirm the JDK supports the desired mode and measure CPU, RSS, pauses, throughput, and p99. Shorter pauses do not guarantee lower total operating cost.

### 3.5. Shenandoah

Shenandoah is a low-pause collector that uses concurrent techniques to mark and compact the heap while application threads continue running. It can suit latency-sensitive workloads and large heaps if supported by the deployed JDK/vendor.

Advantages:

- Aims to reduce pauses by shifting much of the reclamation/compaction work into concurrent phases.
- Can fit services with strict latency goals and workloads large enough to benefit from concurrent collection.

Considerations:

- Concurrent work consumes CPU and can increase contention with the application.
- Memory headroom and behavior under high allocation rates must be measured.
- Not every JDK distribution enables or bundles Shenandoah.
- Compatibility, configuration flags, and version characteristics must be verified for the specific vendor/JDK.

If supported by the runtime, you can test:

```bash
java -XX:+UseShenandoahGC -Xms4g -Xmx4g -jar latency-sensitive-service.jar
```

If the JVM reports that the flag is unrecognized or unsupported, do not force that configuration on that build. Use an approved supporting distribution or benchmark another available collector.

### 3.6. Epsilon GC and special options

Epsilon is a no-op collector that does not reclaim memory. It can be useful for benchmarking, testing allocation behavior, or very short-lived processes with a pre-calculated heap budget. When the heap fills up, the application has no GC to reclaim memory and can terminate with `OutOfMemoryError`.

Epsilon is not a typical choice for long-running services. Use it only in controlled environments with clear objectives, heap limits, and bounded execution time.

CMS is an example of an older collector removed from newer JDKs (CMS was removed in JDK 14). Do not copy CMS configurations from legacy documentation or applications into modern runtimes.

## 4. Choosing a collector by operational goal

You can start with the following guidance matrix, then verify with benchmarks:

| Goal/workload | Collector to test | Conditions to verify |
|---|---|---|
| Small CLI, small heap, few cores | Serial | Short run time, pauses do not impact experience |
| Throughput-prioritized batch, pauses acceptable | Parallel | Enough CPU cores; total batch time improves and pauses do not break deadlines |
| Server service balancing latency and throughput | G1 | p95/p99 pauses, GC CPU, and heap occupancy meet SLO |
| Latency-sensitive service, large heap | ZGC or Shenandoah if supported | CPU headroom, native memory, p99, and throughput remain within targets |
| High-allocation workload, many short-lived objects | G1/Parallel as baseline; test concurrent collectors when latency goals require | Allocation rate, young collections, GC CPU, and pauses |
| Large live-set workload | Benchmark G1/ZGC/Shenandoah depending on JDK and goal | Heap headroom, marking/relocation duration, RSS, and CPU |

The matrix is not an automated selection rule. For example, a batch job with a tight latency deadline might still need a low-pause collector; a small service running on one vCPU may lack the CPU needed to benefit from a concurrent collector. Choose based on real SLOs, not application category names.

### 4.1. When prioritizing throughput

Measure total requests/jobs completed per time window, CPU time per unit of work, and pause times. Parallel can be a good option when spare CPU exists and pauses are acceptable. G1 can also achieve suitable throughput if the workload is balanced. Do not assume high CPU utilization alone is good; confirm actual throughput rises while errors/latency stay within limits.

### 4.2. When prioritizing p99 latency

Measure pause distribution and correlation between GC events and request latency. G1 can satisfy many typical server applications if heap and allocation are controlled. If GC pauses are the primary cause pushing p99 past SLO, benchmark ZGC or Shenandoah on a supporting JDK/build. Also verify that I/O wait, locks, or CPU throttling are not larger contributors.

### 4.3. When CPU quota is constrained

Concurrent collectors can starve the application of CPU for requests. With small quotas, benchmark total CPU seconds/request and p99, not just pauses. A collector producing shorter pauses while taking extra CPU can lower throughput. Monitor CPU throttling and runnable thread count when comparing.

### 4.4. When memory limit is tight

Calculate total heap, native memory, and headroom before selecting. A collector needing extra native structures or free space for concurrent work may be unsuitable if the container runs close to its memory limit. Track RSS/container working set, direct buffers, metaspace, code cache, and thread stacks alongside the heap.

## 5. Memory budgets must include the collector

Do not set `-Xmx` to the container's entire memory limit. The Java process also uses memory for:

- Metaspace and class metadata.
- Code cache and JIT compiler.
- Thread stacks.
- Direct/off-heap buffers.
- Native memory of the JVM and JNI libraries.
- Internal structures, metadata, and working regions of the collector.
- Agents, profilers, TLS/compression, and other native libraries.
- A reserve buffer for load fluctuations and measurement error.

You can use a budgeting model:

\[
M_{limit} \geq M_{heap} + M_{native} + M_{headroom}
\]

Where `M_native` includes the native groups listed above, including GC-related portions; `M_headroom` is the reserve. This is a planning model, not a direct sum of every metric because some committed/reserved figures can overlap or remain non-resident. When validating inside a container, use RSS/working set and platform memory metrics.

Two collectors with the same `-Xmx` can still exhibit different RSS and CPU. Therefore, benchmarks must record both heap occupancy and total process/container memory.

## 6. Process for selecting and verifying a collector

### Step 1: Record the current runtime baseline

Collect:

- `java -version`, vendor, OS/architecture, and JVM configuration.
- Active collector, `-Xms`, `-Xmx`, and related GC flags.
- CPU quota/limit, memory limit, and instance count.
- Throughput, p50/p95/p99, timeout/error rate.
- Allocation rate, heap after GC, estimated live set, and GC pauses.
- GC CPU, process CPU, throttling, and RSS/container memory.

### Step 2: Determine whether bottlenecks are GC-related

Correlate GC timestamps with latency spikes. If p99 is high without overlapping GC pauses, further investigate I/O, locks, queues, scheduler, and dependencies. If GC CPU is high while pauses are short, concurrent work may be contending for CPU. If post-GC occupancy climbs steadily, investigate retention/live set before merely switching collectors.

### Step 3: Select available collectors

Only test collectors supported on the exact JDK/vendor. Use a baseline collector and an alternative with a clear rationale. Avoid changing JDK, heap size, GC flags, and application code simultaneously because it becomes hard to tell which factor produced the outcome.

### Step 4: Run the same workload

Keep equivalent:

- Application build and input dataset.
- Target throughput, concurrency, and warm-up duration.
- CPU/memory limits and instance count.
- `-Xms`/`-Xmx` when the goal is a pure collector comparison.
- Measurement duration long enough to span multiple GC cycles and representative load phases.

After comparing collectors under the same heap, you can perform a separate tuning round for the chosen collector. Separating the two phases helps distinguish algorithmic gains from gains caused by changing heap size or parameters.

### Step 5: Read GC logs and metrics

With HotSpot JDK 9 and later, you can enable unified GC logging:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
```

With JDK 8, GC logging options differ; use the syntax appropriate for that runtime. When reading logs, inspect cycle type, pause duration, heap before/after, phase timings, concurrent cycles, and signs of allocation stalls or failures if logged by the collector.

Combine logs with metrics:

| Metric | Purpose |
|---|---|
| GC pause p50/p95/p99/max | Evaluate impact of stopping application threads |
| GC frequency | Know how often the collector runs |
| GC CPU time/share | Evaluate CPU spent on GC |
| Allocation rate | Identify object creation pressure |
| Heap after GC/live set | Evaluate data still retained |
| RSS/container memory | Check native overhead and headroom |
| CPU throttling | Determine if quota is slowing the application/GC |
| Throughput and request p95/p99 | Evaluate service goals |

### Step 6: Select based on SLO and total cost

Choose the collector that meets latency/throughput goals within CPU/memory limits. If two options both meet SLOs, weigh CPU seconds/request, RSS, stability, operational complexity, and JDK/vendor supportability. A collector with lower pauses that uses more CPU or native memory may raise total cost.

### Step 7: Roll out with control and monitor

Roll out experimentally to a fraction of traffic or a canary environment. Monitor GC logs, CPU, RSS, p99, timeouts, and OOMs. Establish clear rollback criteria if SLOs degrade or memory headroom is insufficient. After changing the JDK or base image, re-verify the active collector and re-benchmark because defaults/ergonomics may change.

## 7. Selection examples across three scenarios

### Scenario A: API server prioritizing p99 latency

A service runs in a multi-vCPU container with a multi-GiB heap and steady traffic, yet p99 spikes along with G1 pauses. Traces confirm most slow requests coincide with GC pauses. The operations team keeps G1 as the baseline, then benchmarks ZGC or Shenandoah if supported by the runtime.

Compare not only pauses, but also GC CPU share, throughput, RSS, and memory headroom. If the concurrent collector reduces pauses while CPU throttling rises, inspect quotas or total CPU cost before selecting. If latency is primarily caused by the database, switching collectors will not fix the root cause.

### Scenario B: Large data-processing batch

A scheduled batch job has an overall deadline of tens of minutes and can tolerate longer pauses than an interactive API. The goal is completing as many records as possible within CPU and memory limits. Parallel GC is a candidate to test alongside G1; measure total batch time, throughput, GC CPU, and pauses.

If Parallel achieves better throughput while the deadline stays safe, it may be suitable. If pauses stretch the batch or disrupt other tasks on the node, G1 or another collector may yield better results.

### Scenario C: Small process running on one core

A CLI tool processes small files with a heap under a few hundred MiB and runs only briefly. Serial GC can reduce unnecessary overhead. However, if files grow large or the live set increases, measure completion time and memory before adopting it.

These three scenarios show that even for the same workload category, you cannot choose a GC purely from the label "API," "batch," or "CLI." CPU, memory, data, and SLOs determine the right choice.

## 8. Mistakes in selection and tuning

- **Choosing a collector from a generic ranking table.** Results depend on JDK, heap, CPU, allocation, and workload.
- **Assuming concurrent GC has zero pauses.** ZGC and Shenandoah still have some STW phases; inspect the actual pause distribution.
- **Comparing pause time alone.** Ignoring GC CPU, throughput, RSS, and native headroom can lead to an unsuitable choice.
- **Treating pause targets as hard SLAs.** G1's pause target is a soft goal; the JVM does not guarantee every pause stays below it.
- **Using the same flags across all JDKs/vendors.** Availability, defaults, and flags can differ across builds/versions.
- **Setting `-Xmx` right against the memory limit.** Native memory and collector activity can push the process past container limits.
- **Increasing GC workers arbitrarily.** Too many workers can increase CPU contention and throttling.
- **Changing multiple parameters at once.** Makes it hard to tell whether the collector or a flag caused the change.
- **Switching collectors to fix a memory leak.** Collectors do not reclaim reachable objects; retention must be fixed first.
- **Benchmarking under non-equivalent loads.** Different throughput, warm-up, or data invalidates comparisons.
- **Ignoring the collector after a JDK upgrade.** Defaults and ergonomics can change; re-verify after upgrading.

## 9. Checklist before finalizing a collector

- [ ] Recorded JDK version, vendor, OS/architecture, and actual collector.
- [ ] Confirmed the collector is supported on the production build.
- [ ] Measured allocation rate, live set, heap size, and object lifetimes.
- [ ] Defined throughput goals, p95/p99 latency, and pause tolerance.
- [ ] Identified CPU quota, throttling, memory limit, and native headroom.
- [ ] Distinguished GC pauses from GC CPU time/concurrent work.
- [ ] Compared at least a baseline against a justified alternative.
- [ ] Ran the same workload, dataset, concurrency, warm-up, and resource limits.
- [ ] Inspected GC logs, heap after GC, GC CPU, RSS, and service latency.
- [ ] Checked for OOMs, allocation stalls, failures, and burst behavior.
- [ ] Prepared canary/rollback criteria and post-deployment monitoring.

Collector selection is a balance between pauses, throughput, CPU, and memory within a specific runtime. Start from the running JDK/vendor and measured workload, define service goals alongside container limits, and benchmark available collectors under equivalent conditions. Finalize only when GC pauses, GC CPU, throughput, latency, and RSS all stay within budget; when upgrading the JDK or when traffic shifts, re-verify the choice with fresh measurements.