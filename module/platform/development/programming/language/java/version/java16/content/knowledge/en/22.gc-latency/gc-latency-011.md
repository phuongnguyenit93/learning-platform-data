# Comparing G1 and ZGC with Representative Workloads Using Realistic Thread Counts

Comparing G1 and ZGC is meaningful only when both collectors run the same workload, under the same CPU/memory limits, and at concurrency levels close to the real environment. A benchmark using one thread when production runs dozens of workers, many concurrent requests, or virtual threads will not accurately reflect allocation pressure, CPU contention, or GC behavior of the service. You must simultaneously measure tail latency, throughput, GC pauses, CPU, memory, and the actual number of active threads.

G1 aims to balance throughput and pause goals; ZGC performs most work concurrently to keep pauses very short. Both carry their own resource costs and limits. Results cannot be decided from pause duration alone: ZGC may reduce pauses while using extra CPU headroom, whereas G1 may achieve better throughput for a given workload. Measure under representative load, including production worker counts and concurrency.

This lesson belongs to the **GC and Latency** chapter of module **JAVA_VERSION_JAVA16**. Both G1 and ZGC are official collectors still used in modern JDKs. On JDK 23 and later, Generational ZGC is the default mode when selecting ZGC; always verify documentation for the exact JDK running. The content does not use old experimental flags or assume one collector is always better than the other.

## 1. What Do G1 and ZGC Optimize?

| Aspect | G1 | ZGC |
| --- | --- | --- |
| Orientation | Balances throughput, footprint, and pause goals | Reduces stop-the-world pauses via many concurrent GC phases |
| Pause goal | Has `-XX:MaxGCPauseMillis` as a heuristic goal | Do not use G1 pause goals to set SLAs for ZGC |
| Concurrent work | Has concurrent phases and stop-the-world phases | Most main work runs concurrently |
| Costs to monitor | Pauses, GC frequency, throughput, and CPU | Concurrent CPU, memory headroom, allocation stalls, and throughput |
| Best suited when | General workloads needing balanced performance | Pause-sensitive workloads with sufficient CPU/memory headroom |

G1 can adjust its collection set to try to meet pause goals, but it does not guarantee a hard deadline. ZGC reduces GC pauses, yet it does not eliminate wait times from queues, locks, databases, networks, or CPU scheduling. Both must be evaluated via end-to-end request latency.

## 2. Why Do Realistic Thread Counts Change Results?

Thread count affects how the application generates load and competes for resources:

- Many concurrently active workers can drive up the allocation rate, forcing GC to process more objects in the same interval.
- Many runnable platform threads can compete for CPU with GC workers and concurrent phases.
- Threads blocked on databases or networks do not consume CPU continuously, yet still retain stacks, context, and potentially object references.
- An overly large thread pool can increase queueing, context switching, and lock contention without raising throughput proportionally.
- With virtual threads, the number of virtual threads can be huge without implying the same number of platform threads running simultaneously. You must record virtual threads, platform threads, and CPU concurrency separately.

Do not take configured thread count as the sole proxy. Record all of these:

| Metric | Meaning |
| --- | --- |
| Configured worker count | Maximum workers configured on the thread pool or server |
| Active workers | Workers actively processing tasks during measurement |
| Runnable platform threads | Platform threads ready to run or competing for CPU |
| Blocked/waiting threads | Threads waiting on locks, I/O, pools, or other conditions |
| Virtual threads | Existing/active virtual threads if the application uses this model |
| Queue depth | Requests/tasks waiting for a worker |
| CPU quota and throttling | Effective CPU limit and container throttling time |

A service with a 64-thread pool where only 8 workers are active is not equivalent to a service with 64 continuously runnable workers. Conversely, a service using virtual threads might have thousands of requests waiting on I/O while only a handful of platform threads actually execute CPU work. Benchmarks must mirror the application's real concurrency model.

## 3. Define a Representative Workload Before Benchmarking

Before selecting a collector, gather information from production or staging with similar load:

1. **Request mix:** endpoint ratios, payload sizes, code paths, and processing times.
2. **Concurrency:** concurrent requests, worker pool size, active threads, and queue depth.
3. **Allocation profile:** allocation rate, object sizes, frequency of short-lived vs. long-lived objects.
4. **Live set:** volume of objects still reachable after stable GC.
5. **Dependencies:** databases, caches, networks, filesystems, and connection pools.
6. **Resources:** CPU quota, RAM/container limit, heap limit, and native memory limits.
7. **Timing:** startup, warm-up, steady state, bursts, and sustained peak load periods.

If no production profile is available yet, build a workload simulating key flows and state assumptions clearly. A benchmark that merely allocates objects in a loop cannot substitute for a workload with real requests, locks, I/O, and dependencies.

## 4. Designing a Thread Count and Concurrency Matrix

Do not benchmark at just a single thread level. Build a matrix reflecting how the service operates:

| Scenario | Worker/Thread Count | Purpose |
| --- | --- | --- |
| Low concurrency | Typical low level | Establish baseline cost and low-load latency |
| Normal production | Typical worker count and concurrency | Compare under normal operating conditions |
| Peak production | High observed concurrency | Evaluate tail latency and ability to sustain throughput |
| Burst | Rapid load ramp to peak | Observe queue buildup, allocation pressure, and recovery |
| Saturation | Ramp load until resources hit limits | Identify saturation point and overload behavior |

For example, if production typically runs 32 workers, peaks around 64 workers, and briefly bursts to 96 workers, test those exact levels. Do not arbitrarily pick 1, 100, or 1000 threads just because they are round numbers. Record configured workers, active workers, and runnable platform threads for each run.

With virtual threads, design two separate axes: concurrent virtual threads/requests and platform threads/CPU workers able to execute in parallel. Do not switch a workload from platform threads to virtual threads mid-comparison across collectors; that changes the concurrency model and ceases to be an isolated GC test.

## 5. Controlling the Environment for a Fair Comparison

Keep these factors identical between G1 and ZGC runs:

- Same JDK distribution and build.
- Same machine, CPU quota, RAM limit, kernel, and container configuration.
- Same application artifact, configuration, data, and dependency versions.
- Same worker counts, request concurrency, request mix, and arrival rate.
- Same heap limits, e.g., `-Xms4g -Xmx4g`, in the baseline round.
- Same logging configuration, JFR settings, and benchmark duration.
- Same state for caches, databases, and downstream services.

Run each collector in a fresh process so heap or JIT state from a previous run does not carry over. Warm up until throughput, compilation, and latency stabilize. Repeat runs multiple times and alternate execution order to minimize effects of CPU thermals, caching, or infrastructure variance.

Two evaluation rounds are recommended:

1. **Controlled baseline:** identical `-Xms`, `-Xmx`, CPU, and workload; use default collector settings to observe initial differences.
2. **SLO-driven tuning:** tune each collector individually while holding the same CPU/memory budget and latency/throughput requirements. Do not pass `MaxGCPauseMillis` to ZGC; that is a G1 goal.

Holding `-Xmx` constant keeps heap budgets comparable, though the two collectors may not have the same native memory footprint. Therefore, record both RSS and total container memory, not just heap.

## 6. Running the Same Application with G1 and ZGC

Baseline example on Linux/macOS with identical heap and GC/safepoint logging:

~~~bash
java -Xms4g -Xmx4g \
  -XX:+UseG1GC \
  -Xlog:gc*,safepoint:file=g1-gc.log:time,uptime,level,tags \
  -jar service.jar
~~~

Re-run the identical workload with ZGC:

~~~bash
java -Xms4g -Xmx4g \
  -XX:+UseZGC \
  -Xlog:gc*,safepoint:file=zgc-gc.log:time,uptime,level,tags \
  -jar service.jar
~~~

On JDK 23 and later, ZGC uses Generational ZGC by default. Do not add flags enabling generational mode from older JDK releases if your current JDK no longer supports them. If comparing on another JDK, verify options against that version's documentation and keep the JDK identical across runs.

Do not pass `-XX:MaxGCPauseMillis` to the ZGC command and assume both collectors share the same pause goal; that parameter is a G1 target. Compare default behavior first, then tune each collector toward the same SLO.

## 7. Choosing Load and Request-Generation Models

Load tests must reflect how requests arrive at the service:

- **Open-loop:** the load generator sends requests at a target arrival rate independent of response speed. Suitable for detecting queue buildup and avoiding coordinated omission.
- **Closed-loop:** clients send the next request after the previous one completes. Useful for testing fixed concurrency, though it can mask latency when the system slows because the sending rate drops automatically.
- **Burst:** rapidly increases arrival rate to observe how queues and GC react when allocations spike suddenly.

If using closed-loop, understand histogram limitations and supplement with open-loop testing or coordinated-omission-corrected latency measurements. Use the same load generator, arrival rate, client count, and payloads for both collectors.

Do not run purely CPU-bound load if production mainly waits on databases or networks. Nor should you simulate only I/O-bound load if the real application allocates heavily or processes large JSON payloads. Request mix and downstream wait times must approximate reality.

## 8. Metrics to Collect

| Group | Metrics |
| --- | --- |
| Request | Throughput, p50, p95, p99, p99.9, maximum, timeout, and error rate |
| GC | Pause duration/percentiles, pause count, GC cycle duration, allocation stalls, and reclaimed volume |
| Allocation | Allocation rate, object allocation profile, promotion/live set |
| CPU | Process CPU, CPU quota, throttled time, runnable threads, and GC CPU |
| Thread | Configured pool size, active workers, platform threads, virtual threads, blocked/waiting, and queue depth |
| Memory | Heap used/committed, RSS, native memory, container working set, and memory limit |
| Application | Connection pool wait, database latency, lock contention, and downstream latency |

For G1, watch pauses, evacuation, concurrent marking, and signs of to-space exhaustion if present. For ZGC, track pauses, concurrent cycles, allocation stalls, and headroom. Event names and log contents can vary by JDK; interpret logs using documentation for the running release.

## 9. Measuring Actual Thread Counts Under Load

Record thread counts within the same latency measurement window. You can capture thread dumps and JVM state with `jcmd`:

~~~bash
jcmd <pid> Thread.print -l > threads.txt
jcmd <pid> VM.flags
~~~

Thread dumps show platform threads, states, and stacks at a single instant. They do not replace time-series metrics; combine JFR thread events, application thread pool metrics, and container/OS metrics. Notably, thread dumps are not a complete inventory of existing virtual threads in every configuration or JDK.

For executors, record `pool size`, `active count`, `completed task count`, and queue size. For requests, record in-flight requests and concurrency. For virtual threads, record created virtual threads and active tasks, while also observing the platform threads used by the scheduler to execute them.

Do not force `-XX:ParallelGCThreads` or `-XX:ConcGCThreads` in the baseline round. Let the JVM pick ergonomic values first, and tune separately only if logs and CPU profiles show GC worker count is a bottleneck. If using `-XX:ActiveProcessorCount` to simulate a CPU quota, apply the exact same value to both collectors and document it in the report.

## 10. Reading Results and Identifying Trade-offs

Illustrative example of a workload running with 64 active workers under identical CPU quota and heap limits:

| Metric | G1 | ZGC |
| --- | ---: | ---: |
| Throughput | 12,000 req/s | 11,600 req/s |
| Request p99 | 180 ms | 125 ms |
| Request p99.9 | 420 ms | 260 ms |
| GC pause p99 | 75 ms | 2 ms |
| Average CPU | 68% | 78% |
| Container memory | 5.2 GB | 5.7 GB |

These numbers only illustrate how to read the table, not general benchmark results for G1 or ZGC. In the example, ZGC improves tail latency and GC pauses while consuming more CPU and memory, alongside slightly lower throughput. If the CPU quota is already near saturation, the CPU difference can make the system less resilient to burst loads.

Another outcome is equally possible: G1 achieves higher throughput and meets p99 SLOs, while ZGC does not provide enough improvement to justify the extra resource cost. Choose the collector based on SLOs and operational budgets, not on a benchmark table from another machine.

## 11. Interpreting Common Scenarios

| Observation | Possible Interpretation | Next Step |
| --- | --- | --- |
| ZGC pauses are much lower, yet p99 barely changes | Tail latency comes mainly from queues, DB, locks, or CPU | Use JFR and tracing to locate where time is spent waiting |
| ZGC p99 is better, yet CPU is higher | Concurrent GC uses additional CPU headroom | Check CPU quota/throttling and peak throughput |
| G1 throughput is higher, yet p99 is worse | Pauses or allocation/evacuation pressure affect the tail | Inspect GC logs, pause distribution, and live set |
| Both degrade as workers increase | CPU saturation, allocation rate, or downstream became the bottleneck | Compare active/runnable threads, queues, allocations, and dependencies |
| One collector only wins at 1 thread | Test workload does not represent production concurrency | Re-run with a realistic thread-count matrix |
| Latency rises during bursts while GC pauses stay flat | Queue buildup or CPU saturation may dominate | Check arrival rate, queue depth, and throttling |

Do not compare solely on maximum pause or maximum request latency. Maximums are sensitive to outliers; inspect percentiles, sample counts, run durations, and consistency across repetitions.

## 12. Repeatable Benchmarking Process

1. **Lock down workload:** request mix, data size, dependencies, and open/closed-loop model.
2. **Lock down thread matrix:** low, normal, peak, and burst levels based on production workers/concurrency.
3. **Lock down resources:** JDK build, CPU quota, RAM, heap, container limits, and OS.
4. **Run G1 baseline:** warm-up, steady state, and collect full metrics/logs.
5. **Run ZGC baseline:** keep workload, thread matrix, and resource limits identical.
6. **Repeat:** run multiple iterations and alternate collector order to reduce environmental bias.
7. **Analyze:** compare throughput, p99/p99.9, CPU, RSS, GC metrics, queues, and error rates.
8. **Tune individually:** adjust each collector toward the SLO while keeping the same resource budget.
9. **Validate:** run peak/burst/long-duration tests and confirm no regressions or memory pressure.

A change is beneficial only when it improves the defined target without violating other constraints. For instance, lower p99 paired with rising error rates, CPU throttling, or container OOMs is not yet an acceptable result.

## 13. Common Benchmarking Mistakes

- Using only one thread even though production runs many workers and concurrent requests.
- Setting the same thread count without verifying actual active/runnable threads.
- Using synthetic workloads that only allocate objects while ignoring I/O, locks, and dependencies.
- Comparing two different JDK builds, CPU quotas, or heap limits.
- Measuring before warm-up or running for too short a duration.
- Using a closed-loop load generator while ignoring coordinated omission.
- Reporting only GC pauses without reporting request p99/p99.9 and throughput.
- Reporting only heap used while ignoring RSS/native memory and container limits.
- Tuning GC worker counts before establishing a baseline and evidence.
- Using old JDK experimental ZGC flags on newer JDKs without checking support.

## 14. Self-Check Exercise

A production service uses 48 platform workers, typically averaging 40 active workers under normal load and 64 active workers at peak. It has a p99 target under 200 ms, a high allocation rate when processing JSON, and database calls through a connection pool. A benchmark team compares G1 and ZGC with only 1 worker and no database, then concludes ZGC is always faster because its pauses are shorter.

Answer:

1. Why is a single-worker workload not representative of production?
2. Which worker/concurrency levels should be chosen for benchmarking?
3. Which factors must be held constant between G1 and ZGC?
4. Besides GC pauses, what metrics must be measured?
5. If virtual threads are used, which thread categories must be distinguished?

**Answers:**

1. It does not generate production-like allocation pressure, CPU contention, queueing, or database/connection-pool interaction.
2. At least a low level, normal 40 active, peak 64 active, and a burst scenario matching real traffic; record pool size and active/runnable threads separately.
3. Same JDK build, application artifact, request mix, data, CPU/RAM quotas, heap, dependencies, load generator, and warm-up/measurement durations.
4. Throughput, p95/p99/p99.9, timeouts/errors, allocation rate, GC cycles/pauses, CPU/throttling, RSS/native memory, queues, connection pool wait, and database latency.
5. Distinguish virtual threads, platform threads, active workers, and runnable threads; virtual thread count does not equal the number of threads executing CPU work in parallel.

## Summary

**Comparing G1 and ZGC must use representative workloads with worker counts, active threads, and request concurrency close to production.** Hold JDK, CPU/memory budgets, heap, data, and request mix constant; run baselines before tuning each collector separately. Measure p99/p99.9, throughput, GC pauses/cycles, allocation stalls, CPU, RSS, queues, thread states, and downstream latency. G1 pause goals are not hard guarantees; ZGC's low pauses still require CPU and memory headroom. Choose a collector based on SLOs and repeatable results under normal, peak, and burst loads.

## References

- [Oracle Java SE 26 — Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/26/gctuning/)
- [Oracle Java SE 26 — G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html)
- [Oracle Java SE 26 — Z Garbage Collector](https://docs.oracle.com/en/java/javase/26/gctuning/z-garbage-collector.html)
- [Oracle Java SE 26 — The `java` Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Oracle Java SE 26 — `jcmd` Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
- [JEP 248 — Make G1 the Default Garbage Collector](https://openjdk.org/jeps/248)
- [JEP 377 — ZGC: A Scalable Low-Latency Garbage Collector](https://openjdk.org/jeps/377)
- [JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474)
