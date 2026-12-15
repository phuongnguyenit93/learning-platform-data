# Capturing a Recording From a Running Process with Java Flight Recorder (Java 11+)

**Parent topic: Flight Recorder.** When a running Java application experiences a CPU spike, unusual latency, GC pauses, or long thread waits, restarting the process to attach a profiler can make the phenomenon under investigation disappear. **Java Flight Recorder (JFR)** lets you start recording diagnostic events directly inside a **live JVM**, without recompiling the application or adding flags prior to launch.

On JDK 11+, the standard workflow is finding the right PID, running `jcmd <PID> JFR.start`, verifying with `JFR.check`, exporting a `.jfr` file with `JFR.dump`, and ending with `JFR.stop`. The APIs in this lesson remain supported in modern JDKs; do not rely on commercial options or legacy mechanisms from earlier JDKs.

## 1. What Does JFR Record and What Does It Not?

Flight Recorder is an **event recording** system built into the JVM. Depending on configuration, a recording can contain:

- CPU samples and call stacks to locate time-consuming code paths.
- Garbage collection events, GC pause durations, and heap usage.
- Thread activity, thread parking, synchronization, and monitor contention.
- I/O, socket, file, class loading, or compilation operations when those event types are enabled.
- Business events defined by the application via `jdk.jfr.Event`.

JFR **is not** a full heap snapshot like `.hprof`, nor a line-by-line tracer of every method invocation. JFR records only **enabled events** over a time window with corresponding sampling/threshold/period/stack-trace settings. You cannot conclude an event never happened merely because it is absent from the file.

Three entities to distinguish:

| Concept | Meaning |
| --- | --- |
| **Target JVM** | Running process to diagnose, identified by PID |
| **Recording** | Live event collection session inside the JVM, with name/ID, settings, duration, and retention |
| **Dump file `.jfr`** | Binary file exported for reading via `jfr`, JMC, or the JFR API |

Diagram:

```text
Running JVM (PID)
     |
     +-- jcmd PID JFR.start ---> Recording RUNNING
                                   |
                                   +-- collects CPU/GC/thread/custom events
                                   +-- retention in buffers/repository
                                   |
     +-- jcmd PID JFR.check ------+  inspect status
                                   |
     +-- jcmd PID JFR.dump -------+----> incident.jfr
                                   |       |
                                   |       +-- jfr summary
                                   |       +-- jfr print
                                   |       +-- JDK Mission Control
                                   |
                                   +-- still RUNNING after dump!
                                   |
     +-- jcmd PID JFR.stop -------+---> Recording ends
```

**Most common confusion:** `JFR.dump` **does not stop** the recording; it saves currently held data to a file while continuing to record. `JFR.stop` is what ends the running recording.

## 2. Prerequisites for Attaching to a Running JVM

You need a **JDK containing `jcmd`**, a JFR-capable JVM, and OS permissions allowing attach.

1. **JDK:** use `jcmd` from a JDK compatible with the target runtime; minimal runtime images may omit this tool.
2. **Same environment:** `jcmd` operates locally; it normally must run on the same host and appropriate process namespace as the target JVM.
3. **Matching OS identity:** the executing user/group must have matching permissions for the Java process's user/group. Avoid escalating privileges or weakening security just to capture data without approval.
4. **Attach mechanism:** if the JVM blocks attach via policy, flags like `-XX:+DisableAttachMechanism`, or container/OS restrictions, commands can fail.
5. **Writable path:** the `.jfr` output path is resolved against the **filesystem visible to the target JVM**, not necessarily the operator's laptop filesystem.
6. **Free disk space:** sufficient space for repository/snapshots, paired with retention and resource bounds for production.

**You do not need `-XX:+UnlockCommercialFeatures`** when using built-in JFR on OpenJDK/Oracle JDK 11 and later. Guides requiring commercial JFR activation from older Java versions should not be applied to modern systems.

### Identify the Right PID

```bash
java -version
jcmd -l
```

Illustrative example output (PIDs and application classes differ per environment):

```text
12345 com.example.orders.Application
67890 jdk.jcmd/sun.tools.jcmd.JCmd -l
```

In subsequent examples, **`12345` is a placeholder PID** and must be replaced with the real PID. Never pass `jcmd 0 JFR.start ...` to test indiscriminately: certain diagnostic commands can target multiple JVMs, which is unsafe when investigating a single service.

Inspect details before starting:

```bash
jcmd 12345 VM.command_line
jcmd 12345 help
jcmd 12345 help JFR.start
```

These commands confirm you picked the right JVM and show diagnostic commands supported by the target JVM. Do not assume every option from a newer JDK exists on a different JDK 11 build.

## 3. Quick 60-Second Capture with Automatic Export

This suits situations where an incident is unfolding live and an operator wants a short capture window.

```bash
jcmd 12345 JFR.start name=incident60 settings=profile duration=60s filename=/var/tmp/incident60.jfr
jcmd 12345 JFR.check
```

Explanation:

- `name=incident60` names the session to distinguish among multiple recordings.
- `settings=profile` uses a richer event profile suited for short-term diagnosis, though with higher overhead than `default`.
- `duration=60s` caps the length. When time expires, the recording stops and attempts to write to the chosen file.
- `filename=/var/tmp/incident60.jfr` is the file path **on the target JVM side**; the directory must exist and be writable by the target JVM.
- `JFR.check` inspects status before the session ends; after 60 seconds, the recording will no longer be `RUNNING`.

Wait for the full duration, then inspect:

```bash
jfr summary /var/tmp/incident60.jfr
```

There is no single uniform output for every application because event counts and types depend on workload, settings, and JDK. If the file does not exist, check the `start` command output, elapsed time, directory permissions, and disk quota before assuming JFR failed.

**Important:** the phenomenon under investigation must happen **during the recording**. A session started at 15:02 cannot retroactively recover CPU stacks that weren't recorded at 15:00.

## 4. Continuous Capture and Dumping on Incident

For hard-to-reproduce incidents occurring at unpredictable times, keep a lightweight recording running continuously with bounded retention.

```bash
jcmd 12345 JFR.start name=rolling settings=default disk=true maxage=2h maxsize=256m
jcmd 12345 JFR.check name=rolling
```

| Option | Effect |
| --- | --- |
| `settings=default` | Event preset lighter than `profile`, better suited for continuous capture |
| `disk=true` | Uses the on-disk JFR repository during recording |
| `maxage=2h` | Caps retained data age; does not guarantee keeping a full 2 hours if other limits trigger |
| `maxsize=256m` | Caps retained recording volume in the repository |
| No `duration` | Runs until stopped or JVM exit |
| No `filename` | Does not lock in an output file yet; dump on demand when needed |

When an alert fires:

```bash
jcmd 12345 JFR.dump name=rolling filename=/var/tmp/rolling-first.jfr
jcmd 12345 JFR.check name=rolling
```

If the JVM stays up without errors, `JFR.check` continues showing `rolling` as active. This is a **snapshot**, not a stop action. You can take a second snapshot later:

```bash
jcmd 12345 JFR.dump name=rolling filename=/var/tmp/rolling-second.jfr
```

The two files can contain **overlapping time ranges** because the recording preserves its retained history. Do not treat the "first dump" as clearing old buffers or starting a fresh recording.

Once enough data is gathered and you want to finish:

```bash
jcmd 12345 JFR.stop name=rolling
jcmd 12345 JFR.check
```

If you want to keep the final data, **dump before stopping** to make sure a file is written. Do not arbitrarily stop a `rolling` recording managed by another monitoring system.

### Repository and Exported Files Are Two Separate Storage Pools

`maxsize`/`maxage` constrain data kept in the recording's repository; **they do not automatically delete already-dumped `.jfr` files**. Multiple snapshots need their own naming, copy management, and retention TTLs. Under high event rates, `maxsize` can make retained history shorter than `maxage`.

## 5. Distinguishing the Four Core `jcmd` Commands

| Diagnostic Command | Purpose | Does Recording Keep Running? |
| --- | --- | --- |
| `JFR.start` | Starts a new capture session | Yes, if start succeeds |
| `JFR.check` | Lists/inspects sessions, optionally with event settings | Unchanged |
| `JFR.dump` | Exports currently retained content to a `.jfr` file | **Yes**, dump does not auto-stop |
| `JFR.stop` | Ends the capture session | **No** |

When multiple recordings exist, specify `name` explicitly to avoid hitting the wrong one. These examples target a specific recording by name rather than relying on JVM-generated defaults when omitted.

Verify options right on the target JDK:

```bash
jcmd 12345 help JFR.start
jcmd 12345 help JFR.check
jcmd 12345 help JFR.dump
jcmd 12345 help JFR.stop
```

Newer JDKs add capabilities like inspecting events live on the JVM or capturing finer time spans. On Java 11, the **start/check/dump/stop** workflow is the stable foundation; use extended options only after checking your version.

## 6. Choosing `default`, `profile`, and Custom Event Configurations

The JDK ships configuration templates `default.jfc` and `profile.jfc` in `JAVA_HOME/lib/jfr`.

**`settings=default`:** typically suited for long-term capture, prioritizing lower overhead and a balanced event set. **`settings=profile`:** gathers more analytical detail, suitable for hotspot/stack sampling over short windows.

Never assign an absolute overhead number across all applications. Cost depends on traffic, CPU, event types, stack depth, settings, repository I/O, and concurrent recordings. Measure empirically under realistic workloads.

If a file lacks the information you seek, before concluding "no GC" or "no contention," inspect the configuration:

```bash
jcmd 12345 JFR.check name=rolling verbose=true
```

`verbose=true` typically prints per-event settings. An event may be disabled, filtered by threshold, or outside the retained window. You can also supply a custom `.jfc` when starting a recording:

```bash
jcmd 12345 JFR.start name=focused settings=/opt/app/jfr/focused.jfc duration=90s filename=/var/tmp/focused.jfr
```

This assumes `/opt/app/jfr/focused.jfc` **actually exists in the target JVM's environment** and is valid. Never edit the JDK's shared `default.jfc`/`profile.jfc` arbitrarily in production.

## 7. Java 11 Example: A Live JVM to Practice Attaching

This small Java app emits **custom JFR events** and keeps the process alive while the learner opens a second terminal. It needs no external libraries.

### File `JfrLiveTarget.java`

```java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

public class JfrLiveTarget {
    @Name("demo.LivePulse")
    @Label("Demo Pulse")
    @Category({"Training", "JFR"})
    static final class LivePulse extends Event {
        @Label("Sequence")
        long sequence;

        @Label("Checksum")
        long checksum;
    }

    public static void main(String[] args) throws Exception {
        System.out.println("PID: " + ProcessHandle.current().pid());
        System.out.println("Use Ctrl+C to stop this demo.");

        long sequence = 0;
        while (true) {
            LivePulse pulse = new LivePulse();
            pulse.sequence = ++sequence;
            pulse.begin();

            long sum = 0;
            for (int i = 0; i < 20000; i++) {
                sum += (i * 17L) ^ sequence;
            }

            pulse.checksum = sum;
            pulse.end();
            pulse.commit();

            if (sequence % 20 == 0) {
                System.out.println("pulses: " + sequence);
            }
            Thread.sleep(100);
        }
    }
}
```

Compile and run in **Terminal A**:

```bash
javac --release 11 -encoding UTF-8 JfrLiveTarget.java
java JfrLiveTarget
```

Illustrative stdout (PID differs per environment):

```text
PID: <process-PID>
Use Ctrl+C to stop this demo.
pulses: 20
pulses: 40
...
```

Keep the program running and open **Terminal B** in the same environment with attach permissions. Replace `12345` with the actual PID.

```bash
jcmd 12345 JFR.start name=lab settings=profile duration=30s filename=/var/tmp/lab.jfr
jcmd 12345 JFR.check name=lab
```

After the 30-second recording finishes and writes the file:

```bash
jfr summary /var/tmp/lab.jfr
jfr print --events demo.LivePulse /var/tmp/lab.jfr
```

If `demo.LivePulse` is missing, verify the capture window, event name, `JFR.check verbose=true` output, and `.jfc` settings. Event counts and timestamps are not fixed due to thread scheduling and runtime settings. If attach is blocked in a sandbox, use a JDK environment with proper permissions rather than modifying system policies outside authorized scope.

**Note:** `ProcessHandle.current().pid()` was added in Java 9 and works in Java 11. `@Name("demo.LivePulse")` enables filtering by event name, while `Event.commit()` does not retain events if no recording is active or the event is disabled.

## 8. Reading `.jfr` Files with the `jfr` Command

The `jfr` tool resides in the `bin` directory of an appropriate JDK.

### 8.1. Summarize Contents

```bash
jfr summary /var/tmp/lab.jfr
```

Summary displays the time window, duration, event counts, and storage size per event type. A file with zero matching events can still be valid; distinguish a file missing expected events from a malformed/unreadable file.

### 8.2. Filter by Event

```bash
jfr print --events demo.LivePulse /var/tmp/lab.jfr
jfr print --events jdk.CPULoad /var/tmp/lab.jfr
jfr print --events jdk.GarbageCollection /var/tmp/lab.jfr
```

There is no fixed stdout: timestamps, event counts, threads, and stack frames depend on workload. Structured output can be used for scripted processing, keeping in mind JFR files can be large and contain sensitive metadata.

### 8.3. Using JDK Mission Control

**JDK Mission Control (JMC)** offers a GUI for timeline/GC/CPU/thread/memory analysis from JFR files. It may be installed separately; **do not assume every JDK installation includes the JMC app**. When files are dumped on a server/container, transfer them via an authorized channel to the analyst machine while maintaining security permissions.

Tip: start from the timeline and a concrete investigation question. For high CPU, correlate CPU samples, host usage, and workload; for GC spikes, inspect pauses, heap, and allocations rather than jumping to "memory leak" from a single sample.

## 9. Analyzing Files with the Java 11 Consumer API

Module `jdk.jfr.consumer` provides `RecordingFile` and `RecordedEvent`. Reading **one event at a time** suits large files far better than collecting all events into a list.

### File `JfrReadEvents.java`

```java
import java.nio.file.Files;
import java.nio.file.Path;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrReadEvents {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java JfrReadEvents <file.jfr>");
        }
        Path file = Path.of(args[0]);
        if (!Files.isRegularFile(file)) {
            throw new IllegalArgumentException("File not found");
        }

        long all = 0;
        long pulse = 0;
        long gc = 0;

        try (RecordingFile reader = new RecordingFile(file)) {
            while (reader.hasMoreEvents()) {
                RecordedEvent event = reader.readEvent();
                all++;
                String type = event.getEventType().getName();
                if ("demo.LivePulse".equals(type)) {
                    pulse++;
                }
                if ("jdk.GarbageCollection".equals(type)) {
                    gc++;
                }
            }
        }

        System.out.println("parsed: true");
        System.out.println("events: " + all);
        System.out.println("demo pulses: " + pulse);
        System.out.println("GC events: " + gc);
    }
}
```

```bash
javac --release 11 -encoding UTF-8 JfrReadEvents.java
java JfrReadEvents /var/tmp/lab.jfr
```

The code compiles on JDK 11+. Counts vary by file; `parsed: true` prints only when reading finishes without exceptions. `try-with-resources` closes the file even if reading fails. When accepting files from external sources, still enforce limits on size, CPU/time, and parser resources.

## 10. In-App JFR API: Dumping Without Stopping

`jcmd` attaches **externally** to a running JVM. If you control the application's code, Java 11 also offers `jdk.jfr.Recording` to start, dump, stop, and close a recording **in-process**.

Below is a self-contained demo: create 10 custom events, export a file while the recording remains in `RUNNING` state, and read it back to confirm.

### File `JfrSelfCapture.java`

```java
import java.nio.file.Files;
import java.nio.file.Path;
import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.RecordingState;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrSelfCapture {
    @Name("demo.InProcess")
    @Label("In-Process Event")
    static final class CustomEvent extends Event {
        long value;
    }

    public static void main(String[] args) throws Exception {
        Path file = Path.of("self-capture.jfr");

        try (Recording recording =
                new Recording(Configuration.getConfiguration("default"))) {
            recording.enable(CustomEvent.class);
            recording.setName("self-capture");
            recording.setToDisk(true);
            recording.start();

            for (int i = 0; i < 10; i++) {
                CustomEvent event = new CustomEvent();
                event.value = i;
                event.commit();
            }

            // Dump is called while in RUNNING state.
            recording.dump(file);
            System.out.println("file exists: "
                    + Files.isRegularFile(file));
            System.out.println("still running: "
                    + (recording.getState() == RecordingState.RUNNING));

            recording.stop();
        }

        long count = 0;
        try (RecordingFile reader = new RecordingFile(file)) {
            while (reader.hasMoreEvents()) {
                RecordedEvent event = reader.readEvent();
                if ("demo.InProcess".equals(
                        event.getEventType().getName())) {
                    count++;
                }
            }
        }
        System.out.println("custom events: " + count);
    }
}
```

```bash
javac --release 11 -encoding UTF-8 JfrSelfCapture.java
java JfrSelfCapture
```

Expected stdout when JFR is available and the current directory is writable:

```text
file exists: true
still running: true
custom events: 10
```

Key highlight: `recording.dump(file)` does not auto-stop the session; afterward the state stays `RUNNING`. `recording.stop()` stops it, and `close()` (via `try-with-resources`) frees resources. `recording.enable(CustomEvent.class)` explicitly enables the event type instead of assuming the default template collects it.

**Limitation:** the in-process API works only when code is integrated and deployed. It does not replace `jcmd` when you must attach externally to a JVM that cannot be edited or restarted. Never expose an unauthenticated, unbounded public HTTP endpoint to control recordings.

## 11. Running in Docker or Kubernetes

In containers, three questions commonly cause confusion: **which PID? where are the tools? where is the file?**

Illustrative Docker example:

```bash
docker exec -it my-java-container jcmd -l
docker exec -it my-java-container jcmd 1 help JFR.start
```

**PID 1 is only an assumption**, true when Java actually runs as PID 1 inside the container; verify with `jcmd -l` or OS tools. Minimal JRE/runtime images may lack `jcmd`. In that case, you need an approved debug/JDK image sharing the namespace with matching permissions, or a pre-built collection mechanism.

If a file is created at `/tmp/incident.jfr` inside the container, it does not automatically appear at `/tmp/incident.jfr` on the host. Example copying the file with authorized permissions:

```bash
docker cp my-java-container:/tmp/incident.jfr ./incident.jfr
```

In Kubernetes, a similar workflow uses `kubectl exec` and `kubectl cp` targeting the right pod/container; copying may depend on `tar` availability or RBAC policies. Before modifying images, mounting host volumes, or attaching to production pods, verify authorized permissions and operational rules.

**Never expose JFR controls publicly over the Internet.** `jcmd` is a local tool; if a remote management solution such as JMX is used, enforce authentication, transport encryption, and proper authorization.

## 12. Production Operation Rules

A recording can contain sensitive information: class/method names, thread names, file paths, system properties, startup commands, endpoints, or custom event fields. Therefore:

- Operate only with explicitly justified permissions; never share `.jfr` files on public repositories.
- Store files in protected directories with least-privilege access and retention/deletion policies.
- Never log passwords, tokens, personal data, or cryptographic keys into custom JFR events.
- Monitor repository size and dump files separately; `maxsize` does not manage retention of exported files.
- Use `duration` for short captures; for continuous capture pick `settings=default` and bound `maxage/maxsize`.
- Avoid enabling `path-to-gc-roots=true` routinely across every recording: tracing paths to GC roots can cause major pauses/overhead; enable only for planned memory leak investigations.
- Overhead can rise with high event frequencies, deep stack traces, multiple concurrent sessions, or slow disk I/O.
- If rapid application responsiveness matters, compare CPU/latency/GC before, during, and after capture.

**Events in JFR are not automatic root-cause verdicts.** Seeing long GC pauses does not prove heap sizing is wrong; seeing high allocation stacks does not prove a memory leak; correlate phenomena, timestamps, and operational metrics.

## 13. Handling Common Errors

| Symptom | Cause to Check | Remediation |
| --- | --- | --- |
| `jcmd` not found | Runtime image omits JDK tools | Use an appropriate JDK/approved debug container |
| `jcmd -l` misses the process | Different namespace/user or attach blocked | Find PID in the right environment; check user/permissions |
| Attach command fails | Unsupported JVM, `DisableAttachMechanism`, or OS policy | Follow policy; never bypass security |
| `JFR.start` not recognized | Target JVM lacks this diagnostic command | `jcmd PID help`, check JDK build |
| Start succeeds but no file appears right away | `duration` hasn't finished or no dump/stop yet | Wait for duration, or run `JFR.dump` explicitly |
| Dump fails to write file | Path unwritable, missing directory, disk full | Use a writable filesystem visible to target JVM |
| Expected event missing | Event disabled, high threshold, or outside window | Run `JFR.check verbose=true` and inspect settings |
| Few CPU samples | App idle, short window, sampling mismatch | Capture while workload runs, use `profile` |
| `.jfr` file very large | Missing quota/retention or repeated dumps | Set `maxage/maxsize` on repository, expire snapshots |
| Unsure if recording is still active | Confusing dump with stop | Verify with `JFR.check` |
| File inside pod not visible on laptop | Different filesystems | Copy via authorized channel |
| Reader doesn't understand newer events | Tool/file version mismatch | Use matching JDK/JMC version |

Some errors only surface after moving into containers or tightening OS security, not because of JFR itself. Never disable attach protections or arbitrarily switch to privileged users just to make a demo work.

## 14. Scenarios and Short Answers

**A.** A running app hits a CPU spike; you need a 2-minute capture written to a file when time expires. Which command?

```bash
jcmd 12345 JFR.start name=cpu-spike settings=profile duration=120s filename=/var/tmp/cpu-spike.jfr
```

**B.** A `rolling` recording is active and you want a file without stopping monitoring. Use `JFR.dump` or `JFR.stop`? — **Dump**.

**C.** After `JFR.start duration=60s filename=...`, no file appears after 5 seconds. Did it fail? — **Not necessarily**; the file is written when the recording completes or when dumped.

**D.** Calling `JFR.dump` twice guarantees two non-overlapping consecutive intervals? — **Not guaranteed**; snapshots can overlap in time because retained history stays in the recording.

**E.** `jfr summary` shows zero occurrences of an event type. Can you be sure that event never happened? — **No**; check settings, thresholds, retention, and timing.

**F.** Running `jcmd` on the host cannot see the PID of an app in a container. Does that prove the app isn't running? — **No**; they may be in different PID namespaces.

**G.** Do you need to restart Java 11 to turn on JFR after a service is already running? — **No**, if the JVM supports it and allows attach: use `jcmd PID JFR.start`.

**H.** Does `maxsize=256m` clean up `.jfr` files already dumped into `/var/tmp`? — **No**; exported files require separate retention management.

**I.** Should `settings=profile` stay on forever in production because JFR has "zero overhead"? — **No**; measure overhead and pick configurations per goal.

**J.** Can a recording reconstruct yesterday's CPU stacks if it wasn't running then? — **No**; only a recording that was already capturing has that history.

## 15. Complete Execution Checklist

- [ ] Selected the right PID/main class/JVM and verified with `jcmd -l`.
- [ ] Authorized attach permissions; `jcmd PID help JFR.start` works.
- [ ] Output path is on the target's filesystem, writable, with ample space.
- [ ] Settings match the goal: `default` for long-term, `profile` for short incidents.
- [ ] Recorded while the **workload/incident was active**.
- [ ] Verified recording ID, name, and state via `JFR.check`.
- [ ] Used `JFR.dump` for snapshots while keeping collection active.
- [ ] Used `JFR.stop` only when ready to terminate that recording.
- [ ] Confirmed `.jfr` readability via `jfr summary` or JMC.
- [ ] Protected sensitive data, recorded owner and retention policy.
- [ ] Cleaned up snapshots per policy and remembered to stop temporary recordings.

## 16. Summary of Key Commands

```bash
# List JVMs:
jcmd -l

# Check JFR support:
jcmd 12345 help JFR.start

# Short 60-second capture:
jcmd 12345 JFR.start name=short settings=profile duration=60s filename=/var/tmp/short.jfr

# Long-term capture with retention:
jcmd 12345 JFR.start name=rolling settings=default disk=true maxage=2h maxsize=256m

# Inspect recordings:
jcmd 12345 JFR.check

# Export snapshot; recording STAYS RUNNING:
jcmd 12345 JFR.dump name=rolling filename=/var/tmp/rolling.jfr

# Stop session:
jcmd 12345 JFR.stop name=rolling

# Read exported file:
jfr summary /var/tmp/rolling.jfr
jfr print --events jdk.CPULoad /var/tmp/rolling.jfr
```

**Four core actions:** `JFR.start` → `JFR.check` → `JFR.dump` → `JFR.stop`. When the file matters, **dump before stopping**, then verify the output was saved.

## Official Documentation

- [Java SE 11 — Diagnostic Tools: JFR for Running JVMs](https://docs.oracle.com/en/java/javase/11/troubleshoot/diagnostic-tools.html).
- [Java SE 11 — `jcmd`](https://docs.oracle.com/en/java/javase/11/tools/jcmd.html).
- [Java SE 11 — `java` launcher, JFR options](https://docs.oracle.com/en/java/javase/11/tools/java.html).
- [Java SE 11 — `jdk.jfr.Recording` API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html).
- [Java SE 11 — `jdk.jfr.Configuration`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Configuration.html).
- [Java SE 11 — `jdk.jfr.consumer.RecordingFile`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html).
- [Java SE 11 — `jdk.jfr.Event`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html).
- [Java SE 25 — `jcmd` `JFR.start`, `check`, `dump`, `stop`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html).
- [Java SE 21 — `jfr` command: `print` and `summary`](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html).
- [OpenJDK JEP 328 — Flight Recorder integrated into OpenJDK](https://openjdk.org/jeps/328).
