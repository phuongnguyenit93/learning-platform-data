# JDK Flight Recorder — `jcmd` `JFR.start`, `JFR.check`, `JFR.dump`, `JFR.stop` (Java 11+)

## Objectives

**JDK Flight Recorder (JFR)** is an event collection mechanism built into the JVM for observing CPU, allocation, GC, threads, I/O, exceptions, class loading, and application-defined events. For **Java 11+** applications, JFR is the standard modern tool for diagnosing a running JVM without restarting it just to enable a normal recording. JFR was contributed to OpenJDK via **JEP 328**, providing APIs in module `jdk.jfr` and the `jcmd` command-line tool.

This lesson focuses directly on **four diagnostic commands**:

- `JFR.start` — starts a *recording* with a specific name/configuration.
- `JFR.check` — inspects existing recordings and their states.
- `JFR.dump` — exports already-recorded data to a `.jfr` file **without stopping the recording**.
- `JFR.stop` — **stops** a specified recording; can write to a file when configured appropriately.

After this lesson, you will be able to locate the right JVM, run a start → check → dump → stop workflow, inspect the resulting file, distinguish taking a snapshot from stopping collection, choose between `settings=default` and `profile`, cap resources with `maxage`/`maxsize`, avoid leaking data when using JFR in production, and troubleshoot common errors.

**Special Note:** Use only knowledge that applies to modern JDKs. Since Java 11, JFR has been open-source; **do not use old guides** requiring `-XX:+UnlockCommercialFeatures` or treating JFR as a commercial feature unlocked via historical licensing flags. Certain `jfr` and `jcmd` options/features evolve across JDK versions; look them up with `jcmd <PID> help JFR.start` on the **actual JVM**.

## 1. Distinguishing JVM, Recording, Event, and JFR File

A Java JVM can have **multiple recordings** with different names, start times, event sets, and retention policies.

```text
Running host
  |
  +-- JVM A (PID 12345)
  |     |
  |     +-- Recording name=OpsBaseline (default.jfc)
  |     |      +-- events: CPU, GC, threads, I/O ...
  |     |
  |     +-- Recording name=IncidentProfile (profile.jfc)
  |            +-- more detailed events, sampling ...
  |            |
  |            +-- JFR.dump --> snapshot.jfr
  |            |                (recording stays RUNNING)
  |            |
  |            +-- JFR.stop --> recording STOPPED
  |
  +-- JVM B (PID 23456) -- separate recording, untouched by above commands
```

Key terms:

| Term | Meaning | Example |
| --- | --- | --- |
| **JVM/PID** | Target Java process that `jcmd` attaches to | PID `12345` |
| **JFR recording** | A collection session with name/ID and settings | `IncidentProfile` |
| **Event** | A record with timestamp, duration/metadata, and payload | `jdk.CPULoad`, `jdk.GarbageCollection` |
| **Settings file** | Configuration of event types, thresholds, sampling | `default.jfc`, `profile.jfc` |
| **Repository/buffer** | Temporary storage where JFR holds data prior to export | Memory buffers / disk chunks |
| **Dump/snapshot** | `.jfr` file created from collected data | `snapshot.jfr` |
| **JFR analysis** | Reading/summarizing/visualizing data inside the file | `jfr summary`, JDK Mission Control |

**`JFR.dump` is not a Java heap dump.** Even though it can include allocation/GC events, a `.jfr` file is not an HPROF containing the full object graph. Investigating real heap retention uses separate diagnostic commands with their own costs and risks. Do not treat JFR as a complete heap copy or a trace of every method call.

### Limitations to Understand

- A newly started recording does not contain JVM history **from before it started**; events are recorded from collection start according to configuration.
- Ring-buffers/retention may discard older data once `maxage` or `maxsize` is exceeded.
- `settings=default` aims for low-overhead collection; `profile` records more detail and can raise overhead.
- Some events depend on thresholds/sampling; absence of an event in output **does not prove** the application has no issue.
- JFR events can contain stack traces, file names, hosts, classes/methods, thread names, or payloads you added; **treat JFR files as potentially sensitive operational data**.

## 2. Preparation: JDK Version, Attach Permissions, and the Right PID

`jcmd` is a tool inside the **JDK** used to send diagnostic commands to a running JVM. Typically you need:

1. A `jcmd` executable from a JDK able to interact with the target JVM (prefer the same distribution/major version or a verified compatible version).
2. A target JVM supporting JFR commands; here, HotSpot/OpenJDK with the `jdk.jfr` module.
3. Execution on **the same host/appropriate attach namespace** with matching OS permissions (usually the same user / effective UID/GID); do not assume you can attach to every container/JVM by default.
4. A JVM not configured to block attach, and a security environment permitting diagnostic tools.
5. Sufficient disk space and permissions to write `.jfr` files at paths accessible to the target JVM.

**Check tools:**

```bash
java -version
javac -version
jcmd -l
```

From `jcmd -l`, locate the right running Java process by PID and main class/command line. Do not casually pass PID `0` when you only mean to target one service—depending on the diagnostic command, PID `0` can broadcast to **all JVMs** and cause unintended impact.

**Illustrative** example output (PIDs change on every run):

```text
12345 JfrTargetDemo
23456 com.example.application.Main
```

In the commands below, **`12345` is a sample PID**. When practicing, substitute the real PID just obtained from `jcmd -l`; never copy an arbitrary PID that might belong to another process.

Inspect commands supported by the specific JVM:

```bash
jcmd 12345 help
jcmd 12345 help JFR.start
jcmd 12345 help JFR.check
jcmd 12345 help JFR.dump
jcmd 12345 help JFR.stop
```

**Prefer `jcmd PID help <command>`** over guessing options from a tutorial written for another JDK. The command names in this lesson are widely supported from Java 11 through modern JDKs, but extended options or argument descriptions can vary across versions.

### Which JVM Receives the `jcmd` Command?

`jcmd 12345 JFR.start ...` sends a request to the **JVM with PID 12345**, not to the `jcmd` process itself. When running `JFR.dump filename=...`, the path **is normally resolved against the target JVM's environment/working directory**, not necessarily the directory your terminal happens to be in. Absolute paths or file paths with spaces require proper quoting for your shell and JDK.

When the target runs inside a container, the PID outside on the host can differ from the PID inside the container namespace. Do not assume a PID shown by a monitoring server is automatically reachable by `jcmd`; verify user namespaces, filesystem visibility, and attach permissions.

## 3. Four JFR Commands: Meaning, Syntax, and Lifecycle

| Command | Effect | Changes Recording? | Produces File? |
| --- | --- | --- | --- |
| `JFR.start` | Creates a new recording, applies settings, sets name and retention | **Yes**, starts/schedules | May produce a file later per `filename/duration/stop` |
| `JFR.check` | Lists recordings and their states | **No**, read-only | No |
| `JFR.dump` | Creates a data snapshot as `.jfr` | **Does not stop**, continues collecting | **Yes** |
| `JFR.stop` | Ends a specific recording | **Yes**, stops | Can write a file if specified; otherwise un-dumped data may be discarded |

**Quick rule of thumb:** `dump = snapshot`, `stop = end`. You can dump multiple times from the same running recording, but you cannot expect new events after the recording has stopped.

### 3.1. `JFR.start`

General syntax:

```bash
jcmd 12345 JFR.start name=IncidentProfile settings=profile disk=true maxage=10m maxsize=64m
```

Explanation:

- `name=IncidentProfile`: name identifying the recording in subsequent commands. Pick a name **that does not collide with or confuse** running recordings.
- `settings=profile`: event set for short-term detailed analysis.
- `disk=true`: allows JFR to use the disk repository; paired with `maxage` and `maxsize` to bound retained data.
- `maxage=10m`: limits how long data chunks are retained in the repository.
- `maxsize=64m`: limits total retained data size for the recording. On modern JDKs, this limit must satisfy chunk size constraints; if too small, the command may be rejected.
- Omitting `duration` lets the recording run until stopped, JVM exit, or another policy takes effect.

Commonly used options that remain valid:

| Option | Purpose | Example |
| --- | --- | --- |
| `name` | Identifies the recording | `name=IncidentProfile` |
| `settings` | Selects `default`, `profile`, or a `.jfc` file | `settings=default` |
| `delay` | Waits an interval before starting | `delay=5s` |
| `duration` | Automatically limits recording duration | `duration=2m` |
| `filename` | Output file path when the recording stops/completes | `filename=incident.jfr` |
| `disk` | Uses the disk repository | `disk=true` |
| `maxage` | Maximum age of data retained in repository | `maxage=10m` |
| `maxsize` | Maximum data volume retained | `maxsize=64m` |
| `dumponexit` | Dumps data on JVM exit where supported | `dumponexit=true` |
| `path-to-gc-roots` | Collects paths to GC roots on dump/stop where supported | Can be very expensive; **do not enable casually** |

**Never promise zero impact.** Default JFR usually has low overhead, but it is not fixed across every workload/JDK. `profile` and custom event settings—especially stack traces or high-frequency events—can raise cost significantly.

**Distinguishing `settings=default` and `settings=profile`:**

- `default` suits continuous observation or establishing a baseline with lower cost.
- `profile` captures richer detail, suited for **short** sessions investigating CPU, allocations, and hotspots, with time/size bounds.
- Settings presets are `.jfc` files that can be customized; do not assume every event is enabled in every JDK build. Check enabled/threshold/period settings in the actual profile/runtime.

### 3.2. `JFR.check`

```bash
jcmd 12345 JFR.check
```

**Illustrative** example output, independent of specific PID or timestamp:

```text
12345:
Recording 1: name=IncidentProfile maxsize=64.0MB maxage=10m (running)
```

Output may include recording ID, name, state, duration, and retention. A JVM can have **multiple recordings**, so `JFR.check` helps prevent dumping or stopping the wrong one.

**Do not confuse `JFR.check` with validating the output file.** Check only shows recording state inside the JVM. To verify that a `.jfr` file is readable and contains expected events, run `JFR.dump` and inspect with `jfr summary`/`jfr print` or JDK Mission Control.

### 3.3. `JFR.dump`

```bash
jcmd 12345 JFR.dump name=IncidentProfile filename=snapshot.jfr
```

Effects:

1. Selects the exact recording by name, rather than all recordings if multiple exist.
2. Exports recorded data to `snapshot.jfr`.
3. **Does not stop** the recording: subsequent events continue being collected per settings.
4. Lets you investigate the current state while keeping a baseline recording active.

**Watch the output location:** if `filename=snapshot.jfr` is relative, the file is created relative to the **target JVM's** working directory in tested environments. In production, prefer an absolute path inside a directory with write permissions and clear retention rules; remember to escape/quote paths containing spaces, especially on Windows.

On supporting JDKs, `JFR.dump` can also accept `maxage`/`maxsize` to limit the exported range, or `begin/end` for time bounds. Those options apply **at dump time** and do not modify the running recording's `maxage/maxsize`. Check `jcmd PID help JFR.dump` to verify support and syntax on your actual runtime.

**Do not dump indefinitely** or too frequently because every dump incurs I/O and security handling; schedule and rotate/delete files per operational policy.

### 3.4. `JFR.stop`

```bash
jcmd 12345 JFR.stop name=IncidentProfile
```

This stops the recording named `IncidentProfile`. Any snapshot already created with `JFR.dump` beforehand remains intact and can be analyzed independently.

To **stop and save data to a new file**, you can run:

```bash
jcmd 12345 JFR.stop name=IncidentProfile filename=final.jfr
```

**Important:** invoking `JFR.stop` without `filename` can **discard** un-dumped data. Do not assume "stop always creates a `.jfr` automatically." In our main workflow, we **dump first, stop second**, so `snapshot.jfr` is already saved.

If a recording was started with `duration=2m filename=...`, the JVM may finish and write the file automatically; a manual stop sent after it already finished will find no running recording with that name. Do not treat that as a serious error if auto-stop was intended.

## 4. Standard Workflow on a Running JVM

**Terminal window A:** Java application stays running.

**Terminal window B:** attaches to the right PID. Numbers and paths below are **examples**; replace the PID using `jcmd -l`.

```bash
# Step 0: identify the right Java process
jcmd -l

# Step 1: start a recording
jcmd 12345 JFR.start name=OpsSnapshot settings=default disk=true maxage=10m maxsize=64m

# Step 2: check the running recording
jcmd 12345 JFR.check

# Step 3: create a snapshot without stopping the recording
jcmd 12345 JFR.dump name=OpsSnapshot filename=ops-snapshot.jfr

# Step 4: stop the recording
jcmd 12345 JFR.stop name=OpsSnapshot
```

If your goal is to keep collecting data after taking a snapshot, **do not call stop right away**: continue monitoring, dump again later, or stop when the investigation finishes.

### Lifecycle Diagram

```text
NOT_STARTED
    |
    | JFR.start
    v
RUNNING <-------------------------+
    |                              |
    | JFR.check (read-only)        |
    | JFR.dump (export snapshot) --+
    |
    | JFR.stop
    v
STOPPED

Snapshot .jfr: standalone file ready for analysis
```

Once a recording is stopped, continuing collection requires starting a new recording; you cannot dump newly arriving events from a stopped recording.

## 5. Complete Java 11 Example: Generating Events to Test All Four Commands

So that the exercise has **verifiable** data instead of hoping for random CPU/GC events, the application regularly emits a custom JFR event named `demo.LessonPulse`.

The code uses only **Java 11** APIs from module `jdk.jfr`:

- `@Name`: structured event name for easy filtering.
- `@Label`: display label.
- `@Category`: event category.
- `Event.commit()`: sends the event to the recorder if enabled.
- A 45-second loop giving you time to run `jcmd` in another window.

**File `JfrTargetDemo.java`:**

```java
import java.util.concurrent.TimeUnit;
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

public final class JfrTargetDemo {
    @Name("demo.LessonPulse")
    @Label("Lesson pulse")
    @Category({"Demo", "Health"})
    static final class LessonPulse extends Event {
        long sequence;
    }

    public static void main(String[] args) throws Exception {
        long until = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(45);
        long count = 0;

        System.out.println("jfr-target-ready");
        System.out.flush();

        while (System.nanoTime() < until) {
            LessonPulse event = new LessonPulse();
            event.sequence = count++;
            event.commit();
            Thread.sleep(100);
        }
    }
}
```

In this example, the event holds no personal data or secrets—only a `sequence` counter. In real applications, custom events may carry sensitive info, so design event schemas and retention per policy.

### Compile and Start

In an empty directory, save `JfrTargetDemo.java`:

```bash
javac --release 11 -encoding UTF-8 JfrTargetDemo.java
java JfrTargetDemo
```

**Stdout of the Java program** at startup:

```text
jfr-target-ready
```

The program keeps the JVM alive for roughly **45 seconds**, then exits; run the JFR commands while the JVM is alive. When practicing manually at a slower pace, you can change `45` to `180` in `TimeUnit.SECONDS.toNanos(...)`, recompile, and re-run for extra time. **The verification test described below used 45 seconds.**

### Run `jcmd` in a Second Terminal

```bash
jcmd -l
```

Suppose the real PID observed is `12345`:

```bash
jcmd 12345 JFR.start name=Lesson274 settings=profile disk=true maxage=5m maxsize=32m
jcmd 12345 JFR.check
jcmd 12345 JFR.dump name=Lesson274 filename=snapshot.jfr
jcmd 12345 JFR.stop name=Lesson274
```

**`snapshot.jfr` is placed in the demo JVM's working directory** when using a relative filename. Terminal B may be in a different directory; check the working directory/path printed by `JFR.dump`.

Inspect the file (from the directory containing it):

```bash
jfr summary snapshot.jfr
jfr print --events demo.LessonPulse snapshot.jfr
```

`jfr summary` returns statistics of event types and counts in the recording. In `jfr print`, you can see events with the `sequence` field; **exact counts and timestamps vary** with start timing, dump timing, and the OS scheduler.

### Actual Test Results

The program was:

1. Compiled with `javac --release 11 -encoding UTF-8`.
2. Run in a local JVM on JDK Zulu 24.0.2 (a modern runtime supporting classfile 11).
3. Controlled with the exact commands `JFR.start`, `JFR.check`, `JFR.dump`, `JFR.stop`.
4. Successfully produced `snapshot.jfr`, measuring **253,759 bytes** in that run.
5. Verified with `jfr summary` showing **24 `demo.LessonPulse` events** in the file.

Harness-level check lines:

```text
compile=PASS javac --release 11
JFR.start=PASS
JFR.check=PASS
JFR.stop=PASS
jfrBytes=253759
JFR_COMMAND_FLOW=PASS
```

This is a summary from an actual test run, **not fixed stdout from `jcmd`/JFR tools**. File size, event count, and PID will certainly differ when you run it yourself. `JFR.dump` also reported snapshot creation successfully. On the first Windows run, an absolute path containing spaces failed because it was not quoted properly; after configuring the **target JVM's working directory** and using `filename=snapshot.jfr`, the entire workflow succeeded. This highlights the importance of quoting/paths in real environments.

### Why Not Print Exact `jcmd` Output?

`jcmd` output typically includes PIDs, recording IDs, names, states, size/age, and environment-dependent file paths. They are **not a fixed contract** to copy into snapshot assertions. Automated tests should verify **meaningful signals**: the recording appears after start, the file is created after dump, the file is readable and contains the expected event, and the recording disappears/stops after stop.

**Do not use `demo.LessonPulse=24` as a universal assertion.** Event counts depend on the elapsed time between start and dump; with a 100 ms loop over 2–3 seconds, the number fluctuates.

## 6. Using `settings=default`, `profile`, and `.jfc` Files Appropriately

The two built-in configurations typically live at `JAVA_HOME/lib/jfr/`:

- `default.jfc`: common events with low overhead, suitable for baseline/longer observation.
- `profile.jfc`: increased detail on certain events, which may increase CPU, allocations, and file size; suitable for monitored short-term capture.

Examples:

```bash
jcmd 12345 JFR.start name=Baseline settings=default disk=true maxage=30m maxsize=128m
```

or:

```bash
jcmd 12345 JFR.start name=CpuInvestigation settings=profile duration=2m filename=cpu-profile.jfr
```

**These two commands are independent scenarios**, not meant to be run together unconditionally. For a recording with `duration=2m`, the JVM stops it after that interval and writes the output file per the configured `filename` policy.

`.jfc` files let you customize event types, thresholds, periods, and stack trace collection. Do not assume enabling `profile` records **every single object allocation**; several events rely on sampling/thresholds, and field availability varies by JDK.

### Using Recordings in Production

A safe runbook might include:

1. Start with `settings=default` and appropriate retention/disk limits.
2. If drill-down is needed, start **a time-bounded `profile` recording** instead of leaving high-overhead settings running indefinitely.
3. Capture a `JFR.dump` snapshot upon CPU spikes, GC pauses, or latency alerts.
4. Inspect the JFR file with analysis tools, correlating against incident timestamps.
5. Stop the `profile` recording once investigation wraps up, keeping the baseline if policy calls for it.
6. Restrict file access/downloads, enforce encryption-at-rest, and expire files per retention policy.
7. Measure overhead rather than assuming a fixed percentage for every service.

**Do not enable `path-to-gc-roots=true` casually.** Tracing reference paths to GC roots can be expensive and cause notable pauses depending on heap/workload. Enable it only during deliberate memory leak investigations after assessing impact.

## 7. File Paths, Disk Repository, and Data Limit Mechanisms

### `filename` on `JFR.start` Is Not an Immediate Dump

When running:

```bash
jcmd 12345 JFR.start name=Capture settings=default filename=capture.jfr duration=60s
```

this declares where to write the file when the recording **finishes** per policy. It **does not mean** a complete file with the latest data already exists right at start. If you need a snapshot while recording is active, use `JFR.dump`.

### Pay Attention to Relative Paths

- `filename=snapshot.jfr`: relative name, typically resolved by the target JVM against its own working directory.
- `filename=/var/diagnostics/snapshot.jfr`: Unix absolute path example; path must be writable with sufficient disk space.
- On Windows: paths containing spaces can be split into multiple tokens by shell/JVM parsing if improperly quoted. Test the command on a real shell, or control the target JVM working directory so an absolute path isn't needed.
- If the target runs in a container, the path refers to the **filesystem visible to the JVM**. The file may exist inside the container without appearing directly on the host outside.

**Do not assume the file lands in Terminal B's directory** merely because `jcmd` was invoked there.

### How to Understand `maxage` and `maxsize`

When `disk=true`, JFR uses a repository to store data/chunks. With limits like `maxage=5m maxsize=32m`, older portions can be evicted by retention, allowing long-running recordings without unbounded history. When dumping after several hours, the snapshot file may contain only **the retained portion**, not everything since the recording started.

Do not set `maxsize` smaller than the JFR runtime's chunk size/minimum constraints, or you may hit parameter errors. Never put an output file path on a nearly full disk; writing `.jfr` adds I/O and fails if space runs out. In production, implement automated cleanup for dumped files rather than limiting only the repository.

## 8. Multiple Concurrent Recordings: Choose the Right Name to Avoid Mixing Data

A JVM can have two recordings:

```text
Recording 1: name=Baseline     (running)
Recording 2: name=IncidentCpu  (running)
```

If you run:

```bash
jcmd 12345 JFR.dump filename=all.jfr
```

on many JDKs, omitting `name` can dump data from **all recordings**, which is not always what you want. When targeting a specific recording, specify it explicitly:

```bash
jcmd 12345 JFR.dump name=IncidentCpu filename=cpu-snapshot.jfr
jcmd 12345 JFR.stop name=IncidentCpu
```

Then `Baseline` can keep running. Do not run `JFR.stop` without a name expecting it to pick the "most recent recording." On modern JDKs, omitting the name stops nothing or returns an error/missing-parameter message depending on runtime. **The safest practice is to always pass a name confirmed via `JFR.check`.**

### Recording ID vs. Name

`JFR.check` can display both a numeric ID and a name. Names are convenient in runbooks, though if multiple people/operators start recordings concurrently, enforce unique naming conventions and record PID/start time. Never stop by name without checking first, lest you stop another team's recording.

## 9. Sequence: Dump–Stop vs. Stop–Dump

**Correct if you want a snapshot before stopping:**

```bash
jcmd 12345 JFR.dump name=IncidentProfile filename=incident.jfr
jcmd 12345 JFR.stop name=IncidentProfile
```

**Correct if you want a single step to stop and save:**

```bash
jcmd 12345 JFR.stop name=IncidentProfile filename=incident-final.jfr
```

**Wrong expectation:**

```bash
jcmd 12345 JFR.stop name=IncidentProfile
jcmd 12345 JFR.dump name=IncidentProfile filename=too-late.jfr
```

At this point the recording is already stopped, so you cannot dump from it as if it were still running. If data was not saved during stop, un-exported data may already be lost.

### When Continuing to Record After a Dump

```bash
jcmd 12345 JFR.dump name=IncidentProfile filename=first.jfr
# Continue investigating while the recording is still running.
jcmd 12345 JFR.dump name=IncidentProfile filename=second.jfr
jcmd 12345 JFR.stop name=IncidentProfile filename=final.jfr
```

Snapshot files can contain **overlapping time ranges** rather than strictly disjoint slices. When merging reports, avoid double-counting events across multiple snapshots from the same recording.

## 10. Analyzing the JFR File After Dumping

The `jfr` CLI tool ships with the JDK for reading/inspecting `.jfr` files.

```bash
jfr summary snapshot.jfr
jfr print --events demo.LessonPulse snapshot.jfr
```

- `jfr summary`: summarizes event types, counts, and basic recording info.
- `jfr print`: prints filtered events to inspect data fields.
- Newer JDKs include additional analysis modes; **do not treat those new options as Java 11 requirements**.
- JDK Mission Control (JMC) provides a GUI suited for CPU, memory, GC, thread, and timeline analysis; how files are opened may vary by JMC version.

### Questions Answerable From JFR

| Issue | Events/Signals to Inspect | Notes |
| --- | --- | --- |
| CPU spike | Execution sampling, CPU load, thread states | Sampling is not 100% of method invocations |
| GC pause | GC events, heap summary, allocation data | Distinguish pause time from object allocation |
| Thread blocking | Java monitor, thread park, lock-related events | Events have thresholds and may be incomplete |
| Slow I/O | File read/write, socket read/write events | Check thresholds and sensitive host/path info |
| Rising exceptions | Exception throw/error events if enabled | Increases overhead if enabled heavily |
| Abnormal class loading | Class load/unload events | Inspect JFR configuration and startup |
| Business latency | Custom JFR events with duration | Never record tokens, PII, or sensitive request payloads |

Do not jump from "JFR shows no event X" to "X never happened": the event could be disabled, above threshold, missed by sampling, or evicted by retention.

## 11. Help Commands and Discovering Capabilities on a Real JVM

### Commands Worth Knowing

```bash
jcmd -l
jcmd 12345 help
jcmd 12345 help JFR.start
jcmd 12345 help JFR.check
jcmd 12345 help JFR.dump
jcmd 12345 help JFR.stop
```

**Do not use options absent from the target JVM's help output.** JDK 11 differs from JDK 25 in several added features. Even if web docs show a newer option, the target runtime ultimately determines what works.

### Current Documentation vs. Java 11 Documentation

Some older online tutorials on Java Flight Recorder mention commercial licensing, unlock flags, or historical recorder tools. Those instructions **are no longer the standard path for modern OpenJDK 11+** and should not be followed.

Java 11 APIs:

- `jdk.jfr.Event`, `@Name`, `@Label`, `@Category`, and `Recording`.
- `jdk.jfr.consumer.RecordingFile` to read recording files programmatically when needed.
- `jcmd PID JFR.start/check/dump/stop`, along with `jfr summary/print`.

You are not required to write Java API code for these basic operational tasks; `jcmd` suffices to start, check, dump, and stop a recording on a running JVM.

## 12. Optimizing Overhead and Event Granularity

There is no single best JFR configuration for every workload. Decide based on the **investigation goal**:

| Goal | Recording Suggestion | Risks to Control |
| --- | --- | --- |
| All-day baseline | `settings=default`, appropriate maxage/maxsize | Repository size, retention, and sensitive data |
| 2-minute CPU hotspot | `settings=profile duration=2m` | Sampling/stack traces raise overhead |
| Sudden GC spike | Rolling baseline + `JFR.dump` on alert | Dump uses I/O; older windows may already be evicted |
| Memory leak | Short profile and relevant events; consider GC roots | GC root paths are very expensive on large heaps |
| Custom business metric | JFR Event API with restricted schema | Sensitive payloads and high-frequency events |
| Shipping debug file to support | Snapshot with controlled access | JFR data does not auto-redact PII/credentials |

**Overhead depends on configuration**, event rate, thread count, workload, JDK, and enabled analyses. Do not treat a fixed percentage from another article as a production SLA guarantee.

### Why `duration` and Retention Differ

- `duration=2m`: recording auto-stops after that span.
- `maxage=10m`: limits **how long data is kept** in the repository while recording.
- `maxsize=64m`: limits **retained data volume**.
- `dumponexit=true`: attempts to dump on JVM exit where supported/configured; not a substitute for verified dumps if the app crashes or is hard-killed.

Do not think `maxage=10m` will automatically **stop** the recording after 10 minutes. It is a retention limit, not a recording timeout.

## 13. Security and Production Operations

A JFR file can contain:

- Class/method names, thread names, stack traces, and file paths.
- Hostnames, sockets/ports, and I/O metadata.
- Application-defined custom event payloads.
- Information correlating to workloads, transactions, or specific users if your custom events include them.

**Do not assume JFR redacts any of that automatically.** For production:

1. Grant `jcmd` attach permissions only to authorized operators/service accounts.
2. Never use PID `0` to affect all JVMs unintentionally.
3. Write files to access-restricted directories, avoiding uncontrolled shared `/tmp` when contents are sensitive.
4. Use encryption at rest and in transit, restricting who can open or download files.
5. Define retention and deletion workflows once an incident ends.
6. Design custom JFR events **without credentials, request bodies, or unnecessary PII**.
7. Monitor overhead, memory/disk repository usage, and concurrent recording count.
8. In containers, verify mounts, disk pressure, user namespaces, and attach policies.
9. Record PID, hostname/node, start/end timestamps, and JDK version alongside stored artifacts.
10. Before sending files to third parties, review contents and sharing approvals first.

A recording should never run indefinitely without ownership, retention, and disk monitoring. **Starting a recording is an operational diagnostic action on a live JVM** and must be governed like any other operational change.

## 14. Common Errors and How to Handle Them

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| `jcmd -l` does not list the JVM | Different user, namespace/container, or attach disabled | Check PID/OS user, container PID namespace, and attach policy |
| `Could not attach` / permission denied | OS permissions or JVM blocking attach | Run under matching account/host, review security policy |
| `Unknown diagnostic command` | JVM/provider lacks command or typo | `jcmd PID help`, verify JDK |
| `JFR.start` reports duplicate name or invalid parameters | Recording name/options conflict | `JFR.check` and adjust name/settings |
| `JFR.start maxsize=...` error | Value smaller than chunk limit or invalid suffix | Check `help JFR.start` and raise size accordingly |
| `JFR.check` shows no recording | Wrong PID, recording stopped/auto-finished, or start failed | Verify target process and `duration` |
| `JFR.dump` produces no file | Wrong path, missing write permissions, disk full, broken shell quoting | Use proper path and inspect `jcmd` output |
| File appears in another directory | Relative filename resolved by target JVM | Check returned path; use exact absolute path |
| `JFR.dump` succeeds with few events | Events disabled, sampling/threshold, started too late, or evicted | Check settings, start time, and `jfr summary` |
| `JFR.stop` produces no file | `filename` omitted and no prior dump | Dump beforehand or stop with `filename` |
| Dump after stop fails | Recording is no longer running | Dump before stop or save during stop |
| `jfr summary` cannot read file | Empty/truncated/corrupt file, or incompatible JDK tool | Check size, format, and matching JDK tools |
| Custom event missing | Recording not started, event disabled, or dumped too early | Check settings and capture window |
| High overhead | `profile`, excessive events, stack traces/GC roots | Narrow scope, raise thresholds, shorten duration, measure |
| JFR writes many files and fills disk | Unmanaged repository/exports | Set `maxage/maxsize` + expire exports per retention |
| Operator stops wrong recording | Multiple recordings, unclear names | `JFR.check` first, then stop by exact name |
| Windows path with spaces fails | Shell splits `filename` argument | Quote/escape properly or use a relative path in target JVM |
| JFR lacks events from before incident | Wasn't recording then or old data evicted | Rolling baseline, proper retention, and timely dump triggers |

**Do not use outdated workarounds** like commercial unlock flags on modern Java 11+; check the actual JDK/provider and command help.

## 15. Real-World Operational Scenarios

### Scenario A — Rolling Baseline, Dump on Incident

You have a long-running Java service and want to keep recent minutes of data:

```bash
jcmd 12345 JFR.start name=Baseline settings=default disk=true maxage=15m maxsize=128m
```

When an incident occurs:

```bash
jcmd 12345 JFR.check
jcmd 12345 JFR.dump name=Baseline filename=incident-snapshot.jfr
```

After the snapshot, `Baseline` keeps running unless stopped. This captures context around the incident without restarting the service for diagnostics.

### Scenario B — Short-Term CPU Profile

```bash
jcmd 12345 JFR.start name=CpuSpike settings=profile duration=2m filename=cpu-spike.jfr
```

At the end of `duration`, the recording stops automatically and you can inspect the file. If you need an early dump before expiry, run `JFR.dump name=CpuSpike filename=partial-cpu.jfr` while the recording is still running.

### Scenario C — Snapshot First, Then Stop and Save

```bash
jcmd 12345 JFR.start name=Investigate settings=profile disk=true maxage=5m maxsize=64m
jcmd 12345 JFR.check
jcmd 12345 JFR.dump name=Investigate filename=before-stop.jfr
jcmd 12345 JFR.stop name=Investigate filename=final.jfr
```

The two files can contain overlapping event ranges. Do not sum their event counts as two independent intervals without reconciling timestamps.

## 16. Exercises and Answers

**Exercise 1.** Which command starts a new recording on a running JVM? **`jcmd PID JFR.start`**, with settings/name as needed.

**Exercise 2.** Does `JFR.check` stop or export a file? **No.** It inspects recording state.

**Exercise 3.** Does `JFR.dump` stop a recording? **No**; it only creates a snapshot. The recording continues unless stopped.

**Exercise 4.** How do you stop and save data in a single command? Use **`JFR.stop name=... filename=...`** if the runtime supports that syntax.

**Exercise 5.** Why might `JFR.stop name=Demo` produce no file? If `filename` was omitted and no prior dump occurred, data may be discarded.

**Exercise 6.** Is `settings=default` or `settings=profile` generally better for a long-term baseline? **`default`**, because it targets lower overhead; still measure under your workload.

**Exercise 7.** Does `maxage=10m` automatically stop a recording after 10 minutes? **No**; it is a retention window, not a duration.

**Exercise 8.** A JVM has `Baseline` and `Incident` recordings. To dump only `Incident`, what should you write? **`JFR.dump name=Incident filename=incident.jfr`**.

**Exercise 9.** You run `jcmd` from a different directory than the JVM and don't see `snapshot.jfr` in your terminal directory. Why? A relative path may be resolved by the target JVM against the **target's working directory**; check `jcmd` output.

**Exercise 10.** `JFR.dump` creates a valid file, yet your custom event is missing. Can you conclude the app never emitted it? **No**; the event might not have been enabled, might have occurred outside the recording window, or might have been evicted by retention.

**Exercise 11.** Should you pass `-XX:+UnlockCommercialFeatures` to enable JFR on modern JDK 11+? **No**; that is obsolete historical guidance.

**Exercise 12.** Can a `.jfr` file be treated as completely non-sensitive data and posted on a public ticket? **No**; inspect contents, enforce access controls, set retention, and protect sensitive info.

### Pre-Production Operation Checklist

1. Verified the **exact host, user, JVM, and PID**?
2. Read `jcmd PID help JFR.start/check/dump/stop` on the live runtime?
3. Assigned a **unique name** and logged recording ID/time?
4. Is `settings=default` vs `profile` appropriate for the goal?
5. Set `duration/maxage/maxsize` limits and measured overhead?
6. Clearly understood `JFR.dump` **does not stop**, whereas `JFR.stop` **stops**?
7. Planned the **file path** and verified write permissions of the target JVM?
8. Verified the dumped file using `jfr summary`/JMC?
9. Avoided overly verbose events, GC root paths, and unnecessary overhead?
10. Protected, encrypted, access-controlled, and scheduled deletion for the JFR file?
11. Tested against **JDK 11** if committing to runtime 11, beyond `javac --release 11`?
12. Avoided obsolete commercial instructions/flags?

## Official Documentation and Reference Sources

- [Oracle Java SE 11 — jcmd Tool](https://docs.oracle.com/en/java/javase/11/tools/jcmd.html): JFR diagnostic commands and Java 11 syntax.
- [Oracle Java SE 25 — jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `JFR.start/check/dump/stop` and current options.
- [Oracle Java SE 25 — jfr Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): reading and analyzing recording files.
- [Oracle Java SE 11 — jdk.jfr Package](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/package-summary.html): Event/Recording APIs for JFR.
- [Oracle Java SE 11 — Event](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html): custom events, `commit()`, metadata.
- [Oracle Java SE 11 — Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): controlling recordings via Java API.
- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): integrating JFR into OpenJDK 11.
- [dev.java — Introduction to JDK Flight Recorder](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/intro/): how to use JFR, event data model, and operational characteristics.
- [JDK Mission Control](https://openjdk.org/projects/jmc/): GUI tool for analyzing recordings.

**Conclusion:** `JFR.start` begins collecting events; `JFR.check` lists active recordings; `JFR.dump` exports a snapshot **without stopping**; `JFR.stop` ends a recording and should be paired with a clear data-saving strategy. On Java 11+, this remains the standard current JFR workflow. Above all: **right PID, right recording name, appropriate settings, bounded time/size, and protected `.jfr` files**.
