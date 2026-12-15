# Distinguishing Low-Pause Goals from Application-Wide Latency Guarantees

A short GC pause does not mean every application request has low latency. A GC pause is the time a garbage collector pauses application threads during certain phases; end-to-end latency also includes queue wait time, business logic processing, CPU scheduling, locks, I/O, and external services. Therefore, `-XX:MaxGCPauseMillis` is a target for the JVM to optimize GC behavior, not a guarantee that requests always complete under a time threshold.

When setting latency targets, measure both GC pauses and the request latency distribution, especially p95, p99, and p99.9. A low-pause collector can reduce application pause times, but it still requires CPU and memory to run concurrent phases; if the system lacks resources or the allocation rate is too high, the application can still slow down or suffer allocation stalls.

This lesson belongs to the **GC and Latency** chapter of module **JAVA_VERSION_JAVA16**. The principles regarding G1 pause goals, concurrent collectors, and latency measurement continue to apply in modern JDKs. The content focuses on how to correctly interpret pause goals, identify GC limits, and measure application performance; do not treat a GC option as an SLA guarantee.

## 1. GC Pauses and Request Latency Are Two Different Measurements

**GC pause** is the duration a GC phase stops application threads (stop-the-world). During that pause, Java threads do not continue executing business code. Depending on the collector, other GC phases may run concurrently while the application continues operating.

**Request latency** is the time from when a request is received until the response is returned. It can include:

- Time the request sits in a queue before a worker processes it.
- Time executing application code.
- Time waiting on locks, thread pools, or shared resources.
- Time waiting on databases, filesystems, networks, or other services.
- Time the application is paused by a GC pause or another safepoint.
- Time affected by CPU scheduling, throttling, or memory pressure.

A simple model:

```text
Request latency
  = queue wait
  + application processing
  + lock / pool / I/O wait
  + scheduling delay
  + time affected by GC and safepoints
```

This is an analytical model, not a formula for mechanically summing log fields. Intervals can overlap, especially when requests wait on I/O while GC runs concurrently.

Example: the largest GC pause in a measurement window is 30 ms, yet p99 request latency is 900 ms. There is no contradiction. Most of the latency may come from queues, databases, or CPU contention; GC pauses are only a small component.

## 2. G1's Pause Goal Is Not a Hard Limit

G1 is the default collector in many modern HotSpot configurations. You can set a pause goal with:

```bash
java -XX:MaxGCPauseMillis=100 -jar service.jar
```

`-XX:MaxGCPauseMillis` asks G1 to try to keep pause times near the specified target. The JVM uses this goal in ergonomics decisions, such as adjusting young generation size and the amount of work placed into the collection set.

Points to remember:

- This is an optimization goal, not a hard deadline.
- G1 may exceed the target if heap state, allocation rate, or required work does not allow meeting it.
- Setting the target too low can cause G1 to shrink the work per pause and perform GC more frequently.
- More frequent GCs can increase overhead and reduce throughput.
- The pause goal does not control database, network, lock, or queue times.

For example, setting a 50 ms goal does not mean every GC pause is less than or equal to 50 ms, let alone that every HTTP request completes within 50 ms. Treat this as a hint to the GC tuning algorithm, then verify results via logs and actual latency.

## 3. Short Pauses Do Not Mean GC Consumes Zero Resources

Concurrent collectors perform part of their work while the application is still running. This reduces stop-the-world time, but GC work still uses CPU and memory.

If GC competes with the application for CPU:

- Workers may receive less CPU time.
- Request queues may grow even when pauses are very short.
- Concurrent phases lengthen when CPU is constrained.
- The application may have to wait when the allocation rate exceeds the safe allocation capacity at that moment.

With concurrent collectors, distinguish **pause time** from **GC cycle completion time**. A cycle may span several hundred milliseconds or longer while having only a few short pauses; throughout that cycle, GC continues consuming resources and can affect throughput.

## 4. ZGC Targets Low Pauses but Does Not Guarantee End-to-End Latency

ZGC is a concurrent collector made production-ready in JDK 15. It is designed to keep GC pauses very short and largely independent of heap size. It is worth considering for applications with tight latency requirements, though it does not eliminate every source of slowness.

Example selecting ZGC on modern JDKs:

```bash
java -XX:+UseZGC -jar service.jar
```

On newer JDKs, ZGC has generational mode; consult the documentation for your exact JDK version to determine available modes and options. Do not copy experimental flags or options from an older JDK release to a new environment without checking support.

Even with very short pauses, an application can still encounter:

- **Allocation stalls:** application threads must wait when needing to allocate but GC has not reclaimed or reused memory in time.
- **CPU contention:** concurrent GC phases compete for CPU with workers.
- **Memory pressure:** the operating system or container lacks RAM, leading to reclaim, paging, or throttling.
- **Application bottlenecks:** slow databases, networks, locks, queues, or business logic.

ZGC reduces one source of application pauses; it does not place a bound on total request duration.

## 5. Comparing Collector Goals with Application SLOs

| Metric or Goal | What Does It Measure? | Does It Guarantee Request Latency? |
| --- | --- | --- |
| G1 `MaxGCPauseMillis` | Pause target for G1 to adjust GC behavior | No |
| GC pause duration | Time a GC phase pauses the application | No |
| Concurrent GC cycle duration | Time to complete concurrent GC phases | No |
| Allocation rate | Speed at which the application creates objects | No |
| Request p95/p99/p99.9 | Actual request latency distribution | Direct measurement for evaluating SLOs |
| Timeout/error rate | Share of requests not completing on time | Direct measurement of service quality |

If an SLO requires 99% of requests to complete within 200 ms, measure request p99 at the service boundary. A GC pause goal can help meet the SLO, but it cannot replace that measurement.

## 6. Use Percentiles Instead of Looking Only at Averages

Latency usually has a skewed distribution: many fast requests and some very slow requests. Averages can hide tail requests.

| Metric | How to Read It |
| --- | --- |
| p50 | Half of requests are faster than or equal to this value |
| p95 | 95% of requests are faster than or equal to this value |
| p99 | 99% of requests are faster than or equal to this value |
| p99.9 | 99.9% of requests are faster than or equal to this value |
| Maximum | Slowest request in the measurement window; sensitive to outliers and sample size |

Illustrative example:

| Metric | Before Tuning | After Tuning |
| --- | ---: | ---: |
| GC pause p99 | 80 ms | 35 ms |
| Request p50 | 18 ms | 18 ms |
| Request p99 | 240 ms | 225 ms |
| Request p99.9 | 1.2 s | 1.1 s |

Pauses dropped significantly, yet request tail latency improved only slightly. This is a sign to continue investigating queues, CPU, locks, or downstream dependencies rather than continuing solely to push pauses lower.

When benchmarking, choose a sufficiently long measurement window and representative load. Load generators should avoid coordinated omission: if the load-generating client itself stops sending requests while the system is slow, the histogram can miss part of the latency actual users experience.

## 7. Latency Sources Outside GC Pauses

When p99 increases without a corresponding rise in GC pauses, inspect these categories:

| Source | Common Symptoms | Investigation Direction |
| --- | --- | --- |
| CPU saturation | CPU near limit, runnable threads rising | CPU profile, container CPU throttling, GC/worker contention |
| Queue buildup | Wait time before processing increases | Queue depth, worker pool size, admission control |
| Lock contention | Threads waiting long on monitors or locks | JFR monitor/park events, thread dumps |
| Database | Query time or pool wait increases | Database metrics, connection pool wait, query plans |
| Network/I/O | Socket read/write or filesystem waits lengthen | JFR I/O events, network and storage metrics |
| Non-GC safepoints | Pauses present without matching GC events | Safepoint logs and VM operation causes |
| JIT/compiler | Latency rises during warm-up or deoptimization | JFR compiler events, compilation logs |
| Memory pressure | CPU reclaim, swap, or container OOM pressure | RSS, container memory metrics, OS metrics |

Do not conclude that every pause of Java threads is caused by GC. The JVM has safepoints serving many other activities. Enabling safepoint logs helps distinguish GC-related pause times from other safepoints.

## 8. Collecting GC and Safepoint Logs

Unified Logging is the current way to record GC and safepoints on modern JDKs:

```bash
java -Xlog:gc*,safepoint:file=gc-safepoint.log:time,uptime,level,tags -jar service.jar
```

When reading logs, compare:

- Timestamp and duration of each pause.
- GC event type and trigger cause.
- Heap occupancy before and after GC.
- Intervals between pauses and GC frequency.
- Duration of concurrent phases if recorded by the collector.
- Safepoint synchronization and pause duration related to VM operations.

Do not look only at the longest pause line. Compare logs against request histograms over the same time window to see whether pauses coincide with tail latency.

## 9. Using JFR to Find Causes of Slow Requests

Java Flight Recorder (JFR) collects JVM and application events to aid analysis. You can start a time-bounded recording:

```bash
jcmd <pid> JFR.start name=latency settings=profile duration=60s filename=latency.jfr
```

Open the recording file with Java Mission Control or a compatible JFR analysis tool. Depending on the workload and recording settings, inspect event groups:

- Garbage collection and GC phases/pauses.
- Execution samples and CPU load.
- Thread parking, monitor contention, and thread scheduling.
- Socket/file I/O and wait times.
- JIT compilation and compiler activity.

JFR helps correlate moments of rising latency with JVM activity. It does not replace application request metrics; preserve appropriate timestamps or trace IDs to correlate histograms and distributed tracing.

The `profile` recording has some overhead. Record for long enough to capture the issue, consider settings appropriate to the environment, and avoid enabling detailed collection by default on every instance without evaluating the cost.

## 10. Reading GC Signals to Watch For

| Signal | What It May Suggest | What Else to Check |
| --- | --- | --- |
| Pause duration rising | Larger heap/collection set or increased GC work | Collector, heap occupancy, allocation rate |
| Short pauses but long GC cycles | Concurrent work stretched out or CPU shortage | CPU headroom, allocation rate, GC cycle logs |
| Allocation stall | Application allocating faster than safe allocation capacity at that time | Allocation rate, heap headroom, concurrent GC progress |
| Frequent GC with little reclaim | Large live set or objects still reachable | Heap dump when appropriate, object retention, caches |
| Request p99 rising while pauses stable | Latency source may lie outside GC pauses | Queues, CPU, locks, I/O, downstream |
| Pauses stable but timeouts rising | Deadlines or dependencies failing to respond | Timeout budget, retries, pool saturation |

With ZGC, watch collector-specific events and allocation stalls in logs for the exact JDK running. Do not interpret G1 log lines the same way as ZGC or another collector.

## 11. Repeatable Process for Evaluating a GC Change

Do not change collectors or pause goals based on a single number. Use a repeatable process:

1. **Define SLO:** specify target p95/p99/p99.9 and timeouts at the request boundary.
2. **Measure baseline:** record latency histograms, throughput, error rate, CPU, memory, and GC logs under representative load.
3. **Determine correlation:** check whether slow requests coincide with GC pauses, concurrent GC, or safepoints.
4. **Find bottlenecks:** inspect queues, CPU throttling, locks, I/O, pools, and downstream services.
5. **Change one factor:** for example, change G1 pause goal or test another collector; do not change multiple parameters simultaneously.
6. **Re-run the same workload:** compare p99/p99.9, throughput, CPU, memory, and error rate.
7. **Check stability:** test high load, bursts, warm-up, and long-running periods.

Keep a change only if it improves target latency without degrading throughput, stability, or resource cost beyond acceptable bounds.

## 12. Choosing G1 or ZGC Based on Real Requirements

| Criterion | G1 | ZGC |
| --- | --- | --- |
| Orientation | Balances throughput and pause goals | Low pauses, most GC work runs concurrently |
| Pause tuning | Has `-XX:MaxGCPauseMillis` as a heuristic target | Do not use G1 pause goals to set SLAs for ZGC |
| Concurrent resources | Has concurrent and stop-the-world phases | Requires CPU headroom for concurrent activity |
| Suitable cases | General applications needing balanced performance | Pause-sensitive applications able to provide sufficient resources |
| What to measure | Pauses, throughput, allocations, and tail latency | Pauses, concurrent cycles, allocation stalls, CPU, and tail latency |

There is no single best collector for every workload. G1 can serve a service with moderate SLOs well; ZGC can fit when tail latency is pause-sensitive. Decisions must be based on benchmarks of the actual application, JDK, heap size, CPU quota, and deployment environment.

## 13. Common Mistakes

- Treating `MaxGCPauseMillis` as a hard limit or request SLA.
- Monitoring only average latency while ignoring p99 and p99.9.
- Assuming concurrent collectors use no CPU or do not affect throughput.
- Choosing ZGC just for low latency without providing enough CPU/memory headroom.
- Increasing heap size or lowering pause goals without checking allocation rate and live set.
- Blaming every safepoint or request spike on GC.
- Comparing two configurations using different workloads or overly short measurement windows.
- Running closed-loop load tests that cause histograms to miss wait time due to coordinated omission.

## 14. Self-Check Exercise

An API has a p99 SLO under 250 ms. The operations team sets `-XX:MaxGCPauseMillis=50` for G1. GC logs show most pauses are under 50 ms, yet API p99 remains 700 ms. JFR shows a large share of request time waiting on the connection pool and database; container CPU is also frequently throttled.

Answer:

1. Does `MaxGCPauseMillis=50` mean API p99 must be under 50 ms?
2. Why are GC pauses low while p99 remains high?
3. Which metrics should be checked before lowering the pause goal further?
4. If trying ZGC, what additional factors must be measured?
5. Which metric determines whether the SLO is met?

**Answers:**

1. No. This is a heuristic target for G1, not a request latency limit.
2. Requests are also waiting on the connection pool/database and are affected by CPU throttling.
3. Queue wait, connection pool wait, database latency, CPU throttling, throughput, GC pauses, and safepoints.
4. Concurrent GC CPU usage, allocation rate, allocation stalls, heap headroom, throughput, and p99/p99.9.
5. The request histogram at the API boundary, especially p99 during a representative load window, along with error/timeout rates.

## Summary

**A low-pause goal only helps the JVM optimize how long GC pauses the application; it does not guarantee end-to-end request latency.** `-XX:MaxGCPauseMillis` is G1's heuristic goal, while concurrent collectors like ZGC still require CPU and memory and can suffer allocation stalls. Measure p95/p99/p99.9, throughput, and timeouts at the application layer; correlate with GC/safepoint logs, JFR, CPU, queues, locks, I/O, and downstream dependencies before tuning the collector.

## References

- [Oracle Java SE 26 — Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/26/gctuning/)
- [Oracle Java SE 26 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html)
- [Oracle Java SE 26 — Z Garbage Collector](https://docs.oracle.com/en/java/javase/26/gctuning/z-garbage-collector.html)
- [Oracle Java SE 26 — Unified Logging](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Oracle Java SE 26 — jcmd](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
- [JEP 248 — Make G1 the Default Garbage Collector](https://openjdk.org/jeps/248)
- [JEP 377 — ZGC: A Scalable Low-Latency Garbage Collector](https://openjdk.org/jeps/377)
