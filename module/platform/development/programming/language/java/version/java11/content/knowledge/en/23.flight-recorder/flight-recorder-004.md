# Starting JDK Flight Recorder via Launcher Options (Java 11+)

## 1. The Problem: Capturing JVM Activity Right From Startup

When a Java service hits issues that only happen during startup—long warm-up times, lock contention, class loading, heavy object allocation, garbage collection, or a slow operation before monitoring can attach—waiting for the application to stabilize before enabling a profiler can miss the events you need to observe.

**JDK Flight Recorder (JFR)** is a mechanism for recording **events** from the JVM, JDK, and application at relatively low overhead. JFR is part of OpenJDK/modern JDKs; it was contributed to OpenJDK in **Java 11** (JEP 328). The way to start a recording **right from the Java launcher** is to pass the JVM option:

~~~text
-XX:StartFlightRecording=param=value,param=value,...
~~~

Rule of thumb: **the option must be passed to the JVM before the main class name, before `-jar`, or before `-m`**. It is a **Java HotSpot JVM** option, not an argument passed into `main`'s `String[] args`.

General example:

~~~bash
java -XX:StartFlightRecording=name=startup,settings=profile,duration=30s,filename=startup.jfr -jar app.jar
~~~

That command **starts the JVM alongside a recording** named `startup` using the `profile` event configuration, automatically stopping after about 30 seconds and writing the result to `startup.jfr`. It assumes `app.jar` is a valid executable JAR, the JVM stays alive long enough for the recording to run, and the target directory is writable. If the app exits early without `dumponexit`, **do not expect a complete file**.

### Why Say "JDK Flight Recorder" Rather Than an External Profiler?

JFR produces recordings of runtime activity (GC, threads, I/O, CPU samples, JVM events...) plus custom events emitted by the application. It is a **JVM built-in event recorder**, requiring no separate Java agent and is neither a **heap dump** nor a "log of every single method call."

Since Java 11, JFR is available for production use without relying on old commercial-feature unlock mechanisms. **Do not instruct using `-XX:+UnlockCommercialFeatures` or `-XX:+FlightRecorder` as prerequisites to start JFR.** The current approaches are `-XX:StartFlightRecording`, `jcmd JFR.start` after startup, or the `jdk.jfr` API for specialized applications.

## 2. Relationship Between Launcher, JVM, Recording, and `.jfr` File

A JFR recording has **its own lifecycle**: configured, optionally delayed, running, stopped, or dumped to a file. A JVM can have multiple independent recordings. When `-XX:StartFlightRecording` is passed, the launcher asks the JVM to **create/start the recording during startup**, without application code calling `Recording.start()`.

~~~text
Terminal / Service manager / Container
               |
               | java -XX:StartFlightRecording=... -jar app.jar
               v
            Java launcher
               |
               v
            JVM startup
               |
               +--> JDK Flight Recorder
               |       |
               |       +--> .jfc config: which events get recorded?
               |       +--> buffers and temporary repository (when disk enabled)
               |       +--> recording: name, duration, delay, data limits
               |       +--> dump/stop --> startup.jfr (binary file)
               |
               +--> application main(...)
                       |
                       +--> JVM work and application events
~~~

**Distinguish two file/directory concepts:**

- **JFR repository:** where **temporary** data chunks are stored during recording when disk mode is enabled.
- **`filename=...`:** output `.jfr` file written when the recording is dumped/stopped per policy. It is **not** a text log appended line by line while the app runs.

Therefore, with `dumponexit=true`, you normally will not see complete contents in the destination file **until the JVM exits cleanly**. With `duration=...`, the file is written when the recording finishes; to extract data while the recording is still running, use `jcmd <pid> JFR.dump ...`.

A JFR file is a **binary format**. Use `jfr summary`, `jfr print`, `jdk.jfr.consumer`, or tools like **JDK Mission Control** to read it; do not open or edit it as a text log.

## 3. Exact Launcher Syntax

### 3.1. Where to Place `-XX:StartFlightRecording`?

With classes on the classpath:

~~~bash
java -XX:StartFlightRecording=name=boot,settings=default,dumponexit=true,filename=boot.jfr -cp out com.example.Main
~~~

With an executable JAR:

~~~bash
java -XX:StartFlightRecording=name=boot,settings=default,dumponexit=true,filename=boot.jfr -jar app.jar
~~~

With a module entry point:

~~~bash
java -XX:StartFlightRecording=name=boot,settings=default,dumponexit=true,filename=boot.jfr -m com.example.app/com.example.Main
~~~

These are **three illustrative commands for three launch modes**, not three commands to run sequentially. They assume the class/JAR/module actually exists.

### 3.2. Common Placement Mistake

~~~bash
java -jar app.jar -XX:StartFlightRecording=name=boot
~~~

**Anti-example:** the option sits **after `app.jar`**. The Java launcher passes tokens after the JAR as **application arguments**, not JVM options. As a result, the app receives `-XX:StartFlightRecording=...` inside `args` and JFR **is not activated as intended**.

A related trap is the difference between `JAVA_OPTS`/`JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS` and direct arguments: environment variables only take effect if the launcher or wrapper reads them properly. Specifically, **`JAVA_OPTS` is not automatically recognized by the JVM itself everywhere**; many wrapper scripts read it, while many invocations do not. Always verify the actual final Java command line inside your container or service manager.

### 3.3. Equals Signs and Commas

Format used in examples:

~~~text
-XX:StartFlightRecording=name=myrecording,settings=profile,delay=10s,duration=60s,filename=recordings/startup.jfr
~~~

- A single `-XX:StartFlightRecording=...` contains multiple `key=value` pairs.
- Pairs are **comma-separated**, not space-separated.
- Common time units: `s` (seconds), `m` (minutes), `h` (hours), `d` (days) depending on the parameter.
- Specify a concrete filename/path and verify write permissions.
- `-XX:StartFlightRecording` has been available since Java 11 and remains supported; newer JDKs also show a colon-separated form `-XX:StartFlightRecording:...`. For code/launchers targeting Java 11, use the `=` form documented and tested for JDK 11.

**Paths with spaces:** quote the **entire JVM argument** in the shell; do not split `filename=...` into a separate argument. Example in PowerShell:

~~~powershell
java "-XX:StartFlightRecording=name=boot,filename=C:\Program Data\jfr\boot.jfr,dumponexit=true,settings=default" -jar app.jar
~~~

This command only illustrates **quoting**; the directory must already exist with matching permissions. If a path contains commas, check the escaping/quoting rules of your JFR option parser rather than assuming every path parses cleanly as `filename`.

## 4. Most Important Parameters of `StartFlightRecording`

| Parameter | Purpose | How to Choose |
| --- | --- | --- |
| `name=<id>` | Names the recording | Easy to manage via `jcmd JFR.check/dump/stop`, e.g., `name=startup` |
| `settings=default` | Uses `default.jfc` configuration | Low overhead, suitable for continuous recording or baseline |
| `settings=profile` | Uses `profile.jfc` configuration | More events/detail; use short-term for profiling |
| `settings=<file.jfc>` | Uses a custom event-settings file | When fine control over events, thresholds, stacktraces, or sampling rate is needed |
| `delay=10s` | Delays starting the recording after JVM launch | Skip warm-up if targeting steady-state behavior |
| `duration=60s` | Auto-stops recording after the time span | Suitable for capturing a bounded time window |
| `filename=path` | Output path on stop/dump | Directory must exist and be writable; not a live log file |
| `dumponexit=true` | Dumps on clean JVM shutdown | Suits short programs or long rolling recordings needing exit data |
| `disk=true` | Writes temporary data to disk repository | Suits long recordings and disk-backed retention limits |
| `maxage=1h` | Retains at most 1 hour of data on disk | Useful for continuous rolling capture; requires `disk=true` |
| `maxsize=128m` | Caps retained data size on disk | Prevents unbounded disk growth; requires `disk=true` |
| `path-to-gc-roots=true` | Collects paths to GC roots at recording end | Expensive; enable intentionally only for leak analysis |

### `settings=default` and `settings=profile`

The JDK ships two built-in configurations under `<JAVA_HOME>/lib/jfr`:

- **`default.jfc`**: balances data and overhead for long-running recordings. This is the default when `settings` is omitted.
- **`profile.jfc`**: enables more events/data for deeper analysis, typically with higher overhead; keep it time-bounded and test under realistic load.

**Do not assign one fixed overhead percentage to every application.** JFR is built to be very lightweight, but cost depends on workload, event count, stacktraces, allocation rate, thresholds, and active recordings. A custom JFC enabling many events can consume substantial resources.

**Do not modify the JDK's `default.jfc`/`profile.jfc` directly.** If you need custom settings, make a copy or use configuration tools, store it in your application config directory, and pass `settings=/path/to/my.jfc`. This keeps deployments reproducible across JDK upgrades.

### `duration`, `delay`, and `dumponexit`

These three parameters have distinct meanings:

~~~text
JVM start ─── delay=10s ─── Recording start ─── duration=30s ─── Stop + dump
     |
     └── if the app exits early, the recording may not start or finish in time
~~~

- `delay` is measured from launch to the scheduled recording start time.
- `duration` bounds **recording runtime**, not total application runtime.
- `dumponexit` acts when the JVM **exits cleanly** while the recording still exists; it is not guaranteed on `kill -9`, container OOM-kill, power failure, or hard crash.
- With `duration=...` and `filename=...`, the recording can finish and write the file before the app exits. For very short programs, use `dumponexit=true` to ensure a dump on normal shutdown.
- With `delay`, if the app finishes before the delay expires, you may end up with no useful data to analyze.

**Do not mistake `duration=60s` for "the JVM will stop after 60s."** The JVM and application continue running after the recording stops if work remains.

### `disk`, `maxage`, and `maxsize`

Long-running recordings can accumulate significant data. With `disk=true`, JFR uses a repository to store temporary chunks. `maxage` and `maxsize` limit **how much data is retained**, typically evicting older chunks when limits are exceeded to preserve the latest window.

~~~bash
java -XX:StartFlightRecording=name=rolling,settings=default,disk=true,maxage=1h,maxsize=128m,dumponexit=true,filename=rolling.jfr -jar app.jar
~~~

**Production-like illustration:** each instance needs its own path, file permissions, and retention/cleanup policy. This does **not** ensure `rolling.jfr` is continuously present on disk while the JVM is running; to grab a snapshot before exit, use `JFR.dump`.

Note that `maxsize` must satisfy the minimum chunk size/`maxchunksize` constraint of the actual JVM. Setting it too small may cause the launcher to reject it. You do not need to tune `-XX:FlightRecorderOptions` for basic exercises; those are extra options for buffer/repository management, not a replacement for `StartFlightRecording`.

## 5. Three Common Recording Startup Scenarios

### Scenario A — Capture a Bounded Time Window

To record for 60 seconds, starting after 20 seconds of warm-up:

~~~bash
java -XX:StartFlightRecording=name=profile-start,settings=profile,delay=20s,duration=60s,disk=true,filename=recordings/startup-60s.jfr -jar app.jar
~~~

This is an **illustrative command**: the `recordings` directory must exist and the app must run at least until the recording ends. On Windows command lines, adjust slashes/paths accordingly and quote the JVM option string if the path contains spaces.

If the app keeps running past 80 seconds, the recording stops and writes the final file; the JVM **does not shut down**. To get a snapshot earlier, use `jcmd` to dump.

### Scenario B — Record From Startup Until Shutdown

To observe the full lifecycle of a short-lived program:

~~~bash
java -XX:StartFlightRecording=name=boot,settings=profile,disk=true,dumponexit=true,filename=recordings/boot.jfr -jar app.jar
~~~

`dumponexit=true` saves the recording when the JVM exits normally or through a handled shutdown flow. Do not rely solely on this option when data is needed **even if the process is `kill -9`'d or crashes**; pair it with periodic dumps, a rolling repository, and an external collection mechanism.

### Scenario C — Long-Running Rolling Recording, Dumped Only on Incident

~~~bash
java -XX:StartFlightRecording=name=rolling,settings=default,disk=true,maxage=2h,maxsize=256m -jar app.jar
~~~

Once the JVM is running, grab a snapshot using:

~~~bash
jcmd <PID> JFR.check
jcmd <PID> JFR.dump name=rolling filename=recordings/incident.jfr
~~~

**`<PID>` in those two commands is a documentation placeholder**; replace it with the numeric PID of the live Java process—do not paste literal `<PID>` into a shell where `<` and `>` mean redirection. `JFR.dump` captures a snapshot of the active recording **without stopping it**. Check `jcmd` output to verify the real output path and write permissions.

`jcmd` must run on **the same machine/appropriate process namespace** as the JVM with proper attach permissions (usually the same user). Containers, sandboxes, process isolation, and JVM policies may restrict attach; do not design workflows requiring external attach if production disallows it.

## 6. Runnable Java 11 Example Proving the Launcher Actually Starts the Recording

Below is a program that runs for over 3 seconds **without using any API to start JFR itself**. It only:

1. Checks whether a recording object was configured by the launcher via `FlightRecorder.getFlightRecorder().getRecordings()`.
2. Emits **8 application events** named `demo.StartupPulse` using the Java 11 `jdk.jfr.Event` API.
3. Prints two simple lines you can verify cleanly, independent of JVM logs.

**Note:** `getRecordings()` may include a recording **scheduled with a delay** that has not started capturing events yet. The line `recordingPresent=true` proves a recording is registered in the JVM, **not** that every event was written to file; verify with `jfr summary/print`.

### File `LauncherRecordingDemo.java`

~~~java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.FlightRecorder;
import jdk.jfr.Label;
import jdk.jfr.Name;

public class LauncherRecordingDemo {
    @Name("demo.StartupPulse")
    @Label("Demo startup pulse")
    @Category({"Tutorial", "Startup"})
    static class StartupPulse extends Event {
        @Label("Step") int step;
    }

    public static void main(String[] args) throws InterruptedException {
        System.out.println("recordingPresent="
                + !FlightRecorder.getFlightRecorder().getRecordings().isEmpty());
        for (int i = 1; i <= 8; i++) {
            StartupPulse pulse = new StartupPulse();
            pulse.step = i;
            pulse.begin();
            Thread.sleep(450);
            pulse.commit();
        }
        System.out.println("pulsesEmitted=8");
    }
}
~~~

**This code compiles on Java 11.** `@Name` sets the event name for `jfr print --events ...`; `@Label` and `@Category` supply analysis metadata. `pulse.begin()`/`pulse.commit()` bracket the event's duration. Each loop iteration waits roughly 450 ms, totaling ~3.6 seconds across 8 iterations plus runtime overhead.

Do not put secrets, tokens, or user data payloads in custom events. Recorded events can contain sensitive diagnostic info such as thread names, file paths, method names, and stacktraces.

### Compile

~~~bash
javac --release 11 LauncherRecordingDemo.java
~~~

Use JDK 11+ containing the `jdk.jfr` module. On standard JDKs, this module is built in and included in the default module set. If running on a custom `jlink` runtime image, make sure JFR and analysis tools are included appropriately; do not assume every minimal image includes the `jfr` binary.

### Test Run 1 — Auto-Dump on JVM Exit

~~~bash
java -XX:StartFlightRecording=name=boot,settings=profile,disk=true,dumponexit=true,filename=boot.jfr LauncherRecordingDemo
~~~

After clean JVM exit, inspect:

~~~bash
jfr summary boot.jfr
jfr print --events demo.StartupPulse boot.jfr
~~~

**Two stdout lines printed by the Java program, verified on JDK 24 after compiling with `javac --release 11`:**

~~~text
recordingPresent=true
pulsesEmitted=8
~~~

**The JFR launcher may also log `[info][jfr,startup]` lines**, showing the PID, recording name, and `jcmd` instructions. Those lines **are not part of the two stdout lines printed by the application** and may vary by JDK version, OS, and logging configuration.

In our test run, `boot.jfr` was created successfully and `jfr summary` listed **`demo.StartupPulse` with 8 events**. That is an observed result in the test environment, **not a guarantee that the count is always 8 if you change settings or timeouts**.

### Test Run 2 — `delay` and `duration`

~~~bash
java -XX:StartFlightRecording=name=timed,settings=profile,disk=true,delay=1s,duration=2s,filename=timed.jfr LauncherRecordingDemo
~~~

The program still prints:

~~~text
recordingPresent=true
pulsesEmitted=8
~~~

However, because the recording starts **after about 1 second** and runs for **about 2 seconds**, `timed.jfr` **will not necessarily contain all eight** `StartupPulse` events. In the JDK 24 test environment, `jfr summary timed.jfr` found **4 `demo.StartupPulse` events**. That is an **observed value, not a fixed requirement**: compiler, JVM, scheduler, JFR initialization time, and commit timing can change the exact count.

~~~bash
jfr summary timed.jfr
jfr print --events demo.StartupPulse timed.jfr
~~~

**PASS criteria:** `timed.jfr` exists after the recording window, `jfr summary` reads it cleanly, and on an unloaded test machine it contains events from the active recording window. Do not hardcode an assertion for exactly 4 events across every run or JDK.

### Reading Part of an Event's Contents

`jfr print --events demo.StartupPulse timed.jfr` can produce output similar to (abbreviated, not full output):

~~~text
demo.StartupPulse {
  startTime = ...
  step = 4
  eventThread = "main" (...)
  stackTrace = [...]
}
~~~

Timestamps, Java thread IDs, and stack trace line numbers will differ. To answer "did the launcher enable the recording?", **a readable file with the expected events present** is stronger proof than just seeing the flag passed.

## 7. Reading and Evaluating Recordings After File Creation

The JDK provides the **`jfr`** tool for reading recording files offline:

| Command | Purpose | When to Use |
| --- | --- | --- |
| `jfr summary recording.jfr` | Summarizes event counts and data sizes | Verify valid file, list event types |
| `jfr print recording.jfr` | Prints all event data as text | Only for small files; output can be huge |
| `jfr print --events demo.StartupPulse recording.jfr` | Filters events by name | Inspect specific custom events |
| `jfr print --events jdk.CPULoad recording.jfr` | Filters a JVM event type if present | Inspect CPU load when event was enabled |
| `jfr metadata recording.jfr` | Displays event type schemas | When event fields/metadata are unknown |
| JDK Mission Control (JMC) | Visualizes event timeline, GC, threads, hotspots | When deep interactive analysis is needed |

**`jfr` is a file reader; it does not start a recording in a running JVM.** To start a recording at launch, use the **launcher** as covered here. For an already running JVM, use **`jcmd JFR.start`** if permitted. Do not confuse the two tools.

`jfr summary` does not guarantee every event type has data: that depends on `settings`, recording duration, sampling thresholds, and workload. For example, GC events may be completely absent if no GC occurred during the captured window.

### File Missing From Current Directory?

Check:

1. The command actually placed `java -XX:StartFlightRecording=...` **before** `-jar`/main class.
2. The JVM ran long enough relative to `delay` and `duration`.
3. `dumponexit=true` was set if relying on shutdown dumping.
4. Relative `filename` paths resolve against the **process working directory**, not the source file or JAR directory.
5. The directory exists, the JVM user has write permission, and disk space is available.
6. The JVM can write the repository without hitting disk quota/permission restrictions.
7. Multiple processes are not overwriting the same filename, and the file was not dumped elsewhere.
8. The file is truly a valid `.jfr`: verify with `jfr summary`.

Not seeing a file at the expected path **does not prove JFR recorded zero events**; the recording might still be running in the temporary repository, or `filename`/working directory might differ. Distinguish an active recording from a dumped file.

## 8. Inspecting Running Recordings with `jcmd`

After launching a JVM with `name=rolling`:

~~~bash
jcmd 12345 JFR.check
jcmd 12345 JFR.dump name=rolling filename=incident.jfr
~~~

**`12345` is an example PID**; replace it with the real Java PID. `JFR.check` lists running or scheduled recordings with configuration details; `JFR.dump` writes a snapshot from an existing recording. `JFR.dump` **is not `JFR.stop`**: dumping does not automatically stop a running recording.

To stop a named recording:

~~~bash
jcmd 12345 JFR.stop name=rolling
~~~

And when a JVM is already running **without launcher JFR** and you want to start a new recording:

~~~bash
jcmd 12345 JFR.start name=on-demand settings=profile duration=60s filename=on-demand.jfr
~~~

These are **operational templates** requiring a real PID, attach permissions, and a writable directory. Read `jcmd`'s output text to confirm the actual recording name/ID; do not assume `name=...` matches without checking.

### Launcher Recording vs. `jcmd` Recording

| Situation | Approach | Characteristics |
| --- | --- | --- |
| Need data right from startup | `-XX:StartFlightRecording=...` | No attach delay, active per launch config |
| JVM already running, need fresh diagnostics | `jcmd <pid> JFR.start ...` | May miss events that happened before attach |
| Need to confirm a recording is still active | `jcmd <pid> JFR.check` | Checks status |
| Need a snapshot without stopping | `jcmd <pid> JFR.dump ...` | Creates a file for analysis |
| Want to stop a recording | `jcmd <pid> JFR.stop name=...` | Ends the recording via command |
| Already have a file, need statistics | `jfr summary file.jfr` | No JVM attach required |

Depending on JVM/configuration, attach may be disabled or restricted by the OS/container. Do not treat `jcmd` as universally usable from any host against any Java process. With launcher JFR, you can pre-configure capture even when external attach is disallowed.

## 9. Choosing Configurations in Real Operations

### Short Analysis: Prefer `profile` with `duration`

When investigating a specific phase:

~~~bash
java -XX:StartFlightRecording=name=profile,settings=profile,delay=10s,duration=2m,filename=recordings/profile.jfr -jar app.jar
~~~

Keep the window tight enough to avoid huge files. If the issue happens at startup, do not add a `delay` that misses it; start immediately or adjust your startup plan to match.

### Long-Term Observation: Prefer `default`, Bound Data

~~~bash
java -XX:StartFlightRecording=name=service,settings=default,disk=true,maxage=2h,maxsize=256m -jar app.jar
~~~

These limits govern the **recording repository**, not your organization's incident archive retention policy. For retrospective incident investigations, define how dumps are taken (by trigger, schedule, or operator) and rotate/expire final files on a schedule.

**Overhead depends on workload.** `default` is designed for low overhead and continuous use, yet it never guarantees staying below a single fixed percentage everywhere; test under representative load.

### Custom `.jfc`

When custom events or thresholds are required:

~~~bash
java -XX:StartFlightRecording=name=custom,settings=conf/app-jfr.jfc,duration=90s,filename=recordings/custom.jfr -jar app.jar
~~~

This assumes `conf/app-jfr.jfc` **already exists and is valid**. Derive custom files from `default.jfc` or `profile.jfc` under version-controlled config rather than editing JDK templates. Some `jfr configure` CLI capabilities from newer JDKs do not exist in the same form across all Java 11 deployments; when targeting Java 11, maintain a compatible `.jfc` and validate it on the target runtime.

**Do not enable all event types and all stack traces by default in production.** High-frequency events, dense allocation sampling, or sensitive payloads can inflate overhead and file size.

## 10. Data Security and JFR File Management

JFR must not be treated as "harmless metrics only." A recording can include class/package names, stack traces, file paths, thread names, system properties, environment metadata, and **custom event payloads**. Depending on event types and collection policies, this can expose system internals or request details.

Operational rules:

- Write only to directories with **restricted access permissions**; never place `.jfr` files under a web root or public static folder.
- Grant `jcmd`/diagnostic attach access only to authorized personnel/processes; do not grant broad privileges just to check CPU.
- Never put tokens, passwords, cookies, or customer data into custom JFR event fields.
- Distinguish the **temporary repository** from the **final dump file**; clean up both per policy and compliance requirements.
- Monitor **disk space**, quotas, active recording counts, and created files.
- Give each instance/pod a distinct output path/name to prevent multiple JVMs on a shared volume from overwriting the same `recording.jfr`.
- When containers use ephemeral filesystems, plan how files are copied/exported before pod termination.
- Do not rely solely on `dumponexit=true` for sudden kills; data may not be flushed in time.
- When sharing files for investigation, use an approved file-transfer channel with expiration dates.

### Setting Safe Paths

In shell:

~~~bash
mkdir -p recordings
java -XX:StartFlightRecording=name=boot,settings=default,dumponexit=true,filename=recordings/boot.jfr -jar app.jar
~~~

`mkdir` creates the folder. `java` runs with the current process's permissions; if the user lacks write permission or the volume is mounted read-only, the JVM may fail on startup or dump. In containers or service managers, the working directory often differs from your dev shell; use a pre-provisioned absolute path for predictability.

When running multiple replicas, include an instance ID or PID/timestamp in the path using a naming convention tested on your actual JDK version; do not point multiple replicas at one file on a shared volume expecting their recordings to merge cleanly.

## 11. Common Pitfalls

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Placing `-XX:StartFlightRecording` after `-jar app.jar` | JVM does not treat it as a launcher flag | Place it before `-jar` or main class |
| Thinking `-XX:StartFlightRecording` is Java code | Confusion about where to debug | Separate JVM launch args from application args |
| Setting `duration=5s`, app exits after 1s without `dumponexit` | Final file may not be written | Ensure app lives long enough or add `dumponexit` |
| Setting `delay=10s` to debug a failure in the first 3s | Startup events missed | Start immediately or adjust delay |
| Thinking `duration=30s` stops the JVM | App keeps running | Duration only stops the recording |
| Thinking `filename` is a live log written in real time | Looking for the file too early | Dump/stop file differs from temporary repository |
| Leaving `profile` on forever without measuring overhead | Unnecessary CPU/IO cost | `default` for continuous, `profile` short-term |
| Leaving `disk` retention unbounded | Repository can grow huge | Set `maxage`/`maxsize` and disk quotas |
| Setting `maxage`/`maxsize` with `disk=false` | Limits do not work as expected | Enable `disk=true` for disk rolling |
| Relying on `dumponexit` during `kill -9` | Crash/kill may skip dump | Use snapshots/rolling/collectors |
| Thinking `JFR.dump` always stops the recording | Assuming recording stopped after dump | Distinguish dump from stop |
| Thinking `jfr summary` starts a recording | Does not enable JFR in the app | Use launcher flag or `jcmd JFR.start` |
| Thinking `recordingPresent=true` means all custom events were saved | Recording may be delayed/filtered | Inspect file with `jfr summary/print` |
| Asserting exact 4 custom events after `delay=1s` | Scheduler and timing vary | Assert events within capture window, not hardcoded counts |
| Relying on `JAVA_OPTS` everywhere | Wrapper may ignore that variable | Inspect actual launched command line |
| Missing output directory or write permissions | No JFR file or launcher/dump error | Create directory and grant permissions beforehand |
| Saving JFR files in a public folder | Exposes paths/stacktraces/custom data | Restrict access and enforce retention |
| Copying `-XX:+UnlockCommercialFeatures` from old guides | Outdated/unnecessary for Java 11+ | Use current `-XX:StartFlightRecording` |
| Testing only `java -version` | Does not verify recording runs | Launch app with flag and inspect `.jfr` file |
| Sharing one output path across containers | Files overwrite/collide | Use unique path/name per instance |

## 12. Troubleshooting Workflow When Recordings Fail to Appear

### Case A — No Sign of Any JFR Recording

1. Verify the executable is really a JFR-capable JVM and flags are in the right position.
2. Check JVM startup logs if available; JFR often prints informational messages when enabled.
3. While the app is alive, run `jcmd PID JFR.check` to inspect recording objects.
4. If no recording exists, inspect the `-XX:StartFlightRecording=...` string, commas, `settings`, and user permissions.
5. Do not pile on old obsolete flags and retry blindly.

### Case B — Recording Exists, File Does Not

1. Is the recording still **RUNNING**/scheduled? The file may appear only on stop or dump.
2. Run `jcmd PID JFR.dump name=<name> filename=<path>` if you need a snapshot right away.
3. Check relative paths against the working directory and write permissions.
4. Check whether the JVM reached `duration` without being killed abruptly.
5. Check whether another process overwrote or moved the filename.

### Case C — File Exists, Missing Expected Data

1. Does `settings=default` enable the needed event type? If not, use a controlled custom JFC or `profile`.
2. Did `delay` skip past when the event happened?
3. Was `duration` too short, or did JFR sampling/thresholds filter out the event?
4. Were the events actually committed within the capture time window?
5. Did `maxage`/`maxsize` evict older data from the rolling window?
6. Is the data in another file because you dumped the wrong recording name?

### Case D — File Too Large or Overhead Too High

1. Shorten `duration` for deep diagnostics.
2. Use `settings=default` for always-on recordings.
3. Tune the JFC to enable only truly needed events.
4. Set `disk=true,maxage=...,maxsize=...` for long runs.
5. Measure actual overhead under a representative workload.
6. Ensure `.jfr` dumps do not accumulate without limit on the volume.

**Never treat a JFR issue as an excuse to weaken JVM/OS security controls or open write permissions across the whole filesystem.**

## 13. Pre-Production Launcher Recording Checklist

- [ ] **JDK/runtime:** verified Java 11+ and that the actual JVM/provider supports JFR.
- [ ] **Flag placement:** `-XX:StartFlightRecording=...` appears before main class/`-jar`/`-m`.
- [ ] **Configuration:** recognizable `name`, `settings=default`/`profile` matched to need.
- [ ] **Timing:** `delay` does not miss the bug under investigation; `duration` fits app lifetime.
- [ ] **Dump:** `filename` configured along with `dumponexit` or `duration`/`jcmd JFR.dump`.
- [ ] **Capacity:** repository bounded with `disk=true,maxage,maxsize` for long recordings.
- [ ] **Directory:** path exists, process can write, correct working directory/container mount.
- [ ] **Valid file:** `jfr summary file.jfr` succeeds.
- [ ] **Events:** `jfr print --events ...` shows expected data, not just an empty shell.
- [ ] **Status:** `jcmd PID JFR.check` confirms the recording if the app is running and attachable.
- [ ] **Runtime behavior:** app is not terminated by `duration`; only the recording stops.
- [ ] **Overhead measured:** checked CPU/IO/storage under real load, especially with `profile` or custom JFCs.
- [ ] **Security:** restricted `.jfr` file access, no secrets in custom events.
- [ ] **Failure modes:** planned for app crash, kill, pod restart, or disk full.
- [ ] **Compatibility:** Java samples compiled with `--release 11` and flags verified on the target deployment JDK without assuming newer-JDK-only options.
- [ ] **Incident collection:** mechanism to collect dumps per instance without file collisions.

**Summary:** To start JDK Flight Recorder at startup on Java 11+, place **`-XX:StartFlightRecording=...` before `-jar`/main class**. Use `settings` to pick events, `delay/duration` to control timing and length, `filename/dumponexit` to control file export, and `disk/maxage/maxsize` to cap retained history. **Verify with the actual `.jfr` file and event data**, not just the flag name or a startup log line.

## Official and Current Documentation

- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): integrates JFR into OpenJDK 11.
- [Oracle Java SE 11 — The java Command](https://docs.oracle.com/en/java/javase/11/tools/java.html): syntax for `-XX:StartFlightRecording`, `settings`, `delay`, `duration`, `filename`, `dumponexit`, and related options.
- [Oracle Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): JFR flags maintained in current JDKs and release additions.
- [Oracle Java SE 25 — Troubleshooting Guide, Flight Recorder](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshooting-guide.pdf): startup recordings, continuous recordings, and `jcmd`.
- [Oracle Java SE 11 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/11/troubleshoot/diagnostic-tools.html): JFR, `jcmd`, and diagnostic commands.
- [Oracle Java SE 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `JFR.start`, `JFR.check`, `JFR.dump`, `JFR.stop`.
- [Oracle Java SE 25 — The jfr Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `jfr summary`, `jfr print`, `jfr metadata`.
- [Oracle Java SE 11 — `jdk.jfr` API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/package-summary.html): `Event` and recording APIs in JDK 11.
- [Oracle Java SE 24 — Flight Recorder Configurations](https://docs.oracle.com/en/java/javase/24/jfapi/flight-recorder-configurations.html): `default.jfc`, `profile.jfc`, and custom configurations.

The material in this lesson is based on **APIs and launcher options still used from Java 11 through current JDKs**. Do not use legacy commercial/JFR flags, do not present newer-version-only options as Java 11 features, and do not treat JFR as a replacement for proper application logging, tracing, and alerting.
