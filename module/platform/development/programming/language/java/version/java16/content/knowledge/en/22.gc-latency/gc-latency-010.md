# Using Unified Logging -Xlog:gc* to Read Collector Cycles and Pauses

## 1. Why Read GC Logs?

Garbage Collection (GC) reclaims heap memory no longer used by the application. For collectors with Stop-The-World (STW) phases, the JVM pauses application threads for a duration to perform required work. These pauses can raise response times, trigger request timeouts, or worsen p95/p99 latency.

GC logs help answer:

- How often does GC occur, when, and for what cause?
- How long does each pause last? Which phase takes the most time?
- How do heap levels before and after GC change?
- Are there Full GCs, evacuation failures, allocation failures, or stretched concurrent cycles?
- Are long pauses caused by GC work, CPU shortage, OS interference, safepoints, or log I/O?

Since JDK 9, the JVM provides Unified Logging via the `-Xlog` option. This is the current mechanism for collecting GC logs on JDK 16 and newer JDKs. Configuring `-Xlog:gc*` replaces legacy detailed logging such as `-XX:+PrintGCDetails` found in older guides.

GC logs are diagnostic evidence, not an automatic pointer to a single flag to tweak. Read cycles and trends under a real workload before changing heap size or collector.

## 2. Basic Syntax of Unified Logging

General syntax:

~~~text
-Xlog:<what>:<output>:<decorators>:<output-options>
~~~

Where:

| Component | Meaning | Examples |
| --- | --- | --- |
| `what` | Tag set and log level to capture | `gc*`, `gc=debug`, `gc+phases=debug` |
| `output` | Where to write logs | `stdout`, `stderr`, `file=logs/gc.log` |
| `decorators` | Metadata prepended to each line | `time,uptime,level,tags` |
| `output-options` | File options such as rotation | `filecount=5,filesize=20M` |

A log entry has a tag set and a level. Common levels are `error`, `warning`, `info`, `debug`, `trace`, and `off`. More detailed levels can generate larger log volumes.

You can inspect the syntax, tags, levels, and decorators supported by the current JVM:

~~~powershell
java -Xlog:help
~~~

The tag list can vary by JDK build and collector. Run `-Xlog:help` on the exact runtime that will run the application to confirm valid tags.

## 3. Understanding the gc Tag and gc* Wildcard

`gc` is the tag for garbage collection information. Example:

~~~powershell
java -Xlog:gc -jar app.jar
~~~

This command captures log entries whose exact tag set is `gc` at the default `info` level.

`gc*` uses a wildcard to select tag sets containing the `gc` tag, including groups such as `gc,heap`, `gc,phases`, `gc,cpu`, or other tag sets provided by the JVM:

~~~powershell
java -Xlog:gc* -jar app.jar
~~~

Therefore, `-Xlog:gc*` offers a broader view than `-Xlog:gc`. It is a useful starting configuration when you need to read GC cycles, heap info, and related phases.

The wildcard selects only tag sets matching `gc`; it does not enable all JVM logs. Groups such as safepoints, class loading, or JIT may need separate selection.

## 4. Logging GC Output to Files with Timestamps and Rotation

In production, log to a rotating file to avoid writing indefinitely into a single file:

~~~powershell
New-Item -ItemType Directory -Force logs | Out-Null
java "-Xlog:gc*:file=logs/gc-%p-%t.log:time,uptime,level,tags:filecount=5,filesize=20M" -jar app.jar
~~~

Meaning:

- `file=logs/gc-%p-%t.log`: writes to a file; `%p` expands to PID and `%t` to JVM startup timestamp.
- `time`: wall-clock date/time stamp.
- `uptime`: elapsed time since JVM startup.
- `level`: log entry level.
- `tags`: log entry tag set.
- `filecount=5`: retains up to five files in rotation.
- `filesize=20M`: triggers rotation when the file reaches a target size of roughly 20 MB.

Rotation size is an approximate target, not a strict byte limit. If the log directory does not exist, create it before launching the JVM. Ensure the application account has write permissions and log collection has an appropriate retention policy.

You can use `uptime` to order events within a single run and `time` to correlate with application logs, metrics, traces, or external incidents. PID and startup timestamp help distinguish logs across multiple JVMs or restarts.

## 5. Choosing the Right Log Level: info, debug, and trace

Start with baseline logging at `info` level:

~~~powershell
java "-Xlog:gc*:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M" -jar app.jar
~~~

When long pauses or abnormal GC activity appear, raise detail during an investigation run:

~~~powershell
java "-Xlog:gc*=debug:file=logs/gc-debug.log:time,uptime,level,tags:filecount=5,filesize=50M" -jar app.jar
~~~

For G1, Oracle recommends `-Xlog:gc*=debug` as a starting point when detailed activity inside and outside pauses is needed. Logs will provide collection types and phase durations within pauses.

You can also raise verbosity for a specific group only:

~~~powershell
java "-Xlog:gc*,gc+phases=debug:file=logs/gc-phases.log:time,uptime,level,tags:filecount=5,filesize=30M" -jar app.jar
~~~

The example above keeps baseline GC info while raising the level for `gc+phases`. Exact selection depends on tags emitted by the collector; verify with `-Xlog:help` and actual logs.

Do not enable `trace` across all GC tags for long periods unless necessary. Overly verbose logs can increase I/O, storage usage, and analysis difficulty.

## 6. Reading the Structure of a GC Event

A GC log line typically has these parts:

~~~text
[4.344s][info][gc,start] GC(46) Pause Full (Ergonomics)
~~~

Interpretation:

- `[4.344s]`: the JVM has been running for approximately 4.344 seconds.
- `[info]`: log level.
- `[gc,start]`: tag set describing the event group.
- `GC(46)`: GC event ID; related lines usually share this ID.
- `Pause Full`: pause type.
- `(Ergonomics)`: trigger cause/source recorded by the JVM in this example.

Another example showing a phase:

~~~text
[4.402s][info][gc,phases] GC(46) Marking Phase 57.896ms
~~~

This line belongs to the same `GC(46)`, recording that the Marking Phase took about 57.896 ms. You can group lines sharing the same GC ID to reconstruct the start, phases, and end of a cycle.

Do not read individual lines in isolation. Group by GC ID, sort by timestamp, and identify start/end pause lines before computing durations.

## 7. Reading Heap Before/After GC, Duration, and Cause

An illustrative pause line:

~~~text
[12.345s][info][gc] GC(42) Pause Young (Normal) (G1 Evacuation Pause) 512M->128M(1024M) 18.456ms
~~~

Common components:

- `Pause Young`: collection belonging to the young generation.
- `Normal`: collector-specific collection classification.
- `G1 Evacuation Pause`: specific G1 pause type.
- `512M->128M`: heap occupancy before and after the event in the example.
- `(1024M)`: heap capacity at the moment of logging.
- `18.456ms`: pause duration recorded for this event.

Labels like `Young`, `Mixed`, `Full`, `Concurrent Mark Cycle`, `Evacuation Failure`, or `System.gc()` have meanings dependent on collector and context. Do not assume all collectors use the same event names or log structure.

A sharp heap drop after GC indicates the collection reclaimed substantial heap at that time. If post-GC heap remains high and climbs over cycles, there may be a large live set, long-held references, or a workload generating lots of live data. Cross-check with heap occupancy, allocation rate, and heap dumps/JFR when needed.

## 8. Distinguishing Pauses from Concurrent Phases

Not all of a GC cycle's duration is time the application is paused.

For example, G1 can run concurrent marking while application threads continue executing, while still having STW phases such as initial mark, remark, cleanup, or evacuation pauses. ZGC and Shenandoah also perform substantial concurrent work interspersed with short pause phases.

A log may show:

~~~text
GC(52) Concurrent Mark Cycle
GC(52) Pause Remark
GC(52) Concurrent Mark Cycle 420.000ms
~~~

These lines only illustrate structure. The duration of `Concurrent Mark Cycle` is the concurrent cycle time, not how long the application was paused throughout that interval. Look for `Pause` events and their durations to evaluate STW latency.

For concurrent collectors, looking only at total cycle duration can misjudge request latency impact. Separate:

- **Pause duration:** time application threads are stopped.
- **Concurrent duration:** time GC runs alongside the application.
- **Cycle duration:** overall span of a collection cycle, which may include both concurrent phases and pauses.

## 9. Tracking Phases with gc+phases

When a pause is long, determine which phase takes the time:

~~~powershell
java "-Xlog:gc*,gc+phases=debug:file=logs/gc-phases.log:time,uptime,level,tags:filecount=5,filesize=30M" -jar app.jar
~~~

Phase names depend on collector and JDK, but typically reflect work such as:

- Root scanning or root processing.
- Marking and reference processing.
- Object evacuation/copying.
- Updating references or remapping.
- Cleanup and region reclamation.
- Compaction in collections that move/compact objects.

If one phase dominates a pause, that indicates the next direction for investigation. For instance, high reference-processing time may relate to reference object counts; long evacuation may relate to live data volume copied, allocation rate, or heap pressure. A single phase name alone is not enough to conclude root cause; cross-check detailed logs, workload, and collector.

## 10. Comparing CPU Time and Real Time

With G1, you can enable CPU info for each pause:

~~~powershell
java "-Xlog:gc*,gc+cpu=info:file=logs/gc-cpu.log:time,uptime,level,tags:filecount=5,filesize=20M" -jar app.jar
~~~

Example CPU line format:

~~~text
User=0.19s Sys=0.00s Real=0.01s
~~~

Meaning:

- `User`: CPU time the JVM spent executing work in user space.
- `Sys`: CPU time spent in OS/kernel work.
- `Real`: wall-clock elapsed time during the measured interval.

Interpretation:

- `User + Sys` explains most of `Real`: pause time was likely spent mainly on CPU work. On multi-core machines, total CPU time across parallel workers can exceed `Real`.
- High `Sys`: examine kernel overhead, memory mapping, page faults, or OS activity.
- `Real` much larger than `User + Sys`: the JVM may not be getting continuous CPU time, the host/container may have CPU contention, or threads may be delayed by the environment.

This is a localization indicator, not standalone proof. On multi-core machines, total CPU time across many threads can exceed real time; comparisons must account for worker count and parallel collector execution.

## 11. Comparing GC Pauses with Safepoints

GC pauses typically require the JVM to reach a safepoint, though not every safepoint is caused by GC. The JVM can also stop threads to perform other VM operations.

To see additional safepoint information:

~~~powershell
java "-Xlog:gc*,safepoint=info:file=logs/gc-safepoint.log:time,uptime,level,tags:filecount=5,filesize=20M" -jar app.jar
~~~

Compare GC event timestamps with safepoint logs:

- If GC pause and safepoint duration are close, GC likely accounts for most of the pause time.
- If total safepoint time is significantly longer, inspect time to bring threads to the safepoint and other VM work.
- If there is a long safepoint without a corresponding GC pause, investigate the safepoint cause separately.

Do not equate the time from when the JVM requests a safepoint with the time the collector spends doing work. Some safepoint logs break down components such as thread synchronization time, cleanup, and VM operation time.

## 12. Signals to Look For in Logs

| Signal | Possible Meaning | Investigation Direction |
| --- | --- | --- |
| Young pauses occurring too frequently | High allocation rate or frequent young collections | Measure allocation rate, object churn, and workload |
| Pause duration rising steadily | Heap pressure, growing live data, or heavy phase work | Compare heap before/after, phase breakdown, and live set |
| Repeated `Pause Full` | Collector forced to collect entire heap; in G1 usually warrants investigation | Find Full GC cause, evacuation failure, old occupancy, and humongous allocations |
| `Evacuation Failure` | Collector lacks destination space to move objects during collection | Check heap headroom, allocation rate, and region logs |
| Concurrent cycle cannot finish in time | Collector under allocation pressure or CPU shortage | Compare cycle duration, allocation rate, and CPU contention |
| Short pauses but high total pause time | Many pauses accumulating and affecting requests | Compute pause frequency and total pause in time window |
| `System.gc()` appears | Explicit GC call or tool requesting GC | Find caller and evaluate necessity |
| Unusually high `Real` time | Possible CPU contention or OS/I/O slowdown | Cross-check `gc+cpu`, safepoints, and system metrics |

A single Full GC during startup or triggered by diagnostic actions is not enough to conclude the system has a problem. Evaluate frequency, duration, cause, and SLA impact.

## 13. Reading GC Logs by Collector

`-Xlog:gc*` is the common entry point, but interpretation must match the active collector:

| Collector | Characteristics to Watch in Logs |
| --- | --- |
| G1 | Track Young/Mixed/Full pauses, regions, evacuation, humongous objects, concurrent marking, and phase breakdowns |
| ZGC | Distinguish concurrent phases from short pauses; do not substitute total cycle duration for pause latency |
| Shenandoah | Track concurrent cycles, degenerated/full collections, and pause phases per version's log format |
| Serial/Parallel GC | GC work is more concentrated in STW pauses; inspect collection durations and heap before/after |

Do not copy conclusions or tuning flags blindly from G1 to ZGC, Shenandoah, Serial, or Parallel GC. Identify the actual collector and read the exact tags/phases it emits.

You can check the active collector and flags with:

~~~powershell
jcmd 12345 VM.flags -all
~~~

Replace the PID with the actual process. When confirming the collector, check `UseG1GC`, `UseZGC`, `UseShenandoahGC`, `UseParallelGC`, or corresponding startup messages. Do not guess the collector from JDK name alone.

## 14. Measuring Latency via Pause Distribution, Not One Log Line

For latency-sensitive applications, aggregate metrics within the same time window:

- Pause count and pause frequency.
- Pause duration p50, p95, p99, and maximum.
- Total time the application was paused in the window.
- Heap occupancy before/after GC and live-set trend.
- Frequency of Full GCs and concurrent cycles.
- Allocation rate, CPU utilization, and request latency.

Example:

| Metric over 10 Minutes | JVM A | JVM B |
| --- | ---: | ---: |
| Pause count | 120 | 24 |
| Pause p99 | 18 ms | 65 ms |
| Longest pause | 24 ms | 90 ms |
| Total pause time | 1.4 s | 1.1 s |

These are hypothetical numbers for illustration. JVM A pauses more frequently with shorter individual pauses; JVM B pauses less often with longer individual pauses. Applications must choose how to evaluate based on SLAs and request sensitivity, rather than ranking by a single figure.

Raw GC logs are not always convenient for computing percentiles. Use a GC log analysis tool or JFR to aggregate pause distributions, then compare against application latency metrics.

## 15. Separating GC Issues from Application and Environment Issues

A slow request is not necessarily caused by GC. When correlating timestamps, check:

- Were threads paused by GC or safepoints during the request window?
- Was CPU throttled in the container or contended by other processes?
- Was there lock contention, slow I/O, network delay, or slow downstream services?
- Did the application have an allocation burst or create many short-lived objects before the pause?
- Were logs being written to a filesystem experiencing I/O congestion?

If GC pauses account for only a small slice of a slow request, focus investigation on application traces, thread dumps, JFR, or external dependencies. Do not tune the collector solely on unconfirmed time correlation.

For G1, Oracle documentation notes that `Real` can be unusually large when the VM does not receive enough CPU time. Writing logs itself can also stall if disk I/O is contended. Once log I/O stalls are proven, asynchronous logging can be evaluated; however, asynchronous mode uses a bounded buffer and drop mode can discard logs when full. Enable it only after weighing diagnostic completeness.

## 16. Legacy Logging Options to Replace with -Xlog

Older guides may use numerous individual GC logging flags. On modern JDKs, use Unified Logging:

| Legacy Approach | Current Approach |
| --- | --- |
| `-XX:+PrintGC` | `-Xlog:gc` |
| `-XX:+PrintGCDetails` | `-Xlog:gc*` |
| `-XX:+PrintGCDateStamps` | Use the `time` decorator in `-Xlog` |
| `-XX:+PrintGCTimeStamps` | Use the `uptime` decorator in `-Xlog` |
| `-XX:+PrintGCApplicationStoppedTime` | `-Xlog:safepoint` |
| `-XX:+PrintHeapAtGC` | `-Xlog:gc+heap=trace` |
| `-XX:+PrintReferenceGC` | `-Xlog:gc+ref*=debug` |

Flags such as `GCLogFileSize`, `NumberOfGCLogFiles`, and `UseGCLogFileRotation` belong to the legacy rotation mechanism. Unified Logging already integrates rotation via `filecount` and `filesize`.

Do not mix legacy flags with `-Xlog` in a new launch script. When migrating from an older JDK, consult the conversion table in the `java` documentation for the exact target JDK; some legacy flags may be deprecated, obsolete, or removed in newer releases.

## 17. Practical Workflow for Reading GC Logs

1. Confirm JDK version, collector, and running JVM flags.
2. Enable `-Xlog:gc*` at default `info` level, writing to a timestamped, rotating file.
3. Collect logs under a representative workload covering warm-up and steady-state load.
4. Locate GC IDs with long pauses, Full GCs, evacuation failures, or abnormal cycles.
5. Group lines by GC ID to inspect cause, heap before/after, and duration.
6. Enable `gc*=debug` or `gc+phases=debug` in the next investigation run to identify the dominant phase.
7. Enable `gc+cpu=info` and `safepoint=info` when needed to separate GC work, CPU contention, and safepoint delays.
8. Correlate pause distribution with request latency, CPU, allocation rate, and container metrics.
9. Identify whether the root cause sits in the application, heap, collector, or environment before changing tuning.
10. After tuning, re-run the identical workload and compare p95/p99, pause sums, throughput, and memory footprint.

**Key Takeaway:** `-Xlog:gc*` is the current starting point for reading GC cycles and pauses. Group logs by GC ID, separate STW pauses from concurrent phases, inspect heap before/after and phase breakdowns; use `gc+cpu` and `safepoint` to isolate CPU or JVM-level delays. Enable debug selectively when needed and always correlate logs with application metrics. Do not use legacy GC logging flags in new configurations.

## Official References

- [The java Command — Unified Logging, JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Garbage-First Garbage Collector Tuning — JDK 26](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html)
- [Troubleshoot Memory Leaks — GC Logging, JDK 26](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshooting-memory-leaks.html)
- [Troubleshoot Performance Issues Using Flight Recorder — JDK 26](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [JEP 271: Unified GC Logging](https://openjdk.org/jeps/271)
