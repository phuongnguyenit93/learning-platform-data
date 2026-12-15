# Unified Logging and Runtime Diagnostics Collection

When a Java application experiences sudden latency spikes, high CPU, steadily rising memory, or thousands of tasks hanging indefinitely, a key question is: **what is happening inside the JVM at the moment of the incident?** Java 27 provides multiple layers of observability, among which **JVM Unified Logging** via the `-Xlog` option records internal events, while **`jcmd`**, **Java Flight Recorder (JFR)**, and **management MXBeans** help collect runtime state and diagnostic data.

These tools complement each other. Unified Logging is suited to tracking events with a **tag/level** such as garbage collection, safepoints, or class loading; MXBeans report **state and aggregate metrics**; thread dumps capture **thread states at a point in time**; JFR collects **a sequence of performance events over time**.

This lesson belongs to the **Diagnostics and Performance** chapter of the **JAVA_VERSION_JAVA27 — Java 27 and Related Knowledge** module. It focuses on APIs and tools still supported in Java 27. In particular, use current `-Xlog` and `jcmd` options instead of guidance built around legacy GC/runtime logging flags that are no longer recognized.

## 1. Choosing the Right Type of Data to Collect

| Diagnostic question | Preferred tool | Data obtained |
|---|---|---|
| When and at what level is GC running? | `-Xlog:gc*` | JVM logging events related to GC |
| Is the JVM stopping at safepoints frequently? | `-Xlog:safepoint`, JFR | Safepoint event logs and timelines |
| Which settings is the JVM running with? | `jcmd PID VM.flags`, `VM.command_line` | JVM flags/parameters at startup |
| How big is the heap currently? | `jcmd PID GC.heap_info`, `MemoryMXBean` | Heap memory information at measurement time |
| Which threads are waiting, locked, or blocked? | `Thread.dump_to_file`, `Thread.print` | Stack traces and thread states |
| Which tasks generate CPU/GC pressure over time? | JFR, JDK Mission Control | Sampling/event timeline |
| Is native memory inside the JVM growing? | Native Memory Tracking (NMT) | Breakdown of native memory tracked by NMT |
| Need continuous metrics from the application itself? | `ManagementFactory` and metrics system | Uptime, heap, GC, platform-thread count, etc. |

An `-Xlog` event **does not by itself prove causation**. For instance, frequent GCs alongside high latency could be the cause, a consequence of a high allocation rate, or merely co-occurring symptoms. Cross-check logs with **actual load, application metrics, CPU, JFR, and deployment context** before concluding.

## 2. What Is JVM Unified Logging?

Unified Logging is the **internal JVM/HotSpot** logging infrastructure, configured primarily with `-Xlog`. Each message has:

- **Tag set:** one or more tags describing the component, such as `gc`, `safepoint`, or `class+load`.
- **Level:** verbosity level such as `info`, `debug`, `trace`.
- **Decorators:** accompanying metadata such as uptime, timestamp, PID, TID, level, and tags.
- **Output:** `stdout`, `stderr`, or a file with rotation support.

An **illustrative** GC log line, varying by collector and actual JVM:

```text
[2.345s][info][gc] GC(0) Pause Young (...) 20M->8M(128M) 2.3ms
```

Here `[2.345s]` is uptime since JVM start, `[info]` is the level, and `[gc]` is the tag. The trailing message string **is not a fixed protocol format** across all collectors or versions. Do not write parsers hardcoded to this example without verifying the exact log format of your target environment.

**Important boundary:** `-Xlog` **does not configure business application logs** produced by `System.Logger`, `java.util.logging`, or frameworks like SLF4J/Logback. Application logging systems have separate configurations. A slow request may require both **application logs** (request ID, endpoint, errors) and **JVM logs** (GC/safepoint/class loading) to analyze.

## 3. `-Xlog` Syntax in Java 27

According to the Java 27 launcher documentation, the general syntax is:

```text
-Xlog[:[what][:[output][:[decorators][:output-options]]]]
```

| Component | Function | Example |
|---|---|---|
| `what` | Selects tag sets and levels | `gc*=debug,safepoint=info` |
| `output` | Where logs are written | `stdout`, `stderr`, `file=logs/jvm.log` |
| `decorators` | Metadata attached to each line | `time,uptime,pid,level,tags` |
| `output-options` | Rotation and output options | `filecount=5,filesize=10M` |

The most important command to start exploring:

```bash
java -Xlog:help
```

It displays **the tags, levels, decorators, syntax, and examples** actually available in the JVM you are running. Do not copy an unfamiliar tag from a blog post for another version and assume HotSpot Java 27 supports it.

When enabling only:

```bash
java -Xlog:gc -version
```

The JVM enables logs whose tag set is **exactly** `gc` at level `info` (and more severe levels), while other warning/error logs keep their default configuration. Because `-version` runs very briefly, **there may not be any GC events** to display; seeing no GC lines does not mean `-Xlog` is broken.

## 4. Levels, Tag Sets, and the `*` Wildcard

Unified Logging levels, from most verbose to most severe:

```text
trace → debug → info → warning → error
off = disable the corresponding selection
```

When you select `gc=debug`, the JVM can log messages at `debug` **and less verbose/more severe levels under that threshold**. You do not need to declare `gc=info` separately just to keep info logs.

### 4.1. Difference Between Exact Tag Sets and Wildcards

```bash
java -Xlog:gc=info -version
java -Xlog:gc*=info -version
java -Xlog:gc+heap=debug -version
```

Meaning:

- `gc=info`: matches **the exact tag set** `gc`.
- `gc*=info`: matches any tag set **containing at least the `gc` tag**, such as `gc`, `gc+heap`, or `gc+ergo`.
- `gc+heap=debug`: matches **exactly** the tag set `gc` and `heap`; it does not implicitly include other tags.

The `*` is the major difference between "only logs of that exact tag set" and "all logs containing that tag." To watch multiple distinct groups, separate them with commas:

```bash
java -Xlog:gc*=info,safepoint=info -version
```

Do not set `all=trace` for extended periods just to "see everything": the huge volume of events can fill disks and alter application performance.

### 4.2. Useful Tag Groups

| Goal | Common selection | Meaning |
|---|---|---|
| High-level GC | `gc=info` | Basic GC messages |
| GC and sub-tags | `gc*=info` | Broader GC information |
| Heap region details during GC | `gc+heap=debug` | More detailed data, collector-dependent |
| Safepoints | `safepoint=info` | Information about safepoints |
| Class loading | `class+load=info` | Class-loading events |
| Class initialization | `class+init=info` | Track class initialization |
| Code cache | `codecache=debug` | Assists compiler/code cache analysis |
| Container | Pick appropriate tag from `-Xlog:help` | Observe container resource detection where available |

Not every tag always emits events: that also depends on program behavior, GC type, JVM build, and log level. Tag selection is a **filter over events emitted by the JVM**, not a command forcing GC or class loading to happen.

## 5. Decorators for Correlating Events with Time

Common decorators:

| Decorator | Content |
|---|---|
| `time` | Wall-clock timestamp in ISO-8601 format |
| `utctime` | UTC timestamp |
| `uptime` | Elapsed time since JVM startup |
| `pid` | Process ID |
| `tid` | Thread ID used by the JVM in logs |
| `level` | Log level |
| `tags` | Message tag set |
| `none` | No decorators |

Example:

```bash
java -Xlog:gc*=info:stdout:time,uptime,pid,level,tags MyApp
```

This command assumes a `MyApp` class exists to run. `time` is useful when correlating with logs from other systems; `uptime` helps inspect JVM startup phases. `pid` helps distinguish multiple processes writing to an observability pipeline.

If no decorators are specified, the JVM defaults to **`uptime,level,tags`**. Do not drop all decorators to save a few bytes if doing so prevents you from telling when an event occurred.

**Clocks:** when correlating logs across multiple hosts, ensure machines have synchronized clocks and clear timezone conventions. Uptime from two different JVMs cannot be compared directly as absolute time.

## 6. Writing Logs to Files and Rotation

A suitable configuration for collecting GC and safepoint events during an investigation:

```bash
java -Xlog:gc*=info,safepoint=info:file=logs/jvm-%p-%t.log:time,uptime,pid,level,tags:filecount=5,filesize=10M -jar app.jar
```

The command **assumes** `app.jar` and the `logs/` directory already exist. In the log file path:

- `%p` expands to the JVM **PID**.
- `%t` expands to the **startup timestamp**.
- `filecount=5` and `filesize=10M` request rotation with target file count and byte size; actual sizes may fluctuate slightly around the threshold.
- Size `filecount`, `filesize`, and retention policies for the **maximum acceptable disk space**, not just the visible file count.

If temporary debug verbosity is needed:

```bash
java -Xlog:gc*=debug:file=logs/gc-%p.log:uptime,level,tags:filecount=3,filesize=5M -jar app.jar
```

Do not leave debug/trace enabled indefinitely in production. Some messages can be very large, slow disks can affect latency, and rotation only manages that JVM logger's output—it does **not** automatically bound heap dumps, JFR files, application logs, or the entire log directory.

**Note:** existing files may be overwritten/rotated depending on configuration; use filenames with PID/timestamp and appropriate collection procedures to avoid losing evidence from prior incidents.

## 7. Changing Logging Configuration at Runtime with `jcmd VM.log`

During many incidents, you cannot restart production just to raise `-Xlog` verbosity. HotSpot JVM allows adjusting configuration **on a running JVM** via the `VM.log` diagnostic command.

From the **machine running the JVM**, identify the PID:

```bash
jcmd -l
jcmd 12345 help
jcmd 12345 VM.log list
```

`12345` is an **example PID**; replace it with the target application's PID. `help` and `VM.log list` show the commands actually supported by that JVM and its current logging configuration.

To open detailed GC logging to a new file:

```bash
jcmd 12345 VM.log output=file=gc-triage.log what=gc*=debug decorators=uptime,level,tags output_options=filecount=2,filesize=5M
```

Then:

```bash
jcmd 12345 VM.log list
```

Key points:

- `VM.log` accepts options such as `output`, `what`, `decorators`, `output_options`, `list`, and `rotate`.
- Specifying `output=file=...` in `jcmd` differs from the colon-delimited `-Xlog` syntax at startup.
- File paths are resolved in the **target JVM's environment**, not necessarily the working directory of the terminal invoking `jcmd`.
- Runtime configuration changes can produce large log volumes; set a time limit for the investigation and **intentionally restore the configuration**.
- Avoid calling `VM.log disable` carelessly: this option **disables all JVM Unified Logging**, potentially losing necessary warnings/errors.

`jcmd` generally must run on the **same machine** as the JVM, under an appropriate user account, with the attach mechanism enabled. In containers, PID namespaces and JVM locations may differ; `jcmd -l` is not guaranteed to see JVMs in other namespaces. Do not enable attach or grant overly broad privileges merely for convenience.

## 8. Synchronous vs. Asynchronous Logging

Java 27 supports asynchronous Unified Logging configuration:

```bash
java -Xlog:async:drop -Xlog:gc*=info -jar app.jar
```

`-Xlog:async` uses a bounded intermediate buffer so logging threads do not necessarily wait on file/console I/O for every event. Two policies when the buffer is full:

- `async:drop`: **drops log events** when space runs out; avoids blocking the logging thread.
- `async:stall`: **blocks/stalls the logging thread** until space becomes available, which can introduce latency.

Per Java 27 JVM documentation, using `-Xlog:async` without specifying a mode defaults to `drop`. Buffer size is controlled via `-XX:AsyncLogBufferSize`.

**Trade-off:** async logging is not automatically "faster with zero loss." If investigating a rare event where **logs must not be dropped**, `drop` can omit the exact lines you need. If choosing `stall`, evaluate its impact on latency. Do not use JVM Unified Logging in place of an audit system that must guarantee delivery of all business events.

## 9. `jcmd`: Entry Point for Live JVM Diagnostics

`jcmd` ships with the JDK and sends diagnostic commands to a running JVM. It lets you gather information **without modifying application code**, though each command carries a different impact level.

```bash
jcmd -l
jcmd 12345 help
jcmd 12345 VM.version
jcmd 12345 VM.uptime
jcmd 12345 VM.flags
jcmd 12345 VM.command_line
jcmd 12345 GC.heap_info
```

| Command | Meaning | Operational notes |
|---|---|---|
| `VM.version` | Actual running JVM version | Verify the JDK in use |
| `VM.uptime` | JVM process uptime | Compare with incident timestamp |
| `VM.flags` | Active JVM flags | Differs from assumptions based on launch scripts |
| `VM.command_line` | Startup command line | **May contain sensitive data** if secrets were placed in arguments |
| `VM.system_properties` | Java system properties | **May contain secrets, tokens, internal paths**; do not collect or share broadly |
| `GC.heap_info` | High-level heap info | Snapshot, not a timeline |
| `VM.log list` | Current JVM logging configuration | Useful before/after runtime changes |

Different JVMs may expose different diagnostic commands. Use:

```bash
jcmd 12345 help VM.log
jcmd 12345 help Thread.dump_to_file
jcmd 12345 help JFR.start
```

Do not treat `jcmd` as "zero-risk": commands can trigger safepoints, pause tasks, or generate large files. Use the minimal command needed to answer the question under investigation.

## 10. Collecting Thread Dumps, Including Virtual Threads

Thread dumps reveal where code is executing or waiting, which monitors/locks are involved, and where many threads are blocked together.

A snapshot of platform threads and **mounted virtual threads**:

```bash
jcmd 12345 Thread.print -l
```

**Limitation of `Thread.print` in Java 27:** per current `jcmd` documentation, this command prints platform threads and mounted virtual threads, **not necessarily all virtual threads**.

To write a thread dump to a file, use:

```bash
jcmd 12345 Thread.dump_to_file -format=json threads-12345.json
```

This command is documented as dumping **all threads** to a `json` or `plain` file, making it better suited for analyzing large numbers of virtual threads. The filename is a **path argument**, while `-format=json` is an option; do not write `filename=...` for this command.

Analysis notes:

- Threads in `BLOCKED` state may be waiting on a monitor; inspect **owner and stack** where available.
- `WAITING` or `TIMED_WAITING` threads **are not automatically bugs**: many threads legitimately wait on queues, I/O, or conditions.
- Collect multiple thread dumps at different times when analyzing deadlocks, starvation, or stuck tasks; a single snapshot rarely shows trends.
- Thread dumps and JFR files may contain thread names, stacks, paths, or sensitive operational data; handle files as internal sensitive artifacts.

With virtual threads, classic `ThreadMXBean` manages only **platform threads**; do not use `getThreadCount()` as the count of all virtual threads in the application.

## 11. Java Flight Recorder: Observing Events Over Time

**JFR** is a structured performance event collector covering GC, CPU sampling, allocations, thread activity, and many other event groups depending on configuration. Unified Logging works well for tagged/leveled JVM messages, whereas JFR excels when you need a **timeline and temporal correlation across multiple event types**.

### 11.1. Starting a recording on a running application

```bash
jcmd 12345 JFR.start name=triage settings=profile duration=60s filename=triage.jfr
jcmd 12345 JFR.check
```

Once the recording has data and the file has been written:

```bash
jfr summary triage.jfr
jfr print --events jdk.GarbageCollection triage.jfr
```

`profile` captures more events than `default`, so it incurs higher overhead. It is suited for **targeted profiling sessions**; `default.jfc` is usually better for continuous low-overhead recording. There is no single fixed overhead across all workloads; choose settings and duration according to real requirements.

### 11.2. Starting JFR at JVM startup

```bash
java -XX:StartFlightRecording=filename=startup.jfr,settings=default,dumponexit=true -jar app.jar
```

This command assumes an existing `app.jar` and write permission at the output path. `dumponexit=true` requests dumping the recording when the JVM exits. You can inspect recordings with the `jfr` command or JDK Mission Control (JMC); consult the `-XX:StartFlightRecording` section in the JDK 27 launcher documentation when tuning other parameters.

### 11.3. Dumping a snapshot from a running recording

```bash
jcmd 12345 JFR.dump name=triage filename=triage-snapshot.jfr
```

Per Java 27 documentation, `JFR.dump` writes recording data to a file **while the recording continues running**. `JFR.stop` ends the recording; to avoid losing data, supply file-output parameters per JVM guidance.

JFR and GC logs can both be enabled during an investigation, but account for the overhead and disk usage of **both**.

## 12. Native Memory Tracking: When RSS Grows Without Heap Growth

If the OS reports high memory usage for a Java process while `MemoryMXBean.getHeapMemoryUsage()` does not grow correspondingly, also consider:

- Metaspace and class metadata areas.
- Runtime native allocations.
- Code cache/JIT, GC structures, and thread stacks.
- Direct/native buffers, memory mappings, JNI/FFM libraries, and other off-heap memory areas.

**Native Memory Tracking (NMT)** inspects native memory tracked by HotSpot. NMT must be **enabled at JVM startup**:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Once you have the PID:

```bash
jcmd 12345 VM.native_memory summary
jcmd 12345 VM.native_memory baseline
# After running the workload or when the issue appears:
jcmd 12345 VM.native_memory summary.diff
```

Meaning:

- `summary`: **reserved** and **committed** memory by category.
- `baseline`: saves a reference point inside the JVM.
- `summary.diff`: shows changes relative to the baseline.
- `detail`/`detail.diff`: deeper information when the corresponding NMT level was enabled, at higher tracking overhead.

**Limitations:** NMT is not a complete accounting of every byte of process RSS. It primarily tracks JVM-managed native allocations and does not cover all third-party native libraries. `reserved` does not mean `committed`, and neither always equals resident memory reported by the OS/container.

NMT carries CPU/memory overhead; decide whether to enable `summary` or `detail` before reproducing an issue rather than leaving high detail enabled indefinitely across all production processes. If the JVM started without NMT enabled, do not expect `jcmd ... VM.native_memory summary` to reconstruct prior allocations.

## 13. Collecting Runtime Information Directly in Java with MXBeans

Stable management APIs live in the **`java.management`** module:

| API | Useful information |
|---|---|
| `ManagementFactory.getRuntimeMXBean()` | JVM name, version, uptime, start time, input arguments |
| `ManagementFactory.getMemoryMXBean()` | Heap and non-heap memory usage |
| `ManagementFactory.getMemoryPoolMXBeans()` | Memory pools per JVM/collector |
| `ManagementFactory.getGarbageCollectorMXBeans()` | GC counts/times per collector |
| `ManagementFactory.getThreadMXBean()` | Count and states of **platform threads** |
| `ManagementFactory.getClassLoadingMXBean()` | Loaded class count and total loaded/unloaded classes |
| `ProcessHandle.current().pid()` | Current Java process PID |
| `Runtime.getRuntime().availableProcessors()` | Number of processors the JVM considers available |

When creating a named module that reads these MXBeans, add:

```java
module com.example.diagnostics {
    requires java.management;
}
```

For applications run on the regular **class path**, the system module `java.management` is resolved automatically by the JDK, so no `module-info.java` is required for a standalone Java file.

### 13.1. Heap, committed, and max have distinct meanings

`MemoryUsage` returns values in **bytes**:

- `used`: amount of memory currently in use.
- `committed`: amount of memory the JVM has committed and guaranteed available for use.
- `max`: maximum limit if defined; may be `-1` when undefined.
- `init`: initial requested amount if available.

A graph showing "high committed heap" **does not by itself prove a memory leak**. Inspect **post-GC used memory, trends over time, allocation rate, live object count, workload, and collector configuration**.

GC count/time values from `GarbageCollectorMXBean` are aggregate counters supported by the JVM; they may return `-1` when unavailable. They do not replace JFR when analyzing individual pauses.

## 14. Complete Example: Self-Printing Runtime Snapshot Application

Create `RuntimeDiagnosticsDemo.java`. The program uses **only stable Java 27 APIs**, prints version, PID, uptime, heap/non-heap usage, platform thread count, and GC info, then keeps the JVM alive briefly so you can run `jcmd` from another terminal.

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.lang.management.RuntimeMXBean;
import java.lang.management.ThreadMXBean;
import java.util.Locale;

public class RuntimeDiagnosticsDemo {
    static long toMiB(long bytes) {
        return bytes < 0 ? -1 : bytes / (1024L * 1024L);
    }

    static void printMemory(String label, MemoryUsage usage) {
        System.out.printf(Locale.ROOT,
                "%s: used=%d MiB, committed=%d MiB, max=%d MiB%n",
                label,
                toMiB(usage.getUsed()),
                toMiB(usage.getCommitted()),
                toMiB(usage.getMax()));
    }

    static void printSnapshot() {
        RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        ThreadMXBean threads = ManagementFactory.getThreadMXBean();

        System.out.println("Java: " + Runtime.version());
        System.out.println("JVM: " + runtime.getVmName()
                + " / " + runtime.getVmVersion());
        System.out.println("PID: " + ProcessHandle.current().pid());
        System.out.println("Uptime (ms): " + runtime.getUptime());
        System.out.println("Processors: "
                + Runtime.getRuntime().availableProcessors());

        printMemory("Heap", memory.getHeapMemoryUsage());
        printMemory("Non-heap", memory.getNonHeapMemoryUsage());
        System.out.println("Platform threads: " + threads.getThreadCount());

        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.printf(Locale.ROOT,
                    "GC %s: count=%d, time=%d ms%n",
                    gc.getName(),
                    gc.getCollectionCount(),
                    gc.getCollectionTime());
        }
    }

    public static void main(String[] args) throws InterruptedException {
        int seconds = args.length == 0
                ? 30 : Integer.parseInt(args[0]);
        if (seconds < 1 || seconds > 300) {
            throw new IllegalArgumentException(
                    "Seconds must be in range 1..300");
        }

        printSnapshot();
        System.out.println("Observing for " + seconds + " seconds...");
        Thread.sleep(seconds * 1_000L);
        System.out.println("--- Final snapshot ---");
        printSnapshot();
    }
}
```

Run in the first terminal:

```bash
java --version
java -Xlog:gc*=info,safepoint=info:stdout:uptime,level,tags RuntimeDiagnosticsDemo.java 60
```

In a **second terminal** while the program is still running, take the printed PID and substitute it into the commands below:

```bash
jcmd -l
jcmd 12345 VM.version
jcmd 12345 VM.uptime
jcmd 12345 VM.log list
jcmd 12345 GC.heap_info
jcmd 12345 Thread.dump_to_file -format=json runtime-threads.json
```

This is an example of reading/writing diagnostic data **on the learner's own machine** when running it themselves, not an operation executed while authoring this lesson. Numeric outputs **vary by JVM, OS, and workload**; do not treat a fixed heap figure or GC count as a universal answer.

The program calls `sleep` to provide time to attach without actively allocating large numbers of objects. Therefore, **no GC events are guaranteed to appear** during the demo; that is normal.

If building as a **named module**, remember `requires java.management;` and set the proper entry point/module path for your project. The commands above use the Java source-file launcher to keep the exercise simple.

## 15. Evidence-Driven Investigation Workflow, Not Guesswork

A logical progression from symptoms to hypotheses:

```mermaid
flowchart TD
    A["Symptom: latency / CPU / memory / stuck"] --> B["Record timestamp, PID, JVM version, workload"]
    B --> C["Collect metrics & JVM configuration"]
    C --> D{"Where is the main issue?"}
    D -->|GC/memory| E["Xlog gc*, heap info, JFR, NMT"]
    D -->|Thread/lock| F["Thread dump, JFR, scheduler info"]
    D -->|CPU/latency| G["JFR sampling + application metrics"]
    E --> H["Form testable hypothesis"]
    F --> H
    G --> H
    H --> I["Apply controlled change"]
    I --> J["Compare before/after and monitor regressions"]
```

Execution workflow:

1. **Record context:** PID, instance/container, Java version, collector, flags, incident time, traffic, and recent deploys.
2. **Collect low-impact data first:** metrics, `VM.uptime`, `VM.flags`, `GC.heap_info`, and existing logs.
3. **Bound the window:** capture logs/JFR while reproducing the issue, not only after it disappears.
4. **Increase depth deliberately:** `gc*=debug`, JFR profile, thread dumps, NMT if needed—noting the cost.
5. **Correlate multiple sources:** for example, do latency spikes align with GC pauses or lock contention? Did the request rate change?
6. **Verify:** change one factor at a time, re-measure with equivalent workload, and watch for other regressions.

Do not change batches of GC flags and declare the system "optimized" without measurements of throughput, tail latency (p95/p99), RSS, CPU, error counts, and operational cost.

## 16. Specific Scenario: Frequent GC and Rising p99 Latency

Suppose p99 latency spikes above normal levels during specific intervals. Steps:

**Step 1 — Observe:**

```bash
jcmd 12345 VM.flags
jcmd 12345 GC.heap_info
jcmd 12345 VM.log list
```

**Step 2 — Enable logging for a short investigation window if needed:**

```bash
jcmd 12345 VM.log output=file=gc-investigation.log what=gc*=debug decorators=time,uptime,level,tags output_options=filecount=3,filesize=10M
```

**Step 3 — Capture a short JFR recording:**

```bash
jcmd 12345 JFR.start name=gc-case settings=profile duration=60s filename=gc-case.jfr
```

**Step 4 — Analyze:**

- Check **actual pause times**, GC frequency, and heap remaining after GC; do not infer impact from a single "GC occurred" line.
- Compare the same time range with application request logs and p99 metrics.
- Inspect allocation/CPU events in JFR to find where objects are heavily allocated or execution is blocked.
- Check heap sizing, container limits, and traffic patterns; a GC event is sometimes a **consequence** of allocation rate, not the root cause.

If p99 is high while GC pauses are short and infrequent, pivot toward slow I/O, CPU scheduling, locks, or downstream services instead of continuing to tweak GC flags.

## 17. Specific Scenario: Process Memory Grows While Heap Looks Stable

First distinguish:

```text
OS/container process RSS
    ├── Java heap
    ├── Metaspace / class data / code cache
    ├── Thread stacks and VM native allocations
    ├── Direct buffers, mapped files, JNI/FFM native memory
    └── Other memory regions and shared mappings
```

Do not treat `Runtime.maxMemory()` or `-Xmx` as an absolute limit on **total process RSS**. `-Xmx` mainly bounds the Java heap; native memory has many other components.

If NMT was enabled at startup, take a baseline and diff:

```bash
jcmd 12345 VM.native_memory baseline
# Wait an interval under equivalent workload:
jcmd 12345 VM.native_memory summary.diff
```

If **post-GC heap used** does not grow while RSS continues rising, examine native memory and OS/container metrics; if NMT does not fully account for the growth, inspect third-party native libraries, mapped files, and platform allocator behavior.

Only capture a **heap dump** when you truly need to analyze retained objects and have prepared disk space, transfer path, and access permissions. `GC.heap_dump` is **high impact**, can cause significant pauses/cost, and contains sensitive data.

## 18. Security and Privacy of Diagnostic Data

Runtime data can expose:

- System properties and JVM command lines containing tokens/passwords if secrets were passed unsafely.
- Heap dumps containing in-memory object data: user records, access tokens, or other sensitive values.
- Thread dumps containing stacks, code paths, thread names, and internal operational context.
- JFR recordings capturing events, stack traces, thread names, and file/network details depending on configuration.
- GC/runtime logs revealing behavior, timing, PID, hostname, or environment configuration.

Principles:

1. **Least privilege:** only authorized personnel/systems may attach to a JVM or read diagnostic files.
2. **Avoid indiscriminate collection:** skip `VM.system_properties` or heap dumps when less sensitive metrics answer the question.
3. **Store only as needed:** log/JFR/dump files must have retention limits, permissions, encryption policies, and deletion procedures.
4. **Control output locations:** verify output directories, disk capacity, and file ownership; files created by the JVM process may sit in a different path than the `jcmd` shell.
5. **Do not publish raw artifacts:** sanitize/redact sensitive fields before sharing broadly internally or uploading to support systems.
6. **Time-bound verbose collection:** lower debug/trace levels and stop recordings once the investigation ends.

Do not expose unauthenticated remote JMX or publish management ports directly to the Internet. Metrics/JMX systems require network controls, authentication, and authorization per organizational policy.

## 19. Common Mistakes

| Mistake | Consequence | Correct approach |
|---|---|---|
| Thinking `-Xlog` configures SLF4J/Logback directly | Business logs do not change | Distinguish JVM Unified Logging from application logging |
| Using `-Xlog:gc` assuming it includes all `gc+...` tags | Misses multi-tag events | Use `gc*` to match any tag set containing `gc` |
| Enabling `all=trace` long-term | Massive logs, I/O overhead, full disk | Choose exact tags/levels and a time limit |
| Omitting PID/timestamp in filenames when multiple JVMs log | Hard to identify source, risk of overwrite | Use `%p`, `%t`, and rotation |
| Treating one GC log line as proof GC caused high p99 | Confuses correlation with causation | Correlate logs with request timestamps, pauses, and JFR |
| Calling `VM.log disable` without considering impact | Disables JVM warnings/errors too | Inspect config and adjust the specific output/selector |
| Using `Thread.print` to count all virtual threads | Misses unmounted virtual threads | Use `Thread.dump_to_file` appropriately; know limitations |
| Treating `ThreadMXBean.getThreadCount()` as virtual + platform total | Wrong metric when using virtual threads | Label it **platform threads** |
| Treating high committed heap as a leak | Confuses reserved/committed/used | Track used trend, GC, and object retention |
| Thinking `-Xmx` bounds total RSS | Ignores native memory, stacks, code cache | Combine OS/container metrics, NMT, and JFR |
| Running `VM.native_memory summary` when NMT was not enabled | Missing required data | Enable `-XX:NativeMemoryTracking=summary` at startup |
| Assuming NMT covers all JNI/native allocations | Misses allocations untracked by JVM | Supplement with OS tools/profilers |
| Running `GC.heap_dump` at peak traffic without assessment | Pauses, disk pressure, data exposure | Prefer lightweight measurements; plan ahead |
| Enabling `-Xlog:async:drop` expecting zero log loss | Events can be dropped when buffer fills | Choose drop/stall policy per requirements |
| Sharing raw `VM.system_properties`/heap dumps publicly | Exposes secrets and user data | Limit collection, redact, enforce access control |

## 20. Hands-On Exercises and Scenarios

**Exercise 1 — Tag selection:** explain the difference between `-Xlog:gc=debug`, `-Xlog:gc*=debug`, and `-Xlog:gc+heap=debug`. For the goal "all GC-related logs at info level or higher," which configuration should you pick?

**Exercise 2 — Rotation:** write a command running `app.jar` that writes `gc*` and `safepoint` logs to `logs/jvm-%p-%t.log` with `time,uptime,pid,level,tags` and rotation `filecount=4,filesize=20M`. Which directory must exist beforehand? What is the retention behavior for older files?

**Exercise 3 — Runtime attach:** run `RuntimeDiagnosticsDemo.java 60`, grab the PID, and run `jcmd PID VM.uptime`, `VM.flags`, and `VM.log list`. Why should you avoid `VM.system_properties` as a first step when you do not yet know who may read the output file?

**Exercise 4 — Virtual threads:** an application creates many virtual threads while `ThreadMXBean.getThreadCount()` barely increases. Explain this behavior and propose a suitable command to capture a thread snapshot.

**Exercise 5 — Heap vs. RSS:** heap used stays relatively steady while process RSS climbs. Analyze the differences among heap, non-heap, NMT, and OS/container metrics. If NMT was not enabled at startup, can a `jcmd` command reconstruct all prior native allocations?

**Exercise 6 — JFR:** write the commands to start a 60-second `profile` recording for a hypothetical PID, inspect it with `JFR.check`, and read the file with `jfr summary`. Why does viewing multiple JFR events complement GC logs?

**Exercise 7 — Investigating p99:** you see many GC events, but pauses are extremely short. List three other hypotheses that could explain high p99 and the data needed to test each hypothesis.

## 21. Unified Logging and Runtime Diagnostics Operational Checklist

1. Do you have a **specific symptom** and timestamp to anchor the investigation?
2. Have you identified the exact JVM/PID, Java version, flags, GC collector, and container?
3. Do you know the difference between **application logs** and **JVM Unified Logging**?
4. Were tags/levels verified with `java -Xlog:help`?
5. Did you use `*` when you meant to match tag sets containing a tag?
6. Do file outputs have an existing directory, permissions, PID/timestamp, and proper rotation limits?
7. Have you avoided leaving `all=trace` enabled or calling `VM.log disable` indiscriminately?
8. When attaching, did you check `jcmd PID help` and assess command impact?
9. If using virtual threads, did you pick the right thread-dump command and avoid misinterpreting `ThreadMXBean`?
10. For GC/memory, did you distinguish heap **used/committed/max**, RSS, and native memory?
11. If using NMT, was it enabled at JVM startup and are its coverage limits understood?
12. If using JFR, did you choose `default` or `profile` based on needed detail and bound its duration?
13. Have you avoided collecting or sharing JVM arguments, system properties, heap dumps, or JFR files that may contain secrets?
14. Are you combining runtime evidence with application metrics and workload to verify rather than guess causes?
15. After the investigation, did you restore logging to normal settings and document findings, change decisions, and re-measurement results?

**Conclusion:** `-Xlog` lets you observe **internal JVM events** with controlled tags/levels and output; `jcmd` inspects and adjusts configuration on a running JVM; JFR provides a **performance timeline**, NMT helps analyze part of **native memory**, and MXBeans let the application expose runtime metrics directly. In Java 27, the effective approach is to **collect the right data, at the right time, with minimal impact and information risk**, and validate hypotheses before optimizing.

## 22. Official References

- [Java SE 27 — The `java` Command, Unified Logging and `-Xlog`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): syntax, tags, levels, decorators, output rotation, async logging, and runtime configuration.
- [Java SE 27 — The `jcmd` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): `VM.log`, `VM.flags`, `VM.native_memory`, `Thread.dump_to_file`, and `JFR.start`.
- [Java SE 27 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): choosing JVM tools and understanding diagnostic impact.
- [Java SE 27 — The `jfr` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html): `jfr summary`, `print`, `view`, and recording analysis.
- [Java SE 27 — Flight Recorder Configurations](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html): differences between `default.jfc` and `profile.jfc`.
- [Java SE 27 — ManagementFactory](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/ManagementFactory.html): MXBeans for runtime, heap, GC, classloading, and threads.
- [Java SE 27 — RuntimeMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/RuntimeMXBean.html): uptime, JVM version, start time, and input arguments.
- [Java SE 27 — MemoryMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap/non-heap usage.
- [Java SE 27 — ThreadMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/ThreadMXBean.html): supports managing/monitoring platform threads only.
- [Java SE 27 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): collector counts and times.
- [OpenJDK JEP 158 — Unified JVM Logging](https://openjdk.org/jeps/158): design goals and tag/level logging model of the JVM.
