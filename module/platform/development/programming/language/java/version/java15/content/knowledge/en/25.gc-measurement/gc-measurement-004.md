# Unified Logging with `-Xlog:gc` and Essential Tags — GC Measurement in Java 15

> **Objective:** Master HotSpot's **Unified JVM Logging** via the `-Xlog` option, especially `-Xlog:gc`, `-Xlog:gc*`, and tag combinations such as `gc+phases`, `gc+heap`, `gc+ergo`, `gc+ref`, and `safepoint`. Learn how to choose log levels, write to files, use decorators/rotation, build a test workload, read GC pauses and heap usage accurately, diagnose cases where expected information is missing, and inspect a running JVM with `jcmd VM.log`. This topic belongs to the **GC Measurement** group in **Java 15**, though all configurations prioritize knowledge **still applicable on modern HotSpot Java**. The full examples use Java 17+ and were compiled and run on OpenJDK 24 with G1.

## 1. Key Takeaways Before Starting

**Command selection by purpose:**

| Need | JVM configuration | What you get |
| --- | --- | --- |
| View basic GC activity | `-Xlog:gc` | GC messages at `info` level with the **exact tag set `gc`**, typically including GC ID, pause, before/after heap |
| View all tag sets containing `gc` | `-Xlog:gc*` | Adds logs such as `gc,heap`, `gc,phases`, `gc,start`... at `info` level |
| Investigate phases and memory | `-Xlog:gc*=info,gc+phases=debug,gc+heap=debug` | GC overview plus phase/heap details (if emitted by the collector) |
| View safepoints alongside GC | `-Xlog:gc*,safepoint*=info` | GC and safepoint messages at `info` level |
| Write diagnostic logs to file | `-Xlog:gc*:file=gc.log:time,uptime,level,tags:filecount=5,filesize=10M` | GC log with timestamps/tags and file rotation |
| Inspect which tags/decorators the JVM supports | `java -Xlog:help` | **JVM-exact** list and syntax |
| Modify logging on a live JVM | `jcmd <PID> VM.log ...` | View/change logging on a running JVM, if attach is permitted |

**Distinguishing the two most commonly confused commands:**

- `-Xlog:gc` **is not equivalent to** `-Xlog:gc*`. Without `*`, the logger selects only the **exact tag set `gc`**. With `*`, it selects **all tag sets containing `gc`**, including those combined with `heap`, `phases`, `start`, etc.
- `-Xlog:gc*=info` does not automatically print `debug`/`trace` details. The `*` expands **tag matching**, not **log level**. Specify the explicit level when finer detail is needed.

The most critical distinction in analysis: **GC event/cycle**, **Stop-The-World pause**, **concurrent phase**, **heap used/committed**, and **API request latency** are distinct concepts. Unified GC logging observes the collector, yet **does not replace application telemetry and profiling**.

## 2. Version Milestones: Unified Logging Exists Since JDK 9, Still Used in Java 15 and Today

**Unified JVM Logging** was introduced in **JEP 158 (JDK 9)**; **JEP 271 (JDK 9)** migrated GC logging into this framework. Therefore:

- Java 15 **is not when `-Xlog:gc` first appeared**. It was already the standard GC logging mechanism years before Java 15.
- Java 15 uses this unified mechanism for GC and many other JVM subsystems.
- Java 17, 21, 24, 25, and newer HotSpot releases still use `-Xlog` with selectors, outputs, levels, decorators, and file rotation.
- The **general syntax** is relatively stable, while **actual emitted tags, phases, collector names, and internal field meanings** may vary across JDK upgrades or collector changes.
- Legacy flags such as `-XX:+PrintGC`, `-XX:+PrintGCDetails`, `-Xloggc`, `-XX:+PrintGCDateStamps`... appeared in Java 8 guides and were replaced/deprecated/removed along the JVM roadmap. **Do not recommend them for new projects**.

Per the JDK 15 and JDK 25 `java` man pages, `-Xlog:gc` and `-Xlog:help` remain official and documented. **Do not confuse JVM `-Xlog` with `java.util.logging`, SLF4J, Logback, or Log4j**: they manage separate logging layers, even when organizations ship all logs to a central observability system.

### Is the GC Logger Independent of the Collector?

The `-Xlog` infrastructure is **shared across HotSpot**, yet its **content** depends on the collector:

| Collector | Logs of interest | Reading notes |
| --- | --- | --- |
| **G1** | `gc`, `gc+phases`, `gc+heap`, `gc+ergo`, `gc+age`, `gc+region`, `gc+humongous` | Phase names like "Evacuate Collection Set" are G1-specific |
| **ZGC** | `gc`, `gc+phases`, `gc+heap`, and tags supported by the JVM | Concurrent marking/relocation duration **is not a pause**; JDK 24+ ZGC uses generational mode |
| **Shenandoah** | `gc`, `gc+phases`, `gc+heap`, build-specific phases/tags | Concurrent mark/evac/update references; phase names and generational mode depend on JDK |
| **Parallel / Serial** | `gc`, `gc+heap`, `gc+phases` when emitted | Different GC model; do not apply ZGC/Shenandoah pause assumptions |

**There is no "universal GC line schema" sufficient to infer every field's meaning without knowing the collector and HotSpot version.** Production log parsers must verify compatibility with the exact JDK/GC configurations running in the system.

## 3. Syntax `-Xlog:what:output:decorators:output-options`

General syntax:

~~~text
-Xlog:<what>:<output>:<decorators>:<output-options>
~~~

Components **can be omitted** from right to left, or left empty between colons `:` to keep defaults for intermediate fields.

| Component | Meaning | Example |
| --- | --- | --- |
| `what` | Tag-selection(s) and level(s) | `gc*=info,gc+phases=debug` |
| `output` | Destination for messages | `stdout`, `stderr`, `file=gc.log` |
| `decorators` | Per-line prefix fields | `time,uptime,level,tags,pid` |
| `output-options` | Output options, especially for files | `filecount=5,filesize=10M` |

Example:

~~~bash
java -Xlog:gc*=info:file=gc.log:uptime,level,tags:filecount=5,filesize=10M MyApp
~~~

This is a **shell command**; `MyApp` is an application's actual class name, not a runnable Java example unless that class exists. To run immediately, use `GcLoggingDemo` in Section 10.

### When Omitting Components

- `-Xlog:gc`: selects tag set `gc` at default level `info`, default output `stdout`, default decorators `uptime,level,tags`.
- `-Xlog:gc*=info`: selects all tag sets containing `gc` at `info` level.
- `-Xlog:gc::uptime,tid`: empty output field between colons uses the default output while overriding decorators.
- `-Xlog:gc=debug:file=gc.txt:none`: writes exact tag set `gc` at debug level to file with **no decorators**.
- `-Xlog:help` is a **help command**, not a GC tag named `help`.

**Note:** Running `-Xlog` with no selector can emit huge volumes of logs across **every HotSpot subsystem**, not just GC. `-Xlog:disable` also disables default warning/error logging; it is **not a safe configuration to use merely to quiet GC noise**.

## 4. Tag Sets: Plus (`+`), Comma (`,`), and Wildcard (`*`) Differ

Each JVM message is tagged with **a set of tags**, for example:

~~~text
[gc]
[gc,start]
[gc,phases]
[gc,heap]
[gc,ergo,cset]
[safepoint]
~~~

**Tag selection** determines which messages are matched.

### `gc` — exact match

~~~bash
java -Xlog:gc MyApp
~~~

Selects lines with the **exact tag set `gc`** at `info` level. `[gc,heap]` or `[gc,phases]` lines are not selected by this selector.

### `gc*` — wildcard (at least these tags)

~~~bash
java -Xlog:gc*=info MyApp
~~~

Selects every tag set **containing the `gc` tag**, such as `[gc]`, `[gc,start]`, `[gc,heap]`, `[gc,phases,start]`. However, only messages at **info priority or higher** are emitted; it does not include `debug`/`trace`.

### `gc+phases` — AND combination, exact unless `*` is added

~~~bash
java -Xlog:gc+phases=debug MyApp
~~~

`+` means an event must **carry both tags**; it is not an addition operator for log levels. Without `*`, an **exact tag set match** is required. For example, `[gc,phases,start]` has a third tag and will not match this exact selector.

To match every tag set **containing both `gc` and `phases`**, even with additional tags:

~~~bash
java -Xlog:gc+phases*=debug MyApp
~~~

### Comma — multiple selectors (OR)

~~~bash
java -Xlog:gc*=info,safepoint*=info MyApp
~~~

Two selectors coexist: matches messages containing `gc` or containing `safepoint`. **Do not confuse** with `gc+safepoint` (which matches only messages carrying **both tags**).

Example published by Oracle:

~~~bash
java -Xlog:gc,safepoint MyApp
~~~

Selects only the **exact tag set `gc` or exact tag set `safepoint`** at info level. It **does not** select `[gc,safepoint]` messages because both selectors are exact. When comprehensive logging is needed, consider wildcards `gc*`/`safepoint*` as appropriate.

### Combining Selectors with Distinct Levels

~~~bash
java -Xlog:gc*=info,gc+phases=debug,gc+heap=debug MyApp
~~~

This configuration is **tested and verified** in Section 11. It captures the `gc*` overview at info level while adding **debug phases** and **debug heap** for the matching exact tag sets, without elevating all `gc*` tags to debug.

**Remember:** `*` is a wildcard on **tag sets**, not a regex/glob on message text; `+` means "co-present in one event"; `,` separates multiple selectors; `=debug` is a **level threshold**.

## 5. Log Levels: INFO Is Not DEBUG, DEBUG Is Not TRACE

Commonly supported levels:

| Level | Practical purpose |
| --- | --- |
| `off` | Disable selector/message group |
| `error` | More severe errors |
| `warning` | Warnings |
| `info` | Overview events, suitable as baseline |
| `debug` | Finer detail for analyzing GC/heap/phases |
| `trace` | Deepest detail; can produce very high volume |

On HotSpot JVM, selecting `=debug` logs messages matching the tags at **debug and all higher-priority levels** (info/warning/error). Selecting `=info` excludes messages emitted only at `debug` and `trace`.

**Never leave `-Xlog:gc*=trace` enabled indefinitely on a high-load application without checking disk and CPU cost.** Trace can generate massive logs and overhead, even skewing latency benchmarks. To locate bottlenecks, typically start with `gc*=info`, then enable `debug` narrowly on the relevant tag set.

### Log Config Changes Output Verbosity

| Config | Volume | Where to use? |
| --- | --- | --- |
| `-Xlog:gc` | Low | Quick baseline, stdout |
| `-Xlog:gc*=info` | Moderate | Also observe GC phases and heap tags at info |
| `-Xlog:gc+phases=debug` | Targeted detail | Phase timer analysis |
| `-Xlog:gc+heap=debug` | Heap detail | Capacity, regions, usage depending on collector |
| `-Xlog:gc*=debug` | Higher | Short-term diagnostics |
| `-Xlog:gc*=trace` | Can be massive | Deep debugging in controlled environments |

Words like "low/moderate/high" are **relative**, not byte guarantees; output depends on GC frequency, collector, heap, workload, and JDK.

## 6. Essential GC Tags and When to Enable Them

Run `java -Xlog:help` on your **running JDK** to see available tags. Not every tag emits events under every collector.

| Tag selection | When needed | What to avoid |
| --- | --- | --- |
| `gc` | Summary of cycles/pauses, chosen collector | Assuming it includes heap/phase details |
| `gc*` | All tag sets containing `gc` | Assuming `*` implies debug |
| `gc+phases=debug` | Step-by-step breakdown and timing of GC phases | Summing all durations as STW time |
| `gc+heap=debug` | Heap sizes, regions, capacity | Treating heap committed as process RSS |
| `gc+ergo*=debug` | GC ergonomic/heuristic decisions | Treating phase/tuning names as cross-collector standards |
| `gc+ref=debug` | Reference processing (weak/soft/phantom) | Confusing with normal Java object reference reads/writes |
| `gc+age=trace` | Object/survivor ages when emitted by the collector | Applying unconditionally to ZGC/Shenandoah |
| `gc+region=trace` | Region-level diagnostics (especially G1) | Enabling long-term without disk limits |
| `gc+humongous=debug` | G1 humongous allocations/regions | Misapplying to collectors without humongous regions |
| `gc+remset=debug` | G1 remembered-set diagnostics | Confusing remembered set with Java `Set` |
| `gc+metaspace=debug` | GC-related metadata/metaspace messages if emitted | Treating `-Xmx` as the metaspace limit |
| `safepoint=info` | JVM safepoint timings | Assuming every safepoint is caused by GC |
| `safepoint*=debug` | Finer safepoint details | Enabling indefinitely without checking overhead |

**Choose based on the question you need to answer:** If the question is **"Did p99 spike from GC pauses or allocation stalls?"**, use `-Xlog:gc*,safepoint*=info` and application latency metrics, then inspect collector-specific tags. If the question is **"Which G1 step consumed 80% of the pause?"**, add `gc+phases=debug`. If the question is **"Why did G1 choose this collection set?"**, you may need `gc+ergo*=debug` or collector-specific tags listed by `-Xlog:help`.

**Do not infer from an absence of `[gc,ref]` lines that Java never used `WeakReference`.** Log level, heap pressure, GC algorithms, and emission conditions all affect output.

## 7. Purposeful Presets: From Minimal to Deep Analysis

### Preset A — Basic GC View on Console

~~~bash
java -Xlog:gc -jar application.jar
~~~

Equivalent in tag+level selection to:

~~~bash
java -Xlog:gc=info:stdout:uptime,level,tags -jar application.jar
~~~

Logs go to **stdout**, where your application may also write stdout/stderr. If you need to parse GC separately and preserve application logs, route GC logging to its own file.

### Preset B — Log All GC Tag Sets at INFO

~~~bash
java -Xlog:gc*=info:file=gc.log:time,uptime,level,tags -jar application.jar
~~~

Appropriate when you want more than GC summaries without dense debug noise. These remain JVM GC logs and do not replace allocation profiling or end-to-end traces.

### Preset C — Analyze GC Phases and Heap with Safepoints

~~~bash
java -Xlog:gc*=info,gc+phases=debug,gc+heap=debug,safepoint=info:file=gc-detailed.log:time,uptime,level,tags:filecount=3,filesize=10M -jar application.jar
~~~

These **tag selectors and levels** were verified on JDK 24/G1 in Section 11. `filecount=3,filesize=10M` is an example for testing/diagnostics; size production storage according to actual log volume.

### Preset D — Inspect References/Heap/Ergonomics During Investigation

~~~bash
java -Xlog:gc*=info,gc+ref=debug,gc+heap=debug,gc+ergo*=debug:file=gc-diagnostics.log:uptime,level,tags:filecount=5,filesize=20M -jar application.jar
~~~

If the collector/JDK does not emit those exact tag sets at that level, those sections may be empty. **Do not treat tag selection as merely a "sensitivity knob"; it must match actual emitted event tags.**

### Preset E — Safepoint Diagnostics Only

~~~bash
java -Xlog:safepoint*=info:file=safepoints.log:time,uptime,level,tags -jar application.jar
~~~

Lets you inspect safepoint timings independently of GC logs. When investigating a p99 spike, compare timestamps on the **same timeline** with application tracing/metrics and GC events.

### Preset F — Short-Term Local Debugging

~~~bash
java -Xlog:gc*=debug:file=gc-debug.log:uptime,level,tags:filecount=2,filesize=10M -jar application.jar
~~~

If you need `trace` for deep inspection, enable it only in a time-bounded measurement environment with explicit file rotation. Excessive verbosity affects **I/O, CPU, disk, and potentially the behavior of the workload being measured**.

## 8. Outputs and Decorators: Making Logs Correlatable with Real Time

Output options:

- `stdout`: convenient for local/container logging.
- `stderr`: separate from application stdout; may still be collected by system log shippers.
- `file=gc.log`: dedicated file, easy to rotate and parse.

Useful decorators:

| Decorator | Meaning | Example |
| --- | --- | --- |
| `time` | ISO-8601 date/time with timezone | `[2026-11-08T09:46:40.575+0700]` |
| `utctime` | UTC time | Compare logs across services/timezones |
| `uptime` | Elapsed JVM runtime at event | `[0.044s]` |
| `uptimemillis` | Uptime in milliseconds | Convenient for relative arithmetic |
| `pid` | Process ID | Distinguish multiple JVM instances |
| `tid` | JVM thread ID | Debug multithreading/event threads |
| `level` | Log level | `[info]`, `[debug]` |
| `tags` | Tag set | `[gc,phases]` |
| `none` | Omit decorators | Use only when raw messages are truly needed |

Example with full context:

~~~bash
java -Xlog:gc*=info:file=gc-%p-%t.log:time,uptime,pid,level,tags:filecount=5,filesize=10M -jar application.jar
~~~

`%p` and `%t` in the **filename** are expanded by the JVM to PID and startup timestamp, reducing the risk of **multiple instances overwriting the same log basename**. Check log directory, write permissions, retention, and bounded volumes in containers. If paths contain spaces, quote the **entire `-Xlog:...` option** appropriately in the shell.

**Correlation note:** `uptime` compares events **within the same JVM lifetime**, whereas `time` or `utctime` aligns with application logs, tracing, and external services. When using wall time, account for clocks, NTP, and telemetry timestamps. Decorators are strictly **log-line metadata** and do not modify the Java heap or GC scheduling.

## 9. File Rotation and Log Size Limits

Unified logging supports:

~~~text
filecount=<number_of_rotated_files>,filesize=<size_threshold>
~~~

Example:

~~~bash
java -Xlog:gc*=info:file=gc.log:uptime,level,tags:filecount=5,filesize=10M -jar application.jar
~~~

Per `java -Xlog:help`, `filesize` accepts `K`, `M`, or `G` suffixes. File rotation is based on **written log size**, not "GC cycles" or heap size.

### Tested Command with Very Small Limits

~~~bash
java -XX:+UseG1GC -Xms32m -Xmx64m -Xlog:gc*=debug:file=gc-rotate.log:uptime,level,tags:filecount=2,filesize=10K GcRotationDemo
~~~

In an experiment using `GcRotationDemo` from Section 12, stdout was:

~~~text
completed=true
~~~

And observed files:

~~~text
gc-rotate.log     284 bytes
gc-rotate.log.0 10399 bytes
gc-rotate.log.1 10463 bytes
~~~

**Explanation:** There is one **active file** `gc-rotate.log` and two rotated files (`filecount=2`); the `10K` target size is approximate, not strictly 10,240 bytes per file. These figures come from **one run** and vary with version and workload.

**Notes:**

- `filecount=0` disables rotation and can overwrite existing logs with the same name.
- If path/filename collides across instances, logs can be overwritten or interleaved/corrupted. Use `%p`/`%t` or separate directories.
- Internal JVM log rotation **does not replace storage retention policies**, centralized shipping, and quota/cleanup when spawning multiple processes.
- Do not enable `gc*=trace` with tiny file limits: you can **lose the exact incident window** because files rotate too fast.
- `filecount`/`filesize` govern **JVM log files**, not collection sets, young generation, `-Xmx`, or how G1 reclaims garbage.

## 10. Complete Java 17+ Program: Generating Observable GC

Create **`GcLoggingDemo.java`**. To produce easily observable logs in the lab, the program allocates 16 KiB arrays 60,000 times, keeping only a small subset in a static array. The rest become unreachable once temporary references go out of scope.

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public final class GcLoggingDemo {
    private static final byte[][] retained = new byte[96][];
    private static volatile long checksum;

    public static void main(String[] args) {
        final int allocations = 60_000;
        for (int i = 0; i < allocations; i++) {
            byte[] data = new byte[16 * 1024];
            data[0] = (byte) i;
            data[data.length - 1] = (byte) (i >>> 8);
            if ((i % 8) == 0) {
                retained[(i / 8) % retained.length] = data;
            }
            checksum += (data[0] & 0xff)
                    + (data[data.length - 1] & 0xff);
        }

        int reachable = 0;
        for (byte[] bytes : retained) {
            if (bytes != null) {
                reachable++;
            }
        }

        boolean gcCountPositive = false;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long count = bean.getCollectionCount();
            if (count > 0) {
                gcCountPositive = true;
            }
        }

        System.out.println("allocations=" + allocations);
        System.out.println("retained=" + reachable);
        System.out.println("checksumPositive=" + (checksum > 0));
        System.out.println("gcCountPositive=" + gcCountPositive);
    }
}
~~~

### Why Does This Code Produce GC Logs?

- 60,000 allocations of 16 KiB arrays generate nearly 1 GiB of total requested allocation throughput, even though heap is capped at 64 MiB and not all arrays are held at once.
- At most 96 slots in `retained` remain reachable at the end. Overwritten or loop-local arrays become garbage.
- `checksum` ensures the program reads the allocated array contents, reducing the chance of dead-code elimination.
- `GarbageCollectorMXBean.getCollectionCount()` verifies GC occurred in the test environment. Counts **can be `-1`** if unsupported by a bean; the program checks `>0`.
- `GcLoggingDemo` never calls `System.gc()`; GC happens naturally from heap pressure and collector decisions, suited for realistic observation.

**Do not over-extrapolate:** a fixed loop count does not guarantee every JVM/provider produces exactly 37 GC log lines. Different JVMs may have different cycle counts, capacities, or compiler/GC heuristics. The number `96` comes from array sizing, not a verification of how many objects GC compacted.

### Compile

~~~bash
javac --release 17 -encoding UTF-8 GcLoggingDemo.java
~~~

Runs on Java 17+ (when the JVM supports those standard APIs). `--release 17` is only the **compile target**; `-Xlog` and the collector are chosen at **runtime** via `java`.

### Run with `-Xlog:gc` (basic)

~~~bash
java -XX:+UseG1GC -Xms32m -Xmx64m -Xlog:gc=info:file=gc-basic.log:uptime,level,tags GcLoggingDemo
~~~

### Run with `-Xlog:gc*=info` (multiple tag sets)

~~~bash
java -XX:+UseG1GC -Xms32m -Xmx64m -Xlog:gc*=info:file=gc-all.log:uptime,level,tags GcLoggingDemo
~~~

### Run with phases+heap DEBUG and safepoint INFO

~~~bash
java -XX:+UseG1GC -Xms32m -Xmx64m -Xlog:gc*=info,gc+phases=debug,gc+heap=debug,safepoint=info:file=gc-detailed.log:time,uptime,level,tags:filecount=3,filesize=1M GcLoggingDemo
~~~

**These commands were run and verified on OpenJDK/Zulu 24.0.2.** `-XX:+UseG1GC` explicitly selects G1 for clear log comparison. It is a **lab configuration**, not a statement that production must always pick G1. The small `-Xmx64m` heap triggers frequent GCs quickly, **not a sizing recommendation for real services**.

### Verified Stdout Across All Three Runs

~~~text
allocations=60000
retained=96
checksumPositive=true
gcCountPositive=true
~~~

This is **application** output, not the GC log file. Because `file=...` was configured, JVM logs go to their respective files and do not interleave with stdout in this experiment.

## 11. Empirical Log Comparison: Exact Tag vs. Wildcard vs. Debug

With the **same source code**, collector, and heap sizing, under three log configurations, observed results were:

| File | Primary tag/level setting | Total lines in run | What was observed |
| --- | --- | ---: | --- |
| `gc-basic.log` | `gc=info` | **37** | GC summaries with `[gc]`; no debug phases/heap |
| `gc-all.log` | `gc*=info` | **548** | Adds `[gc,start]`, `[gc,phases]`, and combined tags |
| `gc-detailed.log` | `gc*=info,gc+phases=debug,gc+heap=debug,safepoint=info` | **4,591** | Includes phase/heap debug and safepoints |

**Tag grep/count results in `gc-detailed.log` from that run:**

~~~text
[debug][gc,phases...] : 3560 lines
[debug][gc,heap...]   :  401 lines
[safepoint...]        :   40 lines
~~~

These counts were obtained by **tag/level filtering and line counting**, not "there were 3,560 GC cycles". **One GC ID can appear across many lines** (start, phases, heap, summary); line counts grow rapidly when debug is enabled.

### Real Sample Lines from the Test Run

`gc-basic.log`:

~~~text
[0.007s][info][gc] Using G1
[0.044s][info][gc] GC(0) Pause Young (Normal) (G1 Evacuation Pause) 18M->3M(34M) 0.899ms
~~~

`gc-all.log`:

~~~text
[0.008s][info][gc     ] Using G1
[0.030s][info][gc,start    ] GC(0) Pause Young (Normal) (G1 Evacuation Pause)
[0.030s][info][gc,phases   ] GC(0)   Pre Evacuate Collection Set: 0.04ms
[0.030s][info][gc,phases   ] GC(0)   Evacuate Collection Set: 0.43ms
[0.030s][info][gc,phases   ] GC(0)   Post Evacuate Collection Set: 0.07ms
~~~

`gc-detailed.log` additionally includes `[debug][gc,phases]` and `[debug][gc,heap]` lines, as well as `[info][safepoint]`. `time` timestamps reflect execution time and naturally differ on each run.

### Explaining a GC Summary Line

~~~text
GC(0) Pause Young (Normal) (G1 Evacuation Pause) 18M->3M(34M) 0.899ms
~~~

- `GC(0)`: event/cycle ID assigned by HotSpot to correlate lines belonging to the same GC.
- `Pause Young`: a G1 young collection pause; this is a recorded **stop-the-world pause** of the collector.
- `(Normal)`: G1 pause sub-classification; not an application "error/normal" status.
- `(G1 Evacuation Pause)`: G1 is evacuating live objects from the collection set during the pause.
- `18M->3M(34M)`: heap used **before → after GC**, plus heap capacity/committed in event context, using HotSpot display units.
- `0.899ms`: **GC pause duration of this event**, not total request latency and not time spent waiting on network or locks.

**Do not subtract 18M−3M to claim the JVM immediately returned 15 MB of physical RAM to the OS.** Reclaimed heap space can remain inside the Java heap for reuse, while committed memory and process RSS are distinct metrics.

### Multiple `GC(0)` Lines Can Belong to One Event

~~~text
GC(0) Pause Young ...
GC(0) Pre Evacuate Collection Set ...
GC(0) Evacuate Collection Set ...
GC(0) Post Evacuate Collection Set ...
GC(0) ... summary ...
~~~

These are not 5 separate GC cycles. Counting 5 occurrences of `GC(0)` and saying "GC ran 5 times" is wrong. If building a log parser, group by **GC ID, event type, and collector-specific phase semantics**, never naively count lines containing `GC(`.

## 12. Auxiliary Java Program to Test Log Rotation

To observe rotation locally, create **`GcRotationDemo.java`**:

~~~java
public class GcRotationDemo {
    private static final byte[][] roots = new byte[32][];

    public static void main(String[] args) {
        long sum = 0;
        for (int i = 0; i < 25_000; i++) {
            byte[] b = new byte[16 * 1024];
            b[0] = (byte) i;
            roots[i % roots.length] = b;
            sum += b[0];
        }
        System.out.println("completed=" + (sum != 0));
    }
}
~~~

Commands:

~~~bash
javac --release 17 -encoding UTF-8 GcRotationDemo.java
java -XX:+UseG1GC -Xms32m -Xmx64m -Xlog:gc*=debug:file=gc-rotate.log:uptime,level,tags:filecount=2,filesize=10K GcRotationDemo
~~~

**Empirical stdout:**

~~~text
completed=true
~~~

After the program finishes, the working directory contains the active file and potentially rotated files depending on log volume. In the verified run, `gc-rotate.log`, `gc-rotate.log.0`, and `gc-rotate.log.1` were all present, matching `filecount=2`.

**Do not copy `filesize=10K` into production.** It is deliberately tiny to demonstrate rotation and would overwrite log history rapidly under heavy GC activity.

## 13. Quick Ways to Filter and Inspect Logs

### PowerShell on Windows

~~~powershell
Select-String -Path .\gc-basic.log -Pattern 'Using G1','Pause '
Select-String -Path .\gc-all.log -Pattern '\[gc,phases','\[gc,heap'
Select-String -Path .\gc-detailed.log -Pattern '\[debug\]\[gc,phases','\[debug\]\[gc,heap'
Select-String -Path .\gc-detailed.log -Pattern '\[safepoint'
~~~

`Select-String` reads the generated files without modifying them. `\` is a **regular expression** escape in `-Pattern`, not a Java String escape. Use `Select-String -SimpleMatch` for literal substring matching without regex metacharacters.

Counting lines:

~~~powershell
(Get-Content .\gc-basic.log | Measure-Object -Line).Lines
(Get-Content .\gc-all.log | Measure-Object -Line).Lines
(Get-Content .\gc-detailed.log | Measure-Object -Line).Lines
~~~

**Caution:** reading entire multi-GB files with `Get-Content` can consume large RAM. For large logs, streaming, centralized collectors/filters, or dedicated analyzers are more appropriate. Never run unbounded `Get-Content` across full rotation history in production.

### Linux/macOS

~~~bash
grep -E 'Using G1|Pause ' gc-basic.log
grep -E '\[gc,(phases|heap)' gc-all.log
grep -E '\[debug\]\[gc,(phases|heap)' gc-detailed.log
grep 'safepoint' gc-detailed.log
wc -l gc-basic.log gc-all.log gc-detailed.log
~~~

**Do not rely on plain `grep` as an exact GC pause histogram tool** when logs contain concurrent phases, multiple event types, and collector-specific formats. It is great for quick checks ("were the expected tags emitted?"), after which you should use a GC analyzer compatible with modern JVMs to compute percentile/pause distributions.

## 14. Reading Logs Accurately Across G1, ZGC, and Shenandoah

### G1: Young Evacuation Pause Is an STW Event

In G1, `Pause Young`/`Pause Full` lines typically reflect GC pauses, and `gc+phases=debug` shows sub-steps of the pause such as `Evacuate Collection Set`. Use these to find which phase dominates GC pause time.

**Do not sum every phase duration blindly when they stand in a parent/child relationship**, as that double-counts. Use the total event duration and phase hierarchy properly, checking whether sub-phases overlap or nest.

### ZGC/Shenandoah: Concurrent Phases Do Not Equal Pauses

You may encounter:

~~~text
GC(7) Concurrent Mark 12.5ms
GC(7) Pause Mark Start 0.03ms
GC(7) Concurrent Relocate 2.1ms
~~~

These three lines are **only format/meaning illustrations, not empirical stdout**. `Concurrent Mark 12.5ms` can execute **while the application continues running**, whereas `Pause Mark Start 0.03ms` is a brief stop-the-world pause. **Do not** report "GC stalled the service for 14.63ms" by adding the two concurrent durations to the pause.

With generational collectors, young/old and mark/relocation lines may differ from G1's layout. Analysts must know the exact collector and runtime mode selected.

### Safepoints Are Not Synonymous with GC

JVM safepoints are coordination points between the VM and Java threads, used for GC **or other JVM operations**. `safepoint=info` reports coordination events and timings, helping identify intervals when application threads stopped, yet not all safepoints belong in GC collection counts.

**To explain "the application froze for 50ms"**, compare GC pauses against safepoint durations, application traces, and scheduling/contention/CPU, not just a single GC summary line.

## 15. Pinpointing Why Expected GC Logs Are Missing

**Case A — `-Xlog:gc` does not print `[gc,phases]`.** By design: exact tag set `gc` does not match `gc+phases`. Use `-Xlog:gc*` or `gc+phases=debug`.

**Case B — `-Xlog:gc*` shows phases without enough detail.** `*` only widens tag selection; `debug`/`trace` requires specifying the corresponding level.

**Case C — `-Xlog:gc+heap=debug` produces almost nothing.** The collector may not emit that exact tag set at debug, or messages may use a tag set with additional tags. Check `java -Xlog:help` and test `gc+heap*=debug` if superset tag sets are needed.

**Case D — Logging is enabled, yet no GC pauses appear.** Workload is tiny, live set is small, heap is spacious, or no GC was needed before exit. **Do not assume logging is broken** when no GC events appear. Use a controlled test workload (Section 10) or observe a real service.

**Case E — Output is not where expected.** With `file=gc.log`, relative paths resolve **relative to the JVM process working directory**, not necessarily the source/JAR directory. In containers, verify the working directory and writable volume.

**Case F — `-Xlog:gc` was set, yet collector names differ from documentation.** `-Xlog` does not select the GC; HotSpot/version/flags decide the collector. Use `java -XX:+PrintFlagsFinal -version` or appropriate JVM logs to verify the real collector rather than assuming G1 from an example.

**Case G — Log file is overwritten on restart.** Check basename, `filecount`/`filesize`, and `%p`/`%t`. When multiple JVMs share a file, rotation cannot substitute for per-process isolation.

**Case H — GC logs exist, yet API p99 is still bad.** May be due to allocation stalls, network latency, application locks, CPU saturation, disk, or non-GC JVM safepoints. Combine multiple metrics.

**Case I — `gc+ref=debug` has no lines for `WeakReference`.** Reference processing logs depend on GC phases and actual references processed, not whether the code contains `WeakReference`.

**Case J — New collector breaks the log parser.** GC log messages/tags are **diagnostics**, not a stable data API guaranteed to preserve every field. Update parsers for the target JDK/collector or use compatible tooling.

## 16. Changing Logging on a Live JVM: `jcmd VM.log`

In HotSpot, `jcmd` provides the **`VM.log` diagnostic command** to list and modify Unified Logging configuration on a **running** JVM. Useful in production for brief investigations without restarting.

On the **same host**, with appropriate attach permissions:

~~~bash
jcmd <PID> VM.log list
~~~

The line above is an **example command**; replace `<PID>` with the **actual PID** of a process you manage. Do not type angle brackets in the shell.

Example adding/changing output on a live JVM via `VM.log`:

~~~bash
jcmd 12345 VM.log output=file=gc-live.log what=gc*=info decorators=uptime,level,tags output_options=filecount=3,filesize=5M
~~~

`12345` is an **example PID**, not an actual PID tested here. `output` sets the destination, `what` selects tags/levels, `decorators` selects line metadata, and `output_options` configures rotation. Afterward:

~~~bash
jcmd 12345 VM.log list
~~~

to confirm the JVM applied the configuration. Run `jcmd 12345 help VM.log` on different runtimes/versions for exact accepted arguments.

**Operational limits:** `jcmd` requires attach permissions, typically same host and matching effective user/group; it may be denied by JVM/container/security policies. **Never attach to someone else's JVM or read private application data.** Raising log verbosity can immediately increase output and overhead; plan start times, stop times, and retention carefully.

**Do not confuse `jcmd VM.log` with `System.setProperty("logging.level.gc",...)` or Logback dynamic reconfiguration.** `VM.log` configures **JVM Unified Logging**; Java application loggers are a separate subsystem.

## 17. Which Java 8 Flags/Logging Styles Should Not Carry Over to New Systems?

On modern JVMs, prefer:

~~~bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar application.jar
~~~

Instead of following tutorials using:

~~~text
-XX:+PrintGC
-XX:+PrintGCDetails
-XX:+PrintGCTimeStamps
-XX:+PrintGCDateStamps
-Xloggc:gc.log
-XX:+UseGCLogFileRotation
-XX:NumberOfGCLogFiles=...
-XX:GCLogFileSize=...
~~~

These are **historical flag examples, not recommended commands**. They belonged to the legacy logging system and were deprecated/removed or temporarily mapped in some JDKs. The unified replacement is `-Xlog`. **You do not need `-XX:+UnlockExperimentalVMOptions` to use `-Xlog:gc`.**

**Especially for Java 15:** Do not force learners to "use Java 8 GC flags because the lesson says Java 15." What remains valid in modern Java is `-Xlog`, tag sets, levels, and output controls; what is obsolete is managing GC logging via legacy flags.

## 18. Logs Do Not Replace JFR, JMX, and Service Metrics

### What Does GC Logging Answer?

- Which collector is the JVM using (when collector selection is logged)?
- When do GC cycles occur?
- How long do pause events last?
- How do heap usage/capacity change around a collection?
- Which phases/heuristics take time?
- Are there Full GCs, allocation stalls, or safepoint events needing investigation?

### What GC Logs Alone Cannot Fully Answer

- Which user or request route was slow?
- What was the service's p99 in each time window?
- Was CPU saturated by GC threads or application code?
- Did network timeouts, DB locking, or disk I/O contribute?
- Which exact Java method/class is the allocation hotspot?
- Did container RSS exceed its limit due to native memory, direct buffers, or thread stacks?

**Recommended complements:**

- **JFR (Java Flight Recorder):** profiles allocations, thread states, GC/safepoints, and CPU (per enabled events and JDK).
- **JMX/`ManagementFactory`:** GC bean collection counts/times, heap/non-heap memory usage; understand each bean's semantics when multiple GC beans exist.
- **Service metrics:** latency p50/p95/p99, throughput, CPU, allocation rate, errors.
- **Tracing:** correlating request-level latency with GC event timestamps.

Example reading GC collection counts from JMX in code:

~~~java
for (GarbageCollectorMXBean bean :
        ManagementFactory.getGarbageCollectorMXBeans()) {
    System.out.println(
            bean.getName() + ": " + bean.getCollectionCount());
}
~~~

This is **code placed inside a method** with `import java.lang.management.*`; output is not fixed because GC bean names/counts depend on collector, JVM, and program activity.

**Do not blindly sum `getCollectionTime()` across all beans** when a collector exposes beans representing both cycles and pauses. Read your runtime's semantics and verify against GC logs.

## 19. Operational Practices: Log at the Right Level Without Skewing Measurements

### Production Baseline

A reasonably practical file-output configuration:

~~~bash
java -Xlog:gc*:file=gc-%p-%t.log:time,uptime,level,tags:filecount=5,filesize=10M -jar application.jar
~~~

This is a **starting example**, not a mandatory policy. Account for volume/disk quotas, instance counts, rotation, and centralized log shipping. Workloads with very high GC frequency will log more than expected, requiring higher quotas or reduced verbosity.

### During a Spike

- Confirm the slow-request event via application metrics.
- Align wall-clock timestamps with GC logs and safepoint logs.
- Identify which GC pauses overlapped the spike; distinguish `Concurrent` from `Pause`.
- Enable `gc+phases=debug` or `gc+heap=debug` **for a bounded period**.
- Check memory headroom, allocation rate, CPU, and any Full GCs/stalls.
- If still insufficient, use JFR/heap analysis or application profiling.
- Afterward, revert logging to normal levels rather than leaving debug/trace on indefinitely.

### During Benchmarks

Use the exact same GC logging configuration across compared runs so **unequal logging overhead does not skew results**. When comparing G1 against ZGC/Shenandoah, never draw conclusions from log line counts alone: collectors use different tags and phases. Compare meaningful metrics **such as GC pause distributions, latency percentiles, throughput, and memory** under consistent hardware/JDK/workload conditions.

## 20. Common Mistakes and Misconceptions

1. **"`-Xlog:gc` prints every line containing `gc`."** False: exact tag set `gc`, not substring matching on messages.
2. **"`-Xlog:gc*` means TRACE is enabled."** False: expands tag matching; default level remains `info`.
3. **"`gc+phases` is an OR."** False: `+` requires both tags simultaneously; `,` creates multiple selectors.
4. **"`-Xlog:gc,safepoint` includes every combination containing either."** False without wildcards; it misses tag sets with additional tags.
5. **"Having one debug selector puts all GC messages at debug."** False: selectors and levels apply per matching tag set.
6. **"`-Xlog:gc*=info` always prints debug phase timers."** False: requires `gc+phases=debug` or an equivalent selector/level.
7. **"`gc+heap=debug` always prints the exact same fields."** False: depends on collector, runtime, and actual tag sets.
8. **"GC line count equals GC count."** False: one GC produces multiple phase/heap/summary lines.
9. **"`GC(0)` is a memory address or thread ID."** False: it is a GC event/cycle ID for correlation.
10. **"`18M->3M(34M)` means 15M was returned to the OS."** False: Java heap reclamation differs from heap commitment and process RSS.
11. **"`Pause ... 0.9ms` is the latency of the whole HTTP request."** False: it is the GC log pause duration, excluding I/O and application delays.
12. **"`Concurrent Mark 20ms` is a 20ms STW pause."** False: concurrent phases run alongside the application.
13. **"Every safepoint is a GC."** False: the JVM has many non-GC safepoint reasons.
14. **"Enabling `-Xlog` selects G1."** False: logging is independent of GC selection; the example used G1 solely for concrete output.
15. **"Running a short program with no GC output means `-Xlog` is broken."** False: no collection may have occurred.
16. **"`filecount=5` means 5 files total including the active file."** False: per modern help, there can be **active file + 5 rotated**.
17. **"`filesize=10M` guarantees each file is exactly 10,000,000 bytes."** False: approximate rotation target and suffix unit per JVM help.
18. **"`file=gc.log` always writes next to the JAR."** False: relative paths resolve against the process working directory.
19. **"All JVM instances can share the same filename."** Risks overwriting/collisions; use `%p`/`%t` or separate paths.
20. **"`-Xlog:gc*=trace` is free."** False: excessive logging impacts CPU/I/O/disk and benchmark results.
21. **"`-XX:+PrintGCDetails` is the best config for Java 25."** False: use Unified Logging `-Xlog`.
22. **"JMX GC bean names/counts always match one example."** False: collector-specific and version-specific.
23. **"GC logs prove there is no memory leak."** False: long-term live-set growth can still happen from reachable references.
24. **"`-Xmx` is all RAM/RSS used by the JVM."** False: native memory, thread stacks, metaspace, and direct memory remain outside it.
25. **"`jcmd VM.log` can switch the running GC algorithm."** False: it adjusts logging, not the GC collector or memory model.
26. **"Parsing logs does not require knowing Java vendor/GC."** False: formats, tags, phases, and detail levels differ.
27. **"The last rotated file holds the entire history."** False: rotation overwrites older segments; use proper retention/shipping.
28. **"GC logs replace service p99 metrics."** False: they capture only one potential source of latency.
29. **"Use `-Xlog:disable` to turn off only GC."** False: it disables all logging framework config including default warnings/errors; specify targeted selectors instead.
30. **"`java -Xlog:help` on a laptop accurately describes tags on a different production JVM."** False: inspect help on the **exact deployed JVM version/build**.

## 21. QA Checklist for GC Logging Configuration

| Verification item | Target criteria |
| --- | --- |
| Exact runtime version? | Record `java -version` and VM vendor/build |
| Using current logging flags? | `-Xlog` instead of legacy PrintGC flags |
| Tag selectors understood? | Distinguish `gc`, `gc*`, `gc+phases`, and `gc+phases*` |
| Appropriate log level? | Info baseline; debug/trace bounded when needed |
| Correct output target? | stdout/stderr/file; verify working directory |
| Enough decorators to correlate? | `time/uptime/level/tags`; PID when multi-process |
| Rotation matches retention? | `filecount`/`filesize` and log shipping system |
| Does the JVM emit that tag? | `java -Xlog:help`; verify empirically after run |
| Collector identified? | G1/ZGC/Shenandoah/Parallel per runtime flags |
| Know which lines are pauses? | Read `Pause` accurately without mixing `Concurrent` |
| Version-aware parser? | Recognizes collector, GC ID, tag sets, and phase semantics |
| Application latency measured? | Have p95/p99 and timestamp-aligned tracing |
| Heap and allocation stalls observed? | Sufficient heap sizing/CPU/alloc metrics to explain causes |
| Logging overhead measured? | Avoid unequal heavy debug/trace across benchmarked runs |
| Results reproducible? | Same JDK/build, workload, GC, flags, and environment |

## 22. Practice Exercises and Pass Criteria

**Exercise 1 — Accurate timeline.** Explain which JDK introduced Unified JVM Logging and Unified GC Logging, and Java 15's role. **Pass** when identifying JEP 158/JEP 271 from JDK 9 and Java 15's continued support for `-Xlog:gc`.

**Exercise 2 — Exact vs. wildcard.** Run `-Xlog:gc` and `-Xlog:gc*` on the same workload. **Pass** when `gc*` captures `gc,phases`/`gc,heap` tags omitted by `gc`.

**Exercise 3 — Separating selectors.** Distinguish `gc+phases=debug` from `gc+phases*=debug`. **Pass** when explaining exact tag-set matching vs. superset matching.

**Exercise 4 — Levels.** Configure `gc*=info` and add `gc+phases=debug`. **Pass** when seeing phase debug lines without enabling debug across all GC tags.

**Exercise 5 — Safepoints.** Add `safepoint=info` or `safepoint*=info`. **Pass** when not folding safepoint counts into GC counts and recognizing non-GC safepoints.

**Exercise 6 — Matching tags to issues.** From the table in Section 6, propose tags for three issues: slow GC phases, post-GC heap not dropping, and G1 humongous allocations. **Pass** when choosing targeted tags without enabling `all=trace`.

**Exercise 7 — Running `GcLoggingDemo`.** Compile with `--release 17`, run G1 with 64 MiB max heap. **Pass** when observing 60,000 allocations, 96 retained slots, and collector activity without asserting a fixed GC cycle count.

**Exercise 8 — Reading a summary.** Explain `18M->3M(34M) 0.899ms`. **Pass** when distinguishing before/after used, capacity, and pause duration without confusing them with OS RSS or end-to-end latency.

**Exercise 9 — Never count GCs by line count.** One cycle has 7 phase lines and 1 summary line. **Pass** when grouping by GC ID and distinguishing events/phases before counting cycles.

**Exercise 10 — Rotation.** Run `GcRotationDemo` with `filecount=2,filesize=10K`. **Pass** when seeing active + rotated files and understanding `filecount` specifies rotated files with approximate sizes.

**Exercise 11 — Time correlation.** Enable `time,uptime,pid,level,tags` and compare a request p99 spike window against GC events. **Pass** when aligning timestamps from the same JVM and not treating concurrent time as pause time.

**Exercise 12 — Live reconfiguration.** On a JVM you manage, run `jcmd <PID> VM.log list` and then test enabling appropriate logging per `help VM.log`. **Pass** when confirming live config changed without restart and stating attach permission requirements.

**Exercise 13 — Collector-specific logs.** Run `GcLoggingDemo` under G1 and a runtime-supported concurrent collector. **Pass** when noticing different phase names/tags and not forcing G1 patterns onto the other collector.

**Exercise 14 — Benchmark overhead.** Compare a workload with `gc*=info` vs. `gc*=debug` under identical runtime/heap/GC. **Pass** when measuring duration, CPU, log size, and p99 instead of assuming logging is free.

**Exercise 15 — JVM in a container.** Run an app with `file=gc.log` and multiple instances. **Pass** when verifying working directory, file permissions, memory/disk quotas, PID/time tokens, and retention.

**Exercise 16 — Log retention limits.** A rotated file lost older events needed for investigation. **Pass** when recognizing rotation does not replace centralized retention and adjusting output/retention accordingly.

**Exercise 17 — Missing data symptoms.** `-Xlog:gc+ref=debug` emits no lines. **Pass** when checking tag support, exact/wildcard selectors, levels, and actual GC events instead of assuming "the JDK is broken".

**Exercise 18 — Diagnostic discrimination.** A service has 1ms max GC pauses yet 100ms p99. **Pass** when investigating allocation stalls, CPU, locks, I/O, safepoints, and tracing rather than blaming all latency on GC.

## 23. Official and Valuable References

- [JEP 158 — Unified JVM Logging](https://openjdk.org/jeps/158): unified JVM logging architecture.
- [JEP 271 — Unified GC Logging](https://openjdk.org/jeps/271): migrating GC logs to the unified framework.
- [Oracle Java SE 15 — The java Command](https://docs.oracle.com/en/java/javase/15/docs/specs/man/java.html): `-Xlog:gc`, `gc*`, tags/levels, output, and file rotation specifically in Java 15.
- [Oracle Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): current `-Xlog` syntax, exact vs. wildcard tag selection, decorators, rotation, samples, and legacy flag mapping.
- [Oracle Java SE 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `VM.log` list/what/output/decorators/output_options and attach requirements.
- [Oracle Java SE 25 — HotSpot VM Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/25/gctuning/index.html): selecting GCs and observing/troubleshooting heap/collector behavior.
- [Oracle Java SE 25 — Garbage-First G1 GC](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html): meaning of G1 phases, `gc+phases=debug`, heap/evacuation.
- [Oracle Java SE 25 — Troubleshoot Memory Leaks](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshooting-memory-leaks.html): `-Xlog:gc*,gc+phases=debug` examples and how GC logs aid live-set pattern detection.
- [Oracle Java SE 25 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): runtime GC collection counts/times.
- [Oracle Java SE 25 — Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/25/jfapi/java-flight-recorder-api-programmers-guide.html): JFR as a complement to GC logs in analysis.

**Key takeaway:** `-Xlog:gc` selects the **exact tag set `gc` at info level**. To view combined tags, use `-Xlog:gc*`; to inspect detailed timings/heap, purposefully add `gc+phases=debug` and `gc+heap=debug`. To correlate with latency, enable timestamps, safepoint logs, sensible rotation, and compare with application metrics. **Never confuse log line count with GC cycle count, concurrent time with STW pauses, or reclaimed heap with OS RSS**; always check `java -Xlog:help` on the exact target JVM and use currently supported knowledge instead of legacy GC logging flags.
