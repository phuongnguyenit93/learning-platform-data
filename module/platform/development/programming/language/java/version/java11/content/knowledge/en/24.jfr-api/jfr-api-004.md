# JFR API: Duration, Destination, and Recording on Application Exit (Java 11+)

> **Context:** Java Flight Recorder (JFR) is the JVM's performance diagnostic event recording mechanism. This lesson focuses on the **`jdk.jfr.Recording`** lifecycle, specifically **`setDuration(Duration)`**, **`setDestination(Path)`**, **`setDumpOnExit(boolean)`**, **`dump(Path)`**, **`stop()`**, and **`close()`**. The content applies from Java 11 through modern JDKs, without using commercial JFR activation options from legacy JDK 8. The runnable examples were verified by compiling with `javac --release 11`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Set a fixed capture duration so a recording **auto-stops**, instead of running indefinitely.
2. Choose the **`.jfr` file path** to be written **when the recording stops**, and distinguish that path from the **JFR disk repository** used during capture.
3. Enable **`setDumpOnExit(true)`** to instruct JFR to write data on **controlled JVM termination**, understanding its limits with `SIGKILL`/crashes/power loss.
4. Distinguish manual snapshot capture **`dump(Path)`** from **`setDestination(Path)`**, which configures the output target for `stop()`.
5. Choose `setToDisk(true/false)`, `setMaxAge`, and `setMaxSize` to balance retention, RAM, I/O, and repository capacity.
6. Track `RecordingState.NEW`/`DELAYED`/`RUNNING`/`STOPPED`/`CLOSED` without confusing "JVM exit" with "recording duration expired".
7. Use `try-with-resources`/`close()` at the right time; avoid closing a recording before a file is needed or inadvertently nullifying dump-on-exit intent.
8. Create a JFR file via API, read back events with `RecordingFile`, and test a clean JVM exit.
9. Understand what happens when **duration expires before JVM shutdown**, when write permissions are missing, when disk is full, or when a container is forcefully terminated.
10. Write production procedures with safe file paths, data limits, output verification, and evidence deletion schedules.

## 2. Four Separate Concepts: Duration, Storage, Export Timing, and JVM Exit

A recording can be written to the **JFR repository** while the application runs, then exported to a **`.jfr` file**. These are not the same file in all cases.

~~~text
JVM running application
       |
       v
Recording.NEW
       |
       | r.setDuration(10 min)         [when to auto-stop?]
       | r.setToDisk(true)             [use disk repository?]
       | r.setMaxAge(...)              [how long to retain repository data?]
       | r.setMaxSize(...)             [how many repository bytes to retain?]
       | r.setDestination(report.jfr)  [if stopped, where to export?]
       | r.setDumpOnExit(true)         [if JVM shuts down, export?]
       |
       v
Recording.RUNNING --> events captured
       |
       +--> r.dump(snapshot.jfr)  [export snapshot; can keep running]
       |
       +--> duration expires -----+
       |                          |
       +--> r.stop() -------------+--> data exported to destination
       |                          |    if set
       |                          v
       |                       STOPPED / auto-close completes
       |
       +--> normal JVM shutdown and dumpOnExit=true
                                  |
                                  v
                          export active recording data
                          to file; JVM exits
~~~

**Note:** `setDestination` does not start a recording, `setDuration` does not choose a file, `setDumpOnExit` does not replace an explicit `stop()`, and `setToDisk(true)` **does not automatically** mean you already have an output file at your desired path. Do not infer one flag has the effect of another.

### Concept Table

| Need | Java 11 API | Effect |
| --- | --- | --- |
| Start immediately | `Recording.start()` | Transitions recording from `NEW` to `RUNNING` |
| Start after a wait | `scheduleStart(Duration)` | Schedules start; state `DELAYED` |
| Auto-stop after fixed time | `setDuration(Duration)` | Sets **running** duration of the recording |
| Output file when recording stops | `setDestination(Path)` | Specifies target file for stop/duration |
| Export on JVM exit | `setDumpOnExit(true)` | Enables dump during normal shutdown phase |
| Capture file while recording runs | `dump(Path)` | Writes snapshot to file **without stopping** |
| Buffer temporarily in disk repository | `setToDisk(true)` | Can retain data longer than memory buffers |
| Retain up to a certain age | `setMaxAge(Duration)` | Caps chunk age in disk repository |
| Retain up to a data limit | `setMaxSize(long)` | Caps retained data size in repository |
| Stop explicitly | `stop()` | Ends capture; cannot restart same Recording |
| Release recording data | `close()` | Releases resources; state `CLOSED` |

## 3. Configuring a Recording Before Start

A meaningful initialization looks like:

~~~java
Configuration configuration =
        Configuration.getConfiguration("default");

Recording recording = new Recording(configuration);

recording.setName("service-diagnostics");
recording.setToDisk(true);
recording.setMaxAge(Duration.ofMinutes(20));
recording.setMaxSize(128L * 1024L * 1024L);
recording.setDuration(Duration.ofMinutes(5));
recording.setDestination(Path.of("/secure/jfr/service-diagnostics.jfr"));

recording.start();
~~~

**Illustrative snippet, not a standalone program**: requires imports, `/secure/jfr` directory with permissions granted, handling `IOException`/JFR exceptions, and appropriate `stop/close` lifecycle.

The `Recording.start()` Javadoc recommends **setting options and event settings before calling start**. Configuring beforehand keeps recording state consistent for analysis data and avoids mid-run setting changes.

### Why Use `Configuration.getConfiguration("default")`?

- `new Recording()` creates a recording **with no initial event settings**; it is easy to end up with a file missing expected events.
- `new Recording(Configuration.getConfiguration("default"))` applies the JDK-provided `default.jfc` configuration. This is usually a sensible starting point for monitoring.
- `"profile"` may capture extra events/stack samples and increase overhead. Do not enable profile long-term just to make the file "full of data".
- When custom events are needed, explicitly call `recording.enable(MyEvent.class)`.
- Never assume every event always appears: an event may be disabled, below threshold, or not triggered by the workload.

A useful recording requires the right **settings + time window + storage location + system load info**, not just producing a non-empty file.

## 4. Exact Lifecycle: NEW, DELAYED, RUNNING, STOPPED, CLOSED

`jdk.jfr.RecordingState` defines the core states:

| State | When Encountered | Permitted Inferences |
| --- | --- | --- |
| `NEW` | `Recording` newly created, not started/scheduled | Can configure and start |
| `DELAYED` | `scheduleStart(delay)` called | Recording will start after delay unless canceled/closed |
| `RUNNING` | Successfully started, actively collecting data | Can `dump(...)` snapshot or `stop()` |
| `STOPPED` | Recording stopped collecting | Cannot restart same object; can dump if data retained |
| `CLOSED` | Data/resources released | Cannot use as an active recording |

Example check:

~~~java
RecordingState state = recording.getState();

if (state == RecordingState.RUNNING) {
    recording.dump(snapshotPath);
}
~~~

**Illustrative snippet**; requires an existing `recording` and writable `Path snapshotPath`.

### Difference Between stop and close

- `stop()` **stops collection**. A stopped recording **cannot be restarted**.
- When **there is no destination**, the Javadoc states JFR retains the recording's data until `close()`; you can `dump(Path)` if the state is valid.
- When **a destination is set**, the Javadoc states that upon stop, data is copied to the destination and the recording **is closed after the copy succeeds**.
- `close()` releases all data attached to the Recording; **it does not mean "closing automatically creates a file"** if you have not defined an export mechanism.
- `try-with-resources` automatically calls `close()` upon leaving scope; place the scope exit **after the file-writing operations you need**.

**Do not write code assuming `CLOSED` is immediately observable at an exact instant after auto-stop**. Runtime observations might catch `STOPPED` during completion; verify outcomes via the file and event analysis, not state alone.

## 5. `setDuration(Duration)`: Limiting Collection Time

~~~java
recording.setDuration(Duration.ofSeconds(30));
recording.start();
~~~

This is an illustrative snippet. When `start` succeeds, JFR automatically ends the recording after **the configured duration**, without necessarily terminating the application.

### Notable Contract Details

- `getDuration()` returns the configured duration, or **`null` if unset**.
- If unset, the recording has no duration limit from this option. A continuous recording must have managed lifecycle/retention.
- `setDuration` can throw `IllegalStateException` if the recording is already `STOPPED` or `CLOSED`.
- The Javadoc recommends setting duration **before `start()`** for consistency, even though the signature allows adjustments in certain states.
- Duration is the **recording run length**, not a timeout for `recording.dump(...)`, JVM lifetime, or a request handling deadline.
- When the duration expires, the recording stops via JFR; if `setDestination(file)` was set, that path is used for export on stop.
- A very short duration can miss the phenomenon under investigation; pick a window covering the workload being diagnosed.
- For long durations, consider `setMaxAge`/`setMaxSize`, disk capacity, and scheduling/retention.

### What If the Application Exits Before Duration Expires?

If the JVM exits cleanly **before** the duration mark:

- `setDuration(...)` **does not guarantee a file will be exported**.
- If the recording is still running and `setDumpOnExit(true)` is enabled, JFR attempts to write data on JVM shutdown.
- If the application explicitly calls `stop()` before exiting and has a destination, the file is created via the stop path.
- If hit by `SIGKILL`, `Runtime.halt`, sudden container loss, or power failure, never treat auto-dump as guaranteed.

**Distinguish two "clocks":** the Recording's duration clock and the JVM process's termination time.

## 6. `scheduleStart(Duration)` vs `setDuration(Duration)`

An easily confused feature:

~~~java
recording.setDuration(Duration.ofSeconds(30));
recording.scheduleStart(Duration.ofSeconds(10));
~~~

**Illustrative snippet**: schedules start in 10 seconds, and once the recording starts, it runs for a 30-second duration. The two durations serve different roles:

- `scheduleStart(10s)`: delays **the start time**, transitioning state to `DELAYED`.
- `setDuration(30s)`: length of **the active capture window**.
- Do not call `start()` again when a recording is already `DELAYED`, unless the API state contract explicitly permits it and you have verified it. `scheduleStart` requires `NEW`.
- If the application exits before the scheduled start time, the recording may not have captured any events.
- `delay` does not mean "save file automatically after 10 seconds"; saving depends on destination/dumpOnExit and stop timing.

For lessons and tests, starting immediately with `start()` is usually simpler; only use `scheduleStart` when you need to measure a specific future window.

## 7. `setDestination(Path)`: File Written When the Recording Stops

~~~java
Path destination = Path.of("/secure/jfr/incident-2026-11-07.jfr");

recording.setDestination(destination);
recording.start();

// After capturing the necessary events:
recording.stop();
~~~

**Illustrative snippet**. `setDestination` sets the final file, and **the file write happens when the recording stops**, not when the setter is called.

### Details to Understand

1. `getDestination()` returns the configured `Path`, or **`null`** if unset.
2. `setDestination(null)` means **do not auto-write to a destination on stop**. Data may remain in the recording until close, and you can call `dump(Path)` manually.
3. `setDestination(Path)` can throw **`IOException` if the path is not writable**. I/O/disk errors can still happen later; handle errors during the final export phase too.
4. Do not set destination after `STOPPED` or `CLOSED`: the Javadoc states it throws `IllegalStateException`.
5. When a destination is set and stop succeeds, JFR writes data to the file, then manages/closes the recording per contract. Do not blindly call an extra `dump` on a closed recording "just to be sure"; it can fail.
6. The path's **parent directory** must exist with proper permissions, quotas, and sufficient disk space. Filenames should be unique per incident/deployment/time if multiple recordings export.
7. Never place JFR files in public/static web directories or unrestricted shared directories.
8. `destination` differs from the **JFR repository**, even though both can reside on disk.

### What If No Destination Is Set?

~~~java
try (Recording recording = new Recording(
        Configuration.getConfiguration("default"))) {

    recording.start();
    // Run workload to record...
    recording.stop();
    recording.dump(Path.of("/secure/jfr/manual-final.jfr"));
}
~~~

**Illustrative snippet** inside a method handling checked exceptions. This is valid when **there is no destination**, because after stop data can still be retained until close.

Do not move `recording.close()` before `recording.dump(...)`: close releases data and does not guarantee anything remains to export.

## 8. `dump(Path)`: Export a Snapshot Without Stopping the Recording

~~~java
recording.start();

// While the recording is running:
recording.dump(Path.of("/secure/jfr/snapshot.jfr"));

// The recording can continue generating events after the snapshot.
~~~

**Illustrative snippet**; writing a snapshot requires time/I/O and permissions. Per the Javadoc, `dump(Path)` requires the recording to have **started**, though it **does not need to be stopped**.

| Operation | Auto-stops collection? | Requires destination set? | Where is file written? |
| --- | --- | --- | --- |
| `setDestination(p)` | No | It is the setter | No file written yet; p is used on stop |
| `dump(p)` while RUNNING | **No** | **No** | Writes snapshot immediately to p |
| `stop()` with destination | **Yes** | Yes | Writes to the configured destination |
| `stop()` without destination | **Yes** | No | Does not auto-pick an output file |
| `close()` | Ends/releases | No | Does not replace dump/stop semantics |
| JVM shutdown and dumpOnExit | JVM exits | Destination may be set | JFR attempts to export active data to file per policy |

**`dump(Path)` is not a command that changes `RecordingState` to `STOPPED`.** A running application can snapshot JFR during an incident while keeping the recording running to capture further events.

### Why Not Dump Continuously Every Second?

- Each dump incurs I/O and can produce large files; if unbounded, it quickly fills the disk.
- Recorded files can contain many duplicate events when two snapshots pull from the same recording with long retention.
- Enforce limits on snapshot count, size, permissions, and cleanup schedules.
- If you need data for exact intervals, consider the `getStream(Instant, Instant)` API or separate properly configured recordings; the Javadoc notes streams can include some data outside the requested interval.

## 9. `setDumpOnExit(true)`: Write When the JVM Exits

~~~java
Recording recording = new Recording(
        Configuration.getConfiguration("default"));

recording.setDestination(Path.of("/secure/jfr/on-exit.jfr"));
recording.setDumpOnExit(true);
recording.start();

// Application continues working; upon normal JVM shutdown,
// JFR attempts to export the still-running recording's data.
~~~

**This is an illustrative snippet**, not a standalone program; complete the application's resource management flow.

### What `setDumpOnExit` Does NOT Guarantee

- **Does not** guarantee the file exists if the process is killed without allowing normal JVM shutdown.
- **Does not** replace an incident dump strategy when data is needed immediately: the exit file may not exist until the JVM terminates.
- **Does not** guarantee complete data if the disk is full, write permissions are denied, or process termination time is capped.
- **Does not** mean `setDuration(30s)` will wait until JVM exit. If duration expires first, the recording has already stopped and may already have exported to destination.
- **Does not** mean application code can close the recording early and expect shutdown to dump the data anyway.
- **Does not** turn `System.exit` or application cleanup into a guaranteed step that frees all resources during a severe crash.

### Why Avoid `try-with-resources` for Exit-Mode Examples?

If you write:

~~~java
try (Recording r = new Recording(
        Configuration.getConfiguration("default"))) {

    r.setDumpOnExit(true);
    r.start();

    // Some operations, then exit scope...
} // Automatically closes Recording here.
~~~

This is a **misused code snippet** if you expect the recording to keep running until JVM shutdown. `try-with-resources` closes the recording **as soon as execution leaves scope**, before the process actually exits; once closed, data is no longer retained to dump during shutdown.

**Rule:** use `try-with-resources` for a recording **owned by a finite task** that dumps/stops before exiting; use an application-level lifecycle manager for a recording meant to **survive until shutdown**, with explicit stop/dump and cleanup rules. Do not leave Recording objects running indefinitely unchecked just to rely on dump-on-exit.

## 10. Three Termination Scenarios: Duration, Graceful Shutdown, and Abrupt Termination

| Scenario | Recording Configuration | Appropriate Expectation | Invalid Conclusion |
| --- | --- | --- | --- |
| Duration expires before JVM exit | `setDuration` + `setDestination` | Recording auto-stops; file exported per destination | `dumpOnExit` will create a second copy on exit |
| Application calls `stop` before exit | `setDestination` | Data exported at stop | Must wait until JVM exit for file |
| Application stops cleanly before duration | `setDumpOnExit(true)` + destination | JFR attempts dump during JVM shutdown | File is guaranteed to exist even on disk errors |
| JVM running continuously | `dumpOnExit=true` | Exit file **not yet exported** before shutdown | Can analyze the exit file immediately |
| Container sends SIGTERM with ample grace period | `dumpOnExit=true` | May complete shutdown/dump per JVM + OS | Every platform/entrypoint behaves identically |
| `SIGKILL` or forced container timeout | Any flags | Final file may not be dumped | JFR reliably recovers data solely via exit flag |
| Severe JVM/process crash or power loss | Any flags | No cleanup/dump guarantee | JFR file is always complete and untruncated |
| Recording `close()`d before exit | `dumpOnExit=true` | No longer a RUNNING recording to auto-dump | Setting the flag earlier is enough |
| Destination path non-writable | `setDestination`/`dumpOnExit` | I/O error, file may be missing | No need to monitor/alert on failures |

**Critical applications need both bounded recordings and explicit snapshot mechanisms**, rather than relying solely on a shutdown signal.

## 11. Complete Java 11 Example: Duration and Dump-on-Exit

The following example uses **one Java file and three run modes**:

- `duration`: sets an **800 ms** duration, destination, emits 3 custom events, waits for the recording to auto-stop, verifies the file, and counts events.
- `exit`: creates a recording without duration, enables `setDumpOnExit(true)`, emits 2 events, **does not stop/close**, and lets the Java process exit normally.
- `verify`: opens the file created by the `exit` process (in **a separate Java process**) and checks the 2 events.

Custom events use the name `lesson.LifecycleMarker` and carry no sensitive data. Uses `Configuration.getConfiguration("default")` for sensible settings and `enable(Marker.class)` to enable the test event.

Create file **`JfrLifecycleDemo.java`**:

~~~java
import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.RecordingState;
import jdk.jfr.consumer.RecordingFile;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.Duration;

public class JfrLifecycleDemo {

    @Name("lesson.LifecycleMarker")
    static class Marker extends Event {
        int sequence;
    }

    static void emit(int n) {
        for (int i = 1; i <= n; i++) {
            Marker event = new Marker();
            event.sequence = i;
            event.commit();
        }
    }

    static long markerCount(Path file) throws Exception {
        long count = 0;

        try (RecordingFile reader = new RecordingFile(file)) {
            while (reader.hasMoreEvents()) {
                if ("lesson.LifecycleMarker".equals(
                        reader.readEvent().getEventType().getName())) {
                    count++;
                }
            }
        }

        return count;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: duration|exit|verify <file.jfr>");
        }

        Path file = Paths.get(args[1]).toAbsolutePath();

        if ("duration".equals(args[0])) {
            try (Recording recording = new Recording(
                    Configuration.getConfiguration("default"))) {

                recording.setName("duration-demo");
                recording.setToDisk(true);
                recording.setMaxSize(16L * 1024 * 1024);
                recording.setDuration(Duration.ofMillis(800));
                recording.setDestination(file);
                recording.enable(Marker.class);
                recording.start();

                emit(3);

                // Avoid waiting indefinitely. Accept STOPPED or CLOSED
                // because auto-stop/copy/close may involve state transitions.
                long deadline = System.nanoTime()
                        + Duration.ofSeconds(8).toNanos();

                while (recording.getState() == RecordingState.RUNNING
                        && System.nanoTime() < deadline) {
                    Thread.sleep(50);
                }

                boolean finished =
                        recording.getState() == RecordingState.STOPPED
                        || recording.getState() == RecordingState.CLOSED;

                System.out.println(
                        "duration.finished=" + finished);
                System.out.println(
                        "duration.fileExists="
                                + Files.isRegularFile(file));
                System.out.println(
                        "duration.events=" + markerCount(file));
            }

        } else if ("exit".equals(args[0])) {
            // Recording owned by process, not closed before exit.
            Recording recording = new Recording(
                    Configuration.getConfiguration("default"));

            recording.setName("exit-demo");
            recording.setToDisk(true);
            recording.setMaxSize(16L * 1024 * 1024);
            recording.setDestination(file);
            recording.setDumpOnExit(true);
            recording.enable(Marker.class);
            recording.start();

            emit(2);

            System.out.println(
                    "exit.dumpOnExit=" + recording.getDumpOnExit());

            // No stop/close: JVM shuts down normally
            // when main finishes and no other non-daemon threads remain.

        } else if ("verify".equals(args[0])) {
            System.out.println(
                    "exit.fileExists=" + Files.isRegularFile(file));
            System.out.println(
                    "exit.events=" + markerCount(file));

        } else {
            throw new IllegalArgumentException(
                    "Unknown mode: " + args[0]);
        }
    }
}
~~~

### Compile and Run

In the directory containing `JfrLifecycleDemo.java`, create a separate output directory, restricting access if used in an environment with real data:

~~~bash
mkdir jfr-output
javac --release 11 JfrLifecycleDemo.java
java JfrLifecycleDemo duration jfr-output/duration.jfr
java JfrLifecycleDemo exit jfr-output/on-exit.jfr
java JfrLifecycleDemo verify jfr-output/on-exit.jfr
~~~

Run initially with **two non-existent file paths** whose parent directory already exists and is writable. On Windows, path separators may be adapted as appropriate; the JDK accepts relative paths resolved via `Paths.get`.

### Verified Stdout via JDK Execution with `javac --release 11`

On the **duration mode run**:

~~~text
duration.finished=true
duration.fileExists=true
duration.events=3
~~~

On the **exit mode run**:

~~~text
exit.dumpOnExit=true
~~~

On the **verify mode run after the exit process terminated**:

~~~text
exit.fileExists=true
exit.events=2
~~~

**Line-by-line analysis:**

1. `duration.finished=true`: the recording's duration expired and reached an appropriate stopped/closed state. Do not pin stdout specifically to `STOPPED` or `CLOSED` because that is not what you need to verify for artifact quality.
2. `duration.fileExists=true`: the configured target file exists. `duration.events=3`: the file is readable via `RecordingFile` and contains 3 custom events.
3. `exit.dumpOnExit=true`: the recording had the dump-on-exit flag enabled. **This line alone does not prove a file was written**; a second process run is required.
4. `exit.fileExists=true`: after the JVM exited cleanly, the file was created at the destination.
5. `exit.events=2`: the file is valid and contains the 2 events from the previous process, not just an empty file.
6. The numbers 3 and 2 are **counts of events explicitly generated by the fixture**; the number of additional JDK events depends on the JDK, settings, and workload. Thus the program counts only the `lesson.LifecycleMarker` event type.
7. `setMaxSize(16 MiB)` in the demo limits the retained repository, **not a guarantee that every final file is strictly under 16 MiB** or that system disk space is always sufficient.

**Production note:** `exit` mode intentionally leaves the Recording active until shutdown to illustrate the feature; real applications should have an owner-managed lifecycle manager, handle shutdown/grace periods explicitly, and take manual snapshots as needed. Do not use this pattern to spawn many unclosed recordings in a long-running server.

## 12. Java 11 Example: Manual Dump While Recording Is Still Running

To clearly show the difference between `dump(Path)` and `stop()`, this program creates an event, dumps while RUNNING, verifies the state is still RUNNING, and then stops and closes.

Create file **`JfrManualDumpDemo.java`**:

~~~java
import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.RecordingState;
import jdk.jfr.consumer.RecordingFile;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

public class JfrManualDumpDemo {

    @Name("lesson.ManualMarker")
    static class Marker extends Event {
        int value;
    }

    public static void main(String[] args) throws Exception {
        Path file = Paths.get(args[0]);

        try (Recording recording = new Recording(
                Configuration.getConfiguration("default"))) {

            recording.setToDisk(true);
            recording.setMaxSize(16L * 1024 * 1024);
            recording.enable(Marker.class);
            recording.start();

            Marker event = new Marker();
            event.value = 7;
            event.commit();

            // Export snapshot without stopping.
            recording.dump(file);

            System.out.println(
                    "dump.keepsRunning="
                            + (recording.getState()
                                    == RecordingState.RUNNING));

            recording.stop();
            System.out.println(
                    "stop.state=" + recording.getState());
        }

        long count = 0;
        try (RecordingFile reader = new RecordingFile(file)) {
            while (reader.hasMoreEvents()) {
                if ("lesson.ManualMarker".equals(
                        reader.readEvent().getEventType().getName())) {
                    count++;
                }
            }
        }

        System.out.println(
                "dump.fileExists=" + Files.isRegularFile(file));
        System.out.println(
                "dump.customEvents=" + count);
    }
}
~~~

Run with a non-existent destination:

~~~bash
javac --release 11 JfrManualDumpDemo.java
java JfrManualDumpDemo jfr-output/manual.jfr
~~~

**Verified stdout on JDK:**

~~~text
dump.keepsRunning=true
stop.state=STOPPED
dump.fileExists=true
dump.customEvents=1
~~~

Key takeaway: **`dump(...)` does not stop the recording**. The target file was created and is readable even though the recording remains RUNNING immediately after the dump operation. This is the right choice when you want to capture behavior while the application is still active.

## 13. setToDisk, maxAge, and maxSize: Managing Where Data Is Held

Distinguish the **retention repository** from the **final file path**.

### 13.1. `setToDisk(true)`

~~~java
recording.setToDisk(true);
~~~

Per the `Recording` Javadoc, when true, recording data is flushed to the **disk repository** during recording rather than being confined solely to memory buffers. `Recording.isToDisk()` defaults to **true** unless set otherwise; nevertheless, configure it explicitly in examples and policy designs.

**Do not confuse `setToDisk(true)` with `setDestination(...)`**. One specifies how temporary data is held while the recording runs; the other specifies the output file JFR writes when the recording stops.

### 13.2. `setToDisk(false)`

~~~java
recording.setToDisk(false);
~~~

Here data is bounded to in-memory buffers. An advantage can be less repository disk writing; however:

- Older data may not be retained adequately in a long recording.
- Do not assume a 30+ minute recording will preserve all events.
- `Recording.getSize()` describes the size in the disk repository, so it can return 0 when no disk repository is used; **0 does not prove no events exist**.
- Do not use `setToDisk(false)` expecting dump-on-exit to always be complete; on crash/kill, RAM can be lost.

### 13.3. `setMaxAge(Duration)`

~~~java
recording.setMaxAge(Duration.ofMinutes(20));
~~~

Per the Javadoc, chunks in the disk repository **older than the age limit** are discarded by the JVM from retained data. Use this to keep a **recent window** in a long-running recording.

### 13.4. `setMaxSize(long)`

~~~java
recording.setMaxSize(128L * 1024 * 1024);
~~~

`maxSize` is measured in **bytes**; when the repository exceeds the retained threshold, the JVM may discard older chunks to make room for newer ones. A value of **0** means **unlimited** by contract. Do not use 0 for unbounded recordings without storage quotas and monitoring.

### 13.5. How Both Limits Work Together

- `maxAge` limits the age of retained data.
- `maxSize` limits the volume of retained data.
- If neither is set, a disk-backed recording can continue growing without useful retention bounds.
- Repository limits are not necessarily a **hard quota** on total filesystem usage, snapshot file counts, final output files, JVM events from other recordings, or all temporary chunks.
- Configure **volume quotas, disk space alerts, artifact retention, and cleanup** at the deployment layer; do not rely solely on the two setters.
- If the recording stops after older chunks were evicted, the `.jfr` file cannot recover previously evicted events.

### Policy Calculation Example

Suppose an API gateway needs to retain the **most recent 20 minutes** and at most **128 MiB** of repository data for a recording:

~~~java
recording.setToDisk(true);
recording.setMaxAge(Duration.ofMinutes(20));
recording.setMaxSize(128L * 1024 * 1024);
recording.setDumpOnExit(true);
~~~

**Illustrative snippet**. You must still ensure the recording has a destination or appropriate auto-naming rules, a valid disk path, and an evidence-protection policy.

## 14. Choosing a Destination: Paths, Permissions, and Operational Safety

A JFR file can contain **stack traces, class names, method names, thread names, I/O paths, JVM metrics**, and **data inside custom events**. In multi-tenant applications, it can expose internal structure and sensitive fields.

### Path Rules

- Use a **non-public** directory with permissions restricted to authorized services/operators.
- Choose filenames unique per deployment/recording/session ID; prevent two JVMs from writing to the same file.
- Use **absolute paths** in production to eliminate working directory ambiguity.
- Verify the parent directory exists and the JVM has write permission, sufficient disk space, and quota.
- Never write to paths taken directly from untrusted user input.
- Avoid writing JFR files to shared persistent volumes without restricted permissions.
- Maintain backup, encryption, retention, and post-processing deletion policies.
- Account for I/O impact on the application when writing very large files in a short time.

### Unique Filename Generation Pattern

~~~java
Path directory = Path.of("/secure/jfr");

String fileName = "incident-"
        + java.util.UUID.randomUUID()
        + ".jfr";

Path destination = directory.resolve(fileName);
~~~

**Illustrative snippet**; does not create the directory itself. `UUID` helps generate distinct names, but **is not an ACL, authentication mechanism, or guarantee of file permissions**. Use within an environment with separate access control and policies.

### Verifying the File Was Actually Written

Do not merely call:

~~~java
System.out.println(recording.getDestination());
~~~

That statement only prints the **configured path**; it does not prove the file exists, has data, or has valid content.

To verify the outcome, confirm:

1. The recording has stopped or been dumped;
2. `Files.isRegularFile(path)` and `Files.size(path)` are reasonable;
3. `RecordingFile`/`jfr summary` can read the file;
4. Expected custom/JVM events are present and fall within the desired time window;
5. The file is protected/retained according to policy;
6. Any errors in `setDestination`, `stop`, and `dump` are properly observed/alerted.

## 15. Relation Between the API and JVM Startup Flags

Writing Java code is not required to use JFR. Java 11+ also offers the `-XX:StartFlightRecording=...` startup flag. This is a convenient option when application code cannot be modified.

### Example Time-Bounded Recording at JVM Startup

~~~bash
java -XX:StartFlightRecording=name=ShortCapture,settings=default,duration=60s,filename=/secure/jfr/short-capture.jfr -jar app.jar
~~~

**Illustrative command**: use a JFR-supporting JDK, a writable file path, and the actual application `app.jar`. The `duration=60s` flag terminates the recording at the time limit; `filename` sets the output file. Do not assume the application itself exits after 60 seconds.

### Example Recent-Window Retention and Dump on JVM Shutdown

~~~bash
java -XX:StartFlightRecording=name=ServiceRing,settings=default,disk=true,maxage=20m,maxsize=128m,dumponexit=true,filename=/secure/jfr/service-exit.jfr -jar app.jar
~~~

This command illustrates a policy equivalent to the API calls **setToDisk + setMaxAge + setMaxSize + setDumpOnExit + setDestination**. When the JVM exits cleanly while the recording is still running, JFR attempts to export the file to the specified path. The exit file is still not guaranteed if the process is forcefully killed or disk errors occur.

**Do not** use `-XX:+UnlockCommercialFeatures` or the JFR licensing steps from legacy Oracle JDK 8 docs. Java 11+ includes the `jdk.jfr` API directly; old commercial flags are no longer current guidance.

### What If `filename` Is Omitted?

With JVM/JFR flags specifying `dumponexit=true` without a filename, the JDK may auto-generate a filename based on PID, recording ID, and timestamp in the working directory. This can make files hard to find, leak files, or write to unwritable locations. In production, **specify the path explicitly** and do not rely on default output if cwd is uncontrolled.

### Avoid Unintended Duplicate Recordings

If an application **already creates a Recording via API**, and you also add `-XX:StartFlightRecording`, **two concurrent recordings can exist**, increasing event volume/overhead and producing two files. Check with `jcmd <PID> JFR.check` or management monitoring before adding another recording from the command line.

## 16. Relation Between the API and `jcmd` While the JVM Is Running

`jcmd` attaches to control JFR on compatible JVMs. Requires OS permissions, matching namespaces, attach support, and write permissions for the target process.

### Check Commands Actually Available on the Target JDK

~~~bash
jcmd -l
jcmd <PID> help JFR.start
jcmd <PID> help JFR.dump
jcmd <PID> help JFR.stop
~~~

These are **illustrative commands**; replace `<PID>` with a verified PID and never run against unauthorized services. Option names/support details may vary by JDK vendor/update; `jcmd help` on the exact target JVM is the accurate source of truth.

### Bounded Recording

~~~bash
jcmd <PID> JFR.start name=IncidentCapture settings=default duration=2m filename=/secure/jfr/incident.jfr
~~~

Sets a duration so the recording auto-stops and writes the file to destination. `settings=profile` can be used for time-bounded investigations, though overhead must be evaluated.

### Snapshot While the JVM Continues Running

~~~bash
jcmd <PID> JFR.dump name=IncidentCapture filename=/secure/jfr/snapshot.jfr
~~~

Equivalent to `Recording.dump(Path)` in terms of **exporting a snapshot**, not stopping the JVM or application.

### Manual Stop

~~~bash
jcmd <PID> JFR.stop name=IncidentCapture
~~~

**Note:** Do not treat `JFR.stop` as equivalent to `Runtime.exit` or `Recording.close` on an object owned by Java code. Tools can control recordings through the management layer, so when integrating, align ownership and verify outcomes/permissions.

## 17. Running in Containers/Kubernetes: Graceful vs Forced Exit

Containerized systems require special evaluation for "dump on application exit".

### Normal Shutdown

1. Orchestrator requests the process to stop.
2. JVM receives the signal handled as normal shutdown; application shutdown hooks/lifecycle execute within allowed limits.
3. JFR has an opportunity to finish dump-on-exit.
4. The file exists **on the container filesystem or mounted volume**.
5. Artifact is collected by operator/tool per policy while still accessible.

### When Grace Period Is Too Short

If the JVM needs several seconds to dump a large file, but the container has very little time before forced termination:

- The file may remain unwritten or incomplete;
- The process may receive `SIGKILL` before shutdown hooks/JFR finish;
- If the file resides on an ephemeral filesystem, pod deletion can make the artifact inaccessible.

**Do not infer "having dumpOnExit makes it crash-proof"**. Use an adequate grace period, controlled persistent volumes, or on-demand snapshots to guarantee diagnostic capability.

### Practical Strategy

- For services requiring postmortems, consider a **bounded continuous recording** and **alert-triggered snapshots** (e.g., `jcmd JFR.dump` or API).
- On controlled shutdown, the service can **explicitly stop/dump** via a lifecycle manager and verify file success.
- Keep `dumpOnExit` as **a fallback layer** in case the application exits without explicit stop.
- Limit file sizes, snapshot counts, disk quotas, and retention.
- Actually test rolling restarts, scale-downs, startup crashes, and out-of-disk scenarios in staging.
- Never expose raw JFR files as a public diagnostic endpoint.

## 18. Common Errors and Troubleshooting

| Issue | Possible Cause | Resolution |
| --- | --- | --- |
| `getDestination()==null` | `setDestination` not called | Pick final file or use manual `dump(Path)` |
| Recording auto-stopped but file missing | No destination set, written elsewhere, write permission error | Check getDestination, logs, path, state, and process cwd |
| `setDestination` throws `IOException` | Parent directory missing, lacking permission, non-writable | Create secure directory, grant permissions, test filesystem |
| `dump(Path)` fails | Recording not started/already closed, bad path, disk full | Check state, path/quota, and exception |
| `stop()` throws `IllegalStateException` | Not in a stoppable state | Check lifecycle; avoid blind double-stop |
| `start()` throws `IllegalStateException` | Already started or Recording closed | Start each Recording once; create new recording if needed |
| `setDuration` rejected after STOPPED/CLOSED | Configured too late | Configure before `start()` |
| `setDestination` rejected after STOPPED/CLOSED | Destination set too late | Set beforehand, or use dump if data remains |
| `dumpOnExit=true` but file missing | JVM forcefully killed, recording already closed, bad path | Distinguish graceful/forced shutdown; check artifact |
| `duration` expired before JVM exit | Recording already stopped earlier | Check stop-generated file; do not expect a second exit dump |
| `try-with-resources` closed recording too early | Scope ended before exit snapshot needed | App-level lifecycle manager, explicit stop/dump |
| Used `setToDisk(false)` expecting long history | Memory buffers do not keep all events | Use disk repository + proper retention |
| `getSize()==0` thinking no events exist | No disk repository or not flushed yet | Read file/RecordingFile; understand getSize semantics |
| Recording consumes too much disk | Missing maxAge/maxSize, too many snapshots | Cap retention, disk quota, and cleanup |
| `.jfr` file unreadable | Partial write, bad copy, incomplete or corrupted | Check errors/checksum/copy, test with jfr summary, verify source |
| File has fewer events than expected | Short duration, event disabled/thresholded, chunks evicted | Check settings, retention, and time window |
| Heavy JVM load with long profile enabled | High event volume/stack samples | Use default or short profile runs with overhead testing |
| Two recordings share same destination | Race/overwrite/hard to audit | Unique filenames, separate ownership |

**Do not just catch `Exception` and print "JFR failed"**. Distinguish `IllegalStateException` (lifecycle), `IOException` (file/repository), `IllegalArgumentException` (arguments), `SecurityException` (permissions when applicable), and JFR configuration errors in real environments.

## 19. Verifying the Final File with `RecordingFile` and the `jfr` CLI

### Java API

~~~java
try (RecordingFile reader = new RecordingFile(output)) {
    while (reader.hasMoreEvents()) {
        RecordedEvent event = reader.readEvent();
        System.out.println(event.getEventType().getName());
    }
}
~~~

**Illustrative snippet**; requires importing `RecordingFile`, `RecordedEvent`, and declaring `Path output`. In applications, do not print every event if the file is huge or contains sensitive content. Filter event types, aggregate counts/time windows, and release resources with try-with-resources.

### Command-Line Tool

~~~bash
jfr summary /secure/jfr/incident.jfr
jfr print --events lesson.LifecycleMarker /secure/jfr/incident.jfr
~~~

`jfr summary` verifies file validity, duration/event types, and total event counts. `jfr print` outputs only matching events; avoid dumping to stdout if sensitive payloads exist.

### What an Existing File Does NOT Prove

- Does not guarantee every workload event was recorded (event settings/thresholds, buffers/retention).
- Does not guarantee the entire JVM uptime is covered.
- Does not guarantee zero overhead.
- Does not guarantee the file belongs to the right process if names/paths could collide.
- Does not prove the file is safe to share externally.
- Does not prove JFR shutdown occurred if you merely checked a stale pre-existing file at the path.

Therefore, when collecting evidence, combine **file metadata, recording name, timestamps, process identity, JDK version, and custom events/checkpoints** per policy.

## 20. Design Checklist for Real Systems

- [ ] Decided whether the recording is for **continuous monitoring** or **time-bounded investigation**.
- [ ] Using `Configuration.getConfiguration("default")` unless extra events are justified.
- [ ] Set `setDuration(...)` for bounded recordings; do not leave recordings "running forever" unchecked.
- [ ] For long-running recordings, configured `setMaxAge`, `setMaxSize`, quotas, alerts, and retention.
- [ ] Distinguished **disk repository** (`setToDisk`) from **destination file** (`setDestination`).
- [ ] Created destination parent directories and verified JVM write permissions.
- [ ] Unique filename per incident/process/deployment; no accidental overwrites.
- [ ] Using `dump(Path)` when snapshots are needed without stopping the recording.
- [ ] Understand when `stop()` writes a file vs when manual `dump()` is required.
- [ ] Do not `close()` before retrieving necessary data.
- [ ] If using `setDumpOnExit(true)`, tested real graceful JVM shutdown on the target environment.
- [ ] Do not expect dumpOnExit to survive `SIGKILL`/power failure.
- [ ] If using Kubernetes, accounted for terminationGracePeriod, volume persistence, and cleanup.
- [ ] Post-condition checks in place: valid file, readable by `jfr summary`/`RecordingFile`, reasonable event counts.
- [ ] Files treated as security evidence with ACLs/encryption/retention.
- [ ] Verified exact JDK/vendor version when using `jcmd`/startup flags.
- [ ] Do not apply JDK 8 commercial JFR licensing instructions to Java 11+.
- [ ] No unintended duplicate recordings across API/startup flags/jcmd.
- [ ] Tested path/quota/stop-state/exit-state error cases and observed corresponding errors.

## 21. Functional Test Matrix

| Test Case | Scenario | PASS Condition |
| --- | --- | --- |
| Short duration | `setDuration(800ms)` + destination | Recording auto-completes; file readable |
| Destination + auto-stop | `setDestination(path)` before start | File has events after stop |
| Destination + manual-stop | Explicit `stop()` | Artifact exists at configured path |
| Manual dump while running | `dump(path)` while RUNNING | File readable; state still RUNNING immediately after dump |
| Manual dump after stop (no destination) | `stop()` then `dump(path)` | File readable before close |
| Dump-on-exit | `setDumpOnExit(true)`, recording RUNNING, normal JVM exit | Another process opens file and sees custom events |
| Without dump on exit | Flag unset and no stop/dump | Do not expect output file by default |
| Duration expires before exit | Recording auto-stops before JVM shutdown | File already exists from stop, independent of exit |
| Recording closed too early | `close()` before JVM exit | Do not rely on exit hook to save it |
| Missing parent directory | Destination at non-existent path | Error reported, not silent success |
| Permission denied | Unwritable directory | Observable error/alert |
| Out of disk/quota | Writing large file | Does not cause uncontrolled disk exhaustion; proper fallback |
| setToDisk(false) | Data only in memory buffers | Do not assume events from process start remain intact |
| Small maxAge/maxSize | Long recording | Old chunks may be evicted; analyze correct time range |
| PID/container changes | Same service restarts | Filename/process identity unambiguous |
| JDK/security update | JFR API/commands still present | Smoke test recording/readback succeeds |
| Forced termination | SIGKILL or container timeout | Do not assert dump file is mandatory |
| JFR custom events | Emit exactly n events | Read back exact n target event types |

The `JfrLifecycleDemo` and `JfrManualDumpDemo` examples test duration, destination, dumpOnExit, and manual snapshots with custom events respectively. OS/permission/container cases should be tested in **authorized test environments**, never by simulating dangerous crashes on production services.

## 22. Common Misconceptions

| Misconception | What Is Wrong? | Correct Understanding |
| --- | --- | --- |
| "`setDestination` writes the file immediately." | Setter only selects storage target | File is exported on stop or dump-on-exit per policy |
| "`setDuration` shuts down the JVM." | Only limits the recording | JVM continues running after recording stops |
| "`setDumpOnExit` guarantees writes when killed." | No guarantee shutdown hook gets to run | Requires graceful exit and fallbacks |
| "With `dumpOnExit`, no path needs to be set." | File may get unwanted auto-generated name/location | Choose destination explicitly |
| "`stop()` and `close()` are the same action." | Stop ends capture; close releases data | Use according to lifecycle |
| "`dump(Path)` stops the recording." | Dump is a snapshot | Can remain RUNNING after dump |
| "`setToDisk(true)` is `setDestination`." | Repository differs from final file | Use both appropriately as needed |
| "`getSize()==0` means no events recorded." | getSize reflects disk repository | Check RecordingFile/event data |
| "`maxSize` is a hard quota for the whole JVM." | Only limits retained repository data | Need separate disk quotas/file cleanup |
| "Setting `maxAge`=20m keeps 20m unconditionally." | Retention is also subject to maxSize and event rate | Understand both limits |
| "`try-with-resources` is always right for dump-on-exit." | Can close before shutdown | Own recording at app lifecycle level |
| "After stop with destination, you can always dump again." | Recording closes after copy per contract | If another snapshot is needed, dump while RUNNING |
| "`getDuration()==null` means the recording is broken." | Null means unlimited duration | Set duration if bounded capture is wanted |
| "File exists = valid and complete recording." | File could be stale/corrupt/missing events | Read with RecordingFile/jfr summary |
| "JFR contains no sensitive data." | Events/stacks/paths can expose info | Protect files as diagnostic evidence |
| "Java 11 JFR API needs commercial unlock flag." | Legacy from JDK 8 | Use `jdk.jfr` module directly |
| "You can leave profile on forever as overhead is always low." | Overhead depends on settings/workload | Benchmark and bound duration/disk |
| "A service only has one recording." | API/startup/jcmd can create multiple | Check ownership, names, limits |

## 23. Self-Check Questions

**Q1.** You want a recording to auto-stop after two minutes and produce `incident.jfr`. Which APIs do you use?

**Answer:** `recording.setDuration(Duration.ofMinutes(2))` and `recording.setDestination(path)` **before start**. When the recording stops, JFR exports data to the destination; verify the file is valid.

**Q2.** `setDestination(path)` was just called, but the JVM has not started the recording yet. Must the file exist right away?

**No.** It sets the destination, not an immediate file write.

**Q3.** To take a JFR snapshot while the application continues running, should you use `stop()` or `dump(Path)`?

**`dump(Path)`**. It exports data to a file while the recording can keep running.

**Q4.** `getDuration()` returns `null`. Does that mean the recording is in an error state?

**No.** It means **no duration has been set**.

**Q5.** `dumpOnExit=true` and the JVM receives SIGKILL. Is the file guaranteed to be created?

**No.** SIGKILL prevents normal shutdown; exit dump is not guaranteed.

**Q6.** You set `setDuration(30s)` and the JVM runs for another hour. Does the recording keep capturing for the whole hour?

**No.** The recording stops per duration; the application can continue running.

**Q7.** Does `setToDisk(true)` imply `getDestination()!=null`?

**No.** Repository policy and file destination are two independent choices.

**Q8.** Does `setMaxSize(128MiB)` keep total disk usage of all JFR files in a pod under 128MiB?

**No.** It controls retained repository data for that recording, not quotas/cleanup across all artifacts.

**Q9.** Why might code using `try-with-resources` fail to produce an exit file despite `setDumpOnExit(true)`?

**Because** the block may call `close()` before JVM shutdown and release the recording data.

**Q10.** To prove dump-on-exit works, is checking `getDumpOnExit()==true` enough?

**No.** Let the JVM exit cleanly, run another process to inspect the file, and **read events** using `RecordingFile`.

**Q11.** If a recording stops and the destination file fails to write, should QA pass simply because `stop()` was called?

**No.** Observe errors, inspect the file, log storage failures, and have an operational mitigation plan.

**Q12.** To use JFR on Java 11, do you need to pass `-XX:+UnlockCommercialFeatures` as in some older guides?

**No.** That guidance belongs to legacy JDK environments and does not apply to built-in JFR in modern Java 11+.

## 24. Official References

1. [Java SE 11 — `jdk.jfr.Recording`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): `setDuration`, `setDestination`, `setDumpOnExit`, `setToDisk`, `dump`, `stop`, `close`, and retention.
2. [Java SE 26 — `jdk.jfr.Recording`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/Recording.html): cross-check APIs still supported on modern JDKs and destination/auto-close contracts.
3. [Java SE 11 — `RecordingState`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/RecordingState.html): `NEW`/`DELAYED`/`RUNNING`/`STOPPED`/`CLOSED`.
4. [Java SE 11 — `RecordingFile`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading and verifying `.jfr` files.
5. [Java SE 11 — `Configuration`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Configuration.html): `default`/`profile` configurations.
6. [Java SE 11 — `Event`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html) and [`Name`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Name.html): custom events used in the demos.
7. [Oracle JDK 27 — Java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-XX:StartFlightRecording`, `duration`, `filename`, `dumponexit`, retention options.
8. [Oracle JDK 27 — jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): `JFR.start`, `JFR.dump`, `JFR.stop`, and `JFR.check`.
9. [dev.java — Configuring the JDK Flight Recorder](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/): setting duration/destination/dumponexit, default/profile, and recording management.
10. [OpenJDK JFR — JEP 328](https://openjdk.org/jeps/328): Flight Recorder mechanism in OpenJDK, without relying on JDK 8 commercial instructions.

**Summary:** `setDuration` determines **how long the recording runs**; `setDestination` determines **which file receives data when the recording stops**; `dump(Path)` lets you **capture data without stopping**; `setDumpOnExit(true)` requests **writing upon controlled JVM shutdown**. `setToDisk`, `setMaxAge`, and `setMaxSize` manage temporary repository data rather than replacing the destination file. In production, add time/size bounds, file permissions, verification with `RecordingFile`, and proactive snapshot mechanisms rather than relying solely on clean JVM termination.