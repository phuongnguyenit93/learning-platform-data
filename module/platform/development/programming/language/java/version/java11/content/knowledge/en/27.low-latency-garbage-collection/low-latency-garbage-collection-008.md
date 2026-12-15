# Reading Unified GC Logging — Low-Latency GC Diagnostics in Java 11+

## 1. Lesson Objectives

**Unified JVM Logging** is the standardized logging framework of the HotSpot JVM. Available since Java 9 and continuing across **Java 11, 17, 21, 25, and modern JDKs**, `-Xlog` syntax lets you select **JVM components**, **detail level**, **output destination**, **timestamps/decorations**, and **file rotation**. For Garbage Collection (GC), common tags include `gc`, `gc+heap`, `gc+phases`, `gc+cpu`, `gc+ergo`, and `safepoint`.

This lesson belongs to **Low-Latency GC** and focuses on three questions:

1. **Did GC pause application threads (stop-the-world — STW), and for how long?**
2. **Before and after GC, how did JVM-reported heap occupancy change; are there signs of frequent repeated GCs or Full GCs?**
3. **During a slow GC, which phase consumed the time and what additional logs/metrics should be cross-checked?**

To answer accurately, you must separate **total duration of a concurrent GC cycle** from **STW pause time**, understand `GC(n)` identifiers, and avoid measuring application latency solely from GC logs.

**Most important point:** *Low-pause GC* does not mean all GC work runs concurrently; G1 has many **STW pauses**, and concurrent collectors may still pause threads during certain stages. Only appropriate log lines should be used to compute pause statistics. G1's `-XX:MaxGCPauseMillis` is a **tuning goal**, not a hard-deadline guarantee for every GC.

### What You Will Practice

- Enable logging with `-Xlog:gc`, `-Xlog:gc*`, and selectively add `safepoint` or `gc+phases=debug`.
- Read decorators `time`, `uptime`, `level`, `tags`, and GC identifiers.
- Interpret real G1 lines such as `GC(0) Pause Young ... 18M->2M(32M) 1.269ms`.
- Separate **Start / Summary / Phase / Concurrent** lines for the same GC ID to avoid double counting.
- Identify Young, Mixed, Remark, Full GC cycles, and signs of heap pressure.
- Write to files, cap file sizes, and adjust log levels dynamically via `jcmd ... VM.log`.
- Compile and run a **Java 11-compatible** example that generates real GC logs and parses them in Java.
- Understand limitations of pause figures, how to investigate tail latency, and collector/JDK differences.

## 2. Unified Logging Syntax

Oracle Java 11 documents the general form:

```text
-Xlog[:[what][:[output][:[decorators][:output-options]]]]
```

| Component | Meaning | Example |
| --- | --- | --- |
| `what` | Tag selection, level, wildcard | `gc*=info,safepoint=info` |
| `output` | Output destination | `stdout`, `stderr`, `file=gc.log` |
| `decorators` | Metadata prefixing each line | `time,uptime,level,tags` |
| `output-options` | File rotation and related options | `filecount=5,filesize=20M` |

You can inspect the exact tags and levels supported by the **running JDK** with:

```bash
java -Xlog:help
```

`-Xlog:help` does not launch an application; it prints syntax, tag names, levels, and available decorators. Never copy an obscure tag from another JDK's log assuming Java 11 or your runtime supports it identically.

### 2.1. Tag Selection and the Asterisk Wildcard

The following commands are **not equivalent**:

```bash
java -Xlog:gc -version
java '-Xlog:gc*' -version
java '-Xlog:gc+heap=debug' -version
```

- `gc` **without wildcard**: selects log messages whose **tag set matches `gc` exactly**, at level `info` or higher. This is a concise summary; it excludes `gc,heap` or `gc,phases` lines.
- `gc*` **with wildcard**: selects tag sets **containing `gc`**, including combinations like `gc,heap`, at level `info` or higher.
- `gc+heap=debug`: selects the **exact tag combination `gc,heap`**, at level `debug` or higher, excluding other tag sets that happen to contain `gc`.
- `gc+phases=debug`: displays GC phases at `debug` on collectors emitting those logs.
- `gc+ergo*=trace`: matches tag sets containing both `gc` and `ergo`; `trace` produces large output and is meant for controlled investigation.

`+` combines tags within the **same tag set**. Commas between `what` selectors act as an **OR** across independent log groups. For example, `gc*,safepoint=info` selects logs with tag `gc` (any combination) at default level `info` plus logs tagged `safepoint` at level `info`.

**Do not mistake the asterisk for “all detail levels”.** `gc*` widens tag matching, yet the default level remains **`info`**; for debug or trace, specify `=debug` or `=trace`.

### 2.2. Active Log Levels

From least to most verbose for the same tag:

| Level | Typical Use |
| --- | --- |
| `error` | Critical errors |
| `warning` | Warnings |
| `info` | Operation summaries, pause durations, collector state |
| `debug` | Detailed GC phases, heap/regions, ergonomics depending on tag |
| `trace` | Deep detail; can generate very large logs |
| `off` | Disables logging for the matching selection |

`error` and `warning` do not automatically mean an application is dead; read the **specific message** and JVM behavior. Conversely, zero warnings **does not prove** good service tail latency.

The default `info` level via `-Xlog:gc` is usually enough to capture pause summaries. Enable `debug`/`trace` only when investigating the cause of already identified pauses.

### 2.3. Decorators: Information Preceding Each Line's Content

An actual observed example:

```text
[2026-11-07T15:32:41.664+0700][0.047s][info][gc          ] GC(0) Pause Young (Normal) (G1 Evacuation Pause) 18M->2M(32M) 1.269ms
```

Where:

- `[2026-11-07T15:32:41.664+0700]` — `time`: wall-clock timestamp with timezone offset.
- `[0.047s]` — `uptime`: seconds elapsed since JVM startup.
- `[info]` — level.
- `[gc          ]` — tag set; the JVM **may pad tags with trailing spaces**, so parsers must not require an exact unpadded `[gc]`.
- `GC(0)` — ID of the GC operation/cycle as logged by the collector.
- The remainder is the event message.

If decorators are **omitted**, unified logging defaults to `uptime,level,tags`. Thus you cannot assume every GC line includes a **wall-clock timestamp**; when correlating with metrics, request logs, or app logs, explicitly request `time`.

`time` and `uptime` are **two distinct axes**: uptime helps measure elapsed intervals since process start; wall-clock aligns logs across services, though NTP, timezones, clock adjustments, and inter-host skew must be considered.

## 3. Configurations for Capturing Useful GC Logs

### 3.1. Quick Terminal Inspection

```bash
java -XX:+UseG1GC '-Xlog:gc*' -version
```

This example only prints initialization/GC info since `-version` creates no real workload. For real applications, replace `-version` with your main class or `-jar app.jar`.

To capture GC summaries plus safepoint details:

```bash
java -XX:+UseG1GC '-Xlog:gc*,safepoint=info' -jar app.jar
```

**`app.jar` is a placeholder** for an actual JAR; the line above is an operational configuration, not a runnable demo without an application file.

### 3.2. File Output and Rotation Limits

Production example with bounded file storage:

```bash
java '-Xlog:gc*,safepoint=info:file=logs/gc-%p-%t.log:time,uptime,level,tags:filecount=5,filesize=20M' -jar app.jar
```

Explanation:

- `gc*,safepoint=info` — logs GC at info and safepoint at info.
- `file=logs/gc-%p-%t.log` — writes to a file; `%p` is PID, `%t` is startup timestamp per JVM formatting.
- `time,uptime,level,tags` — prints all essential decorators for diagnostics.
- `filecount=5,filesize=20M` — configures rotated file count and target file size. **Not a strict byte-exact hard quota**; files must still be managed by system retention policies.
- If using a `logs/` directory, **create it before launching the JVM** and verify the process user has write permissions.

Single quotes around the whole argument suit shells supporting single quotes and prevent wildcard expansion. PowerShell also supports single quotes. On Windows `cmd.exe`, quoting rules differ: use double quotes and verify the JVM receives the expected argument.

When only compact summaries are desired:

```bash
java '-Xlog:gc:file=gc-summary.log:time,uptime,level,tags:filecount=3,filesize=5M' -jar app.jar
```

When investigating long G1 pauses over a short window:

```bash
java '-Xlog:gc*=debug:file=gc-debug.log:time,uptime,level,tags:filecount=5,filesize=20M' -jar app.jar
```

**`gc*=debug` can raise log volume sharply.** Test in staging, measure overhead, and avoid leaving it enabled indefinitely on allocation-intensive services.

### 3.3. Common Tag Groups for Low-Latency GC

| Syntax | Key Output | When to Use |
| --- | --- | --- |
| `-Xlog:gc` | Summary lines `Pause Young/Full/Remark` (collector-dependent) | Measuring pause count and duration |
| `-Xlog:gc*` | Every tag set containing `gc` at info | Overview and general context |
| `-Xlog:gc+phases=debug` | Per-phase and worker timings | Investigating unusually long pauses |
| `-Xlog:gc+heap=debug` | Heap/region details before, after, and around GC | Inspecting heap pressure, young/old regions |
| `-Xlog:gc+cpu=info` | `User`, `Sys`, `Real` | Separating CPU time from wall time |
| `-Xlog:gc+ergo*=debug` | Ergonomics/heuristics decisions | Investigating sizing and collection-set choices |
| `-Xlog:gc+age=trace` | Live object age distribution in survivor space | Deep promotion/tenuring investigation |
| `-Xlog:safepoint` | Safepoint activity | Suspecting app stalls outside GC pauses |
| `-Xlog:gc+ref=debug` | Reference processing details | Suspecting reference processing causes pauses |

Not every collector or JDK emits the same line counts or phase names. **Check `java -Xlog:help` and real logs**, rather than parsing tags against a fixed list from another JDK.

**Scope awareness:** `-Xlog:gc+phases=debug` selects that exact tag combination; to keep GC summary lines in the same file, combine `gc*,gc+phases=debug` appropriately and inspect the resulting log.

## 4. Reading a G1 Pause Summary Line Left to Right

Line observed while running a G1 test workload:

```text
[2026-11-07T15:32:41.664+0700][0.047s][info][gc          ] GC(0) Pause Young (Normal) (G1 Evacuation Pause) 18M->2M(32M) 1.269ms
```

| Component | Interpretation |
| --- | --- |
| `GC(0)` | GC identifier of the logged operation |
| `Pause` | Indicates an **application-halting phase** in G1's summary format |
| `Young` | G1 collection of young regions |
| `(Normal)` | Standard Young GC, neither Mixed nor Full |
| `(G1 Evacuation Pause)` | G1 is evacuating/copying live objects out of the collection set |
| `18M` | Heap **used before GC** per summary line |
| `2M` | Heap **used after GC** |
| `(32M)` | Total **heap capacity** reported in the GC context |
| `1.269ms` | Duration of **this pause** in milliseconds |

**`18M->2M(32M)` does not mean process RSS is 2 MB.** It represents **Java heap usage** in the GC context, excluding native memory, metaspace, thread stacks, direct buffers, code cache, and other managed memory.

Nor does **18M − 2M = 16M mean “exactly 16 MB of leaked objects were cured”**. It is only the change in used heap across this collection; check promotions, surviving objects, concurrent work, and workload to diagnose behavior.

### 4.1. Time and Size Units

Unified logging may emit:

- `B` = bytes.
- `K` = 1024 bytes.
- `M` = 1024² bytes.
- `G` = 1024³ bytes.

When building a parser, **convert to bytes before comparing**; never compare strings like `"900K"` and `"2M"` directly.

`1.269ms` is in **milliseconds**, not seconds. Some phases or collectors may print `us`, `ns`, `s`, or another format. Never apply a G1-specific regex blindly to all collectors without checking schemas.

### 4.2. One GC ID Has Multiple Lines — Do Not Double Count

The very same example run emitted two lines:

```text
[2026-11-07T15:32:41.662+0700][0.045s][info][gc,start    ] GC(0) Pause Young (Normal) (G1 Evacuation Pause)
[2026-11-07T15:32:41.664+0700][0.047s][info][gc          ] GC(0) Pause Young (Normal) (G1 Evacuation Pause) 18M->2M(32M) 1.269ms
```

The `[gc,start]` line announces the **start**; the `[gc]` line with `before->after(capacity) duration` is the **completion summary**. **Counting both as two pauses is wrong.**

Moreover, the same `GC(0)` can appear across many lines:

```text
GC(0) Eden regions: ...
GC(0) Survivor regions: ...
GC(0) User=... Sys=... Real=...
GC(0) [phase / worker stats / heap details]
```

These lines describe **one single operation** under different tags, not four GC operations.

**How to analyze:** group by **GC ID**, then separate start notices, phase breakdowns, heap/CPU details, and completion summaries. When measuring G1 pause times, use **complete pause summary lines**, never simply every line matching `GC(n)`.

### 4.3. A GC ID Does Not Always Equal a Single STW Pause

Some collectors have GC cycles made of **multiple stages** or multiple pauses sharing a cycle. Thus GC identifiers help correlate log lines, yet you **cannot assume “one GC ID = one pause = one cycle” across every collector and JDK**.

Even in G1, a concurrent marking cycle spans concurrent stages alongside pauses like Remark and Cleanup. To measure **STW**, identify each true pause type for the active collector.

## 5. Distinguishing STW Pauses from Concurrent Work

### 5.1. G1 Pause Young, Mixed, Remark, and Full

Common descriptions:

| G1 Log Phrase | Meaning | Latency Impact |
| --- | --- | --- |
| `Pause Young (Normal)` | Normal young-region collection | **STW** for the summary pause duration |
| `Pause Young (Mixed)` | Collects young plus selected old regions after marking | **STW**; may include old-region evacuation |
| `Pause Young (Concurrent Start)` | Young collection that initiates concurrent marking | **STW** for the Pause Young part |
| `Pause Remark` | Finishes marking, processes references, and related tasks | **STW** |
| `Pause Cleanup` | Finalizes/evaluates marking and collection candidates depending on version | **STW** |
| `Pause Full (G1 Compaction Pause)` | Fallback whole-heap collection/compaction when needed | **STW**, worth investigating if frequent |

Exact phrasing can vary between Java 11 and newer JDKs. These reflect **meanings**, not an official cross-version regex catalog.

**A Full GC does not automatically mean Java heap is completely exhausted.** It can stem from allocation pressure, fragmentation, evacuation failure, explicit `System.gc()` (depending on flags), or other conditions. Read the **cause** and the immediately preceding lines.

### 5.2. Concurrent Does Not Mean the Application Was Paused All Cycle

Example lines for concurrent work:

```text
GC(12) Concurrent Mark Cycle
GC(12) Concurrent Scan Root Regions
GC(12) Concurrent Mark From Roots
GC(12) Concurrent Mark Cycle 120.000ms
```

**These are formatting illustrations**, not test program output. Phase names and formats vary by JDK.

A concurrent cycle may run for **120 ms** while application threads keep getting scheduled. **Do not add the entire 120 ms to “GC STW pause time”.** Concurrent GC still consumes CPU and memory bandwidth and can hurt latency via contention, but that differs from halting all application threads.

Within the same cycle, stages like `Pause Remark` or `Pause Cleanup` must be accounted **separately**. For accurate tail-latency diagnosis, align timestamps of GC pauses, safepoints, and request traces.

### 5.3. Safepoint Does Not Equal GC Pause

`-Xlog:safepoint` reveals intervals where the JVM synchronizes or stops threads for operations that may not be GC, such as certain class metadata operations or runtime management.

A safepoint event can report:

- Time for threads to **reach the safepoint**.
- Time spent by the JVM performing the **operation inside the safepoint**.
- Pause/resume timings as formatted by the runtime.

During a latency spike, total application-visible stalls can differ from the GC summary number. **Do not blindly add every safepoint line to every GC pause** because they can overlap in time; group and correlate by timestamp and operation.

If GC logs report 2 ms while requests stalled for 100 ms, check thread scheduling, CPU starvation, lock contention, safepoints, I/O, and tracing; never blame all 98 ms on GC.

## 6. Signs of GC Pressure and Scenarios to Investigate

### 6.1. Rapidly Repeating Young GCs

A dense stream of `Pause Young` lines usually reflects a fast-filling young space or high allocation rate. This is **not automatically a bug**; many high-throughput workloads collect young space frequently while keeping each pause short.

Check:

1. Pause frequency over time — are pauses clustering tightly?
2. **Max/p95/p99 pause duration**, not just mean.
3. Total pause wall-time within the window.
4. Allocation rate and application throughput.
5. Heap before/after; are survivor and old occupancies climbing steadily?
6. Are there Full GCs, evacuation failures, or out-of-memory warnings?

If each GC is only 1 ms yet occurs every 5 ms, cumulative impact can still be large. Conversely, one 30 ms pause per hour must be evaluated against SLAs and traffic rather than prompting an immediate collector switch.

### 6.2. Mixed GCs and Old-Region Growth Rate

G1 can run concurrent marking followed by **Mixed collections** to reclaim portions of old regions. Some old regions remain if live objects persist; that is normal.

Monitor:

- Old-gen occupancy across cycles.
- Whether Mixed collections effectively lower old used space.
- Whether G1 runs out of time for concurrent marking before the heap fills.
- Whether repeated Full GCs/OOMs occur as old heap grows.

Do not label every high old occupancy a leak. Heaps with large caches or long-lived data can stabilize at a high plateau; a leak requires evidence of sustained live-set growth under comparable load.

### 6.3. Full GC or Evacuation Failure

High-priority signals to search for:

```text
Pause Full (...)
To-space exhausted
Evacuation Failure
Allocation Failure
OutOfMemoryError
```

These are **phrases to watch for**, not guaranteed to appear together. Wording varies by collector and JDK.

Actions:

- Read lines **before and after** the event, matching GC IDs and timestamps.
- Inspect heap sizing, allocation rate, reference chains, humongous objects, and GC ergonomics.
- Check request latency and GC CPU before suggesting more heap or a different collector.
- If suspecting a leak, use JFR `OldObjectSample` or a controlled heap dump rather than looking only at after-GC heap.
- Do not change multiple JVM flags simultaneously without a baseline and re-measurement plan.

### 6.4. Humongous Allocations in G1

G1 divides the heap into **regions**. Objects larger than a substantial fraction of a region size are treated as **humongous**, following dedicated allocation and reclamation paths. Logs may print `G1 Humongous Allocation` or humongous-region details.

Do not misread `Pause Young (Concurrent Start) (G1 Humongous Allocation)` as a “Full GC”. It can be a **young pause starting concurrent marking** due to humongous allocation pressure.

If logs show repeated GCs clustered around large objects/arrays, review object sizes, region sizing, and buffer designs rather than just total heap.

## 7. Duration Analysis: Max, p95/p99, and Pause Fraction

### 7.1. Useful Metrics

Given **complete pause summaries** for a single collector/JDK, you can compute:

| Metric | Calculation | Meaning |
| --- | --- | --- |
| `count` | Number of pause summary lines, excluding start/detail lines | Number of observed pauses |
| `max pause` | Maximum individual pause duration | Worst tail pause in the window |
| `mean pause` | Total duration / count | Average cost, easily skewed by sample mix |
| `p95/p99 pause` | Percentile of pause durations | Tail pause distribution |
| `total pause time` | Sum of durations of non-overlapping pauses | Total stop time across measured pauses |
| `pause fraction` | total pause time / wall-clock window | Estimated fraction of time GC halted the app |

If logs rotated away or missed windows, metrics are **biased**. If a parser counts both start and completion lines, count and p95 are wrong. Adding concurrent cycle durations inflates pause fraction falsely.

### 7.2. p99 Pause Is Not p99 Request Latency

**GC p99 pause** is a percentile over **pause events**, while **request p99** is a percentile over **request durations**. They have different denominators and causal mechanisms.

One 20 ms GC pause can hit many concurrent requests at once; a 500 ms slow request may not overlap GC at all. Attribution requires aligned timestamps, traces, and system metrics.

### 7.3. Adequate Windows and Avoiding Statistical Bias

With only 5 pauses in a test, `p99` has little statistical meaning. Over multi-hour service runs, examine:

- Steady-state windows and incident windows separately.
- Traffic rates, concurrency, and allocation rates.
- Warm-up/JIT, heap sizing, and GC ergonomics.
- Whether collector settings, deployments, or host loads changed mid-window.
- Rotated/dropped data or changed collector formats.

Never use a p95 from a 2-second log to certify a long-term SLA.

## 8. `gc+cpu`: Distinguishing User, Sys, and Real

With `-Xlog:gc+cpu=info`, G1 can log:

```text
GC(4) User=0.19s Sys=0.00s Real=0.01s
```

This is an **illustrative line matching Oracle's documented log format**, not demo output. Meaning:

- **User**: total **CPU time across threads** executing user-mode code in the measured operation. Because GC runs in parallel, total CPU seconds can **exceed wall-clock seconds**.
- **Sys**: CPU time spent in kernel/system mode.
- **Real**: **elapsed wall-clock time** of that phase/activity.

For instance, `User=0.19s, Real=0.01s` does not mean the JVM ran “faster than real time”; multiple GC worker threads used CPU simultaneously.

If `Real` is unusually high compared to `User+Sys`, investigate CPU starvation, scheduling, virtualization, or I/O stalls; if `Sys` is high, suspect OS/memory operations. Do not attribute every discrepancy purely to the GC algorithm without measuring the host.

**Important:** `Real` on a `gc+cpu` line applies within that GC event's scope; evaluating request latency still requires application-level tracing/observability.

## 9. `gc+phases`: Tracking Down Time-Consuming Stages

When an anomalous pause appears, enable the right level:

```bash
java '-Xlog:gc*=debug:file=gc-debug.log:time,uptime,level,tags:filecount=3,filesize=20M' -jar app.jar
```

Or select specifically:

```bash
java '-Xlog:gc,gc+phases=debug,gc+heap=debug:file=gc-phases.log:time,uptime,level,tags:filecount=3,filesize=20M' -jar app.jar
```

The second command includes `gc` for pause summaries plus `gc+phases` and `gc+heap` at debug for those exact tag sets. For details under other tags, widen the selection deliberately.

Common G1 phases or equivalents depending on JDK:

- **Pre Evacuate Collection Set**: pause setup, TLAB, roots, and collection-set selection.
- **Merge Heap Roots / Scan Heap Roots**: processing incoming reference sources into the collection set.
- **Evacuate Collection Set / Object Copy**: copying live objects to new regions.
- **Post Evacuate Collection Set**: wrap-up and auxiliary work.
- **Reference Processing**: handling special reference types when needed.
- **Other**: miscellaneous management tasks.

**Do not hardcode phase order or labels across all JDKs.** Oracle documentation and HotSpot releases have evolved phase names and breakdowns over time. Inspect logs from your current JVM to identify prominent phases.

### 9.1. Reading Worker Timing Tables

A debug line may show `Min`, `Avg`, `Max`, `Sum` for GC worker tasks. When multiple workers execute in parallel:

- `Sum` is cumulative time across all workers, **not the STW wall-clock duration of the pause**.
- `Max` reflects the slowest worker, alongside synchronization/parallel phases.
- `Avg` is the per-worker average, not average response latency.
- A phase with `Sum=40ms` across 8 workers may contribute only a few milliseconds of elapsed wall time if parallelized.

**Never add all phase Sums and call it GC pause wall time.** Anchor on the `Pause ... N ms` summary line for elapsed total and investigate subphases within it.

### 9.2. When GC Phases Are Short Yet the Pause Summary Is Long

Also check:

- Phases not enabled at the current log level.
- Runtime safepoint time or OS scheduling.
- Serial portions, thread coordination, or termination imbalance.
- CPU contention from other processes.
- Heap page faults or memory commitment.
- JVM/runtime version-specific details.

Consider tuning flags only after isolating the bottleneck; pinning fixed young-gen sizes can **disable G1's ability to self-tune toward its pause goal**.

## 10. Reading Unified Logs from Other Low-Latency Collectors

### 10.1. G1

G1 is the default collector on many server HotSpot Java 11 configurations. It partitions the heap into regions, collects young/mixed sets in short STW pauses, and runs concurrent marking.

`-Xlog:gc*` shows pause summaries and concurrent phases, yet you **must separate each type** when summing stop times. `-XX:MaxGCPauseMillis` is a **soft goal** G1 strives to meet, not a real-time guarantee.

### 10.2. ZGC

ZGC arrived in JDK 11 as an early-stage feature with specific requirements and builds; modern JDKs have substantially changed ZGC, including introducing the generational model. **Do not treat early-stage experimental flags as general recommendations for JDK 25+.**

With current ZGC:

- Start with `-Xlog:gc*` to observe GC cycles, pause stages, and heap statistics.
- Parse **pause lines** using ZGC's version-specific wording; never reuse the `Pause Young (G1 Evacuation Pause)` regex.
- Many phases are concurrent and can run longer than pause durations without halting the app the entire cycle.
- Cross-check allocation stalls, CPU usage, and request traces; “short pauses” do not guarantee good overall latency if concurrent GC lacks CPU or heap margin.

### 10.3. Shenandoah

Shenandoah is a concurrent/low-pause collector shipped in many OpenJDK distributions, though availability and syntax depend on version/vendor. Do not assume all Java 11 builds include Shenandoah.

It also uses unified `-Xlog`, printing **concurrent phases**, **stop-the-world pauses**, and evacuation/update-refs for that runtime. Never copy a G1 parser onto Shenandoah, and never use invalid collector flags merely because they appeared in older documentation.

### 10.4. Do Not Compare Collectors from a Single Short Log

To compare G1/ZGC/Shenandoah:

1. Pick JDKs/collectors actually **supported and suitable** for the current workload.
2. Hold workload, heap/memory constraints, latency targets, and concurrency fixed.
3. Measure request p95/p99, throughput, CPU, RSS, heap, and GC pause distributions.
4. Parse collector-specific log phases; never use one shared parser or generic “Pause” regex.
5. Repeat across multiple trials, recording sample counts and runtime flags.

Low-latency collectors can trade CPU, memory overhead, or throughput; no single collector optimizes every workload.

## 11. Hands-On: Generating Real G1 Logs and Writing a Java 11 Parser

The `GcLogReadingDemo` program below is a **single standalone Java file**:

- `workload` mode allocates many small arrays in a 32 MiB heap to trigger G1 young collections.
- Run the JVM with `-XX:+UseG1GC -Xms32m -Xmx32m` and unified logging to `gc.log`.
- `read gc.log` mode reads **G1 pause summary lines** matching `GC(n) Pause ... before->after(capacity) duration`.
- Distinguishes **start** logs from **completion** logs because the regex requires before/after sizes and duration.
- Converts `B/K/M/G/T` to bytes before comparing before/after.
- Verifies at least one summary, at least one pause reducing heap, positive max pause, GC IDs, and decorators.
- Does not hardcode **GC count**, **max duration**, or **before/after heap** because those vary by runtime, machine, JIT, and GC.

**Parser scope:** this is an educational parser for the **observed G1 summary format**, **not a production GC log library** covering all collectors, JDKs, rotated logs, alternate formats, or multiline entries. For large logs, use streaming and a maintained runtime-appropriate tool/parser.

### 11.1. Complete Source — `GcLogReadingDemo.java`

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class GcLogReadingDemo {
    private static final Object[] RETAIN = new Object[16];

    private static void allocate() {
        for (int i = 0; i < 6000; i++) {
            byte[] bytes = new byte[64 * 1024];
            bytes[0] = (byte) i;
            RETAIN[i % RETAIN.length] = bytes;
        }
    }

    private static void check(boolean yes, String message) {
        if (!yes) throw new AssertionError(message);
    }

    private static void readLog(Path file) throws Exception {
        List<String> lines = Files.readAllLines(file);

        Pattern pause = Pattern.compile(
            "GC\\((\\d+)\\) Pause .*? " +
            "(\\d+(?:\\.\\d+)?)([BKMGT])->" +
            "(\\d+(?:\\.\\d+)?)([BKMGT])\\(" +
            "(\\d+(?:\\.\\d+)?)([BKMGT])\\) " +
            "(\\d+(?:\\.\\d+)?)ms");

        int count = 0;
        boolean heapDecreased = false;
        boolean idPresent = false;
        boolean decorated = false;
        double maxPause = 0.0;

        for (String line : lines) {
            // GC tags may be padded with spaces.
            if (line.startsWith("[")
                    && line.contains("][info][gc")) {
                decorated = true;
            }

            Matcher m = pause.matcher(line);
            if (m.find()) {
                count++;
                idPresent = !m.group(1).isEmpty();

                double before = Double.parseDouble(m.group(2))
                        * unit(m.group(3));
                double after = Double.parseDouble(m.group(4))
                        * unit(m.group(5));

                heapDecreased |= after < before;
                maxPause = Math.max(maxPause,
                        Double.parseDouble(m.group(8)));
            }
        }

        check(count > 0, "No G1 pause summary found");
        check(heapDecreased, "No GC reduced used heap");
        check(maxPause > 0 && idPresent && decorated,
                "Unexpected GC log schema");

        System.out.println("pause summaries found = true");
        System.out.println("heap decreased in a pause = true");
        System.out.println("max pause positive = true");
        System.out.println("GC identifiers present = true");
        System.out.println("decorators present = true");
        System.out.println("ALL CHECKS PASSED");
    }

    private static double unit(String unit) {
        switch (unit) {
            case "B": return 1.0;
            case "K": return 1024.0;
            case "M": return 1024.0 * 1024.0;
            case "G": return Math.pow(1024.0, 3);
            case "T": return Math.pow(1024.0, 4);
            default: throw new IllegalArgumentException(unit);
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && args[0].equals("workload")) {
            allocate();
            System.out.println("WORKLOAD COMPLETED");
        } else if (args.length == 2 && args[0].equals("read")) {
            readLog(Path.of(args[1]));
        } else {
            throw new IllegalArgumentException(
                    "Use workload or read <gc.log>");
        }
    }
}
```

`Path.of`, `Files.readAllLines`, `Pattern`, `Matcher`, switch, and arrays all exist in Java 11. No external libraries are needed.

**Commands to run in a writable test directory:**

```bash
javac --release 11 GcLogReadingDemo.java

java -XX:+UseG1GC -Xms32m -Xmx32m '-Xlog:gc*,safepoint=info:file=gc.log:time,uptime,level,tags:filecount=3,filesize=5M' GcLogReadingDemo workload

java GcLogReadingDemo read gc.log
```

The second command produces `gc.log` via **JVM logging**. The third runs the program to **read the written file**; it does not need GC logging enabled on the parser process itself.

**Verified output** after compiling with `javac --release 11` and running on HotSpot JDK 24.0.2:

```text
WORKLOAD COMPLETED
pause summaries found = true
heap decreased in a pause = true
max pause positive = true
GC identifiers present = true
decorators present = true
ALL CHECKS PASSED
```

The test `gc.log` file measured **43,047 bytes** and contained `GC(0) Pause Young ...` lines; file size is purely one run's observation, not a fixed demo invariant.

**Limitation note:** although the program compiles against Java 11 APIs, exact log lines can vary across JDK 11/17/21/24/25 and flags. For collectors other than G1 or non-matching log formats, adapt the parser/assertions accordingly—do not treat an `AssertionError` in this example as an application GC failure.

### 11.2. Explaining the Parser Checks

| Check | Meaning |
| --- | --- |
| `pause summaries found = true` | At least one line has full `GC(n) Pause ... before->after(capacity) duration` |
| `heap decreased in a pause = true` | At least one G1 pause had lower after-GC used heap than before |
| `max pause positive = true` | At least one pause summary has a positive duration |
| `GC identifiers present = true` | The parser captured a GC identifier |
| `decorators present = true` | Lines match the expected info/gc decorators |
| `ALL CHECKS PASSED` | Assertions succeeded; does not prove a latency SLA |

A small but useful detail: in current JVMs, the `tags` field can be **padded**, e.g., `[gc          ]`, so the code checks `line.contains("][info][gc")` rather than requiring `[info][gc]` immediately closed by a bracket.

### 11.3. Example Limitations to Understand Before Production Use

- `Files.readAllLines` loads the whole file into RAM; **unsuitable** for multi-GB GC logs. Use `Files.lines` with `try-with-resources`, or stream via `BufferedReader`.
- If logs **rotate**, reading only `gc.log` misses older files; merge in timestamp order and handle duplicates/overlaps.
- The regex selects **G1 pause summaries** formatted with `before->after(capacity) duration ms`. It is **not** a generic parser for ZGC/Shenandoah/Parallel/Serial.
- This parser only verifies required fields; it **does not compute p95/p99**, nor parse safepoint waits or concurrent cycles.
- It validates a **test condition**, not production GC pause performance.
- Never run a workload allocating hundreds of MB inside a production JVM just to test; use an isolated environment.

## 12. Adjusting Logging While the Application Is Running

On a JDK with `jcmd` and attach permission, inspect active logging config:

```bash
jcmd <PID> VM.log list
```

`<PID>` is a placeholder to replace with the **actual PID**. `VM.log` syntax supports `output`, `what`, `decorators`, `output_options`, `list`, `disable`, and `rotate` per the Java 11 tools guide.

Example requesting increased log verbosity on a running JVM:

```bash
jcmd <PID> VM.log what=gc*=debug
```

Or reconfigure output/tags using options supported by that JVM. **Inspect process help before changing:**

```bash
jcmd <PID> help VM.log
jcmd <PID> VM.log list
```

Do not issue a global `disable` when you only want to turn off GC debug logging, because it can silence **other JVM logs**. Changing config via `VM.log` also interacts with existing outputs and selections; verify `jcmd` output and re-run `VM.log list` to confirm.

If the process runs in a container, under another user, without attach support, or blocked by security policy, `jcmd` can fail even while the app runs normally. Never escalate privileges without authorization just to turn on logs.

## 13. Latency Diagnosis Checklist Using GC Logs

When investigating an incident such as “p99 spiked at 14:00”, follow this sequence:

1. **Identify JVM/JDK/collector:** record version/vendor, `-XX:+UseG1GC` or other collector, heap sizes, and active GC flags.
2. **Establish the time window:** do logs have wall-clock `time`? Timezone/skew? Do rotated files cover the full window?
3. **Separate pause summaries:** exclude start notices, debug breakdowns, and concurrent cycles from the STW pause set.
4. **Compute count/max/p95/p99** when samples suffice; never rely on averages alone.
5. **Group by GC IDs** to inspect details before/after slow pauses.
6. **Read before/after used heap and capacity:** frequent GCs, rising old regions, or Full GCs?
7. **Check `gc+cpu` and `gc+phases`** when diagnosing CPU/OS/worker bottlenecks.
8. **Compare safepoints and request traces:** do spikes align with GC pauses, or with CPU/I/O/locks?
9. **Check allocation rate and liveness:** unusual objects/arrays, humongous allocations, leaks, or cache growth?
10. **Form a concrete hypothesis:** e.g., “Mixed pauses lengthened due to object copying” rather than “GC is generally slow”.
11. **Change one variable/setting at a time** when testing fixes, keeping workload comparable.
12. **Re-measure:** request tail latency, GC pauses, CPU, RSS, throughput; never check only one log after changing flags.

### 13.1. Example Analysis from a 1.269 ms Pause

```text
GC(0) Pause Young (Normal) (G1 Evacuation Pause) 18M->2M(32M) 1.269ms
```

**Grounded** conclusions:

- This is a **G1 Young STW pause** per log format.
- The log records **1.269 ms** for this pause.
- JVM used heap dropped from **18 MiB to 2 MiB**, with reported heap capacity **32 MiB**.
- GC ID 0 can be used to locate matching start, heap, and phase detail lines if enabled.

**Ungrounded** conclusions from this line alone:

- “Service p99 definitely increased by 1.269 ms.”
- “The JVM only uses 2 MiB of total RAM.”
- “Every request was delayed by exactly 1.269 ms.”
- “The app has no leak because heap dropped by 16 MiB.”
- “All future GCs are guaranteed under 2 ms.”

**A single GC log line never replaces request tracing, heap profiling, and workload measurement.**

## 14. Common Pitfalls

| Misconception / Symptom | Problem | How to Handle |
| --- | --- | --- |
| `-Xlog:gc` omits heap/phase details | Exact tag selection `gc`, level info | Use `gc*` or add `gc+heap=debug`/`gc+phases=debug` |
| `-Xlog:gc*` produces too many lines | Wildcard matches all tag sets with `gc` | Narrow tags/level and use file rotation |
| Counting `gc,start` increments pause count | One GC emits both start and completion | Count proper **summary** lines, not every `GC(n)` |
| Seeing `Concurrent Mark Cycle 120ms` and logging STW=120ms | Concurrent work ≠ full stop | Isolate real `Pause` stages; keep concurrent durations separate |
| `GC(0)` appears many times | Multiple messages share one GC ID | Group by ID and message type |
| Heap drops yet RSS stays high | Heap used differs from process memory/RSS | Track RSS, native memory, and OS metrics separately |
| Treating `before->after` as exact allocated bytes | That is used heap around collection | Measure allocation rate with proper tools |
| Parser misses `[gc          ]` | Tags are space-padded | Normalize/trim decorators or match flexibly |
| `Real` smaller than `User` | Multiple worker threads sum CPU time | Distinguish CPU seconds from elapsed wall seconds |
| `gc+phases` Sum exceeds pause duration | Multiple workers run in parallel | Never sum worker CPU times as STW |
| Seeing Full GC and assuming a leak | Full GC has multiple causes | Check GC cause, old occupancy, object liveness |
| No GC log in file | Missing write permissions, wrong path, rotation, or flags not passed | Check `-Xlog:help`, output path, actual process command line |
| GC file overwritten | Output filename/rotation misconfigured | Use `%p`/`%t` and external retention |
| Beginning of log lost | Rotation capped filecount/filesize | Expand retention and gather all rotated files |
| `MaxGCPauseMillis=50` yet 80 ms pause | G1 pause goal is soft, not a hard guarantee | Inspect phases, CPU/OS load, heap sizing |
| No safepoint details shown | Only `gc` tag enabled | Add `safepoint` appropriately |
| ZGC logs fail G1 regex | Different wording, phases, and schema | Use collector-specific, version-aware parsing |
| Enabling trace in production adds overhead | Heavy log I/O | Bound time window and output, measure overhead, disable after |
| Changing many GC flags at once | No baseline attribution | Test one hypothesis at a time, record before/after |
| Computing p99 GC pause from 3 samples | Insufficient statistical sample | Widen window and align with workload |

## 15. Operational Safety

- **Restrict log read/write permissions:** paths, GC flags, heap layout, and process metadata can expose internal details.
- **Avoid unbounded logging:** use rotation plus external archiving/cleanup. `filecount/filesize` are targets, not filesystem quotas.
- **Watch logging overhead:** debug/trace generates heavy output and I/O, potentially perturbing the very latency you measure.
- **Include wall-clock + uptime:** aids cross-service correlation and in-process timing; keep timezones consistent.
- **Do not silence all JVM warnings:** avoid `-Xlog:disable` without explicit need and review.
- **Avoid hardcoded legacy GC flags:** use `-Xlog` on Java 11+, never basing new guides on Java 8's `PrintGCDetails`.
- **Update parsers when upgrading JDKs:** do not treat one JDK's log regex as a stable API contract.
- **Verify the active collector:** ZGC, G1, and Shenandoah use distinct phases and log vocabularies.
- **Do not switch collectors mid-incident** without checking memory/CPU/throughput; low latency is a systems problem.

## 16. Knowledge Self-Check

**Q1.** How do `-Xlog:gc` and `-Xlog:gc*` differ?  
**Answer:** `gc` matches the exact tag set, whereas `gc*` matches any tag set containing `gc` such as `gc,heap`; both default to `info` unless specified otherwise.

**Q2.** What is `gc+phases=debug` for?  
**Answer:** Inspecting detailed GC phases for that tag combination to explain a long pause, without turning every GC tag to debug.

**Q3.** Is `[0.047s]` wall-clock time?  
**Answer:** No, it is JVM uptime; wall-clock is printed when the `time` decorator is included.

**Q4.** Is `GC(0) Pause Young ...` under `[gc,start]` a separate pause from `[gc]` with the same GC ID?  
**Answer:** No. The start line and summary line describe the same operation.

**Q5.** Does `18M->2M(32M)` mean process RSS fell from 18 MiB to 2 MiB?  
**Answer:** No. It is used Java heap before/after GC and reported heap capacity.

**Q6.** Does `Concurrent Mark Cycle 120ms` mean the application was STW for 120 ms?  
**Answer:** No. Concurrent work runs alongside the application; extract actual Pause stages when computing STW.

**Q7.** Can `MaxGCPauseMillis` serve as a hard deadline for every G1 pause?  
**Answer:** No. G1 uses a soft pause-time goal and does not guarantee real-time deadlines.

**Q8.** Is `gc+cpu` showing `User=0.19s Real=0.01s` a corrupted log?  
**Answer:** No. `User` sums CPU time across multiple worker threads while `Real` is elapsed wall time; parallel workers can make total CPU exceed wall time.

**Q9.** Why is a parser that simply counts lines containing `GC(` wrong?  
**Answer:** One GC ID spans start, summary, heap, CPU, and phase detail lines; one ID produces many lines.

**Q10.** How do you save and rotate GC logs?  
**Answer:** Use `-Xlog:gc*:file=...:time,uptime,level,tags:filecount=N,filesize=20M`, create the directory beforehand, and enforce retention policies.

**Q11.** How do you inspect the logging config of a running JVM?  
**Answer:** `jcmd PID VM.log list`, and check exact options with `jcmd PID help VM.log`.

**Q12.** Why shouldn't you reuse a G1 parser unchanged for ZGC?  
**Answer:** Collectors differ in log vocabulary, phase names, and summary formats; verify against your exact runtime/version.

**Q13.** Can GC logs explain every request latency spike?  
**Answer:** No. Cross-check safepoints, CPU, thread scheduling, I/O, lock contention, and request tracing.

**Q14.** If logs show 100 quick Young GCs, does that prove a memory leak?  
**Answer:** No. It may simply reflect high allocation rate of short-lived objects; leaks require liveness/retained-heap evidence.

**Q15.** Why must you state the exact JDK version when reporting pause distributions?  
**Answer:** Collector behavior, log details, ergonomics, and formats change across JDKs/vendors; results only apply to the identified environment.

## 17. Summary

```text
JVM Unified Logging (Java 11+)
  -Xlog:<tags>[=level]:<output>:<decorators>:<output-options>
              |
              v
       [time][uptime][level][tags] GC(n) ...
              |
     +--------+----------+------------------+
     |                   |                  |
  Pause Young/Mixed    Concurrent ...    heap/cpu/phases/safepoint
     |                   |                  |
   STW summary       DO NOT treat as STW  Diagnostic context
     |                   |                  |
     +-------------------+------------------+
                         |
                         v
        Group by GC ID, filter proper pause summaries
                         |
                         v
           Count/max/p95/p99/total pause duration
                         |
                         v
      Correlate request tracing, heap, GC & system CPU
```

**Distilled principles:**

1. Start with **`-Xlog:gc*`** and **`safepoint`** when diagnosing latency.
2. Parse **decorators → GC ID → pause/cycle type → before/after heap → duration** accurately.
3. Count completed **pause summaries**, not every line containing a GC ID.
4. Never confuse **concurrent cycle duration** with **STW pause time**.
5. Use `gc+phases=debug` and `gc+cpu=info` to explain anomalous pauses.
6. Never turn `MaxGCPauseMillis` or one heap-reduction line into an SLA or leak claim.
7. Ensure logs have rotation, timestamps, sufficient coverage, and bounded overhead.
8. Always document collector/JDK and verify with application metrics.

The **`-Xlog` mechanism and this reasoning still apply today**. G1 specifics are presented accurately within Java 11+ scope, while other collectors must be interpreted from the logs and documentation of the **actual runtime**.

### Official and Still-Applicable References

- [Oracle Java SE 11 — java command: Enable Logging with JVM Unified Logging Framework](https://docs.oracle.com/en/java/javase/11/tools/java.html)
- [OpenJDK JEP 158 — Unified JVM Logging](https://openjdk.org/jeps/158)
- [OpenJDK JEP 271 — Unified GC Logging](https://openjdk.org/jeps/271)
- [Oracle Java SE 11 — G1 Garbage Collector: phases, STW and concurrent](https://docs.oracle.com/en/java/javase/11/gctuning/garbage-first-g1-garbage-collector3.html)
- [Oracle Java SE 11 — G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/11/gctuning/garbage-first-garbage-collector-tuning1.html)
- [Oracle Java SE 11 — jcmd: VM.log (list, what, output, decorators, rotate)](https://docs.oracle.com/en/java/javase/11/tools/jcmd.html)
- [Oracle Java SE 25 — java unified logging command still supported](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [Oracle Java SE 26 — G1 GC tuning and gc+cpu=info](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html)