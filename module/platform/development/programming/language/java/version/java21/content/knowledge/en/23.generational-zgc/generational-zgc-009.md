# Comparing G1 and Generational ZGC on Representative Workloads

G1 and Generational ZGC are both garbage collectors capable of generational collection in HotSpot, yet their optimization priorities differ. G1 typically suits applications needing a balance between throughput, latency, and memory usage. Generational ZGC targets very low pause times, especially useful for workloads with large heaps, high allocation rates, and strict p99 latency requirements.

There is no single best collector for every application. The choice should be based on workload characteristics and metrics measured in a near-production environment: throughput, p95/p99 latency, pause duration, CPU spent on GC, allocation stalls, and memory usage. Looking at a single GC event or one small pause figure is not enough to draw a conclusion.

## 1. Roles of G1 and Generational ZGC

**G1 (Garbage-First)** divides the heap into relatively uniform-sized regions. The collector collects young regions frequently and can additionally collect old regions during mixed collections. G1 performs many tasks concurrently with the application, yet evacuation phases still incur stop-the-world pauses. It aims for a balance between throughput and pause-time targets.

**Generational ZGC** is the generational mode of ZGC, introduced in Java 21. It divides objects into young and old generations, leveraging the fact that many objects die early. ZGC performs most collection work concurrently with the application and is designed to keep pauses very short, even with large heaps. In return, the collector needs CPU and resources to run concurrent work; the application also needs enough heap headroom to allocate while GC is processing.

Both collectors perform generational collection. The main differences lie in heap management strategy, degree of concurrent work, pause characteristics, and CPU/memory cost for each workload.

## 2. High-Level Comparison

| Criterion | G1 | Generational ZGC |
|---|---|---|
| Primary goal | Balance throughput and pause time | Keep pause times very low |
| Heap organization | Heap divided into regions; young and mixed collections | Heap managed by young and old generations using ZGC mechanisms |
| GC work | Combines stop-the-world and concurrent phases | Most GC work runs concurrently |
| Pauses | Can grow longer as heap/collection pressure increases; pause target can be tuned | Typically very short and less dependent on heap size |
| CPU spent on GC | Varies with allocation rate, live set, and pause goal | May require additional CPU for concurrent work and barriers |
| Throughput | Often a balanced choice, capable of good throughput | May be lower in some workloads due to concurrent overhead, though must be measured |
| Large heaps | Can work well, though pauses may increase with collection pressure | Worth considering when large heaps and low pauses are needed |
| Suitability | Web services, general-purpose apps, batch jobs with moderate pause tolerance | Latency-sensitive services, large heaps, high allocation, high concurrency |

This table describes design tendencies, not performance guarantees. Actual outcomes depend on JDK build, hardware, core count, heap size, live set, allocation rate, object lifetime, and application configuration.

## 3. How G1 Processes Workloads

G1 splits the heap into regions and classifies them by usage state. In a typical cycle:

1. G1 runs young collections to collect regions containing newly created objects.
2. The collector marks live objects in the old generation via concurrent marking phases.
3. After marking, G1 can select old regions with high reclaimable space to include in mixed collections.
4. Selected regions are evacuated during stop-the-world phases.

G1 tries to select a set of regions where reclaimed memory is worthwhile relative to pause cost. The `-XX:MaxGCPauseMillis` parameter sets a pause target for G1; this is a goal for the collector to tune its behavior against, not a hard time limit guarantee.

G1 is usually a sensible starting point when:

- The application needs good throughput and acceptable pause times.
- Heap is medium or large without ultra-low latency requirements.
- The workload mixes short requests, background processing, and long-lived objects.
- The system wants to use HotSpot's default server collector before having evidence requiring a switch.

For example, an internal service handling reports, queries, and data updates with SLAs measured in hundreds of milliseconds may fit G1 well if GC pauses are not a significant share of latency.

## 4. How Generational ZGC Processes Workloads

Generational ZGC separates objects into young and old generations. New objects are allocated in the young generation; objects surviving multiple cycles can be retained and become old-generation objects. By distinguishing object lifetimes, the collector can collect short-lived objects frequently without treating the entire heap uniformly.

ZGC uses mechanisms such as colored pointers and load barriers to track and update references while most collection work runs concurrently with the application. Certain brief phases still need to stop application threads, so "concurrent" should not be interpreted as "zero pauses."

Generational ZGC is worth considering when:

- The application has a large heap and substantial live set.
- Object creation rate is high, especially with many short-lived objects.
- GC pauses noticeably impact p99/p999 latency.
- The system has enough CPU and memory headroom for GC to work concurrently.
- Predictable latency matters more than maximizing throughput per core.

For example, an API gateway or trading system needing low latency under high request concurrency can test Generational ZGC, especially when profiling shows G1 pauses account for a notable slice of tail latency.

## 5. Workload A: API Service Sensitive to p99 Latency

Suppose an API service handles many concurrent requests, each creating many temporary objects like DTOs, JSON buffers, and transformation results. The SLA requires stable p99; a long GC pause can delay many requests simultaneously.

For this workload, test both collectors under identical load:

- G1 may deliver good throughput, yet evacuation pauses may appear in tail latency.
- Generational ZGC can reduce GC pause impact on p99 because most work runs concurrently.
- If CPU is already near saturation, ZGC's concurrent GC cost may reduce request-handling capacity.
- If the live set occupies nearly the entire heap, ZGC may also lack headroom to allocate during collection.

Do not assume Generational ZGC always yields lower p99. Check p99 alongside throughput: a collector with lower p99 that sharply reduces throughput may not fit operational goals.

## 6. Workload B: Throughput-Prioritized Batch Job

A batch job processing millions of records can tolerate longer pauses as long as total completion time is good. Work typically runs in batches, CPU is utilized continuously, and per-operation latency is not the primary metric.

G1 can be a good choice if:

- Overall throughput is high.
- Pauses do not cause batch deadline misses.
- GC CPU overhead is reasonable.
- Heap and allocation rate do not trigger overly expensive mixed collection cycles.

Generational ZGC can still run this workload, yet concurrent work and load barriers may consume CPU without clear benefit if pauses are not an issue. On machines with few cores, CPU spent on GC can compete directly with batch computation.

For batch workloads, compare total completion time, records/second, CPU time, and GC CPU. Do not compare longest pause alone.

## 7. Workload C: Large Heap and Long-Lived Objects

An analytics system or cache may hold many long-lived objects in the heap while continuously creating temporary objects during queries. With large heaps, GC phase processing times and pause impact become metrics to measure.

Generational ZGC can fit if low pauses are required and the system has enough resources for concurrent collection. G1 remains a valid choice if throughput is good and actual pauses stay within SLA.

Distinguish heap capacity from live set:

- **Heap capacity** is the heap size the JVM can use.
- **Live set** is the portion of objects still referenced and needing retention.
- **Allocation rate** is the speed at which the application creates new objects.
- **Headroom** is the remaining capacity for the application to continue allocating while GC is collecting.

No collector can solve a live set nearly equal to heap capacity. If live data fills almost the entire heap, review heap sizing, cache retention, object graphs, and memory limits before switching collectors.

## 8. Workload D: Small Application or CPU-Constrained Environment

In small containers, an application has a modest CPU quota and a modest heap. Generational ZGC may not bring enough benefit to offset the cost of concurrent work.

G1 is usually an appropriate starting point when:

- Current pauses are already within SLA.
- CPU quota is low and the application needs most CPU for business logic.
- Heap is small or medium.
- There is no clear sign that GC pauses cause tail latency.

However, this is not an absolute rule. If a small workload has very strict latency requirements, Generational ZGC can still be benchmarked. The decision should rely on actual CPU throttling, throughput, and latency in the container.

## 9. Test Run Configurations on Java 21

For a fair comparison, run the same application and dataset with each collector in a separate run.

G1:

```bash
java -XX:+UseG1GC \
  -Xms4g -Xmx4g \
  -Xlog:gc*,safepoint:file=g1-gc.log:time,uptime,level,tags \
  -jar application.jar
```

Generational ZGC on Java 21:

```bash
java -XX:+UseZGC -XX:+ZGenerational \
  -Xms4g -Xmx4g \
  -Xlog:gc*,safepoint:file=zg-gc.log:time,uptime,level,tags \
  -jar application.jar
```

In Java 21, Generational ZGC is explicitly enabled via `-XX:+ZGenerational` along with `-XX:+UseZGC`. Starting in JDK 23, generational becomes ZGC's default mode and non-generational mode is deprecated; starting in JDK 24, non-generational mode has been removed. When deploying on newer JDKs, check documentation for the exact runtime version instead of copying the Java 21 configuration verbatim.

The `-Xms` and `-Xmx` parameters in the examples only illustrate using the same heap size during benchmarking. They must be tuned for container memory limits, live set, and actual headroom. Do not force both collectors onto a heap size too small to run stably merely to create an apparently equal comparison.

## 10. Designing a Fair Benchmark

A meaningful benchmark must control variables outside the collector:

1. Use the same JDK vendor and build, same CPU/memory configuration, and same container limits.
2. Use the same application version, input dataset, client count, and request distribution.
3. Keep the same initial and maximum heap size in the initial comparison.
4. Run warm-up long enough for JIT and the application to reach steady state.
5. Measure multiple times, alternating collector order between runs to reduce environmental bias.
6. Separate startup time from steady state if the SLA excludes startup.
7. Collect GC logs, JFR, CPU, memory, and application latency.
8. Run long enough to cover old-generation collection cycles and workload behavior over time.

Do not compare a G1 run after warm-up against a ZGC run right after JVM startup. JIT compilation, cold caches, input data, and OS state can skew results more than the difference between collectors.

## 11. Metrics to Monitor

| Metric | Why measure it |
|---|---|
| Throughput (requests/s or records/s) | Measures completed work volume |
| p50, p95, p99, p999 latency | Shows impact on tail latency |
| GC pause count and pause duration | Identifies pause frequency and length |
| Total application stop time | Evaluates cumulative stop-the-world impact |
| CPU utilization and GC CPU | Detects concurrent collection overhead |
| Allocation rate | Understands object creation speed |
| Live set and heap occupancy | Shows volume of live objects |
| Allocation stalls | Detects application waiting for GC to free space |
| Process RSS and container memory | Ensures off-heap memory limits are not exceeded |
| Full GC or unusual collection cycles | Spots memory pressure or misconfiguration |

Useful JFR events and data sources include GC phase events, garbage collection events, heap summaries, and allocation stalls when recorded by the runtime. GC logs with `-Xlog:gc*` also help inspect collection cycles and pauses. Analyze data over the same time windows as application latency to confirm whether pauses actually align with slow requests.

## 12. Interpreting Results

Some common scenarios:

| Benchmark result | Interpretation |
|---|---|
| Higher G1 throughput, both meet p99 SLA | G1 is usually the simpler, more efficient choice |
| ZGC clearly lowers p99 while throughput still meets targets | Generational ZGC offers an advantage for latency-sensitive workloads |
| ZGC cuts pauses yet CPU rises and throughput drops sharply | Check CPU headroom; latency gains may not justify the cost |
| Both suffer allocation stalls or memory pressure | Review heap, live set, allocation rate, and memory limits |
| G1 has long pauses that are rare and do not hurt SLA | Switching collectors may not be needed yet |
| ZGC has short pauses yet requests remain slow | Investigate lock contention, I/O, scheduler, network, and application latency |
| Results vary widely across runs | Benchmark is unstable or workload/environment is uncontrolled |

GC is only one component of latency. If p99 is high due to databases, network, lock contention, or CPU throttling, switching collectors may not fix the issue.

## 13. Selection by Representative Workload

| Workload | Starting point | When to test the other collector |
|---|---|---|
| API service, moderate latency SLA, throughput matters | G1 | When GC pauses make up a large portion of p99 |
| API service, very strict p99/p999, large heap | Generational ZGC | Benchmark G1 if CPU or throughput is limiting |
| Data processing batch, prioritizes records/second | G1 | When pauses miss deadlines or disrupt pipelines |
| Large cache, many long-lived objects and high allocation | Benchmark both | Choose based on measured live set, pauses, and headroom |
| Low-CPU container, small heap, latency already meets goals | G1 | Only test ZGC for a specific GC latency problem |
| Service with many blocking requests and temporary objects | Benchmark both | ZGC is worth testing if pauses drive tail latency |

Rows in the table are starting points for designing experiments, not fixed rules. Each system can have different object lifetimes, allocation rates, and latency sensitivity.

## 14. Common Misconceptions

| Misconception | Reality |
|---|---|
| Generational ZGC has no stop-the-world pauses | ZGC still has brief pause phases |
| ZGC is always faster than G1 | ZGC optimizes pauses; throughput depends on workload and resources |
| G1 is not a generational collector | G1 has young and old generations |
| Larger heap always makes ZGC better | Large live sets and insufficient headroom still cause memory pressure |
| Comparing pause time alone is enough | Must also inspect p99, throughput, CPU, and allocation stalls |
| G1 pause goal is a hard limit | `MaxGCPauseMillis` is a tuning goal, not a guarantee |
| Switching to ZGC fixes every latency spike | I/O, lock contention, scheduling, and CPU throttling can still cause slowdowns |
| Java 21 ZGC configuration applies unchanged to all newer JDKs | ZGC defaults and modes changed in later JDKs |

## 15. Collector Selection Workflow for Java 21 Applications

You can apply the following workflow:

1. Start with G1 if the application has no data showing GC pauses are a problem.
2. Collect latency distribution, throughput, GC logs, JFR, CPU, and memory under a representative workload.
3. If GC pauses push p99/p999 past SLA, test Generational ZGC.
4. On Java 21, enable it with `-XX:+UseZGC -XX:+ZGenerational`.
5. Keep benchmark conditions identical and run long enough to observe both young and old collections.
6. Weigh latency improvements against changes in throughput, CPU, RSS, and allocation stalls.
7. Pick the collector that meets the SLA with acceptable operational cost; record the JDK build and associated configuration.
8. When upgrading JDKs, re-check GC defaults and options because behavior and support status can change across versions.

For Java 21, G1 is a balanced option and a good starting point for many applications. Generational ZGC is worth testing when GC pauses clearly affect tail latency, particularly with large heaps and high allocation rates. Benchmark results under real load—not collector names or isolated pause numbers—should drive the decision.

## References

- [Oracle Java SE 21 — Available Garbage Collectors](https://docs.oracle.com/en/java/javase/21/gctuning/available-collectors.html)
- [Oracle Java SE 21 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/21/gctuning/garbage-first-garbage-collector.html)
- [Oracle Java SE 21 — Z Garbage Collector](https://docs.oracle.com/en/java/javase/21/gctuning/z-garbage-collector.html)
- [JEP 439 — Generational ZGC (JDK 21)](https://openjdk.org/jeps/439)
- [JEP 474 — ZGC: Generational Mode by Default (JDK 23)](https://openjdk.org/jeps/474)
- [JEP 490 — ZGC: Remove the Non-Generational Mode (JDK 24)](https://openjdk.org/jeps/490)
