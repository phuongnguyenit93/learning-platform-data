# JFR API — start, stop, dump, copy, and close of Recording (Java 11+)

## 1. Overview: Why Manage the Lifecycle Properly?

**JDK Flight Recorder (JFR)** is an event collection system integrated into the JVM for diagnosing performance, GC, threads, allocations, I/O, and application events. Since Java 11, JFR is a standard component of OpenJDK (JEP 328); Java provides the **`jdk.jfr.Recording`** API to control recordings directly in code without manual launcher interaction.

A recording can run for minutes or hours, and you can **export `.jfr` files at different points in time**. It is important to distinguish:

- **Recording object:** a JVM object with state, configuration, buffers/repository, and a lifecycle.
- **`.jfr` file:** a binary artifact created via `dump(Path)` or when a destination is processed at stop time.
- **Events:** data captured by the recording according to enabled event types, timing, and specific thresholds.

For example, a service monitors continuously but needs to take a snapshot immediately when an incident occurs:

~~~text
new Recording --> start() --> RUNNING
                      |
                      +--> emit event A
                      |
                      +--> copy(true) -> COPY STOPPED -> copy.dump(snapshot.jfr)
                      |                           |
                      |                           +--> copy.close()
                      |
                      +--> emit event B -> original.dump(live.jfr)
                      |                        |
                      |                        +--> original still RUNNING
                      |
                      +--> emit event C -> stop() -> STOPPED
                                              |
                                          dump(final.jfr)
                                              |
                                            close()
                                              |
                                            CLOSED
~~~

The five methods in this lesson perform **five distinct jobs**:

| Method | Primary Meaning | Notes |
| --- | --- | --- |
| `start()` | Start capturing events | Cannot restart a STOPPED recording |
| `stop()` | Stop capturing events | If no destination is configured, data may remain for dumping |
| `dump(Path)` | Export data to a file | Calling on RUNNING **does not stop** the recording |
| `copy(boolean stop)` | Create a new recording from the original | The `stop` parameter only decides the copy's state |
| `close()` | Release data/resources | **Not** a default file export command |

**Key takeaway:** `dump` is not `stop`; `copy(true)` does not stop the original; `close` forfeits the chance to dump unexported data. This Java 11+ mechanism **remains applicable** on modern JDKs.

## 2. Related APIs and Their Responsibilities

| API | Package | Purpose |
| --- | --- | --- |
| `Recording` | `jdk.jfr` | Create/configure/start/stop/dump/copy/close |
| `RecordingState` | `jdk.jfr` | Reflect current state |
| `Configuration` | `jdk.jfr` | Load `default`, `profile`, or `.jfc` configs |
| `Event` | `jdk.jfr` | Base class for custom events |
| `EventSettings` | `jdk.jfr` | Event enablement, threshold, and stack trace |
| `@Name`, `@Label` | `jdk.jfr` | Name and label events |
| `FlightRecorder` | `jdk.jfr` | JVM-level API for the recorder and recording list |
| `RecordingFile` | `jdk.jfr.consumer` | Read data in `.jfr` files |
| `RecordedEvent` | `jdk.jfr.consumer` | A recorded event with type, fields, and timestamp |

Do not confuse `Recording.copy(boolean)` with `Files.copy(...)`: `copy(boolean)` returns a **new Recording**, not a file. To save a snapshot, the caller must call `dump(Path)` on the copy and then close it.

### Basic Recording Configuration

~~~java
Configuration config = Configuration.getConfiguration("default");
try (Recording recording = new Recording(config)) {
    recording.setName("sample");
    recording.setToDisk(true);
    recording.start();
    // Perform the operations to observe.
    recording.stop();
    recording.dump(Path.of("sample.jfr"));
}
~~~

This is an **illustrative snippet inside a method** with appropriate imports and checked-exception handling, not a complete program. `try-with-resources` calls `close()` when the block ends. `new Recording()` is also valid but **does not pre-enable every event type**; specify a `Configuration` or `enable(...)` as needed.

JFR `default.jfc` and `profile.jfc` are provided by the JDK:

- `default`: a curated set of events, usually suitable for long-term recording with relatively low overhead.
- `profile`: captures additional detail for deep analysis, which can increase overhead.

Never promise a fixed overhead percentage: it depends on the application, provider, sampling, stack traces, and event configuration.

## 3. State Machine: NEW → RUNNING → STOPPED → CLOSED

`recording.getState()` returns the `RecordingState` enum.

| State | Meaning | Common Operations |
| --- | --- | --- |
| **`NEW`** | Newly created, not started | Configure, `start()`, or `scheduleStart(Duration)` |
| **`DELAYED`** | Scheduled to start after a delay | Wait for capture time or `start()` per contract |
| **`RUNNING`** | Actively capturing events | `dump`, `copy`, `stop`, or `close` |
| **`STOPPED`** | No longer capturing, may retain disk data | `dump` while data remains, then `close` |
| **`CLOSED`** | Resources/data released | Cannot reopen, cannot dump |

~~~text
                  scheduleStart(delay)
                 /                    \
NEW --------> DELAYED ---------------> RUNNING
 |              |                        |
 +---start()----+                        +--- dump(path) ---> RUNNING
                                         |
                                         +--- copy(true) ---> copy STOPPED
                                         |                    original RUNNING
                                         |
                                         +--- stop() ----------> STOPPED
                                         |                           |
                                         |                           +--- dump(path)
                                         |                           +--- close()
                                         |
                                         +--- close() --------------> CLOSED
~~~

**Special note:** if `setDestination(path)` is configured, `stop()` writes to the destination and **auto-closes after writing succeeds**. Thus code sees `CLOSED` immediately after stop, not always `STOPPED`.

### Do Not Restart a Stopped Recording

~~~java
recording.start();  // NEW -> RUNNING
recording.stop();   // RUNNING -> STOPPED if no destination attached
recording.start();  // Wrong: IllegalStateException
~~~

This is a **counterexample**: the last statement is invalid. Calling `stop()` on an unstarted or already stopped recording can also throw `IllegalStateException`. Do not treat `stop` as an operation repeatable indefinitely without checking state.

`scheduleStart(Duration.ofSeconds(5))` moves a `NEW` recording to `DELAYED`. Events occurring before the recording actually starts are not retroactively captured. `DELAYED` is not equivalent to `RUNNING` when calling dump.

## 4. `start()`: Configure First, Record Later

Java SE 11 Javadoc recommends configuring **recording options and event settings before `start()`** to collect data with consistent settings and optimize applying the configuration.

~~~java
Recording r = new Recording(Configuration.getConfiguration("default"));
r.setName("incident-trace");
r.setToDisk(true);
r.enable("jdk.CPULoad");
r.start();
~~~

This is an illustrative snippet that must be placed in a lifecycle with `close` and exception handling. `setName` helps distinguish recordings in management tools; `setToDisk(true)` uses the disk repository to store data for dumping.

### Enabling Custom Events Properly

~~~java
@Name("lesson.Step")
@Label("Lesson step")
static final class Step extends Event {
    @Label("Index") int index;
}
~~~

This is a **class snippet** placed inside an enclosing Java class. To enable and retain even very short events:

~~~java
recording.enable(Step.class)
         .withThreshold(Duration.ZERO)
         .withoutStackTrace();
~~~

`withThreshold(Duration.ZERO)` allows capturing short events; `withoutStackTrace` omits stack traces when unnecessary. **`Event.commit()` does not alone guarantee an event appears in a file**, as it still depends on settings, whether the recording was running at the time, threshold, retention, and disk buffers.

### In-Process API vs Launcher

Using `Recording.start()` in code means the recording starts **when execution reaches that line**. If you need events occurring **before `main`**, use the launcher option `-XX:StartFlightRecording=...`. If the JVM is already running and the operator has attach permission, `jcmd PID JFR.start` is another mechanism. Do not equate a Recording object's lifecycle in code with a command-line process.

## 5. `dump(Path)`: Create a File While the Recording Can Keep Running

`Recording.dump(Path destination)` writes recording data to a `.jfr` file. It **does not automatically transition a RUNNING recording to STOPPED**.

~~~java
Path snapshotPath = Path.of("recordings/live.jfr");
// Directory created and write permissions granted to the application.
recording.dump(snapshotPath);
System.out.println(recording.getState()); // RUNNING, if it was RUNNING before dump.
~~~

This is an **illustrative snippet** in a program that created a valid recording. Key distinctions:

- `dump` while `RUNNING`: exports a file and **continues capturing**.
- `dump` while `STOPPED` **with disk repository data**: can still export a file before `close`.
- `dump` while `NEW`, `DELAYED`, `CLOSED`, or `STOPPED` without suitable disk data: may throw `IOException`.
- `dump` can throw `IOException` if the path does not exist/is not writable, disk is full, I/O fails, or suitable data is missing.
- `dump` does not release the recording object; manage `stop/close` separately.

**The JFR repository differs from the final dump file.** With `setToDisk(true)`, data is flushed to the JFR repository; `dump(Path)` creates a separate binary file for reading/sharing per policy. Do not treat `filename` as an append-only text log file.

### Choosing Paths and Handling Issues

`Path.of("recordings/live.jfr")` is relative to the **process working directory**, not necessarily the source directory. Create parent directories, grant write permissions, check free space, and give each instance a distinct filename. In containers, volumes may be read-only or wiped when the pod stops. Never write `.jfr` files into a web-root/public directory.

When you need a diagnostic snapshot, **you do not need to `stop()` before `dump`**, as stopping interrupts collection.

## 6. `copy(boolean stop)`: Clones the Recording Object, Not the File

The standard method is **`Recording.copy(boolean stop)`**. It creates a new recording with a **new ID and name**. `stop` is a boolean deciding whether **the copy** stops immediately.

| From RUNNING original | Copy after creation | Original after creation |
| --- | --- | --- |
| `recording.copy(true)` | `STOPPED` | `RUNNING` |
| `recording.copy(false)` | `RUNNING` | `RUNNING` |

**Correct pattern for a snapshot:**

~~~java
try (Recording snapshot = recording.copy(true)) {
    snapshot.dump(Path.of("recordings/incident.jfr"));
}
// Copy is closed; the original recording can remain RUNNING.
~~~

The pattern assumes the original recording is RUNNING with disk data available. `copy(true)` only creates a STOPPED copy; **it does not create `incident.jfr` itself**. `snapshot.dump(...)` writes the file. The copy has its own lifecycle and must be `close`d, typically via `try-with-resources`.

**If using `copy(false)`:**

~~~java
try (Recording branch = recording.copy(false)) {
    // branch is RUNNING; original also keeps RUNNING.
    branch.stop();
    branch.dump(Path.of("recordings/branch.jfr"));
}
~~~

This is an **illustrative snippet**; you must actively stop/dump/close the branch. Do not spawn multiple `copy(false)` clones and forget to close them: they can all capture the JVM event stream and hold resources. `copy(false)` is a continuing recording, **not a finished snapshot**.

### Copying Does Not Mean Isolation

Two Recordings can contain the same events occurring in the JVM if both enable that event type during the same time window. A copy does not isolate data to a single user/tenant. If correlation is needed, use non-sensitive event fields; **do not store tokens, passwords, or private payloads in JFR**.

After copying, the Javadoc allows capping the copy's data volume using `setMaxAge(Duration)`/`setMaxSize(long)` as needed. Do not rely on implementation details of the chunk repository; if you need an **immutable snapshot file**, call `dump` and inspect the file.

## 7. `stop()`: Stops Capturing, But Does Not Always Release Data

`Recording.stop()` transitions a RUNNING recording to **STOPPED** in the flow without an automatic destination, and that recording cannot be started again. The method returns a boolean, e.g., tested `stopReturned=true`.

~~~java
recording.stop();
System.out.println(recording.getState()); // STOPPED in the standard branch.
recording.dump(Path.of("recordings/final.jfr"));
~~~

The snippet assumes the recording has `setToDisk(true)` and a valid file path. After stop, the recording can still **retain recorded data in the disk repository** for dumping until close.

**Common mistake:** calling `stop()`, then `close()`, and then `dump()`. After close, data held by the recording object has been released; attempting to dump afterward will fail.

### `setDestination(Path)` Changes State After Stop

~~~java
try (Recording r = new Recording()) {
    r.setToDisk(true);
    r.setDestination(Path.of("auto.jfr"));
    r.start();
    // ...
    r.stop(); // Writes auto.jfr and auto-closes if writing succeeds.
    System.out.println(r.getState()); // CLOSED.
}
~~~

This is an illustrative snippet with a writable file path. **`setDestination` is a policy for stop time**, not an immediate `dump`. According to the Java SE 11/25 Javadoc, when a destination is set and writing succeeds, the recording **is automatically closed**. Do not call `r.dump(...)` after stop in this case: it may already be CLOSED.

## 8. `close()`: Releases the Recording, Not a Dump Command

`Recording` implements `Closeable` and `AutoCloseable`. Prefer:

~~~java
try (Recording r = new Recording(Configuration.getConfiguration("default"))) {
    r.setToDisk(true);
    r.start();
    // ...
    r.stop();
    r.dump(Path.of("final.jfr"));
} // automatically calls close()
~~~

After a successful `close()`:

- `getState()` is `CLOSED`.
- The recording no longer permits `start/stop/dump` under its previous lifecycle.
- Data/buffers/repository resources held by the Recording are released.
- **Files successfully dumped before close still exist** as independent artifacts.
- If `close` is called while RUNNING, the Recording closes with **no guarantee of auto-exporting a file**.

To record a new session, create a **new Recording**. Never try to "reopen" a closed object.

### Safe Order Diagrams

~~~text
For a manual final dump:
  NEW -> start -> RUNNING -> stop -> STOPPED -> dump -> close

To take a snapshot while still recording:
  NEW -> start -> RUNNING -> dump -> RUNNING -> stop -> dump -> close

To take a copy with a snapshot:
  original RUNNING -> copy(true) -> copy STOPPED -> copy.dump -> copy.close
                   \-> original still RUNNING

To auto-write a file on stop:
  setDestination(file) -> start -> stop -> write file -> auto-close (if successful)
~~~

**When to use which pattern?** For short programs, `stop -> dump -> close` is clear. For continuous services, `dump` while RUNNING or `copy(true) -> dump -> close` avoids interrupting the original recording. When a one-shot file write on stop is desired, `setDestination` reduces steps, though it **alters the lifecycle**.

## 9. Complete Tested Java 11 Program

The following example creates a custom event `lesson.Step`, emits events at three points, and exports **three files**: `snapshot.jfr`, `live.jfr`, and `final.jfr`. The program **compiled successfully with `javac --release 11` and ran on JDK 24**, with no external libraries.

Create file **RecordingLifecycleDemo.java**:

~~~java
import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.RecordingState;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import java.util.stream.Collectors;

public class RecordingLifecycleDemo {
    @Name("lesson.Step")
    @Label("Lesson step")
    static final class Step extends Event {
        @Label("Index") int index;
    }

    private static void emit(int index) {
        Step e = new Step();
        e.index = index;
        e.commit();
    }

    private static String steps(Path path) throws Exception {
        List<RecordedEvent> events = RecordingFile.readAllEvents(path);
        return events.stream()
                .filter(e -> e.getEventType().getName().equals("lesson.Step"))
                .map(e -> Integer.toString(e.getInt("index")))
                .sorted()
                .collect(Collectors.joining(","));
    }

    public static void main(String[] args) throws Exception {
        Path dir = Path.of(args[0]);
        Files.createDirectories(dir);
        Path snap = dir.resolve("snapshot.jfr");
        Path live = dir.resolve("live.jfr");
        Path ended = dir.resolve("final.jfr");

        Recording rec = new Recording(Configuration.getConfiguration("default"));
        try (Recording recording = rec) {
            recording.setName("primary");
            recording.setToDisk(true);
            recording.enable(Step.class).withThreshold(Duration.ZERO).withoutStackTrace();
            System.out.println("created=" + recording.getState());
            recording.start();
            System.out.println("started=" + recording.getState());

            emit(1);
            try (Recording copy = recording.copy(true)) {
                System.out.println("copyState=" + copy.getState());
                System.out.println("originalAfterCopy=" + recording.getState());
                copy.dump(snap);
                System.out.println("snapshotSteps=" + steps(snap));
            }

            emit(2);
            recording.dump(live);
            System.out.println("afterLiveDump=" + recording.getState());
            System.out.println("liveSteps=" + steps(live));

            emit(3);
            System.out.println("stopReturned=" + recording.stop());
            System.out.println("stopped=" + recording.getState());
            recording.dump(ended);
            System.out.println("finalSteps=" + steps(ended));
        }
        System.out.println("closed=" + rec.getState());
    }
}
~~~

### Compile and Run

~~~bash
javac --release 11 RecordingLifecycleDemo.java
java RecordingLifecycleDemo recordings
~~~

The `recordings` directory is created by the program if it does not exist; on repeated runs use a clean test directory to avoid reading stale files. The code uses `Path.of`, `jdk.jfr`, and `jdk.jfr.consumer`, all available in Java 11.

**Verified exact stdout:**

~~~text
created=NEW
started=RUNNING
copyState=STOPPED
originalAfterCopy=RUNNING
snapshotSteps=1
afterLiveDump=RUNNING
liveSteps=1,2
stopReturned=true
stopped=STOPPED
finalSteps=1,2,3
closed=CLOSED
~~~

**Explanation:**

1. `created=NEW`: new object, not yet recording.
2. `started=RUNNING`: start succeeded.
3. `copyState=STOPPED`: `copy(true)` stops the copy.
4. `originalAfterCopy=RUNNING`: original is not stopped by copying.
5. `snapshotSteps=1`: snapshot file contains the event emitted before the copy.
6. `afterLiveDump=RUNNING`: dumping the original while RUNNING does not stop it.
7. `liveSteps=1,2`: live file contains two events.
8. `stopReturned=true`, `stopped=STOPPED`: original is stopped but not yet closed.
9. `finalSteps=1,2,3`: final file contains three events, dumped **after stop**.
10. `closed=CLOSED`: `try-with-resources` releases the Recording.

**Cross-checking files with JDK tools:**

~~~bash
jfr summary recordings/snapshot.jfr
jfr summary recordings/live.jfr
jfr summary recordings/final.jfr
jfr print --events lesson.Step recordings/final.jfr
~~~

The test created three valid JFR files; `jfr summary` counted `lesson.Step` custom events as **1 / 2 / 3** respectively. File sizes, thread IDs, timestamps, and other event types are not stable across environments — **do not write assertions treating those values as constants**.

**Why did reading files in the example use `RecordingFile.readAllEvents`?** The test files are very small and easy to inspect. The Javadoc warns **not to use `readAllEvents` for large files**, because it loads all events into an in-memory list; production code should use streaming.

## 10. Tested Edge Cases

To verify semantics not demonstrated by the main program, a separate `RecordingEdgesDemo` program was run targeting Java 11:

### `copy(false)` Copy Continues RUNNING

~~~java
try (Recording copy = recording.copy(false)) {
    System.out.println(copy.getState());     // RUNNING while original is RUNNING.
    // Can continue emitting custom events.
    copy.stop();
    copy.dump(Path.of("copyfalse.jfr"));
}
// Original remains RUNNING.
~~~

This is an **illustrative snippet in a context where the original recording was created**. In testing, the copy is `RUNNING` immediately after copying and becomes `STOPPED` after stop; closing the copy **does not stop** the original recording.

### Closing a Running Recording

~~~java
Recording r = new Recording();
r.start();
r.close();
System.out.println(r.getState()); // CLOSED.
~~~

Illustrative snippet. Actual testing showed that after closing in RUNNING, the state becomes `CLOSED` and a subsequent `dump(...)` is rejected (throwing `IOException`).

### `setDestination` Auto-Exports and Closes on Stop

~~~java
try (Recording r = new Recording()) {
    r.setToDisk(true);
    r.setDestination(Path.of("auto.jfr"));
    r.start();
    // ...
    r.stop();
    System.out.println(r.getState()); // CLOSED after successful auto-dump.
}
~~~

This is an illustrative snippet with a writable path, requiring enabled events to contain data. Testing confirmed `auto.jfr` exists and the state becomes `CLOSED`.

### `setToDisk(false)` Followed by Stop Does Not Guarantee Dumpability

~~~java
try (Recording r = new Recording()) {
    r.setToDisk(false);
    r.start();
    // ...
    r.stop();
    r.dump(Path.of("memoryStopped.jfr")); // IOException in testing.
}
~~~

This is a **counterexample** for an inappropriate disk policy. If you want to dump **after stop**, use `setToDisk(true)` and dump before close.

**Verified output of the edge-case program** (separate from the main program):

~~~text
copyFalse=RUNNING
originalStill=RUNNING
copyStopped=STOPPED
originalAfterCloneClose=RUNNING
closedWhileRunning=CLOSED
closedDumpAllowed=false
destStopReturned=true
destStopState=CLOSED
destFileExists=true
memoryStoppedDump=false
~~~

## 11. Reading JFR Files and Keeping Resources Bounded

For large files, use streaming `RecordingFile`:

~~~java
try (RecordingFile file = new RecordingFile(Path.of("recordings/final.jfr"))) {
    while (file.hasMoreEvents()) {
        RecordedEvent event = file.readEvent();
        if ("lesson.Step".equals(event.getEventType().getName())) {
            System.out.println(event.getInt("index"));
        }
    }
}
~~~

This is an **illustrative snippet** requiring imports and `IOException` handling. Sequential reading is more appropriate than loading the entire file into RAM. The Javadoc also advises reading only **JFR files from trusted sources**.

**Security:** JFR files can contain class names, stack traces, file paths, system metadata, and custom fields. Do not allow arbitrary HTTP clients to specify a raw output path and call `recording.dump(Path)` due to arbitrary file write risks. Enforce authorization, directory allowlisting, filename validation, disk quotas, retention, and least-privilege access control.

**Multi-instance:** do not let multiple JVMs write to the same path on a shared volume. In containers, account for temporary directories disappearing when a pod terminates. `setDumpOnExit(true)` does not guarantee dumping on `kill -9`/OOM kill or power failure, so if forensic retention is needed, take periodic snapshots.

## 12. Test Matrix for start/stop/dump/copy/close

| Test Case | PASS Condition |
| --- | --- |
| `new Recording(...)` | State `NEW` |
| `start()` | State `RUNNING` |
| `dump` while RUNNING | Valid file created, state remains RUNNING |
| `copy(true)` while original RUNNING | Copy STOPPED, original RUNNING |
| `copy(false)` while original RUNNING | Copy RUNNING, original RUNNING |
| Close copy | Original is not closed |
| `stop()` without destination | State STOPPED, cannot restart |
| Dump after stop with disk | File contains events prior to stop |
| Stop with `setDestination` configured | File created and Recording auto-CLOSED upon success |
| Close while RUNNING | State CLOSED, cannot dump anymore |
| Stop memory-only then dump | Must not be treated as a disk-backed scenario; test catches IOException |
| `RecordingFile` | Parses file, finds expected event name/fields |
| Non-writable path | Captures IOException and still cleans up object |
| Event not enabled | Do not conclude dump API is broken just because expected event type is absent |

Use `getState()` and file contents for QA, **not merely the absence of exceptions**. Calling `Event.commit()` does not prove an event is in the file if threshold/state/timing/retention conditions were not met.

## 13. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "`dump()` automatically stops the recording." | Dumping on RUNNING does not stop it. |
| "`copy(true)` stops the original." | `true` stops only the copy. |
| "`copy(false)` already took a snapshot so leave it alone." | It continues RUNNING and must be stopped/closed. |
| "`copy` copies the file." | Returns a new Recording; call dump to get a file. |
| "`close()` saves data to a file." | Close releases resources; dump beforehand if you want to save. |
| "After stop the state is always STOPPED." | `setDestination` can auto-transition to CLOSED. |
| "Even memory-only can always dump after stop." | Requires disk data or dumping while still RUNNING per contract. |
| "One Recording can start/stop across many cycles." | STOPPED cannot restart; use a new Recording. |
| "`new Recording()` enables all events by default." | Requires appropriate configuration/enable calls. |
| "Loading all JFR events into RAM is always fine." | Use `RecordingFile` streaming for large files. |
| "JFR files contain only harmless metrics." | May contain sensitive data; restrict permissions appropriately. |
| "A copy automatically separates events by user." | Recordings follow JVM event types, not per-user isolation. |

## 14. Operational Checklist

- [ ] Use JDK 11+ with the `jdk.jfr` module and repository access permissions.
- [ ] Configure `Configuration`/`enable(...)`/thresholds before `start()`.
- [ ] Use `setToDisk(true)` if you need to dump **after `stop()`**.
- [ ] Set names, retention, and size limits suitable for the application.
- [ ] Call `start()` when state allows and ensure a single owner manages the lifecycle.
- [ ] Call `dump(Path)` while RUNNING for non-disruptive snapshots.
- [ ] Use `copy(true)` followed by dump+close if an independent snapshot is desired.
- [ ] With `copy(false)`, remember to stop/dump/close the copy.
- [ ] Call `stop()` once; never attempt to restart a stopped recording.
- [ ] `setDestination` differs from `dump`; after stop it may auto-close.
- [ ] Ensure `close()` is called, ideally via try-with-resources.
- [ ] Do not dump after close; do not assume a file exists without a successful export.
- [ ] Verify the JFR file and actual events via `jfr summary` or `RecordingFile`.
- [ ] Read large files sequentially, bounding RAM/IO and retention.
- [ ] Protect JFR contents and output paths; never write secrets into events.

**In summary:** `start` opens the recording; `dump` exports a file; `copy` clones a new Recording with its own lifecycle; `stop` halts collection; `close` releases data and resources. To use JFR safely on Java 11+, cleanly separate **state**, **disk recording policy**, **output files**, and **Recording object ownership**.

## Official Still-Applicable Documentation

- [Oracle Java SE 11 — Recording](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): `start()`, `stop()`, `dump(Path)`, `copy(boolean)`, `close()`, `setDestination`, and `setToDisk`.
- [Oracle Java SE 25 — Recording](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html): APIs and semantics that remain supported.
- [Oracle Java SE 11 — RecordingState](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/RecordingState.html): lifecycle states.
- [Oracle Java SE 11 — Configuration](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Configuration.html): `default`/`profile`.
- [Oracle Java SE 11 — Event](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html): creating custom events.
- [Oracle Java SE 11 — EventSettings](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): thresholds and stack traces.
- [Oracle Java SE 11 — RecordingFile](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading JFR files, readAllEvents, and streaming.
- [Oracle Java SE 25 — RecordingFile](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): consumer API still applicable.
- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): JFR in OpenJDK 11.
- [Oracle Java SE 25 — jfr tool](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): summary, print, metadata.
- [Oracle Java SE 25 — jcmd tool](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): managing JFR from outside the JVM.

This lesson uses only **current Java 11+ APIs**, does not rely on commercial/legacy JFR flags, and does not assume capabilities introduced only in newer JDKs were present in Java 11. Examples were compiled and executed targeting Java 11 on JDK 24.