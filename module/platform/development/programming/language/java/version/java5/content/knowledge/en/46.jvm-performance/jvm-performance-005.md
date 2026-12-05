# Trade-Offs Among Throughput, Latency, and Heap Size

## 1. Three Quantities Determining JVM Serving Capacity

When evaluating the performance of a Java service, three questions need to be answered together:

- **Throughput:** how many requests, messages, or tasks does the system complete per unit of time?
- **Latency:** how long must a request or task wait from start to completion?
- **Heap capacity:** how much heap memory does the JVM have to hold live objects and objects allocated during processing?

The three quantities are closely interrelated. A heap that is too small can cause GC to run frequently, increasing wait times and reducing throughput. A heap that is too large can push the process past memory limits, increase the processing time of certain GC cycles, or reduce the number of instances that can run on the same machine. As load approaches serving capacity, queues grow rapidly and latency can spike sharply even though throughput no longer rises proportionally.

In the `JAVA_VERSION_JAVA5` module, this lesson connects Java 5 concepts still used in modern JDKs—such as concurrency, collections, executors, memory management, and timing—with how to evaluate the performance of a running service. The focus is on measuring correctly, interpreting accurately, and choosing heap capacity based on real load.

After this lesson, you will be able to:

1. Distinguish throughput, latency, concurrency, and capacity.
2. Use Little's Law to relate in-flight requests, throughput, and latency.
3. Understand why latency rises rapidly as the system approaches saturation.
4. Distinguish heap capacity, live set, allocation rate, and GC overhead.
5. Explain the impact of heap sizing on throughput and latency.
6. Set heap limits within the process/container memory budget.
7. Design load tests to find the saturation point and tail latency.
8. Build a data-driven heap tuning workflow.

## 2. Definitions and Units of Measurement

| Quantity | Question | Common units |
| --- | --- | --- |
| Throughput | How much work is completed? | request/s, operation/s, message/s |
| Latency | How long does one piece of work take? | ms, µs, s |
| Concurrency | How many pieces of work are simultaneously being processed or waiting? | request, task, thread |
| Heap capacity | How large can the heap grow? | byte, MiB, GiB |
| Live set | How many objects remain reachable and must be kept? | byte |
| Allocation rate | How fast does the application create new objects? | MiB/s, byte/s |
| GC overhead | How much resource/time is spent on GC? | % CPU, pause time, collection/s |

Throughput must have a clearly defined counting point. Requests received, requests accepted, requests completed successfully, and messages processed are different metrics. When comparing two versions, use the same definition and the same measurement window.

Latency also needs clear boundaries. End-to-end latency can include queue wait time, application processing, dependency calls, retries, and response serialization. Service time is only the time a worker actually spends serving the request. Do not use the two metrics interchangeably.

Heap capacity is the limit of the heap region the JVM is allowed to use. It is neither the total RAM of the process nor the volume of live objects. To understand the relationship among the three quantities, you must look at workload, queueing, and GC together.

## 3. Throughput and Latency Are Not Two Names for the Same Metric

A system with high throughput does not necessarily have low latency. For example, a batch worker may process 50,000 records/s while each batch only finishes after several seconds. An interactive API may only handle 2,000 requests/s while keeping p99 under 100 ms.

Throughput measures the rate of work completion across the whole system. Latency measures how long a single piece of work takes to pass through the system. One metric improving does not guarantee the other also improves.

At low load, adding requests usually increases throughput with little change in latency. As resources approach saturation, adding load lengthens queues; throughput may nearly plateau while latency continues to rise.

```mermaid
flowchart LR
    A["Tải tăng"] --> B["Tài nguyên tiến gần bão hòa"]
    B --> C["Queue tăng"]
    C --> D["Latency tăng nhanh"]
    B --> E["Throughput đạt plateau"]
    E --> F["Tải thêm không tạo thêm năng lực"]
```

Performance goals require balance: achieving the required throughput while keeping latency, error rate, and resources within SLO limits.

## 4. Little's Law: Relating Concurrency, Throughput, and Latency

Little's Law describes a stable system:

\[
L = \lambda W
\]

Where:

- \(L\): average number of work items in the system (in-flight or queued).
- \(\lambda\): average throughput, measured in work items per unit of time.
- \(W\): average time a work item spends in the system.

Example: a service completes an average of 800 requests/s and each request takes an average of 50 ms:

\[
L = 800 \times 0.05 = 40
\]

On average, about 40 requests are in the system. If latency rises to 200 ms while throughput stays at 800 requests/s, the average number of in-flight requests rises to:

\[
L = 800 \times 0.2 = 160
\]

This law is useful for estimating concurrency and detecting queueing. It does not say that adding threads or increasing the heap will automatically lower latency. If the bottleneck is a database, lock, or CPU, increasing concurrent requests may only deepen the queue.

An important condition is that the system is stable during the measurement interval: arrival rate and departure rate do not diverge persistently, and the quantities are measured consistently. When the queue grows continuously, the system is not in steady state; do not use this calculation as a steady-state forecast.

## 5. Why Does Latency Rise Sharply Near Saturation?

A worker, CPU core, connection pool, or downstream service has finite capacity. As utilization approaches 100%, the slack available to absorb bursts and variance shrinks.

Illustrative example: if a worker has a service capacity of 1,000 requests/s, a load of 500 requests/s leaves plenty of slack. When load reaches 950 requests/s, even small service-time fluctuations can build a queue. If requests arrive in bursts or some requests are unusually slow, subsequent requests must wait.

Common causes of rising tail latency:

- CPU near saturation causing runnable threads to wait on the scheduler.
- Worker pools or executor queues filling up.
- Lock contention causing threads to wait on monitors/locks.
- Connection pool exhaustion, leaving requests waiting for connections.
- GC pauses halting application threads.
- Allocation pressure causing GC to run more frequently.
- Downstream services increasing latency or limiting concurrency.
- Retries adding extra load to an already overloaded system.

Do not look only at average CPU. A single core or a single lock can be saturated while total machine-wide CPU remains low. Inspect per process, thread, pool, and dependency.

## 6. Heap Capacity, Live Set, and Allocation Rate

Three memory concepts to distinguish:

- **Heap capacity:** the amount of heap the JVM has committed or can use up to the `-Xmx` limit.
- **Live set:** objects that remain reachable after GC finishes in the corresponding state.
- **Allocation rate:** the speed at which the application creates new objects.

For example, a service has a max heap of 4 GiB, a post-GC live set of about 1.2 GiB, and an allocation rate of 700 MiB/s. A 4 GiB heap does not mean the application holds 4 GiB of live objects. It means the JVM has up to that much heap space configured.

A high allocation rate is not necessarily a memory leak. An application may create many short-lived objects and GC may reclaim them efficiently. Conversely, a live set growing across comparable GC cycles can indicate that caches, sessions, or object graphs are being retained longer than expected.

A heap with plenty of free space can still experience high latency due to CPU, I/O, or locks. A heap nearly full right before GC can be normal behavior; look at post-GC usage and trends.

## 7. How Does Heap Capacity Affect GC?

A smaller heap can cause allocation regions to fill quickly and trigger collections more frequently. Higher GC frequency can increase CPU overhead, pause times, or concurrent work depending on the collector and workload.

Increasing the heap can:

- Create more headroom between collections.
- Reduce the frequency of certain GC types.
- Allow holding a larger live set or larger caches.
- Reduce allocation pressure in some workloads.

However, increasing the heap is not free:

- The process requires a larger RAM budget.
- A larger heap can make some collection cycles do more work.
- A large live set still has to be scanned, marked, relocated, or processed by the collector.
- It can reduce the number of instances running concurrently on a node.
- In containers, an overly large heap can cause the process to be OOM-killed due to insufficient room for native memory.

There is no rule that "bigger heap is always faster". Observe the collector in use, live set, allocation rate, pauses/CPU, and memory limits.

## 8. GC Pauses and Concurrent Work Have Different Impacts

A garbage collector may do some work while application threads are stopped (stop-the-world) and some work concurrently with the application. Details depend on the collector, JDK, configuration, and heap state.

Two costs commonly monitored:

- **Pause time:** duration application threads are paused for a GC phase.
- **Concurrent GC CPU:** CPU consumed by the collector running alongside application threads.

A collector with short pauses can still consume significant concurrent CPU, lowering application throughput. A collector prioritizing throughput may accept longer pauses in some workloads.

For example, a concurrent collector may shorten pauses while using extra CPU to mark/relocate objects. If CPU quota is nearly exhausted, GC work competes with application threads and throughput can drop. Conversely, a collector that pauses the application for longer can cause tail latency even when total CPU overhead is lower.

Therefore, examine GC pause distribution, CPU utilization, allocation rate, and application throughput together. Do not optimize solely for a single pause-time number.

## 9. Choosing Heap Size Within the Process/Container Budget

`-Xms` sets initial heap and `-Xmx` sets the maximum heap limit. In production, `-Xmx` must fit within the memory budget of the entire process and container.

The budget must also leave room for:

- Metaspace and class metadata.
- JIT code cache.
- Thread stacks.
- Direct/mapped buffers.
- Native libraries and JNI allocations.
- GC data structures and native memory.
- Agents, profilers, and runtime libraries.
- A safety margin for load spikes and off-heap allocations.

For example, a container with a 4 GiB memory limit should not default to `-Xmx4g`. The heap is not the whole process memory; if the heap sits right against the container limit, native allocations can cause the kernel/container runtime to terminate the process.

```mermaid
flowchart TB
    A["Container memory limit"] --> B["Heap: -Xmx"]
    A --> C["Metaspace + code cache"]
    A --> D["Thread stacks"]
    A --> E["Direct/native buffers"]
    A --> F["JNI, agents, runtime native"]
    A --> G["Safety headroom"]
```

The fraction allocated to the heap depends on the application and JVM. Measure RSS/container memory alongside heap metrics under representative load; do not treat a fixed percentage as a standard for every service.

## 10. Determining the Live Set and Required Headroom

The heap must hold the live set and provide enough space for the application to continue allocating before GC finishes. Required headroom depends on allocation rate, time between collections, collector, and latency goals.

If the allocation rate is 500 MiB/s and a phase takes about 2 seconds before enough memory is reclaimed for further allocation, allocations during that window can reach roughly 1 GiB. This is only an intuitive model; collectors can reclaim by region, by phase, or concurrently, so do not use simple multiplication for production sizing.

Observe:

- Post-GC live set across multiple cycles.
- Allocation rate over time and per request.
- Pre-GC and post-GC heap occupancy.
- GC cycle duration, pauses, and concurrent CPU.
- Burst loads and peak periods.
- Growth rate of caches, sessions, and retained objects.

If the live set already occupies most of the heap, increasing the heap can be a short-term fix to create headroom, while you investigate object retention. If the live set is small but the allocation rate is very high, reducing object churn or improving data structures can be more effective than enlarging the heap.

## 11. Relationship Between Heap and Throughput

Heap size can affect throughput through GC and allocation. Yet throughput is also constrained by CPU, I/O, locks, executors, connection pools, and dependencies.

Several scenarios:

| Observation | Possible impact | What to check |
| --- | --- | --- |
| Heap too small, frequent GC | High CPU spent on GC, lower throughput | Live set, allocation rate, GC logs/JFR |
| Sufficient heap, allocations reclaimed well | Stable throughput | Monitor baseline and bursts |
| Very large heap, large live set | GC must process lots of live data | Collector, pauses, concurrent CPU |
| Stable heap but 100% CPU | CPU is the bottleneck | JFR, hot methods, thread CPU |
| Low heap usage but low throughput | Bottleneck may be I/O/locks/dependencies | Queues, pool waits, tracing |

Do not use low heap occupancy to conclude an application is optimal. Nor should you increase `-Xmx` just because throughput is low if GC is not the bottleneck.

## 12. Relationship Between Heap and Tail Latency

Average latency can hide pauses or queueing that affect a subset of requests. Inspect p50, p95, p99, and when necessary p99.9.

A stop-the-world pause can delay many waiting requests simultaneously. Requests may be delayed by roughly the pause duration, though actual impact also depends on arrival patterns, queues, timeouts, and retries.

With concurrent collectors, pauses may be shorter, yet CPU contention or allocation stalls can still raise latency. When the heap is too close to its limit, allocations may have to wait for the collector to free enough space.

To analyze tail latency, correlate on the same timeline:

- Request latency histogram.
- GC pause events.
- Allocation rate and heap occupancy.
- CPU throttling or CPU saturation.
- Executor/connection queue depth.
- Downstream latency and retry counts.

Do not blame every latency spike on GC just because timestamps are close. Correlate multiple samples and verify with traces or JFR.

## 13. Queueing and Backpressure in Java Applications

A system can keep accepting requests while workers are busy, causing queues to grow. Large queues retain many request and context objects, further increasing heap pressure. This is a feedback loop that can amplify overload:

1. Incoming load exceeds processing speed.
2. Queues grow and retain more objects.
3. Live set/heap usage increases.
4. GC and memory pressure increase.
5. Workers process more slowly.
6. Queues keep growing and latency stretches out.

Backpressure limits how much work is accepted or held in queues. Use bounded queues, admission control, rate limits, and timeouts to prevent the system from accumulating unprocessable requests.

In Java, size executor and connection pool queues according to real capacity. An unbounded queue can turn an overload failure into heap exhaustion instead of failing fast.

## 14. High Concurrency Does Not Equal High Throughput

Increasing worker count can improve throughput when spare resources exist and work can run in parallel. However, if CPU or dependencies are already saturated, raising concurrency typically increases context switching, lock contention, queueing, and memory footprint.

Each thread has a stack; each task can hold request objects, buffers, and context. High concurrency therefore increases both native memory and heap live set.

Use Little's Law to estimate in-flight requests at target throughput/latency. Then measure thread pools, connection pools, queue depth, and memory per request. Do not set worker counts solely by CPU count or a generic formula without benchmarking the workload.

## 15. Designing Load Tests to Find Capacity

Load tests should determine the load level at which the system meets its SLO, not merely the maximum momentary load.

A workflow:

1. Define a request mix and data close to production.
2. Set SLOs for throughput, p95/p99 latency, and error rate.
3. Warm up the application so class loading/JIT reach an appropriate state.
4. Step up offered load with steady-state holding intervals.
5. Record completed throughput, latency histograms, queue depth, and error rates.
6. Collect heap/live set, allocation rate, GC pause/CPU, and process memory.
7. Identify the point where latency/errors spike sharply or throughput plateaus.
8. Repeat after changing one configuration variable.

Test both steady load and bursts. Tests must run long enough to observe GC cycles and cache behavior. Record JDK, collector, flags, CPU quota, memory limit, and application version.

Do not run load tests in production without a plan and impact controls. Use a staging environment with equivalent configuration or approved, bounded production experiments.

## 16. Open-Loop and Closed-Loop Load Generation

In a closed-loop test, a client sends a new request after the previous request finishes. When the server slows down, the send rate drops automatically; this model can mask saturation and cause coordinated omission.

In an open-loop test, the load generator issues requests at a target rate independent of response time. This model helps measure the system under a defined offered load, but queues must be bounded and generator under-pacing must be handled.

Choose the model matching real traffic. Synchronous API clients may resemble closed-loop; event ingestion or scheduled traffic may resemble open-loop.

When using load test tools, check how they record latency, timeouts, and dropped/missed requests. Do not compare results from two generators if their measurement semantics differ.

## 17. Measuring Latency Properly

To evaluate latency, use a histogram or distribution capable of computing percentiles. Averages do not represent tail latency well when distributions are skewed or have outliers.

Metrics to separate:

- Queue wait time.
- Application service time.
- Dependency time.
- End-to-end latency.
- Timeout/error rate.
- GC pauses and allocation stalls if observable.

Align timelines among application metrics, GC logs/JFR, and the load generator. When using distributed histograms, merge buckets properly; do not average per-instance p99 values to produce an overall p99.

For in-code measurements, use `System.nanoTime()` to measure duration. For timestamps in logs and traces, use wall-clock timestamps. The two types of time serve different purposes.

## 18. Choosing a Collector by Workload Goals

Modern collectors have different trade-offs across throughput, pause time, CPU overhead, and footprint. G1, ZGC, Shenandoah, and Parallel GC are options you may encounter in modern JDKs depending on vendor/build/platform; exact availability and support must be verified on the deployment runtime.

There is no single best collector for every workload:

- Throughput-prioritized workloads may suit collectors optimizing overall processing capacity.
- Low-latency workloads may evaluate concurrent/low-pause collectors.
- Small-heap or resource-constrained environments must inspect footprint and CPU overhead.
- Large live-set workloads must verify headroom sustainability and reclamation speed.

Choose a collector via representative benchmarks/load tests. Do not rely on a collector's name or a public benchmark article to predict production. Avoid deprecated/removed collectors or legacy GC configurations in guidance for new systems.

## 19. Heap Sizing with Containers and JVM Ergonomics

Modern JDKs can detect container resource limits on supported platforms and adjust ergonomics according to CPU/memory limits. However, detection behavior and default heap ratios depend on the JDK, vendor, flags, and container runtime.

When deploying:

- Verify that the JVM actually sees the container's memory limit.
- Record the effective max heap value rather than looking only at manifests.
- Reserve room for native memory, thread stacks, direct buffers, and agents.
- Check RSS/working set alongside heap committed/used.
- Test under actual memory limits and peak load.
- Prevent total process memory from exceeding the limit during bursts or GC.

You can use `-Xms` and `-Xmx` to control the heap. Setting them equal can reduce resize churn in some environments, but also commits a large heap upfront; base this decision on startup behavior, memory budget, and runtime policy.

## 20. Example Analysis of a Service

Suppose an API exhibits these metrics during a steady load phase:

| Metric | Baseline | After increasing offered load |
| --- | ---: | ---: |
| Completed throughput | 1,000 req/s | 1,050 req/s |
| p50 latency | 20 ms | 24 ms |
| p99 latency | 80 ms | 420 ms |
| Post-GC heap used | 1.1 GiB | 1.2 GiB |
| Allocation rate | 350 MiB/s | 520 MiB/s |
| Executor queue | 10 | 900 |
| CPU utilization | 55% | 96% |

Interpretation:

- Offered load increased, yet throughput grew only 5%, indicating the system is near a plateau.
- p99 spiked sharply while p50 rose slightly, signaling severe tail latency/queueing.
- Post-GC heap used increased only slightly; current data does not prove heap capacity is the primary bottleneck.
- Allocation rate and executor queue grew, which can worsen GC and latency further.
- CPU is near saturation; inspect hot paths, concurrency, and downstream dependencies.

Do not immediately increase `-Xmx`. Identify the CPU bottleneck and queue behavior first, while also checking whether GC is consuming significant CPU.

## 21. Controlled Heap Tuning Workflow

When suspecting heap sizing affects performance:

1. Capture a baseline under representative load: throughput, p50/p95/p99, errors, heap, live set, allocation, and GC.
2. Identify the current bottleneck: CPU, GC, queues, locks, I/O, or downstream.
3. If heap pressure is clear, choose one small change to `-Xmx` or `-Xms`.
4. Re-run the exact same workload, duration, and container limits.
5. Compare throughput, latency distribution, GC CPU/pauses, and process memory.
6. Verify it does not erode headroom for native memory or instance count.
7. Keep the configuration only if it improves SLOs without causing regressions at peak load.

Change only one major variable at a time. Changing collector, heap, thread pool, and request queue simultaneously makes it hard to know which change caused the outcome.

Heap tuning does not fix memory leaks, unbounded queues, or unnecessary allocation churn. Fix the root cause in code or policy when data points to those issues.

## 22. Common Mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Optimizing only throughput | Tail latency may violate SLOs | Monitor throughput alongside p95/p99 and errors |
| Treating low latency at low load as good capacity | Saturation has not been tested | Ramp offered load in a controlled manner |
| Increasing `-Xmx` whenever requests are slow | Bottleneck may be CPU, queues, or I/O | Identify root cause with metrics/JFR |
| Setting `-Xmx` equal to container memory limit | Leaves no room for native memory | Budget for the entire process and headroom |
| Treating heap used as live set | May include uncollected garbage | Check post-collection usage and heap analysis |
| Ignoring allocation rate | GC pressure can be high despite small live set | Monitor allocation bytes/s |
| Increasing thread pool to raise throughput | Can increase queues, stacks, and contention | Measure saturation and cap concurrency |
| Using unbounded queues | Retains request objects until heap exhaustion | Bounded queues, backpressure, and admission control |
| Looking only at average latency | Hides tail latency | Histograms and percentiles |
| Averaging percentiles across instances | Does not produce a valid aggregate percentile | Merge histograms/buckets |
| Choosing GC from mismatched benchmarks | Workloads and runtimes differ | Load test with production-like data |
| Checking only heap while ignoring RSS | Misses native/direct memory | Monitor process/container memory |
| Changing multiple flags at once | Cannot attribute cause | Change one variable and re-measure |

## 23. Self-Check Exercises

### Exercise 1. Throughput and latency

Does an increase in throughput guarantee that latency decreases?

**Answer:** No. Throughput measures system-wide completion rate; latency measures the duration of one request. Near saturation, throughput can plateau while latency increases.

### Exercise 2. Little's Law

A service handles 500 requests/s with an average latency of 100 ms. Approximately how many requests are in-flight on average?

**Answer:** \(L = 500 \times 0.1 = 50\) requests.

### Exercise 3. Heap capacity and live set

Does a 4 GiB max heap with a 1 GiB post-GC live set mean the application is holding 4 GiB of objects?

**Answer:** No. Max heap is the limit; live set is the reachable objects. The remainder is headroom or unused space depending on heap state.

### Exercise 4. Allocation rate

Is a high allocation rate with a stable live set always a leak?

**Answer:** No. The application may create many short-lived objects and GC reclaims them. Check GC overhead and allocation profiles.

### Exercise 5. Container sizing

The container limit is 2 GiB. Should you set `-Xmx2g`?

**Answer:** Not by default. Budget must be left for Metaspace, thread stacks, direct/native memory, agents, and headroom.

### Exercise 6. Tail latency

What does stable p50 alongside sharply rising p99 under increasing load suggest?

**Answer:** A subset of requests is experiencing queueing, contention, GC, or slow dependencies. Decompose latency and correlate queues/GC/CPU.

### Exercise 7. GC and throughput

Can a collector that reduces pauses while using extra concurrent CPU affect throughput?

**Answer:** Yes. CPU spent on GC competes with application threads, especially when CPU quotas or cores are saturated.

### Exercise 8. Load test

Why are open-loop load tests needed in some systems?

**Answer:** They maintain offered load independently of response time, exposing queueing and saturation that closed-loop tests can hide.

## 24. Production and Capacity Planning Checklist

1. Define throughput by completed requests/messages, not confused with requests received.
2. Measure end-to-end latency and service time separately.
3. Store histograms to track p50, p95, p99, and error rates.
4. Use Little's Law with steady-state data and consistent units.
5. Track in-flight requests, queue depth, and concurrency.
6. Monitor heap used, committed, max, and post-GC live set.
7. Measure allocation rate and GC CPU/pauses.
8. Monitor process RSS/container working set alongside heap metrics.
9. Budget for Metaspace, code cache, stacks, direct/native memory, and headroom.
10. Use bounded executor queues, backpressure, and admission control.
11. Test steady load, bursts, and saturation with a representative request mix.
12. Choose open-loop/closed-loop per traffic model and understand coordinated omission.
13. Verify the CPU/memory limits the JVM perceives inside containers.
14. Choose the collector according to workload, JDK, and SLO targets.
15. Change only one major tuning variable per experiment.
16. Compare results with the same JDK, flags, data, and measurement duration.
17. Use JFR/GC logs/metrics to pinpoint root causes before increasing heap.
18. Have load-shedding or admission-reduction thresholds before queues and heap exhaust.
19. Document baseline, configuration, results, and rollback decisions.
20. Re-verify at peak load and after long-running operation.

## 25. References

- [Java SE 26 API — MemoryMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap and non-heap metrics.
- [Java SE 26 API — MemoryUsage](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryUsage.html): used, committed, max, and init.
- [Java SE 26 API — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): collection and memory pool metrics.
- [Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/26/jfapi/): observing allocation, GC, threads, and runtime events.
- [Java SE 26 G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-g1-garbage-collector1.html): G1 behavior and tuning options.
- [OpenJDK JMH](https://github.com/openjdk/jmh): JVM microbenchmarks with warmup and measurement.
- [The Tail at Scale](https://research.google/pubs/the-tail-at-scale/): impact of tail latency in distributed systems.
- [Little's Law](https://en.wikipedia.org/wiki/Little%27s_law): relationship among work in system, throughput, and residence time.

**Key takeaway:** Throughput indicates how much work the system completes; latency indicates how long each item waits; heap capacity determines allocation space but does not represent live set or total process RAM. Near saturation, queues and tail latency grow rapidly. Size the heap within the container budget, measure allocation/GC alongside throughput and latency, and adjust configurations through controlled load tests.
