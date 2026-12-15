# Reading GC Logs and Evaluating Latency, Throughput, and Memory

Evaluating Generational ZGC requires combining **GC logs**, application metrics, and process memory data. GC logs report collection cycles, application pause phases, concurrent phases, and heap state. They do not by themselves tell you how much latency users experience or how many requests per second the system handles. To draw accurate conclusions, correlate GC events with latency, throughput, allocation rate, heap headroom, and process memory.

This article uses JDK 27 as the current baseline. Generational ZGC was introduced in JDK 21, became ZGC's default mode in JDK 23, and has been the sole mode since JDK 24 after non-generational mode was removed. On JDK 27, only **-XX:+UseZGC** needs to be configured; do not use **-XX:+ZGenerational** or **-XX:-ZGenerational** in new guides.

## 1. Understanding Generational ZGC Before Reading Logs

ZGC is a concurrent garbage collector aimed at low latency. Most time-consuming work is performed while application threads remain running; a few short phases still stop the application to establish or finalize safe states. Therefore, ZGC substantially reduces pause times, though that does not mean zero pauses or low latency for every request.

Generational ZGC divides the heap into two generations:

- **Young generation:** where most new objects are allocated. Short-lived objects are typically reclaimed here.
- **Old generation:** holds longer-lived objects. Reclaiming this generation is organized separately, avoiding scanning all long-lived data on every pass over new objects.

Generational splitting leverages the *weak generational hypothesis*: most objects in an application exist for a short time. The young generation can be collected frequently; the old generation needs to be collected at a pace matching the accumulation rate of long-lived objects.

### Version Milestones to Remember

| JDK | ZGC Status |
|---|---|
| JDK 21 | Generational ZGC introduced per JEP 439 |
| JDK 23 | Generational mode became default per JEP 474; non-generational mode deprecated |
| JDK 24 | Non-generational mode removed per JEP 490 |
| JDK 27 | Only Generational ZGC remains; enabled via **-XX:+UseZGC** |

Do not continue using JDK 21–23 examples that pass **-XX:+ZGenerational** or revert to non-generational via **-XX:-ZGenerational**. Those instructions are obsolete on current JDKs.

### ZGC Adapts to Workloads

ZGC automatically tunes generation sizes, the number of GC threads, and tenuring thresholds based on application activity. Oracle recommends starting with a simple configuration and focusing first on the maximum heap size **-Xmx**. Do not begin by forcing young/old sizes or setting numerous internal flags without data showing the issue lies there.

## 2. Enabling GC Logs with Unified Logging

In modern JDKs, GC logging uses **Unified JVM Logging** through the **-Xlog** option. A starting configuration usable on JDK 27:

~~~shell
java -XX:+UseZGC -Xms4g -Xmx8g ^
  -Xlog:gc*=info,safepoint*=info:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M ^
  -jar application.jar
~~~

This example uses Windows Command Prompt line-continuation syntax. In PowerShell or Unix shells, you can write the command on one line or use the corresponding line-continuation character.

Meaning of the parts:

- **-XX:+UseZGC:** selects ZGC; on JDK 24+ this is Generational ZGC.
- **-Xms4g:** initial heap size.
- **-Xmx8g:** maximum heap limit.
- **gc*=info:** logs entries at the info level whose tag set contains gc, including sub-tags such as gc+heap or gc+phases.
- **safepoint*=info:** additionally logs safepoint events to correlate JVM stoppages.
- **file=gc.log:** writes output to a file.
- **time,uptime,level,tags:** adds wall-clock time, time since JVM startup, log level, and tags.
- **filecount=5,filesize=20M:** rotates log files, keeping up to five files targeting about 20 MB each.

When detailed phase investigation is needed, you can raise the log level:

~~~shell
java -XX:+UseZGC -Xms4g -Xmx8g ^
  -Xlog:gc*=debug,safepoint*=info:file=gc-detail.log:time,uptime,level,tags:filecount=5,filesize=20M ^
  -jar application.jar
~~~

Debug level generates more data. Enable it only during targeted investigation windows, monitoring log volume and logging overhead. Before using specialized tags, you can check tags and levels supported by your JDK build with:

~~~shell
java -Xlog:help
~~~

Do not use legacy GC logging flags such as **-XX:+PrintGCDetails**, **-XX:+PrintGC**, or **-Xloggc:** for new configurations. Use **-Xlog:gc**, **-Xlog:gc***, and appropriate tags.

## 3. Identifying Cycle Structure in Logs

Unified Logging usually labels each cycle with a GC ID. Lines sharing the same **GC(n)** belong to the same cycle or the same cycle work group. Tags indicate the type of information:

| Common Tag | Information to Look For |
|---|---|
| gc | Cycle start/end, trigger cause, and summary |
| gc+init | Initial configuration of collector, heap, and worker count |
| gc+phases | Durations of pause phases and concurrent phases |
| gc+heap | Heap capacity and utilization details |
| gc+stats | Summary statistics after a cycle, depending on log level |
| safepoint | Timestamp and duration of JVM stops at safepoints |

An example illustrating log shape, not a fixed output across all JDK builds:

~~~text
[uptime][info][gc] GC(17) Garbage Collection (cause)
[uptime][info][gc,phases] GC(17) Pause Mark Start ...
[uptime][info][gc,phases] GC(17) Concurrent Mark ...
[uptime][info][gc,phases] GC(17) Pause Mark End ...
[uptime][info][gc,phases] GC(17) Concurrent ...
[uptime][info][gc,phases] GC(17) Pause Relocate Start ...
[uptime][info][gc,phases] GC(17) Concurrent Relocate ...
~~~

Phase names, line counts, tags, and printed details depend on cycle type, log level, and build version. Read actual logs from the exact JDK you run, and do not write parsers assuming every cycle has the exact same line count or phase-name ordering.

Basic reading approach:

1. Find the opening GC(n) line to identify the cycle and cause.
2. Group lines sharing the same GC ID to view the entire cycle.
3. Separate phases labeled Pause from Concurrent phases.
4. Correlate start/end timestamps with safepoints and application latency.
5. Read pre/post-cycle heap details and summary statistics to assess reclamation effectiveness.
6. If the log distinguishes Young and Old, compare the cadence and cost of each generation separately.

**Do not sum the durations of all phases and treat that as application stop time.** Concurrent phases run while application threads remain active; they may consume CPU, yet they are not equivalent to a stop-the-world pause.

## 4. Evaluating Latency

ZGC is usually selected for low-latency requirements. Therefore, measure application-level latency alongside GC pauses.

### Metrics to Monitor

| Metric | Meaning | Measurement Source |
|---|---|---|
| GC pause p50/p95/p99/max | Distribution of application pause phase durations | GC log or JFR |
| Total pause time | Total stop time within a measurement window | GC log/JFR |
| Pause ratio | Total pause divided by observation window | Derived from logs |
| Request latency p50/p95/p99/p99.9 | Actual latency experienced by clients | APM, metrics, or load test |
| Timeout/error rate | Requests timing out or failing | Application metrics |
| Allocation stall | Time threads must wait due to no memory available for allocation | GC log/JFR, depending on recorded events |

For example, a service can have very short GC pauses while p99 request latency remains high because:

- Concurrent GC phases contend for CPU with application threads.
- Container CPU is throttled or consumed by other processes.
- Requests wait on databases, networks, locks, or executors.
- Allocation rate spikes suddenly, leaving insufficient heap headroom.
- A thread has to wait on allocation before GC has reclaimed enough memory.

Thus, **low GC pauses do not automatically mean low p99 request latency**. Use the same time window to correlate GC events with latency histograms, CPU usage, thread states, and timeout timestamps.

### Calculating Pause Ratio

If over a 10-minute observation window, the total duration of stop-the-world phases is 120 ms:

**Pause ratio = 120 ms / 600,000 ms × 100% = 0.02%**

This number shows the percentage of time spent paused in the counted phases. It is not the percentage of latency improvement, nor does it reflect CPU consumed by concurrent GC.

For systems with strict latency requirements, set separate thresholds for request p99/p99.9 and pause distributions. Do not use averages to mask rare yet impactful latency spikes.

## 5. Evaluating Throughput

GC throughput in the traditional sense is the fraction of time the application does not spend on GC over a long interval. In production systems, more meaningful metrics are usually units of work completed per unit of time:

- Requests/second or transactions/second.
- Batches completed per minute.
- CPU time per request.
- Error and timeout rates at the same load level.

Because ZGC does a great deal of concurrent work, collector overhead can still manifest as CPU consumption. When GC thread counts rise or a workload allocates heavily, GC can compete with the application for CPU. Consequently, throughput can drop even when stop-the-world pauses stay short.

### How to Benchmark Fairly

1. Use the same application build, JDK, data, and request configuration.
2. Keep CPU/memory limits, instance counts, and network conditions identical.
3. Use the same heap budget or document each heap configuration clearly when comparing.
4. Warm up before measurement to avoid mixing startup/JIT with steady state.
5. Run multiple times for long enough to cover both young and old cycles.
6. Record request throughput, latency distribution, CPU, GC pauses, allocation rate, and memory footprint together.
7. Test both steady load and bursts to observe allocation spike absorption.

Do not conclude ZGC is faster from a single run or from GC pause duration alone. One configuration may lower pauses while consuming more CPU and reducing throughput; the choice must fit actual SLAs.

## 6. Evaluating Memory and Heap Headroom

ZGC is a concurrent collector, so the heap must be large enough both to hold the **live set** and to provide room for the application to keep allocating while GC runs.

Quantities to distinguish:

| Quantity | Meaning |
|---|---|
| Allocated bytes/rate | Speed at which the application creates new objects |
| Live set | Volume of objects still referenced after collection |
| Heap used | Heap memory currently in use |
| Heap committed | Heap memory the JVM has committed for use |
| -Xmx | Maximum heap limit |
| Headroom | Remaining space available for allocations while GC processes |
| RSS / process memory | Physical memory occupied by the process, including heap and various native regions |

### Live Set and Allocation Rate

Two applications with the same heap size may require different headroom if their allocation rates differ. An application creating many temporary objects per request can consume memory faster than an application retaining fewer, longer-lived objects.

If the heap frequently nears -Xmx, check:

- Is the allocation rate spiking unexpectedly?
- Is the post-cycle live set climbing steadily?
- Are long-lived objects retained by caches, collections, or static references?
- Do higher concurrent requests increase the number of live objects?
- Is CPU allocated to concurrent GC sufficient to reclaim memory before the application needs more?

If post-GC utilization keeps rising across comparable intervals, investigate object retention or memory leaks. If the live set is stable yet the heap lacks headroom during bursts, the issue may lie in allocation rate or heap limit.

### RSS Is Not Heap Used

Process RSS also includes metaspace, code cache, thread stacks, direct buffers, native libraries, GC metadata, and other native regions. Therefore, high RSS does not by itself prove a heap leak.

When isolating native regions, enable Native Memory Tracking at JVM startup:

~~~shell
java -XX:NativeMemoryTracking=summary -XX:+UseZGC -Xmx8g -jar application.jar
~~~

Then capture a summary:

~~~shell
jcmd <pid> VM.native_memory summary
~~~

NMT carries overhead and tracks only native memory categories managed by the JVM. Combine results with container/OS metrics and GC logs to understand total footprint.

## 7. Detecting Insufficient Headroom and Allocation Stalls

One advantage of ZGC is handling most work concurrently. However, if the application allocates faster than GC reclaims and the heap runs out of room, application threads may have to wait for memory. An allocation stall event is a signal that warrants investigation even if pause times remain low.

Common causes:

- -Xmx is too low relative to live set plus required headroom.
- Allocation bursts are higher than anticipated.
- Concurrent GC is starved of CPU because the container is throttled or other workloads compete.
- Many long-lived objects increase the live set.
- Concurrent request load increases, raising total live objects proportionally.
- The application retains objects in caches or queues longer than expected.

The troubleshooting order should be:

1. Verify the live set and allocation rate.
2. Check heap headroom at the time of stalls.
3. Check CPU availability and concurrent GC activity.
4. Reduce unnecessary allocations or cap application-layer concurrency if appropriate.
5. Re-evaluate -Xmx and soft limits.
6. Only adjust GC thread counts once data indicates GC lacks CPU or is competing excessively for CPU.

Do not treat increasing the heap as a cure-all. If the live set grows endlessly due to retained references, a larger heap only delays hitting the issue again.

## 8. Heap Configuration and Footprint Impact

### -Xmx: Maximum Heap Limit

-Xmx is ZGC's primary tuning parameter. Choose a value sufficient to hold the live set and headroom under the worst predictable workload. Do not set -Xmx equal to the entire container memory limit because the JVM still needs native memory, thread stacks, metaspace, and other regions.

### -XX:SoftMaxHeapSize: Soft Limit

SoftMaxHeapSize gives ZGC a soft target for sizing the heap. ZGC attempts to keep the heap within this limit, yet can still use additional memory up to -Xmx if needed to avoid stalling the application on GC.

Example:

~~~shell
java -XX:+UseZGC -Xmx8g -XX:SoftMaxHeapSize=6g -jar application.jar
~~~

Here 6 GB is the soft limit for heuristics; 8 GB remains the hard maximum. Concrete values must be based on live set, allocation rate, and process memory budget.

### Returning Unused Memory to the OS

By default, ZGC can uncommit heap regions that are no longer needed. -XX:ZUncommitDelay specifies how long memory must go unused before becoming eligible for uncommit; the default is 300 seconds.

Committing/uncommitting while the application runs can impact latency. For workloads highly sensitive to latency with ample memory budgets, you can test fixing the heap:

~~~shell
java -XX:+UseZGC -Xms8g -Xmx8g -XX:+AlwaysPreTouch -jar application.jar
~~~

When -Xms equals -Xmx, the heap cannot shrink below that minimum, so uncommit is implicitly disabled. AlwaysPreTouch instructs the JVM to touch heap pages before handing them to the application, avoiding part of the runtime page-in cost at the expense of longer startup time and higher initial footprint.

Do not apply a fixed-heap configuration by default to every service. In multi-container environments or tight memory budgets, returning memory to the OS can matter more than shaving minor commit/uncommit latency.

## 9. Using JFR and JDK Mission Control to Supplement GC Logs

GC logs provide cycle and phase timings. **Java Flight Recorder (JFR)** adds a timeline of JVM and application events; **JDK Mission Control (JMC)** helps analyze recordings.

A recording can be started on a running JVM:

~~~shell
jcmd <pid> JFR.start name=ZGCProfile settings=profile duration=120s filename=zgclatency.jfr
~~~

The profile template collects more data than the default template, so it may carry higher overhead. Pick a recording duration representative of the workload and avoid leaving heavy profiling on indefinitely unless needed.

In JMC, focus on:

- **Garbage Collections / GC Phases:** correlate cycles, pauses, and concurrent phases.
- **Memory / Allocation:** identify classes and stack traces creating many objects.
- **Threads:** detect threads that are blocked, waiting, or contended.
- **CPU / Method Profiling:** locate CPU-intensive code, separating application cost from GC cost.
- **I/O and Locks:** uncover requests slowed by network, file, or lock delays instead of GC.

JFR helps tie GC events to application behavior by timestamp. For example, if p99 climbs at the same time concurrent GC consumes high CPU, inspect CPU saturation; if p99 climbs while GC pauses do not, inspect threads, locks, I/O, and queueing.

## 10. Reading Symptoms and Choosing Investigation Paths

| Symptom | Possibilities to Check | Troubleshooting Direction |
|---|---|---|
| Short pauses yet high request p99 | CPU contention, I/O, locks, allocation stalls | Combine GC logs with JFR, APM, and thread metrics |
| Frequent GC cycles | High allocation rate or low heap headroom | Inspect allocation profile, live set, and -Xmx |
| Concurrent GC uses significant CPU | GC competing for CPU with application threads | Check CPU quota, core count, and workload |
| Post-GC heap grows over time | Object retention or growing live set | JFR allocations, heap dumps, and reference analysis |
| High RSS yet low heap used | Native memory, committed heap, or thread stacks | OS metrics and NMT |
| Allocation stalls occur | GC not reclaiming fast enough for allocation demand | Inspect headroom, bursts, live set, and CPU |
| Footprint drops slowly after load ends | Uncommit delay or live objects | Inspect ZUncommitDelay, live set, and observation window |
| Unusual pauses at safepoints | Could be other JVM work or OS scheduling | Correlate safepoint logs, JFR, and OS scheduling |

Do not infer a memory leak from a single heap increase. Compare multiple equivalent cycles after workloads and caches have stabilized. Heap dumps can help locate retained objects and reference chains to GC roots, though they should be used once you have a clear hypothesis because taking a dump can heavily impact the application.

## 11. Process for Evaluating Generational ZGC on an Application

A repeatable process:

1. **Define SLAs:** lock down p99/p99.9, minimum throughput, error rate, and memory budget.
2. **Record baseline:** measure with real traffic or synthetic workloads matching the distribution.
3. **Enable GC logging:** log gc* and safepoint* with timestamps, GC IDs, and rotation.
4. **Capture JFR:** take recordings during normal load and when issues arise.
5. **Analyze latency:** compare pause distributions against request latency distributions and timeouts.
6. **Analyze throughput:** measure requests/second, CPU/request, and completed load levels.
7. **Analyze memory:** measure allocation rate, live set, committed/used heap, headroom, and RSS.
8. **Identify root cause:** determine whether issues stem from pauses, concurrent CPU, allocation, retention, or native memory.
9. **Change one factor at a time:** e.g., adjust only -Xmx or soft limits in a single test run; do not alter multiple flags simultaneously.
10. **Re-measure:** use the same dataset, load, duration, and machine configuration for comparison.

The results table should record:

| Category | Metrics to Record |
|---|---|
| Runtime | JDK build, GC, JVM flags, container CPU/memory |
| Workload | Requests/s, request distribution, payload, burst pattern |
| Latency | p50, p95, p99, p99.9, max, timeouts |
| Throughput | Requests/s or transactions/s, error rate |
| GC | Young/Old cycles, cause, pause p50/p99/max, total pause, concurrent phases |
| Allocation | Allocation rate, allocation stalls if any |
| Heap | Used, committed, post-cycle live set, -Xmx, headroom |
| Process | RSS, native memory, CPU usage |
| Conclusion | SLA pass/fail and which change made the difference |

Do not use fabricated figures as performance evidence. A conclusion is trustworthy only when multiple runs show consistent results and the measurement environment is fully documented.

## 12. Checklist When Reviewing GC Logs

- [ ] Confirm the JVM is running Generational ZGC on a current JDK.
- [ ] Do not use removed ZGenerational flags or non-generational mode.
- [ ] Enable Unified Logging with -Xlog:gc* and record safepoints when needed.
- [ ] Include timestamp, uptime, level, tags, and GC ID.
- [ ] Group lines with the same GC ID before interpreting a cycle.
- [ ] Distinguish pause phases from concurrent phases.
- [ ] Measure request p99/p99.9 over the same window as GC events.
- [ ] Measure throughput at the application level, rather than inferring it from GC logs.
- [ ] Track allocation rate, live set, and heap headroom.
- [ ] Distinguish heap used/committed from RSS and native memory.
- [ ] Investigate allocation stalls, CPU contention, and object retention.
- [ ] Change heap/GC flags only after gathering data, and re-measure on the same workload.

## References

- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439)
- [JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474)
- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490)
- [The Z Garbage Collector — Java SE 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html)
- [Garbage Collector Implementation — Java SE 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-collector-implementation.html)
- [The java Command — Java SE 27, Unified Logging and ZGC options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Diagnostic Tools — Java SE 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [Flight Recorder — JDK Mission Control User Guide](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/using-jdk-flight-recorder.html)
