# Evaluating Pause Time, Allocation Stalls, CPU, and Throughput

## Goal

Generational ZGC is designed to maintain low latency by performing most garbage collection work concurrently with the application. However, short pause times do not automatically prove a GC configuration is suitable. The collector still consumes CPU, requires sufficient heap headroom, and can force application threads to wait when memory cannot be allocated promptly.

When evaluating Generational ZGC, four metric groups should be examined together: **pause time**, **allocation stalls**, **CPU**, and **throughput**. This lesson explains how to collect data, how to read each metric, how to run comparable benchmarks, and how to recognize when GC is impacting the application.

## 1. Verify Exact Version and ZGC Mode Before Measuring

Generational ZGC was introduced in JDK 21 as an experimental feature. When evaluating the exact Java 21 configuration, ZGC and generational mode must be enabled with the corresponding JVM flags:

```bash
java \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseZGC \
  -XX:+ZGenerational \
  -jar application.jar
```

Newer JDKs have changed the status of generational mode: starting in JDK 23, Generational ZGC becomes ZGC's default mode; JDK 24 removes the non-generational mode. Therefore, do not carry the exact set of Java 21 flags to a newer JDK without checking the documentation and option list for that exact runtime.

Before collecting metrics, record at least:

- JDK version and vendor (`java -version`).
- Actual collector enabled and related JVM flags.
- `-Xms`, `-Xmx`, container memory limit, and CPU quota.
- Instance count, application settings, and dependency settings.
- Application version, workload, and input dataset of the run.

Two runs cannot be reliably compared if one accidentally runs non-generational ZGC or uses a different JDK with different defaults.

## 2. Four Metrics to Evaluate Together

| Metric | Question to answer | Signs to watch |
|---|---|---|
| Pause time | How long is the application stopped by GC phases? | p95/p99/max pause, pause frequency, and safepoints |
| Allocation stalls | Do application threads have to wait to allocate memory? | Stall count, total stall duration, and longest stall |
| CPU | How much processing capacity does concurrent GC work consume? | Process-wide CPU, GC CPU, throttling, and run queue |
| Throughput | How much work does the application complete per unit of time? | Requests/second, operations/second, and error rate |

These metrics are interrelated. For example, insufficient CPU headroom can slow down concurrent GC phases; the heap may lack free regions for allocation and trigger allocation stalls. A configuration with very low pause times that consumes excessive CPU or reduces throughput may still not fit operational goals.

## 3. Evaluating Pause Time

Pause time is the duration the application is stopped during stop-the-world GC phases. ZGC aims for very short pauses, though that does not mean every pause is zero or every request has low latency.

When analyzing pause times, inspect:

- **p50:** typical pause level.
- **p95 and p99:** longer pauses experienced by part of the workload.
- **Maximum:** longest pause within the observation window.
- **Frequency:** number of pauses per unit of time.
- **Total pause time:** cumulative time the application stopped due to recorded pauses.

Do not rely solely on averages. A few long pauses can heavily impact tail latency even when the average pause stays very low.

### Reading pauses in GC logs

You can enable JVM unified logging:

```bash
java \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseZGC \
  -XX:+ZGenerational \
  '-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags' \
  -jar application.jar
```

GC logs record collection cycles, GC phases, and safepoint details. Phase names and detail levels may vary across JDK updates; use logs from the exact running runtime rather than depending on a single rigid log string.

To see finer detail during an investigation, you can raise the log level:

```bash
java \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseZGC \
  -XX:+ZGenerational \
  '-Xlog:gc*=debug,safepoint=info:file=gc-debug.log:time,uptime,level,tags' \
  -jar application.jar
```

Debug level generates more data and can increase logging overhead. Enable it only when diagnosing, then return to a log level suited for operations.

### Distinguishing GC pauses from request latency

Pause time is not total request latency. Requests can also wait on network, database, locks, schedulers, or thread pools. Conversely, a request can be affected by a pause occurring right before or during its processing even if the pause itself is very brief.

Correlate GC log timestamps with the application's p95/p99 latency charts. If request latency rises without a corresponding GC pause, investigate other causes rather than immediately blaming ZGC.

Besides GC pauses, inspect safepoint logs. Some JVM safepoints are not GC phases; looking only at GC pauses can miss stop times caused by other JVM activities.

## 4. Evaluating Allocation Stalls

An allocation stall happens when an application thread needs to allocate an object, yet the JVM cannot immediately satisfy it from ready heap regions. That thread must wait while GC or heap management activities create more allocation capacity.

Allocation stalls differ from GC pauses:

- A GC pause stops application threads during a stop-the-world phase.
- An allocation stall may only block one or a subset of allocating threads; other threads can still keep running.
- Therefore, low pause times do not rule out requests slowing down due to allocation stalls.

In detailed GC logs, look for `Allocation Stall` events or messages and record:

1. Occurrence count per time interval.
2. Total time threads spent stalled.
3. Longest stall and duration distribution.
4. Which threads were affected if the log provides that information.
5. Heap occupancy, allocation rate, and GC activity around the time of the stall.

Very short but frequent stalls can increase CPU scheduling overhead and tail latency. A rare yet prolonged stall can produce very poor p99 request latency. Examine both count and duration, not just a single aggregate figure.

### Common causes

- Sudden spikes in allocation rate due to traffic or workloads creating many temporary objects.
- Maximum heap too small relative to live set and allocation speed.
- Concurrent GC cycles unable to keep pace with object creation speed.
- Saturated CPU or container throttling starving GC of processing time.
- Application retaining too many long-lived objects, shrinking reusable heap space.
- Large allocation bursts or abrupt workload shifts.

Generational ZGC separates young and old objects to collect short-lived objects more efficiently. When evaluating, observe young/old generation activity in logs and JFR, without assuming every workload shares the same short-lived ratio or promotion behavior.

## 5. Evaluating CPU and Concurrent GC Cost

ZGC performs most work concurrently with the application. This reduces pause times without eliminating GC work. GC uses CPU to mark, process references, and relocate objects; that CPU competes with CPU for business logic.

Measure:

- Process-wide and per-container CPU utilization.
- JVM/GC CPU time if observability tools allow separating it.
- Actual allocated cores and container CPU quota.
- CPU throttling, run queue, and time runnable threads wait for CPU.
- CPU seconds per request or per million operations.
- CPU changes as load increases and GC cycles run more frequently.

Do not draw conclusions from CPU percentage alone. For instance, 70% CPU on a 2-vCPU container is completely different from 70% on a 32-core machine. For containers, read CPU quota and throttling instead of looking only at host core counts.

If CPU is already saturated, concurrent GC work can slow down and increase heap pressure or allocation stalls. Increasing worker counts or concurrency in that situation can worsen CPU contention.

## 6. Evaluating Throughput

Throughput reflects how much work the application completes per unit of time, such as:

- HTTP requests completed per second.
- Messages processed per second.
- Transactions completed per second.
- Business operations completed per minute.

Measure throughput alongside latency and error rate. If throughput rises while p99 breaches SLOs or timeout rates climb, that configuration is not an operational improvement.

Generational ZGC optimizes for low latency and may consume extra CPU for concurrent GC work. Consequently, compared to other collectors, throughput can differ. Do not assume ZGC always has higher or lower throughput than G1; outcomes depend on allocation rate, live set, heap, CPU, workload, and JDK version.

### Comparing under identical conditions

A meaningful benchmark must keep consistent:

- Same application version and input dataset.
- Same machine/container type, CPU quota, and memory limits.
- Same load level, warm-up duration, and steady-state duration.
- Same dependencies, network path, and connection pool settings.
- Same latency SLO and criteria for successful requests.
- Explicit documentation of heap flag and collector configuration differences between runs.

Run multiple rounds and use percentiles instead of taking a single run. You can run a step-load test to find maximum throughput before p99, allocation stalls, or error rates breach thresholds.

## 7. Tracking Heap, Allocation Rate, and Live Set to Explain Results

Pause time, allocation stalls, CPU, and throughput show the symptoms. To understand root causes, inspect additional memory metrics:

| Additional metric | Meaning |
|---|---|
| Heap used/committed/max | Heap usage level and headroom |
| Post-GC live set | Volume of objects remaining alive after collection |
| Allocation rate | Speed at which the application creates new objects |
| Young/old generation activity | Frequency and duration of each generation's activity |
| Promotion/aging behavior | How long-lived objects move to long-term managed areas |
| GC cycle duration | Time concurrent GC cycles take to complete |

For example, a sharp rise in allocation rate while live set stays steady usually suggests a workload creating many short-lived objects. If live set grows continuously, investigate retention or growing caches. If GC cycles stretch out alongside CPU throttling, the issue may lie in insufficient CPU headroom rather than just a small heap.

Do not look solely at current heap used. Examine trends over time, post-GC values, and fluctuations during peak hours.

## 8. Using Java Flight Recorder for Correlation

Java Flight Recorder (JFR) captures runtime events such as GC, heap summaries, allocation sampling, threads, and CPU. A recording can be enabled when launching the application:

```bash
java \
  -XX:+UnlockExperimentalVMOptions \
  -XX:+UseZGC \
  -XX:+ZGenerational \
  '-XX:StartFlightRecording=filename=zgc.jfr,settings=profile,dumponexit=true' \
  -jar application.jar
```

Open the recording file in JDK Mission Control or an appropriate JFR analysis tool. Correlate GC pause/concurrent phase events, heap summaries, allocation samples, thread states, and CPU load over the same time range in GC logs and application metrics.

Allocation sampling is sampled data, not an exact count of every allocated object. Use it to find classes or call paths with notable allocations; do not interpret sample counts as absolute total allocations.

JFR and GC logs complement each other: logs are convenient for tracking GC cycles and stalls; JFR helps correlate GC with allocations, threads, and CPU. Detailed recording has some overhead, so verify its cost in a near-production environment.

## 9. Repeatable Benchmarking Process

A practical process should include the following stages:

1. **Lock down the baseline:** record JDK, flags, heap, CPU/memory limits, application, dependencies, and workload.
2. **Warm-up:** run long enough for the application to reach steady state, avoiding treating startup as representative.
3. **Steady-state:** maintain stable load long enough to observe multiple GC cycles.
4. **Peak/burst:** generate rapid load spikes to observe allocation spikes, stalls, and recovery.
5. **Soak:** run longer to detect growing live set, retention, or throughput degradation trends.
6. **Repeat:** run multiple rounds under equivalent conditions and compare percentiles.
7. **Correlate:** align GC logs/JFR with request latency, throughput, error rate, and CPU metrics.

Do not use a small microbenchmark to conclude which collector suits a real service. Workloads must represent the application's payload sizes, request mix, object lifetimes, concurrency, and dependencies.

## 10. Symptom Interpretation Table

| Observation | Possible cause | Next investigation step |
|---|---|---|
| Low pauses, high request p99 | I/O, locks, scheduler, allocation stalls, or other safepoints | Correlate JFR timestamps, safepoint logs, and request traces |
| Low pauses but Allocation Stalls occur | Low heap headroom, allocation bursts, GC falling behind | Inspect allocation rate, live set, heap max, and GC cycle duration |
| Allocation Stalls rise with CPU throttling | Concurrent GC work and application lack CPU | Check quota, throttling, CPU seconds/request, and load |
| CPU increases without throughput rising | GC overhead, contention, or saturated dependencies | Inspect CPU profile, GC phases, queue times, and dependency latency |
| Good throughput but poor p99 | Bursts, tail allocations, rare stalls, or slow dependencies | Inspect p99/max histograms, stall durations, and point-in-time traces |
| Heap occupancy grows across cycles | Growing live set, caches, or object retention | Compare heap summaries and allocation/retention profiles |
| Sudden pause spikes | Unusual safepoint or GC phase, system pressure | Inspect detailed GC phase logs and safepoint logs |

Symptoms only suggest directions for investigation, not definitive root causes. Always confirm with data from the same timestamps and workload.

## 11. Example Benchmark Results Table

Suppose a service runs the same workload under two GC configurations. The table below only illustrates how to present results; the numbers are not reference benchmarks for ZGC:

| Metric | Configuration A | Configuration B |
|---|---:|---:|
| GC pause p99 | 1.8 ms | 0.9 ms |
| GC pause max | 7.0 ms | 3.2 ms |
| Allocation stall count | 0 | 4 |
| Allocation stall max | 0 ms | 12 ms |
| CPU utilization | 58% | 76% |
| Throughput | 8,900 req/s | 8,500 req/s |
| Request latency p99 | 42 ms | 55 ms |

In this hypothetical example, Configuration B has lower pauses yet exhibits allocation stalls, higher CPU usage, lower throughput, and worse request p99. Choosing based solely on pause time could lead to the wrong decision. Inspect heap headroom, allocation bursts, and CPU capacity to determine whether B can be improved or Configuration A better fits SLOs.

## 12. Evidence-Based Tuning Principles

When issues appear, change one factor at a time and re-measure:

- If allocation stalls occur, inspect heap headroom, live set, allocation rate, CPU throttling, and GC cycle speed before merely raising `-Xmx`.
- If CPU is high, distinguish GC CPU from application CPU; check container quotas and workload before adding CPU.
- If throughput is low, inspect CPU, lock contention, dependency saturation, and GC overhead.
- If pauses are already low yet latency remains high, investigate the entire request path instead of further optimizing pauses.
- If the heap grows steadily, investigate object retention and cache lifecycles instead of switching collectors by default.

Do not change heap size, CPU quota, concurrency, and GC configuration simultaneously in a single benchmark run. When multiple variables change at once, it is hard to tell which change produced the outcome.

## 13. Generational ZGC Evaluation Checklist

Before deciding to promote a configuration to production, confirm:

1. Are the exact JDK and generational mode running?
2. Do GC logs have timestamps, phases, and safepoints sufficient for analysis?
3. Is pause time evaluated via p95/p99/max and frequency rather than averages alone?
4. Have allocation stall count and duration been checked separately from GC pauses?
5. Have CPU utilization, CPU throttling, and CPU time per request been measured?
6. Is throughput evaluated alongside latency percentiles and error rates?
7. Are heap headroom, live set, allocation rate, and young/old generation activity observed?
8. Does the benchmark include warm-up, steady-state, peak/burst, and soak tests?
9. Do compared runs share the same workload, resources, and dependencies?
10. Are tuning changes applied one step at a time and re-measured?

## Conclusion

Evaluating Generational ZGC cannot rely solely on pause time. Pause p99/max shows application stop durations; allocation stalls show whether allocating threads had to wait for heap; CPU shows concurrent GC cost and remaining headroom; throughput shows actual completed work. Combine GC logs, safepoint logs, JFR, and application metrics across the same time window, run representative workloads, and compare under identical conditions. On Java 21, verify generational mode is enabled in the way required by that version; newer JDKs have made Generational ZGC the default mode and changed the associated flags.
