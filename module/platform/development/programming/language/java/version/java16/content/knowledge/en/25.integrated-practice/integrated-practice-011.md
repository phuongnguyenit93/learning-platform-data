# Using JFR, GC Logs, and Metaspace Metrics to Analyze a Unified Workload

To diagnose why a Java workload is slow or growing in memory, you must inspect JFR, GC logs, and Metaspace metrics from the same process over the same time window. JFR reveals what the JVM and application are doing; GC logs reveal collection cycles, pauses, and safepoints; Metaspace metrics reveal how much native memory class metadata consumes and which class loaders hold that metadata. These three sources complement each other, but only have value when correlated against the same workload, timeline, and load phase.

A single Metaspace snapshot at the end is not enough to prove a leak; a long GC pause alone does not prove it caused p99 latency spikes; a JFR recording without allocation events does not prove the app allocates few objects. You must design measurements with baseline, warm-up, steady state, peak/burst, and cooldown phases, then align timelines, inspect trends, and verify hypotheses with controlled runs.

This lesson belongs to the **Integrated Practice** chapter of the **JAVA_VERSION_JAVA16** module. It combines standard JDK tools such as Java Flight Recorder, Unified Logging, jcmd, and jfr, all of which remain standard in modern JDKs. The focus is analyzing a coherent workload while avoiding outdated or distorting practices such as relying on a single snapshot or forcing GC during benchmarks.

## 1. Roles of the Three Data Sources

| Source | Data Provided | Questions Answered |
| --- | --- | --- |
| JFR | Timestamped events for GC, CPU, threads, allocation, locks, I/O, class loading, and JVM activity | While the workload was slow, were threads running, waiting on locks, waiting on I/O, or impacted by GC? |
| GC log | GC cycles, trigger causes, pause durations, heap before/after GC, safepoints, and collector-specific details | When did GC occur, how long were pauses, and was memory reclaimed? |
| Metaspace metrics | Used, committed, reserved, chunk/free-space, and class loader statistics | Is class metadata growing or shrinking? Which loader holds the most metadata? |

None of the three sources replaces the other two:

- JFR gives application and JVM context, though which events are recorded depends on the recording configuration.
- GC logs are the direct source for GC cycles and pauses; they do not fully explain requests waiting on a database or lock.
- jcmd VM.metaspace gives a detailed Metaspace snapshot, but one snapshot does not show trends over time.

To investigate a specific issue, correlate all three sources with request latency, throughput, error rate, CPU, and system memory metrics.

## 2. Designing a Unified Workload

Before collecting data, define a repeatable workload:

1. **Request mix:** which endpoints or operations are called, their proportions, and payload sizes.
2. **Concurrency:** concurrent requests, worker pools, active threads, and queue depths.
3. **Allocation profile:** whether the workload creates many short-lived objects, long-lived objects, proxies, or dynamic classes.
4. **Class loader lifecycle:** whether plugins, hot reloads, application redeploys, or dynamic class generation occur.
5. **Dependencies:** databases, caches, filesystems, networks, and external services.
6. **Resource budget:** identical JDK build, heap, CPU quota, RAM/container limits, and GC configuration.
7. **Timing:** durations for warm-up, steady state, peak/burst, and cooldown.

Example run plan:

| Phase | Example Duration | Activity | Purpose |
| --- | ---: | --- | --- |
| Startup | 2 minutes | Boot application, initialize connection pools | Observe class loading and initialization |
| Warm-up | 5 minutes | Ramp load gradually to normal traffic | Stabilize JIT, caches, and connection pools |
| Steady state | 10 minutes | Hold request rate and concurrency constant | Capture stable baseline |
| Peak | 5 minutes | Increase load to production peak levels | Observe GC, CPU, and Metaspace under high load |
| Cooldown | 5 minutes | Drop load back down to low levels | Check memory reclamation and class unloading trends |

Durations are illustrative. Choose them according to the application's actual operational cycle. If an issue only appears after several hours or multiple redeploys, the recording and workload must span that cycle.

Keep the following factors identical across runs:

- Same application artifact and dependencies.
- Same JDK vendor, version, and build.
- Same heap, collector, CPU quota, RAM limit, and container settings.
- Same dataset, request mix, arrival rate, and worker counts.
- Same database/cache setup or dependent environment.
- Same JFR, GC logging, and NMT flags if enabled.

Do not change collector, heap size, worker count, and request mix all at once. When comparing two configurations, change one variable at a time to isolate what caused the difference.

## 3. Synchronizing Timelines Across JFR, GC Logs, and Metaspace

This is the single most critical requirement for accurate analysis. GC logs can record both wall-clock time and JVM uptime; JFR timestamps every event; jcmd snapshots must be tagged with collection timestamps.

Follow these practices:

- Enable GC logging with time and uptime decorators.
- Start JFR at JVM startup if startup needs observation; if attaching later, record the exact start timestamp.
- Record an ISO-8601 timestamp before each jcmd VM.metaspace call.
- Record start/end timestamps for warm-up, steady state, peak, and cooldown.
- Synchronize clocks across the application host, load generator, and monitoring system.
- If application code can be modified, emit an application log marker or custom JFR event at each workload phase.

Example JFR phase marker:

```java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("com.example.WorkloadPhase")
@Label("Workload phase")
@Category({"Application", "Workload"})
public final class WorkloadPhase extends Event {
    @Label("Run ID")
    String runId;

    @Label("Phase")
    String phase;

    @Label("Active workers")
    int activeWorkers;

    static void mark(String runId, String phase, int activeWorkers) {
        WorkloadPhase event = new WorkloadPhase();
        if (event.isEnabled()) {
            event.runId = runId;
            event.phase = phase;
            event.activeWorkers = activeWorkers;
            event.commit();
        }
    }
}
```

Invoke WorkloadPhase.mark(...) at phase boundaries such as warmup, steady-state, peak, and cooldown. The marker is an instant event; it helps filter the JFR timeline, while load-generator timestamp logs should still be kept to correlate request metrics.

If code cannot be modified, log the same runId and phase marker in application or load-generator logs with clear timestamps. Never rely on the operator's memory of when they started the test.

## 4. Enabling JFR from Startup

JFR is built into the JDK and records timestamped events. Two built-in configurations are commonly used:

| Configuration | Purpose | Usage |
| --- | --- | --- |
| default.jfc / settings=default | Continuous recording with low data volume and low overhead | Long-term monitoring, capturing data for post-incident investigation |
| profile.jfc / settings=profile | Collects more events, useful for profiling | Short-term investigations or controlled test workloads |

Example launching a workload with a 30-minute profile recording, covering the sample workload plan above:

```bash
java \
  -XX:StartFlightRecording=name=workload,settings=profile,duration=30m,filename=workload.jfr \
  -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -XX:NativeMemoryTracking=summary \
  -jar service.jar
```

This command:

- Starts JFR at JVM launch and writes to workload.jfr.
- Logs GC events and safepoints to gc.log with both wall-clock time and uptime.
- Enables Native Memory Tracking at summary level so additional native memory metrics can be collected via jcmd.

profile.jfc collects more data and can add higher overhead than default.jfc. Use short recordings and measure overhead before enabling in production. For continuous recording, prefer default.jfc; when allocation profiling or detailed events are required, take short profile recordings or use a scoped custom JFC.

Note: recordings using default.jfc do not enable full heap statistics or allocation profiling by default. If analyzing where objects are allocated, verify the necessary events are enabled in the recording configuration. Do not conclude "there is no allocation" merely because the JFR file lacks allocation events.

## 5. Starting JFR on a Running JVM

If the application cannot be restarted, attach via jcmd. First find the PID:

```bash
jcmd -l
```

Start a timed recording:

```bash
jcmd <pid> JFR.start name=workload settings=profile duration=10m filename=workload.jfr
```

Check recording status:

```bash
jcmd <pid> JFR.check
```

To dump data before the recording ends:

```bash
jcmd <pid> JFR.dump name=workload filename=workload-partial.jfr
```

Or stop the recording:

```bash
jcmd <pid> JFR.stop name=workload
```

When attaching to a running JVM, events prior to JFR.start are absent from the new recording. If the issue happens during startup, initial class loading, or warm-up, start the recording with the JVM or dump from an already running continuous recording.

jcmd must run on the same host under the same effective user/group that launched the JVM. Inside containers, resolve the PID within the proper PID namespace and use a JDK/tool compatible with the target process.

## 6. Configuring GC Logs with Unified Logging

Unified Logging is the standard way to collect GC logs on modern JDKs:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar service.jar
```

You can enable extra Metaspace detail during a short investigation:

```bash
java -Xlog:gc*,gc+metaspace=debug,safepoint:file=gc-metaspace.log:time,uptime,level,tags -jar service.jar
```

The gc+metaspace tag shows Metaspace-related details; debug level can produce heavy output, so enable it only when needed and monitor file sizes. Limit log rotation with filecount and filesize as shown earlier.

When reading GC logs, gather:

- Timestamp and duration of each pause.
- Collector/event type and trigger cause.
- Heap occupancy before/after GC.
- Interval between cycles and pause frequency.
- Concurrent phase durations if logged by the collector.
- Safepoint synchronization and associated VM operations.
- Metaspace details if that tag was enabled.

Do not look only at the longest pause line. Correlate the entire time window against request latencies and JFR to see whether pauses actually align with spikes.

## 7. Collecting Metaspace Metrics with jcmd

jcmd VM.metaspace provides a Metaspace snapshot:

```bash
jcmd <pid> VM.metaspace basic=true scale=MB
```

To inspect breakdown by class loader:

```bash
jcmd <pid> VM.metaspace show-loaders=true scale=MB
jcmd <pid> VM.classloader_stats
```

These commands inspect:

- used: metadata currently in use.
- committed: memory committed and available for allocation.
- reserved: reserved virtual address space, not physical RAM in use.
- Number of loaders and metadata associated with each loader.
- Chunk/free-list state and memory reuse when deeper inspection is needed.

VM.metaspace basic=true produces a basic summary without requiring a safepoint. show-loaders=true and VM.classloader_stats are useful when suspecting continuous loader growth; output can be large in apps with many loaders/classes.

Timestamp every snapshot. Example on PowerShell:

```powershell
Get-Date -Format o
jcmd 12345 VM.uptime
jcmd 12345 VM.metaspace basic=true scale=MB
jcmd 12345 VM.metaspace show-loaders=true scale=MB
jcmd 12345 VM.classloader_stats
```

Replace 12345 with the actual PID. Repeat at startup, post-warm-up, end of steady state, mid-peak, and post-cooldown. If output is too large, collect basic=true frequently and loader statistics at planned diagnostic checkpoints.

## 8. Adding Native Memory Tracking When Needed

Metaspace is part of JVM native memory. Native Memory Tracking (NMT) helps correlate Metaspace against total native memory by subsystem. NMT must be enabled at JVM startup:

```bash
java -XX:NativeMemoryTracking=summary -jar service.jar
```

Take a snapshot:

```bash
jcmd <pid> VM.native_memory summary
```

Set a baseline and view diffs:

```bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
```

NMT does not replace VM.metaspace; it provides an overall view of native memory. NMT adds overhead, so enable it only when needed for measurement and note it in the report. Do not compare an NMT-enabled run against a non-NMT run and blame the collector for memory differences.

## 9. Analyzing the JFR Recording

Once recording finishes, view the summary:

```bash
jfr summary workload.jfr
```

This shows event counts by type and confirms required events were captured. You can print specific event groups:

```bash
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.GCHeapSummary,jdk.ClassLoadingStatistics,jdk.ThreadAllocationStatistics workload.jfr
```

Useful events when analyzing a workload:

| Category | Common Events | Question |
| --- | --- | --- |
| GC | jdk.GarbageCollection, jdk.GCPhasePause, jdk.GCHeapSummary | When did GC run, how long were pauses, and how did the heap change? |
| Class loading | jdk.ClassLoadingStatistics, jdk.ClassLoad, jdk.ClassUnload if present in recording | Did loaded/unloaded class counts shift with the workload? |
| Allocation | jdk.ObjectAllocationSample, jdk.ObjectAllocationInNewTLAB, jdk.ObjectAllocationOutsideTLAB, jdk.ThreadAllocationStatistics when enabled | Which classes/methods allocate the most objects? |
| CPU | jdk.CPULoad, jdk.ThreadCPULoad, jdk.ExecutionSample | Which JVM processes or threads are consuming CPU? |
| Synchronization | jdk.JavaMonitorEnter, jdk.JavaMonitorWait, jdk.ThreadPark | How long do threads wait on locks/parks? |
| I/O | jdk.SocketRead, jdk.SocketWrite, jdk.FileRead, jdk.FileWrite | Is there significant network or filesystem wait time? |

Actual events depend on JDK build and JFR settings. Use Event Browser in JDK Mission Control or jfr metadata workload.jfr to verify which events exist in the recording. Do not assume an event is always present or enabled in every configuration.

To filter events:

```bash
jfr print --events jdk.GCPhasePause workload.jfr
jfr print --events jdk.ThreadAllocationStatistics workload.jfr
jfr print --events jdk.JavaMonitorWait,jdk.ThreadPark workload.jfr
```

For duration events, examine start time, duration, thread, and stack trace. A missing event may mean it was disabled, its duration threshold exceeded the actual event duration, or the workload did not trigger that condition.

## 10. Aligning All Three Sources on One Timeline

After collection, build a timeline table by matching runId and phase:

| Phase | Request Metrics | JFR | GC Log | Metaspace |
| --- | --- | --- | --- | --- |
| Startup | Boot time, unstable requests | Class loading, JIT, thread starts | Initial GCs and heap init | Baseline used/committed/reserved |
| Warm-up | Latency and throughput stabilizing | CPU, allocation, compilation | GC frequency and pauses | Metadata grows as framework loads classes |
| Steady state | p50/p95/p99, throughput, errors | Allocation, CPU, locks, I/O | Pauses and reclamation | Used/committed and loader distribution |
| Peak | Tail latency and queue depth | CPU contention, allocation, thread stalls | GC cycles/pauses under heavy load | Additional metadata growth or stability |
| Cooldown | Latency after load drops | Class unloading and thread activity | Post-peak GCs if occurring naturally | Does used drop, does committed uncommit? |

Do not mechanically add up durations of all JFR events and GC pauses. Many events overlap in time or describe the same activity at different levels of granularity. Use timestamps and thread context to establish cause and effect.

## 11. Interpreting Metaspace Trends

An illustrative snapshot series:

| Checkpoint | Used | Committed | Reserved | Class loaders |
| --- | ---: | ---: | ---: | ---: |
| After startup | 80 MB | 112 MB | 256 MB | 45 |
| After warm-up | 105 MB | 144 MB | 256 MB | 48 |
| End of steady state | 108 MB | 144 MB | 256 MB | 48 |
| End of peak | 116 MB | 160 MB | 256 MB | 49 |
| After cooldown | 109 MB | 144 MB | 256 MB | 48 |

These numbers illustrate how to read trends, not standard thresholds for an application. In this example, used rises during warm-up and then stabilizes; after peak, some metadata is reclaimed. This can be normal behavior for an app loading classes on demand.

A more concerning pattern is loader count and used memory growing across every deploy/plugin reload cycle without returning to baseline. Use VM.metaspace show-loaders=true and VM.classloader_stats to pinpoint lingering loaders. Then inspect thread context class loaders, live threads, ThreadLocals, static references, caches, and callbacks retaining those loaders.

Do not expect committed memory or RSS to drop immediately whenever used drops. Elastic Metaspace may retain empty chunks for reuse before uncommitting them per memory management policies. reserved is virtual address space, not physical RAM currently consumed.

## 12. Reading GC Signals Alongside Allocation and Heap

| Observation | Possibility | Next Check |
| --- | --- | --- |
| GC pause aligns with request latency spike | Stop-the-world pause may contribute to slow requests | Correlate timestamp, duration, and affected requests |
| Low pauses but high request p99 | Queuing, CPU, locks, I/O, or downstream may be the bottleneck | JFR thread stalls, CPU, socket/database, and app metrics |
| Allocation rate spikes before frequent GCs | Workload generates many temporary objects | JFR allocation events and stack traces |
| Post-GC heap keeps rising across cycles | Live set growing or objects retained | Heap analysis when needed, object retention, and caches |
| Metaspace used grows with class loader count | New classes/loaders per workload or loader leak | Class loading/unloading and loader statistics |
| Metaspace used drops but committed does not | Free chunks held for reuse or not yet uncommitted | Track multiple snapshots and NMT |
| GC log shows little reclamation, JFR shows high allocation | Allocation pressure or large live set | Allocation sites, object lifetimes, and heap sizing |

Never declare a leak from a single indicator. For instance, rising class count during startup/warm-up is normal; unbounded growth across workload cycles or redeploys warrants deeper investigation.

## 13. Case Study: Workload Slowing Down After Repeated Plugin Reloads

A service handles requests normally for the first few minutes. After each plugin reload, Metaspace used increases and p99 begins degrading. Operations collects JFR, GC logs, and Metaspace snapshots in the same run.

Hypothetical findings:

- JFR shows class loads increasing after each reload; class unloads are much lower.
- VM.metaspace show-loaders=true shows multiple old loaders still alive.
- GC logs do not show pauses long enough to explain the full p99 increase.
- Request traces show some workers holding the old context class loader after the plugin closed.

Remediation:

1. Identify threads or objects still referencing old loaders.
2. Fix plugin lifecycle to restore/reset thread context class loaders and stop threads spawned by the plugin.
3. Clear ThreadLocals, listeners, callbacks, and caches holding plugin classes/instances.
4. Re-run the exact same workload with the same number of reloads.
5. Confirm class unloads increase, loader count stays bounded, and Metaspace used stabilizes after cooldown.

This case study shows GC logs can rule out pauses as the primary cause, while JFR and Metaspace metrics steer the investigation toward class loader lifecycles. Do not raise MaxMetaspaceSize before investigating why loaders are retained.

## 14. Repeatable Investigation Workflow

1. **State hypothesis:** latency, allocation pressure, GC pauses, or Metaspace/class loader growth?
2. **Lock workload:** request mix, concurrency, workers, dataset, dependencies, and durations.
3. **Enable tooling:** JFR, GC/safepoint logs, and NMT if needed.
4. **Mark phases:** startup, warm-up, steady state, peak, and cooldown.
5. **Capture snapshots:** VM.metaspace and class loader stats at scheduled checkpoints.
6. **Inspect recording:** review jfr summary, GC, allocation, CPU, locks, I/O, and class loading events.
7. **Align timeline:** correlate JFR, GC logs, Metaspace, request metrics, and timestamps.
8. **Test hypothesis:** change only one variable in the next run.
9. **Verify:** re-run the same workload and check p99, throughput, error rate, memory, and loader trends.

Preserve JVM configs, JDK build, workload definition, logs, and recordings under the same runId. That allows future runs to be compared reliably against the baseline.

## 15. Measurement Mistakes to Avoid

- Collecting JFR, GC logs, and Metaspace from different processes or runs and merging them as one timeline.
- Comparing a pre-warm-up snapshot from one run with steady state from another.
- Taking a single VM.metaspace snapshot and declaring a memory leak.
- Running profile.jfc continuously for long periods without measuring overhead and disk growth.
- Using default.jfc and assuming full allocation/heap statistics were captured.
- Calling jcmd <pid> GC.run or System.gc() during a workload benchmark, distorting the observed behavior.
- Taking untimely heap histograms/heap dumps without considering pause impact.
- Confusing reserved memory with physical RAM or expecting committed memory to drop immediately after class unloading.
- Concluding GC caused p99 spikes merely because two events occurred nearby without checking queues, locks, CPU, and I/O.
- Ignoring timestamps, uptime, timezones, or clock skew between application and load generator.

## 16. Self-Check Exercise

A service runs a fixed 30-minute workload. After warm-up, request p99 gradually climbs. GC logs show relatively stable pauses; JFR shows class loads increasing after each plugin reload; Metaspace snapshots show used and class loader count keep climbing across three reload cycles. After cooldown, used drops very little.

Answer the following:

1. Why can you not conclude GC pauses are the primary cause of the p99 increase?
2. Which JFR event groups help identify threads or code retaining plugin loaders?
3. Which jcmd commands show Metaspace broken down by class loader?
4. Why are multiple snapshots needed instead of a single measurement?
5. If used drops but committed does not drop immediately, can you conclude a leak?
6. Which factors must remain identical when re-running after fixing plugin lifecycle management?

**Answers:**

1. Stable GC pauses do not clearly correlate with rising p99; check CPU, locks, I/O, queuing, and plugin lifecycle.
2. Class loading/unloading, thread start/end, ThreadPark, monitor contention, allocation, and execution samples; examine stack/thread context in JFR.
3. jcmd <pid> VM.metaspace show-loaders=true scale=MB and jcmd <pid> VM.classloader_stats.
4. Multiple snapshots show trends across warm-up, reloads, peak, and cooldown; one snapshot cannot prove whether metadata continues growing.
5. No. Empty chunks may be retained for reuse; inspect used, committed, reserved, and trends over time.
6. Same JDK build, artifact, request mix, reload count, workers/concurrency, CPU/RAM, heap, dependencies, and JFR/GC/NMT settings.

## Key Takeaways

**JFR, GC logs, and Metaspace metrics must be collected from the same JVM and the same workload timeline.** JFR explains thread activity, allocation, class loading, locks, and I/O; GC logs pinpoint pauses, cycles, and safepoints; jcmd VM.metaspace and VM.classloader_stats reveal native class metadata and loader trends. Synchronize using timestamps, uptime, and phase markers; measure from startup through warm-up, steady state, peak, and cooldown. Rely on multiple snapshots and request metrics to verify hypotheses rather than concluding from a single pause or memory reading.

## References

- [Oracle Java SE 26 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html)
- [Oracle Java SE 26 — Flight Recorder Configurations](https://docs.oracle.com/en/java/javase/26/jfapi/flight-recorder-configurations.html)
- [Oracle Java SE 26 — The jcmd Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
- [Oracle Java SE 26 — The jfr Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jfr.html)
- [Oracle Java SE 26 — Troubleshoot Performance Issues Using JFR](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [Oracle Java SE 26 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/26/vm/native-memory-tracking.html)
- [JEP 328 — Flight Recorder](https://openjdk.org/jeps/328)
