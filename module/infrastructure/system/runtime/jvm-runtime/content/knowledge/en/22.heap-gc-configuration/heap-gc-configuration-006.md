# Reading Unified GC Logs Using `-Xlog` with Tags, Levels, and Timestamps

Garbage collection (GC) is a runtime activity that can directly impact throughput, CPU usage, and tail latency of a Java application. When a service exhibits long pauses, allocation pressure, or abnormal Full GCs, GC logs are among the first sources of evidence to collect. Starting with JDK 9, HotSpot uses **Unified JVM Logging** via `-Xlog`; GC and safepoint events are classified by tag, log level, output, and decorators.

Reading GC logs is not just searching for lines containing `Pause`. You need to know which collector the JVM is running, which tags the selector captures, whether the log level provides enough detail, which clock the timestamps use, whether files are rotating or dropping data, and which phase of a collection a log line reflects. Choosing too little detail can miss the cause; enabling trace for every tag can produce massive log volumes, spike I/O, and complicate analysis.

This lesson belongs to the **Heap and GC Configuration** chapter of module RUNTIME_JVM_RUNTIME. The module explores JVM internals from class loading, execution, memory model, and GC to threading and resource management; this lesson focuses on configuring and interpreting unified GC logging to form testable hypotheses.

After this lesson, you will be able to:

- Explain the selector structure of `-Xlog` and the relationship between tags, tag sets, and levels.
- Choose appropriate tags/levels to monitor GC, heap, age, phases, and safepoints.
- Select decorators to align logs with application timelines and other observability sources.
- Direct logs to stdout, stderr, or files and configure rotation.
- Distinguish JVM startup configuration from dynamic configuration via `jcmd`.
- Recognize differences between JDK 9+ unified logging and legacy JDK 8 GC logging.
- Read GC log lines, before/after heap values, pause durations, and safepoint timings.
- Avoid false conclusions from logs missing tags, missing timestamps, or showing only a single collection.
- Build a workflow for collecting, retaining, and analyzing GC logs in production.

## 1. Why Are GC Logs Needed?

GC logs record runtime events and information related to garbage collection. Depending on the collector, JDK, and configuration, logs can reveal:

- Why a collection started.
- Collection type: young, mixed, concurrent cycle, full, or collector-specific label.
- Pre- and post-collection heap usage.
- Pause duration and per-phase durations.
- Eden, Survivor, Old, or region occupancy.
- Age/tenuring details if supported by the collector and enabled by tags.
- Concurrent phases, allocation failures, evacuation failures, or humongous regions.
- Safepoint synchronization and VM operation timing.

GC logs help answer questions such as:

1. How many collections is the application having per minute?
2. Are long pauses caused by bringing threads to a safepoint or by the GC operation itself?
3. Does post-collection heap drop back to a steady baseline?
4. Is the old generation or live set growing over time?
5. Is there allocation pressure, promotion pressure, or evacuation failure?
6. Did changing the collector/heap/application improve latency and throughput?

GC logs do not record every object allocation or every reference. They are telemetry at the collection/phase/runtime level, not a heap dump. To find which objects retain memory, you may need a heap histogram, heap dump, JFR allocation data, or specialized tools.

## 2. Unified JVM Logging and `-Xlog`

Unified JVM Logging was introduced into HotSpot in JDK 9. It consolidates multiple JVM logging subsystems into a single common framework structured around tags, levels, output, decorators, and output options.

General syntax:

```text
-Xlog[:what[:output[:decorators[:output-options]]]]
```

Where:

| Component | Role |
|---|---|
| `what` | Selects the tag/tag set and log level to record. |
| `output` | Selects destination: stdout, stderr, or file. |
| `decorators` | Selects metadata attached to each record, such as timestamp, level, tags, and thread id. |
| `output-options` | Configures output behavior, such as rotation by file size and file count. |

Components after `what` can be omitted to use default settings. In operations, specify output and decorators explicitly so logs can be analyzed consistently across runs.

### 2.1. Checking Supported Syntax and Tags on the Running JDK

Do not guess tags from collector names or copy selectors from another JDK. Run:

```bash
java -Xlog:help
```

This command prints available tags on the build, tag sets, log levels, decorators, and output syntax. Tags and log details can vary between JDK versions or vendor builds.

For a running process, verify the exact runtime:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
```

The default terminal `java` and the production process may use different JDKs. Verify the actual PID and JDK before configuring.

## 3. Tags and Tag Sets

Tags classify groups of JVM events. A record can carry one tag or a combination of tags. Commonly useful tags when investigating GC include:

| Tag | Typical Content |
|---|---|
| `gc` | General GC events, collection start/end, and pauses. |
| `heap` | Heap usage, regions, and heap state. |
| `age` | Age tables and object age details if supported by collector. |
| `phases` | Detailed GC phases. |
| `ergo` | Ergonomics: automatic JVM/collector decisions. |
| `ref` | Processing of reference objects such as Soft/Weak/Final/Phantom per runtime logging. |
| `marking` | Marking phases if the collector exposes this tag. |
| `safepoint` | Global safepoints and related synchronization details. |

This list is only a starting point. Not every tag exists on every build; run `-Xlog:help` to confirm.

### 3.1. Single-Tag Selector

```bash
java -Xlog:gc -jar app.jar
```

This selector chooses the `gc` tag set at the selector's default level. To be explicit, specify the level:

```bash
java -Xlog:gc=info -jar app.jar
```

### 3.2. Tag-Combination Selector

```bash
java -Xlog:gc+heap=debug -jar app.jar
```

`gc+heap` selects tag sets containing both `gc` and `heap`. This requests heap information at debug level if that tag set exists on the runtime.

Another example:

```bash
java -Xlog:gc+age=trace -jar app.jar
```

This selector requests age details at trace level. If the collector/JDK emits no records for that tag set, the log file will not contain matching lines.

### 3.3. Wildcard `*`

A trailing wildcard selects all tag sets containing the specified tag:

```bash
java -Xlog:gc*=info -jar app.jar
```

`gc*` is useful when you want multiple GC-related log groups without enumerating every tag combination. It can produce more records than `gc=info`.

### 3.4. Multiple Selectors

Multiple selectors can be separated by commas:

```bash
java -Xlog:gc*=info,safepoint=info -jar app.jar
```

This example enables GC tag sets and safepoint at info level. Each selector can have its own level.

### 3.5. Setting Level for All Tags

```bash
java -Xlog:all=warning -jar app.jar
```

This is a broad configuration that can help in special cases, though it is rarely the first choice for diagnosing GC. Prefer narrow selectors tailored to the issue under investigation.

## 4. Log Levels

Unified logging has these primary levels:

| Level | General Meaning | When to Use |
|---|---|---|
| `off` | Disables records for that selector. | When suppressing a specific log group. |
| `error` | Critical errors. | When only runtime errors are needed. |
| `warning` | Warnings. | Monitoring abnormal signals with low log volume. |
| `info` | Standard informational events. | Production baseline GC logging. |
| `debug` | Investigative detail. | Examining heap, phases, or collector decisions. |
| `trace` | Very deep detail. | Targeted investigation for a bounded period. |
| `develop` | JVM development/debug info, if supported by build. | Usually unavailable/unused on standard production builds. |

More detailed levels include records from less verbose levels. For example, `debug` normally includes `info` and `warning` records for that selector; `trace` can be very dense.

### 4.1. Choosing Level by Question

- Need collection timeline and pauses: start with `gc*=info`.
- Need heap regions/heap usage: add `gc+heap=debug` if available.
- Need age/tenuring: try `gc+age=trace`.
- Need phase breakdown: try `gc+phases=debug` or the corresponding tag listed by the runtime.
- Need global safepoint timing: add `safepoint=info` or supported detail level.

Do not leave `trace` enabled for all tags long term without assessing volume, disk, and overhead. Escalate detail based on the hypothesis you need to test.

## 5. Decorators: Timing and Record Metadata

A decorator is metadata prepended to each log record. Commonly useful decorators include:

| Decorator | Meaning |
|---|---|
| `time` | System wall-clock date/time. |
| `uptime` | Elapsed time since JVM startup. |
| `timemillis` | Wall-clock timestamp in milliseconds. |
| `uptimemillis` | Uptime in milliseconds. |
| `timenanos` | Wall-clock timestamp in nanoseconds per runtime representation. |
| `uptimenanos` | Uptime in nanoseconds. |
| `pid` | Process ID. |
| `tid` | Thread ID per runtime/log format. |
| `level` | Log level of the record. |
| `tags` | Tag set attached to the record. |
| `none` | Do not add decorators. |

Lists and formats can differ by JDK. Run `java -Xlog:help` to confirm decorators on the runtime.

### 5.1. Wall-Clock Time and Uptime

`time` helps correlate logs with deployments, request logs, alerts, and metrics from external systems. However, wall clock can be adjusted by NTP or system clock changes.

`uptime` advances monotonically from JVM startup and is ideal for ordering events within the same process. When comparing across processes, uptime lacks a shared baseline; combine PID and wall-clock timestamps.

In production, it is usually best to record both:

```bash
-Xlog:gc*=info:file=logs/gc.log:time,uptime,level,tags
```

### 5.2. Why Include `pid`, `tid`, `level`, `tags`?

- `pid` helps distinguish logs from multiple JVMs/processes.
- `tid` helps identify the thread emitting the record, especially when viewing concurrent GC phases or runtime events.
- `level` shows the emitted verbosity.
- `tags` clarifies which event group the record belongs to.

If files are collected from multiple containers or processes, also preserve log collector metadata such as hostname, pod/container ID, and service instance.

## 6. Choosing Output: stdout, stderr, or File

Unified logging can write to different outputs.

### 6.1. Writing to stdout

```bash
java -Xlog:gc*=info:stdout:time,uptime,level,tags -jar app.jar
```

Suited to container platforms where the runtime log collector scrapes stdout/stderr. Check log driver policies, retention, and log ingestion limits.

### 6.2. Writing to stderr

```bash
java -Xlog:gc*=info:stderr:time,uptime,level,tags -jar app.jar
```

Useful when the deployment environment separates stdout and stderr streams. Ensure the log collector does not ignore stderr.

### 6.3. Writing to a File

```bash
java -Xlog:gc*=info:file=gc.log:time,uptime,level,tags -jar app.jar
```

The parent directory must exist and the process must have write permission. In production, place logs on a volume with managed capacity/retention; do not write to an ephemeral filesystem if you need to retain logs after container replacement.

## 7. Log Rotation via Output Options

GC logs can grow continuously. Writing to an unbounded single file can fill the disk and impact the application. Unified logging supports file rotation by size and file count on file outputs.

Example:

```bash
java \
  -Xlog:gc*=info:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

In this example, the JVM keeps a rotating set of log files per the configured limits: up to five files and a 20 MB threshold per file under the runtime's rotation mechanism. Once limits are reached, older files can be overwritten in rotation; this is not long-term archival storage.

### 7.1. Choosing File Size and File Count

Estimate:

- Log volume per minute/hour for the chosen selector and level.
- Retention duration needed to investigate incidents.
- Container/host disk quota.
- Number of JVM instances writing logs.
- How log collectors gather and store rotated files.

If log volume is high, narrow the selector/level or use external log rotation/collection matching operational architecture. Avoid letting two different rotation mechanisms manage the same file without understanding how they interact.

### 7.2. Inspecting Files After Rotation

During an incident investigation, collect all files belonging to the same rotation set. The current file may hold only recent entries; the opening event of a sequence might sit in a rotated file. Sort by timestamp and uptime, while preserving original filenames so ordering is not scrambled.

## 8. Common GC Log Configurations

The examples below target HotSpot JDK 9+; check tags/levels via `-Xlog:help` on the target JDK.

### 8.1. Production Baseline

```bash
java \
  -Xms1g -Xmx1g \
  -Xlog:gc*=info:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

The goal is a collection timeline, pauses, and GC records at info level. `-Xms`/`-Xmx` are example heap sizes only, not general recommendations.

### 8.2. GC with Safepoints

```bash
java \
  -Xlog:gc*=info,safepoint=info:file=logs/gc-safepoint.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

Combines both log groups to analyze collection pauses and global safepoint coordination on the same timeline. Some safepoint details may require debug level or different tags depending on the JDK.

### 8.3. More Detailed Heap and Phases

```bash
java -Xlog:gc*=info,gc+heap=debug,gc+phases=debug:file=logs/gc-detail.log:time,uptime,level,tags:filecount=5,filesize=20M -jar app.jar
```

Enable phase detail only when hunting time-consuming phases. Verify `gc+phases` exists on the runtime and evaluate log volume before keeping long term.

### 8.4. Age/Tenuring Detail

```bash
java -Xlog:gc*=info,gc+age=trace:file=logs/gc-age.log:time,uptime,level,tags -jar app.jar
```

Suitable when investigating survivor occupancy, age distribution, and promotion. The `age` tag has different semantics across collectors; not every collector has classic Eden/Survivor spaces.

### 8.5. Temporary Debug

```bash
java -Xlog:gc*=debug:file=logs/gc-debug.log:time,uptime,level,tags:filecount=3,filesize=50M -jar app.jar
```

Debug can substantially increase volume. Define collection duration, disk quota, and who is responsible for turning off or lowering the level after investigation.

## 9. Dynamic Configuration on a Running JVM

In many cases, you cannot restart a service merely to increase GC logging. HotSpot provides the `VM.log` diagnostic command via `jcmd` to list and modify logging configuration at runtime on supported versions.

First check the exact syntax on the running JDK:

```bash
jcmd <pid> help VM.log
jcmd <pid> VM.log list
```

Example adding GC logging:

```bash
jcmd <pid> VM.log output=gc-dynamic.log what='gc*=debug' decorators='time,uptime,level,tags'
```

Exact `VM.log` syntax can differ by JDK/vendor. Check `help VM.log` on the target process before running; verify the active output and selectors afterward with `VM.log list`.

### 9.1. Advantages and Limitations

Advantages:

- Enable extra logging during an ongoing incident without restarting.
- Bound the investigation window and gather additional evidence.
- Inspect currently active logging outputs.

Limitations:

- Cannot reconstruct events that occurred before logging was enabled.
- Debug/trace levels can create heavy volume while the service is under load.
- Attach permissions and `jcmd` availability depend on user/process/container permissions.
- Dynamic configuration does not persist across JVM restarts; document changes if consistent startup configuration is desired.

### 9.2. Reverting Logging to an Appropriate Level

After the investigation, review:

```bash
jcmd <pid> VM.log list
jcmd <pid> help VM.log
```

Use the disable/selector syntax provided by the runtime's `help VM.log` to turn off the added output or lower its level. Do not guess disable syntax because options vary by JDK. Re-verify with `VM.log list` and check that the log file stops growing unexpectedly.

## 10. JDK 8 and Legacy GC Logging

HotSpot JDK 8 does not have JDK 9+ `-Xlog` unified logging. GC logging typically uses legacy flags, for example:

```bash
java \
  -Xms1g -Xmx1g \
  -Xloggc:gc.log \
  -XX:+PrintGCDetails \
  -XX:+PrintGCDateStamps \
  -XX:+PrintGCTimeStamps \
  -XX:+UseGCLogFileRotation \
  -XX:NumberOfGCLogFiles=5 \
  -XX:GCLogFileSize=20M \
  -jar app.jar
```

Legacy flags depend on the HotSpot JDK 8 distribution/update. Check `java -XX:+PrintFlagsFinal -version` and documentation for the deployed runtime.

From JDK 9 onward, prefer unified logging for its consistent tag/level/decorator syntax and better runtime configurability. Some legacy flags may still be accepted as aliases or deprecated in certain releases; do not rely on them for new configurations when `-Xlog` is available.

## 11. Reading a GC Log Line

Actual output depends on the JDK, collector, and selector. An illustrative line might look like:

```text
[2026-12-05T10:15:20.123+0700][12.345s][info][gc] GC(42) Pause Young (Normal) (G1 Evacuation Pause) 256M->96M(512M) 8.7ms
```

This is a synthetic line to explain structure, not a format guaranteed verbatim across every release. You can read the components as:

| Component | Meaning |
|---|---|
| `2026-12-05T...` | Wall-clock timestamp from the `time` decorator. |
| `12.345s` | Uptime since JVM startup. |
| `info` | Record level. |
| `gc` | Tag set. |
| `GC(42)` | Collection event identifier in the log. |
| `Pause Young` | Collection/pause category per collector. |
| `G1 Evacuation Pause` | Cause/phase type per G1 in this example. |
| `256M->96M(512M)` | Pre-/post-collection heap usage and capacity reported in the record. |
| `8.7ms` | Pause duration reported by the record. |

Do not infer that `96M` is the exact live set after a full collection in all cases. This is heap usage for a specific record and collection phase; to evaluate retained live set, examine collection type, timing, heap summaries, and other evidence sources.

### 11.1. Collection ID

Records can share a collection ID like `GC(42)` to group multiple lines belonging to the same GC event. When filtering logs, keep lines sharing the same ID rather than keeping only the first pause line; phase details can explain where time was spent.

### 11.2. Before/After Is Not the Whole Story

Pre-/post-heap usage shows usage at specific checkpoints. To understand performance, also inspect:

- Collection cause and collector phase type.
- Pause duration and phase breakdown.
- Allocation rate prior to collection.
- Old/region occupancy and promotion.
- Concurrent cycle activity.
- Application throughput and latency in the same period.

## 12. Analyzing Safepoint Timing

GC pauses and safepoints are related, not identical concepts. A global safepoint requires Java threads to reach a safe state before a VM operation performs work requiring global coordination.

When enabling:

```bash
-Xlog:safepoint=info
```

the log can record VM safepoint requests, thread synchronization time, and time at safepoint. Field details and format vary by JDK.

When reading, separate:

- **Time to safepoint / synchronization:** time waiting for threads to reach a safe state.
- **At-safepoint / VM operation:** time the VM spends executing the operation once conditions are met.
- **Cleanup/other timing:** auxiliary phases if reported by the log.

If total pause is long while the VM operation is short, a thread may be taking a long time to reach the safepoint. If synchronization is short while the operation is long, inspect the GC phase or VM operation. Do not assume every safepoint is caused by GC; other VM operations can also request global safepoints.

## 13. From Log Signals to Diagnostic Hypotheses

| Signal | Hypothesis to Check | Next Evidence |
|---|---|---|
| Frequent young GCs, short pauses | High allocation rate or unsuitable young sizing. | Allocation profiling, young occupancy, workload rate. |
| Long pause during evacuation | Many surviving objects, heavy copy/scan work, or memory pressure. | Phase logs, survivor/region occupancy, live set. |
| Old occupancy rises after collection | Objects retained long term, high promotion, or growing cache/queue. | Old region/heap summary, heap histogram/dump. |
| Repeated Full GCs | Heap pressure, allocation failure, fragmentation, or collector-specific issue. | Full GC cause, before/after heap, native/heap metrics. |
| Long safepoint synchronization | One or more threads slow to reach safepoint. | Safepoint logs, thread dumps, JFR execution/native samples. |
| Long VM operation | GC or runtime operation at safepoint is expensive. | Phase breakdown and VM operation type. |
| Missing segments in GC log file | Rotation, log collector, disk full, or insufficient selector. | File list, rotation settings, disk/collector status. |
| No `age` records | Unsuitable tag/level or collector does not emit that record. | `-Xlog:help`, selector, and collector. |

These signals yield hypotheses, not conclusions. For example, high heap usage after young GC does not by itself prove a leak; objects may still be reachable and reclaimed in another phase. Compare across multiple cycles and inspect the live set.

## 14. Production GC Log Collection Workflow

A baseline configuration should answer key questions without generating excessive volume.

1. **Verify the runtime:** JDK vendor/version, collector, PID, container, and current flags.
2. **Choose selectors:** start with `gc*=info`; add `safepoint=info` if analyzing global pauses.
3. **Choose decorators:** record `time,uptime,level,tags`; consider `pid,tid` if correlation is needed.
4. **Choose output:** stdout/stderr for centralized logging, or files with explicit rotation and retention.
5. **Estimate volume:** test under representative load, checking file size and ingestion cost.
6. **Collect synchronized metrics:** throughput, p95/p99 latency, CPU, heap, request rate, and downstream latency.
7. **Preserve files:** collect all rotated files, maintaining ordering and process metadata.
8. **Escalate detail selectively:** add heap/phase/age debug or trace when the baseline raises specific questions.
9. **Mark changes:** log timestamps when logging is turned on/off, selector used, and reason so analysts understand the timeline.
10. **Restore configuration:** after an incident, lower log levels or revert to baseline; check disk and log ingestion.

### 14.1. Example Recommended Baseline

```bash
java \
  -Xlog:gc*=info,safepoint=info:file=logs/gc.log:time,uptime,pid,tid,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

This is an illustrative starting point, not a universal optimal configuration. Verify decorators exist on the JDK, ensure the path exists, and tune rotation to real log volume and retention needs.

## 15. Filtering and Reading Logs Systematically

Once you have the log file, analyze by collection ID and timeline rather than reading scattered lines.

Steps:

1. Identify JVM start time and the incident window.
2. Filter `[gc]` and `[safepoint]` records in that interval.
3. Group lines by `GC(n)` to keep complete phase details.
4. Compute collection frequency and total pause time per window.
5. Compare before/after heap and occupancy trends.
6. Inspect phase breakdowns of the longest pauses.
7. Pair safepoint synchronization with GC pauses to separate wait time from operation time.
8. Compare against request latency, throughput, CPU, and allocation metrics.
9. Form hypotheses and validate via JFR, heap analysis, or controlled changes.

Example filtering commands on Linux:

```bash
grep -E '\[gc|\[safepoint' gc.log
```

Finding collection IDs or long pause chains:

```bash
grep 'Pause' gc.log
grep 'GC(42)' gc.log
```

These commands are only simple text filters; logs may be rotated, multiline, or formatted differently. For production pipelines, use a parser supporting unified logging rather than relying on fragile regex across every JDK.

## 16. Pairing GC Logs with JFR and Metrics

GC logs typically give the GC/heap/pause timeline; JFR adds runtime perspectives such as allocation samples, thread activity, CPU samples, monitor contention, and GC events depending on profile.

Capture JFR during an issue window:

```bash
jcmd <pid> JFR.start name=gc-investigation settings=profile duration=120s filename=gc-investigation.jfr
```

Inspect metadata and summary:

```bash
jfr summary gc-investigation.jfr
jfr metadata gc-investigation.jfr
```

Event names, fields, and defaults depend on the JDK/profile. Use metadata to verify before filtering. JFR allocation events may be sampled; do not assume every allocation is recorded.

A useful comparison table:

| Source | Question |
|---|---|
| GC log | Which collections occurred, how long were pauses, how did heap change? |
| Safepoint log | Did thread synchronization or VM operation take the time? |
| JFR | Which allocation/CPU/thread/lock activities coincided? |
| Application metrics | Were throughput and p95/p99 latency affected? |
| OS/container metrics | Did CPU throttling, memory pressure, or I/O occur? |

Do not blame every latency spike coinciding with a GC pause on a GC bug. Compare timing, magnitude of impact, and competing causes.

## 17. Common Configuration Mistakes

| Config/Error | Consequence | Fix |
|---|---|---|
| Using tags absent on the JDK | No expected records or JVM rejects invalid config depending on case. | Check `java -Xlog:help`. |
| Enabling `trace` for too many tags | Log volume and I/O surge sharply. | Narrow selectors, lower level, bound duration. |
| Omitting timestamps | Hard to align with application logs/metrics. | Add `time` and `uptime`. |
| Recording only uptime when correlating multiple processes | Uptime lacks a common baseline across JVMs. | Add wall-clock time and PID. |
| Writing to a file without rotation | Disk can fill up. | Configure `filecount`/`filesize` or a proper log pipeline. |
| Rotation too small | Long incidents get overwritten before collection. | Estimate volume and retention. |
| Missing rotated files | Timeline misses the beginning. | Collect all files and sort by timestamp/uptime. |
| Mixing JDK 8 flags with JDK 17+ | JVM rejects flags or config behaves unexpectedly. | Verify runtime and use the matching logging syntax. |
| Reading only one `Pause` line | Misses phase breakdown or safepoint synchronization. | Group by collection ID and inspect the full timeline. |
| Treating GC log as a heap dump | Cannot see which objects hold references from GC logs alone. | Use heap histograms/dumps or JFR when needed. |

## 18. Practice Lab: Configuring and Analyzing Unified GC Logs

The goal is to create an allocation workload, collect GC logs with different tags, and analyze the pause/heap timeline. The exercise uses HotSpot JDK 9+; if using JDK 8, substitute legacy GC logging and note format differences.

### 18.1. Create the Workload

```java
import java.util.ArrayList;
import java.util.List;

public class GcLogDemo {
    private static final List<byte[]> retained = new ArrayList<>();
    private static volatile byte[] sink;

    public static void main(String[] args) throws InterruptedException {
        for (int batch = 0; batch < 150; batch++) {
            for (int i = 0; i < 2_000; i++) {
                byte[] value = new byte[4 * 1024];
                value[0] = (byte) i;

                if (i % 200 == 0) {
                    retained.add(value);
                } else {
                    sink = value;
                }
            }

            System.out.println("batch=" + batch
                    + ", retained=" + retained.size());
            Thread.sleep(30);
        }
    }
}
```

Most arrays are overwritten in `sink` and can become unreachable; a small fraction is retained in the static list. This is a GC observation workload, not a performance benchmark.

### 18.2. Compile and Run with Baseline Logging

```bash
javac GcLogDemo.java
mkdir -p logs
java -Xms128m -Xmx128m \
  -Xlog:gc*=info,safepoint=info:file=logs/gc.log:time,uptime,level,tags:filecount=3,filesize=10M \
  GcLogDemo
```

On Windows PowerShell, create the directory first with `New-Item -ItemType Directory -Force logs`; then run the `java` command with the `-Xlog` argument on a single line. Use path syntax appropriate for your shell.

### 18.3. Run Again with Detail

```bash
java -Xms128m -Xmx128m \
  -Xlog:gc*=info,gc+heap=debug,gc+phases=debug,gc+age=trace:file=logs/gc-detail.log:time,uptime,level,tags:filecount=3,filesize=10M \
  GcLogDemo
```

If a tag does not exist on your runtime, adjust the selector based on `java -Xlog:help`. Do not directly compare runtime between two runs unless workload, environment, and JIT warm-up are controlled.

### 18.4. Analysis Questions

- How many young collections occurred in each run?
- Were pause durations stable?
- How did pre-/post-collection heap usage change?
- Were Eden/Survivor/Old or region occupancy details shown?
- Did age tables and tenuring thresholds appear?
- Did Old occupancy grow with batch count?
- Did safepoint synchronization account for a significant share of pauses?
- How did log volume differ between the baseline and detail configurations?

### 18.5. Record Results

| Metric | Baseline | Detail |
|---|---:|---:|
| Collection count | Record from log | Record from log |
| Total pause time | Sum from pause records | Sum from pause records |
| Pause p95/max | Compute from log | Compute from log |
| Heap after collection | Record per collection | Record per collection |
| Promotion/Old growth | Record if log supports | Record if log supports |
| Log size | Measure actual file | Measure actual file |
| Runtime duration | Measure in same env | Measure in same env |

Do not conclude detail logging slows down GC solely from two isolated runs. Logging adds overhead, but workload variation, JIT warm-up, OS scheduling, and GC ergonomics can also shift results.

## 19. Pre-Production GC Log Checklist

1. Have JDK vendor/version and collector been confirmed?
2. Does the selector use tags that actually exist on the runtime?
3. Is the log level informative without being overly verbose?
4. Are both wall-clock time and uptime included?
5. Are PID/tags/level included to distinguish processes and records?
6. Is output reliably collected from stdout/stderr or files?
7. Are file rotation and disk quota configured?
8. Does the log collector preserve all rotated files and their order?
9. Is correlation set up with request latency, throughput, CPU, and memory metrics?
10. Is there a procedure to enable debug/trace temporarily and revert to baseline?
11. Are the limits of GC logs understood, along with when JFR/heap dumps are needed?
12. Could logs contain sensitive environment details requiring access control/retention management?

## 20. Self-Check

**Scenario 1:** How does `-Xlog:gc*=info` differ from `-Xlog:gc=info`?

**Hint:** The wildcard selector matches multiple tag sets containing the `gc` tag; the exact selector matches only the `gc` tag set. Wildcards typically generate more records.

**Scenario 2:** Why should both `time` and `uptime` be recorded?

**Hint:** `time` helps align with external systems; `uptime` gives a steady chronological order within the same JVM.

**Scenario 3:** A log reads `Pause Young ... 256M->96M(512M) 8ms`. Can you conclude the exact live set is 96 MB?

**Hint:** No. That is heap usage at that specific record/collection checkpoint; check collection type, collector semantics, and other heap summaries.

**Scenario 4:** Why should lines sharing the same `GC(n)` be grouped together?

**Hint:** A single collection can emit multiple phase/heap records; reading only the pause line can miss what took the time.

**Scenario 5:** What do long safepoint synchronization and a short GC phase suggest?

**Hint:** A thread may be slow to reach a safepoint; check safepoint logs, thread dumps, and JFR.

**Scenario 6:** Why is `-Xlog:all=trace` not a production default?

**Hint:** Log volume, I/O, and observability overhead can spike sharply; select tags/levels based on hypotheses.

**Scenario 7:** JDK 8 rejects `-Xlog:gc*`. What should you do?

**Hint:** Use legacy GC logging flags suitable for JDK 8; do not apply JDK 9+ unified logging syntax.

**Scenario 8:** Does seeing no `gc+age` records prove no objects survived?

**Hint:** No. The tag may not exist or be enabled, the collector may not emit age details that way, or the level may be insufficient.

## Conclusion

Unified JVM Logging provides a standardized way to collect GC and safepoint evidence from HotSpot JDK 9+. `-Xlog` lets you configure tags/tag sets, log levels, outputs, decorators, and rotation. Start with a narrow selector at info level, record both wall-clock time and uptime, include PID/tags/level, and manage file rotation. When deeper investigation is needed, add targeted heap/phase/age details for an appropriate duration. Read logs grouped by collection ID, separating pre-/post-heap, pauses, phases, and safepoint synchronization; then cross-check JFR, application metrics, and OS metrics. GC logs help form runtime hypotheses, but they do not replace heap dumps or evidence of object retention.
