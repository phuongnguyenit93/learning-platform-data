# Reading Pause Times and Distinguishing Concurrent Events in JVM Logs

When analyzing JVM performance, you need to separate **application pause time** from **the duration of concurrent GC work (concurrent phases)**. A pause is an interval during which Java application threads are stopped at a safepoint so the JVM can perform stop-the-world work; a concurrent phase runs while application threads can continue executing.

Since Java 9, Unified JVM Logging provides the `-Xlog` option to log GC and safepoint events with timestamps, uptime, levels, and tags. In G1 logs, lines such as `Pause Young`, `Pause Remark`, and `Pause Full` indicate pauses; `Concurrent Mark Cycle` and `Concurrent ...` phases indicate concurrent work. Correctly reading event types and durations identifies how long the application was actually paused, rather than mistaking an entire GC cycle for a single pause.

## 1. Enabling GC and Safepoint Logs with Unified Logging

Logging can be enabled when launching the JVM:

```bash
java -Xlog:gc*=info,safepoint=info:stdout:time,uptime,level,tags -jar application.jar
```

Selector meanings:

- `gc*=info`: logs tags starting with `gc` at level `info`, including GC summaries and sub-tag groups such as `gc,heap`, `gc,phases`, and `gc,marking`.
- `safepoint=info`: logs JVM entries into safepoints and related timings.
- `stdout`: sends logs to standard output. Can be replaced with `file=gc.log` to write to a file.
- `time`: adds calendar time from the system clock.
- `uptime`: adds elapsed time since JVM startup.
- `level`: adds the log level such as `info` or `debug`.
- `tags`: adds the tag set identifying the information category.

To write to a file and automatically rotate logs:

```bash
java -Xlog:gc*=info,safepoint=info:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M -jar application.jar
```

In this configuration, the JVM retains up to five log files in the rotation cycle; each file rotates when it reaches roughly 20 MiB. This prevents GC logs from growing indefinitely on disk.

### Choosing verbosity

- Start with `gc*=info,safepoint=info` to see main summaries, causes, and durations.
- When analyzing individual steps inside a pause, you can temporarily enable `gc+phases=debug`.
- `debug` or more verbose selectors generate large volumes of data; avoid enabling them broadly for long periods unless needed.

Example:

```bash
java -Xlog:gc*=info,gc+phases=debug,safepoint=info:file=gc-detail.log:time,uptime,level,tags -jar application.jar
```

Unified Logging replaces pre-Java 9 GC logging flags. On current JDKs, use `-Xlog` instead of legacy options like `-XX:+PrintGCDetails` or `-XX:+PrintGCDateStamps`.

## 2. Reading the Parts of a GC Log Line

A G1 summary line may look like:

```text
[2026-11-06T23:55:56.855+0700][0.035s][info][gc] GC(0) Pause Young (Concurrent Start) (G1 Humongous Allocation) 58M->57M(128M) 0.703ms
```

Reading from left to right:

| Component | Meaning |
| --- | --- |
| `2026-11-06T23:55:56.855+0700` | Calendar time when the log was written, including timezone offset. |
| `0.035s` | JVM uptime when this line was written. |
| `info` | Log level. |
| `gc` | Information group tag. |
| `GC(0)` | GC event/cycle identifier used to correlate related lines. |
| `Pause Young` | Event type: a young collection involving a pause. |
| `(Concurrent Start)` | This pause initiates a concurrent cycle; the pause itself is still a pause. |
| `(G1 Humongous Allocation)` | Cause that triggered the collection in this example. |
| `58M->57M(128M)` | Heap used before and after collection, along with current heap capacity. |
| `0.703ms` | Pause duration reported for this event. |

### Timestamp and uptime serve different purposes

- Use `time` when correlating with application logs, requests, metrics, or events in external systems.
- Use `uptime` to order events and calculate time intervals within a single JVM run. Uptime is unaffected by adjustments to the system wall clock.
- Do not subtract two timestamps in different formats or timezones without normalizing first.

## 3. Identifying Pauses vs. Concurrent Events

In G1 logs, the leading keyword of the event summary is a crucial signal:

| Log line | Interpretation | Counts as an application pause? |
| --- | --- | --- |
| `Pause Young ... 0.703ms` | Young collection stopping application threads. | Yes. |
| `Pause Full ... 1.452ms` | Full GC stopping the entire application. | Yes. |
| `Pause Remark ...` | A short pause during G1's marking cycle. | Yes. |
| `Pause Cleanup ...` | A short pause during G1's cleanup step. | Yes. |
| `Concurrent Mark Cycle 2.883ms` | Total duration of the concurrent marking cycle, which may include sub-pauses. | Do not add this entire duration to pause time. |
| `Concurrent Mark ...` | Marking phase running concurrently with application threads. | No. |
| `Concurrent Cleanup ...` | Concurrent cleanup phase. | No. |

**Common point of confusion:** `Pause Young (Concurrent Start)` is still a pause because the event name starts with `Pause Young`. The phrase `Concurrent Start` simply indicates that this pause triggers the subsequent concurrent cycle.

### Concurrent does not mean parallel

- **Stop-the-world parallel work:** the JVM stops application threads, then multiple GC workers execute together. Logs may state `Using N workers ...`; multiple workers do not imply concurrency with the application.
- **Concurrent work:** GC workers run while application threads can continue executing. For example, G1 `Concurrent Mark`.

Do not conclude a phase is concurrent just because the log mentions multiple workers. Read whether the event type is `Pause` or `Concurrent`, along with collector context.

## 4. Reading GC Pause Durations

On summary lines, the duration is usually at the end of the line:

```text
GC(0) Pause Young (Concurrent Start) (G1 Humongous Allocation) 58M->57M(128M) 0.703ms
GC(1) Pause Remark 74M->74M(128M) 0.211ms
GC(2) Pause Full (System.gc()) 90M->89M(128M) 1.452ms
```

The values above are illustrative measurements from a test run; actual timings depend on JVM, collector, heap, CPU, workload, and environment.

When analyzing:

1. Take the duration from the pause summary line, not from a `... start` line, which marks the beginning of an event.
2. Distinguish each pause type: Young, Mixed, Remark, Cleanup, Full.
3. Compare heap before/after to see how much memory GC reclaimed; a small heap reduction does not mean a long pause, and a large reduction does not mean a bad pause.
4. Compare pauses against application latency in the same time window.
5. Examine multiple pauses, percentiles, and spacing between them; a single pause does not fully describe user experience.

### Calculating total pause time over an interval

To estimate GC stop time within an observation window:

1. Pick the uptime or timestamp interval to analyze.
2. Filter summary lines of type `Pause` with valid durations.
3. Sum the durations of pauses falling in that interval.
4. Divide total pause time by the length of the observation interval if a pause percentage is needed.

Do not add the duration of `Concurrent Mark Cycle` to total pause time. That cycle may span a while while the application runs for most of it; only the nested sub-pauses count toward stop-the-world time.

## 5. Reading Safepoint Logs in Greater Detail

GC pauses usually occur at safepoints, though the JVM also uses safepoints for other tasks. Enable `safepoint=info` to see the breakdown:

```text
[2026-11-06T23:55:56.857+0700][0.037s][info][safepoint] Safepoint "G1PauseRemark", Time since last: 1814400 ns, Reaching safepoint: 3900 ns, At safepoint: 237500 ns, Leaving safepoint: 900 ns, Total: 242300 ns
```

Meaning:

- `Time since last`: elapsed time since the previous safepoint; not the duration of the current pause.
- `Reaching safepoint`: time needed by the JVM to bring all threads to a safepoint.
- `At safepoint`: time the JVM spent inside the safepoint state.
- `Leaving safepoint`: time spent exiting the safepoint and resuming threads.
- `Total`: sum of the reaching, at, and leaving phases.

`Total` may differ from the duration on the GC pause summary line because the two lines measure different scopes. When investigating latency perceived by the application, safepoint total reveals the cost of reaching and leaving safepoints; GC pause summary reveals collection duration.

Not every safepoint is caused by GC. When encountering a safepoint with a different name, check the reason in the log and correlate timestamps with other log groups before blaming GC for the pause.

## 6. Correlating Concurrent Events via `GC(n)`

Unified GC logs can interleave lines from different phases and threads. Use `GC(n)` to group lines belonging to the same GC event or cycle:

```text
GC(1) Concurrent Mark Cycle
GC(1) Concurrent Scan Root Regions
GC(1) Concurrent Mark
GC(1) Pause Remark ... 0.211ms
GC(1) Concurrent Mark 1.4ms
GC(1) Pause Cleanup ... 0.010ms
GC(1) Concurrent Cleanup for Next Mark
GC(1) Concurrent Mark Cycle 2.883ms
```

Lines sharing `GC(1)` belong to the same G1 marking cycle in this example. Inside that cycle are both concurrent work and short pauses. Therefore, a cycle can encompass multiple event types and should not be treated as a single solid pause block.

When multiple events occur close together:

- Compare `GC(n)` before grouping lines.
- Use uptime to establish ordering within the same JVM.
- Use timestamps to correlate with application logs or external metrics.
- Read tags such as `gc,start`, `gc,marking`, `gc,phases`, and `safepoint` to identify the source.
- Do not assume adjacent lines always belong to the same event; logs from different threads can interleave.

`GC(n)` is not a thread ID. It is a GC event identifier; thread information, if recorded, appears in other decorators/tags.

## 7. Understanding a G1 Concurrent Marking Cycle

A G1 marking cycle may include the following steps:

1. A collection pause may initiate the concurrent cycle, such as `Pause Young (Concurrent Start)`.
2. G1 runs concurrent phases such as scanning root regions and concurrent marking while application threads can still run.
3. G1 performs `Pause Remark`, a pause that stops application threads to finalize marking information.
4. G1 continues concurrent phases such as rebuilding remembered sets or cleanup.
5. G1 may perform a brief `Pause Cleanup`.
6. The `Concurrent Mark Cycle ...` line summarizes the duration of the entire cycle.

Specific phases and ordering may vary by JDK version and G1 configuration. Read the actual logs of the running collector rather than applying a rigid diagram to every JVM.

## 8. Complete Example Generating GC Pauses and Concurrent Events

The following program retains 44 arrays of 1 MiB to create heap pressure under G1. Humongous allocations can trigger concurrent marking; `System.gc()` is called to create an easily recognizable Full GC in the example. This is a log observation program, not a GC tuning pattern for production.

```java
import java.util.ArrayList;
import java.util.List;

public class GcLogProbe {
    public static void main(String[] args) throws Exception {
        List<byte[]> live = new ArrayList<>();
        for (int i = 0; i < 44; i++) {
            live.add(new byte[1024 * 1024]);
        }
        System.gc();
        Thread.sleep(50);
        System.out.println("live MiB: " + live.size());
    }
}
```

Save as `GcLogProbe.java`, compile on JDK 17 or later:

```bash
javac --release 17 -Xlint:all GcLogProbe.java
```

Run G1 with unified logging to a file:

```bash
java -Xms128m -Xmx128m -XX:+UseG1GC -Xlog:gc*=info,safepoint=info:file=gc.log:time,uptime,level,tags:filecount=2,filesize=1M GcLogProbe
```

Program stdout:

```text
live MiB: 44
```

GC log lines vary by machine and run. One test run produced lines such as:

```text
GC(0) Pause Young (Concurrent Start) (G1 Humongous Allocation) 58M->57M(128M) 0.703ms
GC(1) Concurrent Mark Cycle
GC(1) Pause Remark 74M->74M(128M) 0.211ms
GC(1) Pause Cleanup 0.010ms
GC(1) Concurrent Mark Cycle 2.883ms
GC(2) Pause Full (System.gc()) 90M->89M(128M) 1.452ms
```

Reading this snippet:

- `GC(0)` is a young pause starting a concurrent cycle.
- `GC(1)` is the concurrent marking cycle containing Remark and Cleanup pauses.
- `2.883ms` is the duration of the entire concurrent cycle, not pause time.
- `GC(2)` is a Full GC pause triggered by `System.gc()` in the test program.

Do not use `System.gc()` to manage GC in real applications. GC may be deferred or handled differently depending on the JVM; the example uses it strictly to produce an easily identifiable Full GC event.

## 9. Reading Logs When Investigating Latency

When users report slow requests or timeouts, follow this analysis flow:

1. Find the timestamp or uptime of the slow request in application logs.
2. Locate GC pauses and safepoints occurring in the same time window.
3. Record pause type, duration, heap before/after, cause, and `GC(n)`.
4. Separate concurrent cycles from nested sub-pauses; do not treat concurrent duration as stopped request time.
5. Compare safepoint total with GC pause summaries to see safepoint entry/exit overhead.
6. Correlate with CPU, allocation rate, heap occupancy, thread activity, and latency metrics.
7. Inspect multiple time windows and percentiles instead of drawing conclusions from one log line.

For example, if a request takes 200 ms while the same window only has a 0.7 ms GC pause, that pause does not explain the full 200 ms. Investigate CPU scheduling, lock contention, I/O, queueing, other safepoints, and concurrent phases that might increase CPU contention.

Concurrent GC does not stop application threads the entire time, yet it still consumes CPU and memory bandwidth. It can slow requests indirectly through contention even without a matching pause.

## 10. Differences Between Garbage Collectors

Do not apply G1 phase names to every collector:

- **G1:** logs typically show `Pause Young`, `Pause Mixed`, `Pause Full`, `Concurrent Mark Cycle`, `Pause Remark`, and marking phases.
- **ZGC:** log and phase structure differ; much work runs concurrently and pauses are typically very brief. Read event summaries and documentation for the exact ZGC version.
- **Shenandoah:** has its own concurrent phases and pauses; names and summary styles differ from G1.
- **Serial/Parallel GC:** pause characteristics and log style differ from G1; Parallel GC may use multiple workers during a stop-the-world collection.

Always check the GC initialization line to see which collector the JVM is using, e.g., `Using G1`. Default collectors can change across JDK versions, platforms, and configurations.

## 11. Common Pitfalls

1. **Treating `Concurrent Mark Cycle` as a pause.** It is the duration of the entire concurrent cycle, which may contain sub-pauses.
2. **Mistaking `Pause Young (Concurrent Start)` for concurrent.** The name begins with `Pause`, so it is still a stop-the-world pause.
3. **Thinking multiple GC workers means concurrent.** Parallel workers can execute together while application threads are stopped.
4. **Adding concurrent durations into pause totals.** Sum only pause summary lines when calculating stop-the-world time.
5. **Confusing `GC(n)` with a thread ID.** It is a GC event/cycle identifier for grouping related lines.
6. **Using calendar timestamps for all interval math.** System clocks can be adjusted; uptime is better for elapsed times within the same JVM.
7. **Reading `Time since last` as pause duration.** It is the interval elapsed since the prior safepoint.
8. **Assuming safepoint total equals exact GC pause duration.** The two lines measure different scopes, including time spent reaching/leaving safepoints.
9. **Overlooking Remark/Cleanup pauses.** A concurrent cycle can still contain brief stop-the-world pauses.
10. **Comparing logs from two collectors as identical semantic formats.** Phase names and measurements can differ.
11. **Leaving debug logging enabled too long.** Verbose logs increase disk usage and overhead; keep enabled only during investigation.
12. **Using legacy GC logging flags on current JDKs.** Use Unified Logging `-Xlog` from Java 9 onward.
13. **Blaming every latency spike on GC.** Correlate GC pauses with CPU, I/O, locks, scheduling, and application metrics.
14. **Using `System.gc()` in production to generate logs.** It is not a way to control GC or optimize latency.

## 12. Key Takeaways

1. Unified JVM Logging `-Xlog` exists since Java 9; `gc*=info,safepoint=info` is a useful starting point for reading GC and safepoints.
2. `time` is calendar timestamp; `uptime` is elapsed time since JVM startup.
3. `Pause Young`, `Pause Full`, `Pause Remark`, and `Pause Cleanup` are pauses; durations appear on summary lines.
4. `Concurrent Mark Cycle` is the duration of the entire concurrent cycle, not time the application was paused.
5. `Pause Young (Concurrent Start)` is still a pause even though it starts a concurrent cycle.
6. Use `GC(n)` to group lines belonging to the same event/cycle; this identifier is not a thread ID.
7. Safepoint logs split `Reaching`, `At`, `Leaving`, and `Total`; do not confuse `Time since last` with duration.
8. Compute total pause time from pause summaries rather than summing entire concurrent durations.
9. Concurrent GC still consumes CPU and memory bandwidth, so it can indirectly affect latency.
10. Verify the exact collector and JVM version; phase names differ across G1, ZGC, Shenandoah, and Parallel GC.