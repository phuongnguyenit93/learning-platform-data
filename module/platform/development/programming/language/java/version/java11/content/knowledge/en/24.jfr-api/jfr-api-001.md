# JFR API: Recording and Programmatic Recording Control (Java 11 and Above)

## 1. What Problem Does Java Flight Recorder Solve?

In a long-running Java service, some issues are very difficult to reproduce in a development environment: abnormal GC pauses, sudden CPU spikes, lock contention, slow I/O, increased allocations, or a business operation that only fails intermittently. Adding `System.out.println` to every line both creates noise and can alter the very behavior being observed.

**Java Flight Recorder (JFR)** is a built-in diagnostic event collection mechanism in modern OpenJDK/Oracle JDK releases. It records a timeline consisting of **events** with timestamps, durations, threads, stack traces, and metadata when the event type supports them. The file storing the results typically has the **`.jfr`** extension.

In Java 11, the **`jdk.jfr`** package in the **`jdk.jfr`** module provides a public API so applications can programmatically:

- create a recording (`Recording`) and select a configuration;
- enable or disable the event types to observe;
- control immediate start, scheduled start, and automatic stop after a duration;
- limit the retention age and size of kept data;
- export a `.jfr` file while the recording is still running or after it has stopped;
- create a copy/snapshot for analysis without stopping the original recording;
- read back a JFR file using `jdk.jfr.consumer.RecordingFile`.

**The main topic of this chapter is `Recording` and the lifecycle of controlling recordings through Java code**, rather than implementing another profiler or covering JFR tools that do not exist in Java 11.

A short example:

```java
import jdk.jfr.Configuration;
import jdk.jfr.Recording;
import java.nio.file.Path;

try (Recording recording =
        new Recording(Configuration.getConfiguration("default"))) {
    recording.start();

    // Perform the work you want to observe.
    doBusinessWork();

    recording.stop();
    recording.dump(Path.of("workload.jfr"));
}
```

This is a **code snippet inside a method** where `doBusinessWork()` is an application function. Below is a **standalone program that compiles and runs with `javac --release 11`**, creates custom events, exports multiple recordings, and reads back the data.

## 2. Distinguishing Recording, Event, EventSettings, and .jfr Files

| Component | Java API | Role |
| --- | --- | --- |
| **Recording** | `jdk.jfr.Recording` | Represents a recording session with its own configuration, state, and data |
| **JFR runtime** | `jdk.jfr.FlightRecorder` | Service managing Flight Recorder inside the JVM |
| **Event** | `jdk.jfr.Event` | An event type emitted by JVM or application code |
| **Event type** | `jdk.jfr.EventType` | Metadata of an event type: name, fields, settings, etc. |
| **Event settings** | `jdk.jfr.EventSettings` | Enable/disable event, duration threshold, stack trace, sampling/emission period |
| **Configuration** | `jdk.jfr.Configuration` | A set of settings loadable from built-in configurations or a `.jfc` file |
| **RecordedEvent** | `jdk.jfr.consumer.RecordedEvent` | An event that has been recorded in JFR data |
| **RecordingFile** | `jdk.jfr.consumer.RecordingFile` | Reads a `.jfr` file on disk |
| **RecordingState** | `jdk.jfr.RecordingState` | Lifecycle states `NEW`, `DELAYED`, `RUNNING`, `STOPPED`, `CLOSED` |

For example, when calling:

```java
Recording recording = new Recording(
        Configuration.getConfiguration("default"));
recording.enable("jdk.CPULoad");
recording.start();
```

`recording` is **not an `Event`**. It is the recording that will capture events enabled according to its settings. JVM events such as `jdk.CPULoad` appear based on runtime activity and sampling intervals, rather than automatically emitting a single event the moment `start()` is called.

One JVM can have **multiple concurrent `Recording` instances** with different configurations. The JFR runtime is shared infrastructure; each `Recording` has its own event selection, retention, and lifecycle. Do not assume that `new Recording()` creates a new JVM or that an event class belongs to only one recording.

## 3. Module, Environment Requirements, and Availability Checks

### 3.1. JFR API on Java 11

Imports:

```java
import jdk.jfr.Recording;
import jdk.jfr.RecordingState;
import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.EventSettings;
import jdk.jfr.FlightRecorder;
import jdk.jfr.consumer.RecordingFile;
import jdk.jfr.consumer.RecordedEvent;
```

To compile a program on **Java 11**, you can explicitly specify the module:

```bash
javac --release 11 --add-modules jdk.jfr JfrRecordingDemo.java
java --add-modules jdk.jfr JfrRecordingDemo
```

If the application runs in a **named module**, `module-info.java` must declare:

```java
module com.example.diagnostics {
    requires jdk.jfr;
}
```

The `module-info.java` above is an **illustrative snippet** for a named module; the example program in Section 11 uses the **standard classpath** and therefore does not require a module descriptor file.

`jdk.jfr` is a standard module included in JDKs that support Flight Recorder. However, **a custom runtime image created by `jlink` or a provider/JVM that does not support JFR may lack this capability**. Therefore, check:

```java
if (!FlightRecorder.isAvailable()) {
    System.out.println("JFR is not available on this JVM");
    return;
}
```

`FlightRecorder.isAvailable()` checks the **current** capability of the JVM; according to the Javadoc, the result can change and should not be cached as an eternal truth. It **does not prove** that the application has write permissions to the export directory or that a recording will produce the expected events.

### 3.2. Do Not Treat Historical Differences as Mandatory Steps

Some older documentation states that commercial/experimental flags must be enabled for Flight Recorder. For **Java 11 and later**, do not follow those legacy instructions. Verify the actual deployed JVM and `jdk.jfr` module, then use the public API.

When operating outside the process, `jcmd` or the `jfr` CLI can be used if the JDK/tools are available; however, this lesson focuses on **direct programmatic control inside the application**, without requiring a shell profiler to start.

## 4. Standard Lifecycle of a Recording

`Recording` implements `AutoCloseable`, so it supports `try-with-resources`.

States:

```text
             new Recording(...)
                       |
                     NEW
                /              \
      start()  /                \ scheduleStart(delay)
              v                  v
           RUNNING             DELAYED
              |                  |
              |            delay expires / start()
              |                  v
              |                RUNNING
              |                  |
              +------------------+
                       |
              stop() / duration expires
                       v
                    STOPPED
                       |
                  close()
                       v
                    CLOSED
```

**Special note:** If `setDestination(path)` is configured, `stop()` exports the data to the destination and **automatically closes the recording when writing succeeds**. In that case, you may observe a direct transition from `RUNNING` to `CLOSED`, instead of stopping in `STOPPED` to wait for `dump`.

| State | Meaning | Common Actions |
| --- | --- | --- |
| `NEW` | Newly created, not yet started | `setName`, `enable`, `setMaxAge`, `setMaxSize`, `setDestination`, `setDuration` |
| `DELAYED` | `scheduleStart` has been called; waiting for start time | Observe state, wait for recording to transition to `RUNNING` |
| `RUNNING` | Actively collecting data according to settings | Read state, `dump` snapshot, `copy(true)`, `stop` |
| `STOPPED` | Stopped collecting, data still retained for export | `dump`, analyze snapshot, `close` |
| `CLOSED` | Recording resources have been released | Cannot restart; create a new `Recording` for a new session |

### 4.1. `start()` Is Not the Same as `new Recording()`

`new Recording(...)` creates an object in **`NEW`**. It has not started recording yet. For a recording that should start immediately:

```java
Recording recording = new Recording();
System.out.println(recording.getState()); // NEW
recording.start();
System.out.println(recording.getState()); // RUNNING
```

The snippet above **does not call `close()`** to keep the explanation simple, but in real code wrap the object in `try-with-resources` or `finally`. Do not leave recordings unclosed, as doing so can retain chunks/resources longer than expected.

### 4.2. You Cannot `start()` a Stopped Recording Again

`Recording` is not an infinitely repeatable start/stop toggle button:

```text
NEW -> RUNNING -> STOPPED -> CLOSED
                  |
                  +-- cannot restart the same Recording instance
```

To record a second session, create a new `Recording`. If code accidentally calls `start()` when already running/closed, or `stop()` outside a valid state, the API may throw `IllegalStateException`.

**Do not** choose to "just call `stop()` many times to be safe"; handle states and errors properly. `getState()` is useful for display, but when multiple threads control the recording concurrently, the state may change between checking and acting. Use **a single lifecycle management point** to avoid races.

### 4.3. `close()` Does Not Mean "Save the File for Me"

`close()` releases the Recording's data/resources. When neither `dump` has been called nor a destination has been set, calling `close()` can render the data unavailable for later export.

**Proper order when you want to keep the file:**

```text
Recording.start()
    → execute workload
Recording.stop()
Recording.dump(destination)
Recording.close()
```

If `setDestination` was configured beforehand, JFR may automatically write the file and close upon stop, so you should not call `dump` a second time on an already `CLOSED` object.

## 5. Three Ways to Create a Recording and Initial Configuration

### 5.1. `new Recording()` — No Settings Provided by the Caller

```java
try (Recording r = new Recording()) {
    r.enable("jdk.CPULoad").withPeriod(Duration.ofSeconds(1));
    r.start();
    // ...
    r.stop();
}
```

Here, the constructor does not load the `default.jfc` settings set. **Do not assume `new Recording()` is automatically equivalent to `new Recording(Configuration.getConfiguration("default"))`**. When you want the catalog of JVM events provided by a predefined JFR configuration, pass `Configuration` explicitly.

### 5.2. `new Recording(Configuration)` — From a `.jfc` Configuration

```java
Configuration configuration =
        Configuration.getConfiguration("default");

try (Recording r = new Recording(configuration)) {
    r.setName("default-with-customized-events");
    r.start();
    // ...
    r.stop();
}
```

`Configuration.getConfiguration("default")` reads a predefined JFR configuration. Depending on the JVM/JDK, configurations such as `"profile"` may exist, with different detail/overhead levels than `"default"`. **The exact event catalog and frequencies may vary by version**; do not assume every JDK emits the exact same number of CPU/GC events.

To list them:

```java
for (Configuration c : Configuration.getConfigurations()) {
    System.out.println(c.getName());
}
```

This is an **illustrative snippet inside a method**. The resulting values come from JVM configuration data and have no fixed stdout.

For an organization-managed configuration:

```java
Configuration custom =
        Configuration.create(Path.of("config/app-profiling.jfc"));
```

The `.jfc` file must exist and be well-formed. Handle `IOException`, `ParseException`, untrusted file risks, and setting differences when carrying files across JDK versions.

### 5.3. `new Recording(Map<String,String>)` — Direct Settings Map

```java
Map<String, String> settings = new HashMap<>();
settings.put("jdk.CPULoad#enabled", "true");
settings.put("jdk.CPULoad#period", "1 s");

try (Recording recording = new Recording(settings)) {
    recording.start();
    // ...
}
```

Imports for `Map`/`HashMap` and business work are omitted from the snippet. Setting keys commonly follow the **`eventName#settingName`** form, such as `jdk.CPULoad#enabled` or `jdk.FileWrite#threshold`.

Prefer `Recording.enable("jdk.CPULoad").withPeriod(...)` when you want more type-safe syntax and to avoid formatting mistakes in setting strings. Valid event names and settings depend on the **actual JDK's capabilities**: do not copy a `period` setting onto an event that does not support periodic sampling.

## 6. Enabling, Disabling, and Tuning JFR Events with `EventSettings`

### 6.1. Basic Operations

```java
recording.enable("jdk.CPULoad")
        .withPeriod(Duration.ofSeconds(1));

recording.enable("jdk.FileRead")
        .withThreshold(Duration.ofMillis(10))
        .withStackTrace();

recording.disable("jdk.ExecutionSample");
```

These are **lines in a context where a `Recording recording` variable exists**, not a standalone program. Specific policies should be based on diagnostic goals and settings supported by the runtime.

| API | Purpose | Notes |
| --- | --- | --- |
| `enable(String)` | Enable event by name | May match multiple event types with the same name across multiple class loaders |
| `enable(Class<? extends Event>)` | Enable a specific application-created event class | Avoids name typos |
| `disable(String/Class)` | Disable event for this recording | Does not necessarily disable it for **all other Recordings** in the JVM |
| `withThreshold(Duration)` | Capture event only when duration meets threshold | Suitable for events with duration |
| `withoutThreshold()` | Use no duration threshold | Convenient for observing very short custom events |
| `withStackTrace()/withoutStackTrace()` | Enable/disable stack trace if supported by event | Stack traces add overhead and may contain sensitive information |
| `withPeriod(Duration)` | Specify period for periodic events | Does not apply to every event |
| `with(name, value)` | Set a named setting | Check event type schema/metadata before applying |

### 6.2. Enabled Does Not Guarantee Events Will Always Appear in the File

An event may not appear because:

- the JVM does not emit the event during the test workload;
- the event type does not exist or is not supported by the runtime;
- the event is not enabled for the recording being inspected;
- the duration is below the threshold;
- the sampling period has not elapsed yet;
- buffers/retention caused older events to be evicted or events to be dropped;
- the recording is not yet `RUNNING`, is already `STOPPED`, or was closed;
- the dump only covers a time span before the event occurred.

For example, `jdk.GarbageCollection` does not mean every short test application is guaranteed to trigger a GC. For reliable learning and testing, this lesson uses **custom events** explicitly emitted by the program.

### 6.3. `getSettings()` Returns Settings Data, Not a Live Editable View

```java
Map<String,String> current = recording.getSettings();
current.put("jdk.CPULoad#period", "2 s");

// Must set it back; modifying current alone does NOT update recording.
recording.setSettings(current);
```

`setSettings(Map)` **replaces all settings of the recording**; it does not automatically merge with old settings. The example above retrieves `getSettings()` and adds a new key before setting it back so other keys are preserved.

A common mistake:

```java
Map<String,String> map = new HashMap<>();
map.put("jdk.CPULoad#enabled", "true");
recording.setSettings(map);
```

If the recording initially used `default.jfc`, the lines above cause settings not present in `map` to be lost due to **replace all**, which can make the recorded dataset very different from what was intended. When adding a setting, prefer `enable/disable` or merging from `getSettings()`.

### 6.4. Choose Settings Before `start()`

The Oracle Javadoc recommends configuring recording options and event settings **before `start()`**, so the application has a consistent configuration transition point and avoids the cost of changing settings while recording.

Some settings/operations can be changed while a recording is running, but that does not mean every configuration operation is valid in every state. Establishing a clear **configuration phase** before starting is simple and resilient.

## 7. Creating Custom JFR Events in Application Code

When you need to know "how long did business operation X take?" or "which branch did a request take?", JFR lets you define an event class:

```java
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

@Name("demo.WorkUnit")
@Label("Work Unit")
public static class WorkUnit extends Event {
    @Label("Task ID")
    public int taskId;

    @Label("Result")
    public String result;
}
```

This is a **nested class** placed inside an enclosing class; the complete program in Section 11 uses this structure.

- `@Name("demo.WorkUnit")`: event type name for filtering JFR data. Use a stable name and avoid colliding with JVM `jdk.*` events.
- `@Label`: human-friendly display name.
- Public instance fields: additional event data, such as a numeric ID and a non-sensitive status.
- `Event`: superclass providing `begin()`, `end()`, `commit()`, `shouldCommit()`.

Emitting an event:

```java
WorkUnit e = new WorkUnit();
e.taskId = 7;
e.result = "OK";

e.begin();
// Measure the work you want to observe.
e.end();

if (e.shouldCommit()) {
    e.commit();
}
```

If `begin()` was called and `end()` was forgotten, `commit()` can end timing at the moment of commit. In code with async work, be clear about what interval the duration measures; do not assume queue waiting time is automatically included if the event only calls `begin` when a worker starts.

### `shouldCommit()` and Event Thresholds

`shouldCommit()` evaluates whether the event is enabled and its duration meets the threshold. Use it before gathering **expensive fields**:

```java
WorkUnit e = new WorkUnit();
e.begin();

performOperation();

e.end();
if (e.shouldCommit()) {
    e.result = buildSafeSummary();
    e.commit();
}
```

This is a **snippet**: `performOperation`/`buildSafeSummary` are application functions. When writing `String result`, do not include access tokens, passwords, raw request/response bodies, or unnecessary PII. A JFR file can be dumped and shared for investigation, so event fields must be treated as **security-sensitive diagnostic data**.

### Is an Event Always Recorded Exactly Once When Calling `commit()`?

Do not write business tests that rigidly depend on a `commit` call guaranteeing an exact, permanent event in every recording: settings, thresholds, buffers, start/stop timing, repository retention, and failures can all affect it.

However, with a **simple, short-lived fixture, thresholds disabled, and a JFR-supporting provider**, custom events are typically recorded completely and can be verified with `RecordingFile`. The program below verified three events in the final file on the test environment.

## 8. Data Retention: `setToDisk`, `setMaxAge`, and `setMaxSize`

### 8.1. `setToDisk(true)`

```java
recording.setToDisk(true);
```

This is the default according to the Javadoc unless configured otherwise. JFR writes data to a **disk repository** using the JVM's chunk/buffering mechanism. Disk I/O and flush timing do not imply synchronous writing of each event directly to the final export file.

`setToDisk(false)` limits data storage to memory buffers according to runtime mechanics. Do not treat this option as "uses zero memory", nor as a guarantee of retaining full long-term history.

### 8.2. `setMaxAge(Duration)`

```java
recording.setMaxAge(Duration.ofMinutes(5));
```

Sets the **retained data age limit** in the repository. When exceeded, the JVM can discard older chunks to retain only a recent window of data. Do not infer that this limit guarantees every event is purged at the exact 5-minute microsecond mark.

A `null` value means no age limit. If neither maxAge nor maxSize is set, a long-running disk-backed recording **can grow unbounded** depending on workload and disk space.

### 8.3. `setMaxSize(long)`

```java
recording.setMaxSize(16L * 1024 * 1024);
```

The value is in **bytes**; the example is **16 MiB**. According to the Javadoc, when data exceeds the limit, the JVM discards older chunks to make room for new chunks. Do not treat `maxSize` as a hard bound on the **final exported `.jfr` file in all cases**, because overhead/chunking and flush timing have an effect.

A value of `0` means no size limit; negative numbers are rejected. In production, combine retention with disk/repository quotas, space monitoring, and a snapshot file cleanup policy.

### 8.4. `getSize()` Is Not the Dump File Size

`recording.getSize()` reflects the number of bytes of the recording in the **disk repository**, updated when buffers flush. If the recording does not use a disk repository, `getSize()` always returns **0** by contract, even when the recording is active.

Do not use `getSize() == 0` to claim "there are no JFR events" in all cases.

## 9. Exporting Recordings: `dump(Path)`, `setDestination(Path)`, and `copy(true)`

These are three related operations, but they are **not equivalent**.

### 9.1. `dump(Path)` While the Recording Is Still `RUNNING`

```java
recording.start();
// Work has emitted several events.
recording.dump(Path.of("live.jfr"));
System.out.println(recording.getState()); // RUNNING
```

`dump` creates a file containing available recording data. **It does not stop the original recording.** It fits production incident investigation: export a snapshot for analysis and continue observing.

`dump` can also be used after `stop()` while the recording still holds data and has not been closed. If you want a point-in-time snapshot, understand that the file reflects events retained/flushed in the window at dump time, not a permanent capture of all JVM data forever.

### 9.2. `setDestination(Path)`: Write on Stop, May Auto-Close

```java
recording.setDestination(Path.of("final.jfr"));
recording.start();
// ...
recording.stop();
// On successful dump, the Recording has been automatically closed.
```

According to the Javadoc, if a destination is set, when the recording stops, data is copied there and the recording **is automatically closed when export succeeds**.

Therefore:

- Do not write code assuming `stop()` always leaves the recording in `STOPPED` if `setDestination` was called.
- Do not call `dump` after the recording is already `CLOSED`.
- Do not confuse `setDestination` with `dump`: one **configures the target location for the stop operation**, while the other **exports data at the time of call**.
- Set the destination before stopping; `setDestination` is invalid if the recording is already `STOPPED` or `CLOSED`.

**Path and permission notes:** the directory must exist and be writable; handle `IOException`/I/O permissions; never use unvalidated user-supplied paths to overwrite arbitrary files.

### 9.3. `copy(true)`: Create a Stopped Copy

```java
try (Recording copy = recording.copy(true)) {
    copy.dump(Path.of("copy.jfr"));
}
```

`recording.copy(true)` creates a duplicate recording with its own ID and name, and **the copy is stopped immediately**. The **original recording is not stopped** just by creating the copy.

Suitable when you want a stable dataset to export/analyze while the original recording continues running. Remember to `close()` the copy after use. Additionally, `copy(false)` creates a clone per the API without stopping it immediately; design lifecycle and retention clearly when using it.

### 9.4. `getStream(start, end)` and `getDumpOnExit()`

`recording.getStream(Instant start, Instant end)` creates an `InputStream` of recording data within a requested time range. Events slightly outside the range may be included due to chunk boundaries. For non-disk-backed recordings, the Javadoc states it can return `null` instead of a stream.

Therefore:

```java
try (InputStream in = recording.getStream(null, null)) {
    if (in != null) {
        // Transfer .jfr data to an authorized handler.
    }
}
```

This is a **snippet**; import `java.io.InputStream` and handle I/O exceptions. If the stream is null, Java's try-with-resources accepts null resources, though checking explicitly before use is recommended.

`recording.setDumpOnExit(true)` is a policy requesting a dump on normal JVM exit on a best-effort implementation basis; **it does not guarantee** a file will be produced on abrupt process kill, crash, power loss, or out-of-disk conditions. Do not use it as a replacement for controlled `dump`/`stop` in shutdown procedures.

## 10. Reading JFR Files: `RecordingFile` and `RecordedEvent`

### 10.1. `readAllEvents(path)`: Convenient for Small Files

```java
List<RecordedEvent> events = RecordingFile.readAllEvents(path);

long matches = events.stream()
        .filter(e -> "demo.WorkUnit".equals(
                e.getEventType().getName()))
        .count();
```

`RecordingFile.readAllEvents` reads **all events into a `List`**. Oracle Javadoc recommends it only for **simple cases/small files**, not for loading multi-GB recordings into production memory.

Each `RecordedEvent` provides:

- `getEventType().getName()`: event type name, e.g. `demo.WorkUnit`;
- `getStartTime()`, `getEndTime()`, `getDuration()` depending on metadata;
- `getThread()`, `getStackTrace()` when provided by the event;
- `getInt("taskId")`, `getString("result")` for fields properly defined in the event.

Do not guess field names arbitrarily. If a JFR event in another JDK version has a different schema, the field getter API may fail. For analysis tools, inspect `EventType.getFields()` or file metadata.

### 10.2. `RecordingFile` Streaming Iterator: Safer for Large Files

```java
try (RecordingFile file = new RecordingFile(path)) {
    while (file.hasMoreEvents()) {
        RecordedEvent event = file.readEvent();
        if ("demo.WorkUnit".equals(event.getEventType().getName())) {
            System.out.println(event.getInt("taskId"));
        }
    }
}
```

This is code **inside a method** with `path` already declared. `RecordingFile` is a closeable file reader; iterating event by event avoids holding all objects in memory simultaneously compared to `readAllEvents`. Even so, processing each event still carries its own CPU/memory cost.

The Javadoc warns to **only read JFR files from trusted sources**. Do not treat `.jfr` files uploaded by untrusted users as harmless data; it is a binary format with a parser and may also contain sensitive information.

### 10.3. Verify Events Before Building Dashboards

Do not simply check `Files.size(file) > 0` and conclude the recording contains the events of interest. The file contains metadata and other events. Filter by the exact event name, and verify timestamps, counts, and fields according to contract.

Conversely, in a default recording, there may be thousands of JVM events besides custom events. Do not write code asserting that the **total event count** equals 3 when the test only created three `demo.WorkUnit` events; filter specifically for your application event.

## 11. Complete Example 1: Create, Control, Dump, Copy, and Read Back a Recording

The following program was **compiled with `javac --release 11` and run on a JVM supporting `jdk.jfr`**. It runs **offline** without Internet or external services.

Goals:

1. Check `FlightRecorder.isAvailable()`.
2. Create a `Recording` with the `default` configuration.
3. Configure recording name, retention, disk mode, and custom event settings **before start**.
4. Emit two custom events.
5. `dump` a snapshot file while the recording is still `RUNNING`.
6. Create `copy(true)` and export the copy.
7. Emit a third event, `stop()` the original recording, and export the final file.
8. Read back the files, counting **only `demo.WorkUnit` events**.
9. `close` properly and clean up temporary files.

### File `JfrRecordingDemo.java`

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;

import jdk.jfr.Configuration;
import jdk.jfr.Event;
import jdk.jfr.FlightRecorder;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public final class JfrRecordingDemo {
    @Name("demo.WorkUnit")
    @Label("Work Unit")
    public static class WorkUnit extends Event {
        @Label("Task ID")
        public int taskId;

        @Label("Result")
        public String result;
    }

    private static void recordTask(int id, String result) {
        WorkUnit event = new WorkUnit();
        event.taskId = id;
        event.result = result;

        event.begin();
        event.end();

        if (event.shouldCommit()) {
            event.commit();
        }
    }

    private static long countEvents(Path path) throws Exception {
        List<RecordedEvent> events =
                RecordingFile.readAllEvents(path);
        return events.stream()
                .filter(e -> "demo.WorkUnit"
                        .equals(e.getEventType().getName()))
                .count();
    }

    public static void main(String[] args) throws Exception {
        if (!FlightRecorder.isAvailable()) {
            System.out.println("jfrAvailable=false");
            return;
        }

        Path directory =
                Files.createTempDirectory("jfr-recording-demo-");
        Path live = directory.resolve("live.jfr");
        Path finalDump = directory.resolve("final.jfr");
        Path copyFile = directory.resolve("copy.jfr");

        try {
            try (Recording recording = new Recording(
                    Configuration.getConfiguration("default"))) {

                recording.setName("controlled-work-units");
                recording.setToDisk(true);
                recording.setMaxAge(Duration.ofMinutes(5));
                recording.setMaxSize(16L * 1024 * 1024);

                recording.enable(WorkUnit.class)
                        .withoutThreshold()
                        .withoutStackTrace();

                System.out.println(
                        "initial=" + recording.getState());

                recording.start();
                System.out.println(
                        "afterStart=" + recording.getState());

                recordTask(1, "OK");
                recordTask(2, "OK");

                // Export a snapshot WITHOUT stopping the original recording.
                recording.dump(live);
                System.out.println(
                        "afterLiveDump=" + recording.getState());
                System.out.println(
                        "liveEvents=" + countEvents(live));

                // Copy is stopped; original recording remains RUNNING.
                try (Recording copy = recording.copy(true)) {
                    System.out.println(
                            "copyState=" + copy.getState());
                    copy.dump(copyFile);
                    System.out.println(
                            "copyEvents=" + countEvents(copyFile));
                }

                recordTask(3, "DONE");

                boolean stopped = recording.stop();
                System.out.println("stopReturned=" + stopped);
                System.out.println(
                        "afterStop=" + recording.getState());

                recording.dump(finalDump);
                System.out.println(
                        "finalEvents=" + countEvents(finalDump));
            }

            System.out.println("filesWritten=" +
                    (Files.size(live) > 0
                    && Files.size(finalDump) > 0
                    && Files.size(copyFile) > 0));
        } finally {
            Files.deleteIfExists(live);
            Files.deleteIfExists(finalDump);
            Files.deleteIfExists(copyFile);
            Files.deleteIfExists(directory);
        }
    }
}
```

### Compile and Run

```bash
javac --release 11 --add-modules jdk.jfr JfrRecordingDemo.java
java --add-modules jdk.jfr JfrRecordingDemo
```

**Verified output in test environment:**

```text
initial=NEW
afterStart=RUNNING
afterLiveDump=RUNNING
liveEvents=2
copyState=STOPPED
copyEvents=2
stopReturned=true
afterStop=STOPPED
finalEvents=3
filesWritten=true
```

### Line-by-Line Analysis

| Line | Meaning |
| --- | --- |
| `initial=NEW` | Constructor has not started capturing events yet |
| `afterStart=RUNNING` | `start()` starts the recording |
| `afterLiveDump=RUNNING` | `dump(live)` **does not auto-stop** |
| `liveEvents=2` | First snapshot contains the two emitted custom events |
| `copyState=STOPPED` | `copy(true)` creates a stopped copy |
| `copyEvents=2` | The copy retains data for the two custom events present at copy time |
| `stopReturned=true` | `stop()` reports successful stop |
| `afterStop=STOPPED` | Original recording has no destination set, so it retains data for dumping |
| `finalEvents=3` | Final file includes the third event |
| `filesWritten=true` | All three temporary files were exported and are larger than 0 bytes |

**Determinism limits:** The 2/2/3 counts were verified in a **specific fixture** with very small custom events and ample retention. In constrained JFR environments, different providers, or under high load, event retention/drops may differ. What is contractual is the API lifecycle and schema-correct event counting, not a guarantee that every JVM always retains 100% of events under all conditions.

### Why Use `try-with-resources`?

`Recording.close()` releases JFR resources. `copy(true)` creates a second Recording, which must also be closed. Nesting two `try` blocks ensures both the original recording and the copy are closed even if file reading or snapshot exporting throws an error. The `finally` block cleans up temporary files; in real production code, replace this with a retention/export policy and **do not immediately delete files needed for investigation**.

## 12. Complete Example 2: `setDestination()` and `scheduleStart()` / `setDuration()`

This is a **separate program with its own `main`**, verifying two lifecycle branches not used in the first example.

### File `JfrLifecycleDemo.java`

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import jdk.jfr.Configuration;
import jdk.jfr.Recording;
import jdk.jfr.RecordingState;

public final class JfrLifecycleDemo {
    public static void main(String[] args) throws Exception {
        Path file =
                Files.createTempFile("jfr-destination-", ".jfr");

        try {
            // Branch 1: destination written on stop, auto-closed.
            try (Recording r = new Recording(
                    Configuration.getConfiguration("default"))) {
                r.setDestination(file);
                r.start();

                System.out.println(
                        "destinationRunning=" + r.getState());

                r.stop();

                System.out.println(
                        "destinationAfterStop=" + r.getState());
                System.out.println(
                        "destinationIsFile=" + (Files.size(file) > 0));
            }

            // Branch 2: delayed start, auto-stop after duration.
            try (Recording r = new Recording()) {
                r.setDuration(Duration.ofMillis(400));
                r.scheduleStart(Duration.ofMillis(250));

                System.out.println(
                        "scheduledState=" + r.getState());

                long deadline = System.nanoTime()
                        + TimeUnit.SECONDS.toNanos(12);

                while (r.getState() != RecordingState.STOPPED
                        && System.nanoTime() < deadline) {
                    Thread.sleep(50);
                }

                System.out.println("autoStopped=" +
                        (r.getState() == RecordingState.STOPPED));
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Compile/run:

```bash
javac --release 11 --add-modules jdk.jfr JfrLifecycleDemo.java
java --add-modules jdk.jfr JfrLifecycleDemo
```

**Verified stdout in test environment:**

```text
destinationRunning=RUNNING
destinationAfterStop=CLOSED
destinationIsFile=true
scheduledState=DELAYED
autoStopped=true
```

Explanation:

- `setDestination(file)`: when `stop()` succeeds in writing the file, `getState()` is already **`CLOSED`**. Therefore do not call `dump()` afterward assuming it is always valid.
- `scheduleStart(Duration.ofMillis(250))`: puts the new recording into **`DELAYED`**, after which the timer transitions it to `RUNNING`.
- `setDuration(Duration.ofMillis(400))`: requests auto-stop after the duration from when the recording starts, not from `new Recording()`.
- The program uses a 12-second deadline to avoid waiting indefinitely if the JFR scheduler behaves abnormally. Since thread scheduling and JVM startup can vary, this is a **lifecycle test**, not a millisecond-precision scheduler benchmark.

**In production:** prefer durations long enough to gather useful diagnostic data, handle `InterruptedException`, timestamps, I/O errors, and policies when auto-stopping without an export. A **`STOPPED`** recording without a destination still needs `dump` before `close` if you want to save a file.

## 13. `FlightRecorder`: Observing Existing Recordings in the JVM

`Recording` represents a single recording, whereas `FlightRecorder` manages and lists recordings.

```java
import jdk.jfr.FlightRecorder;
import jdk.jfr.Recording;

FlightRecorder recorder = FlightRecorder.getFlightRecorder();

for (Recording r : recorder.getRecordings()) {
    System.out.println(
            r.getId() + " / " + r.getName() + " / " + r.getState());
}
```

This is a **code snippet inside a method**. `getRecordings()` returns the list of recordings **currently existing and not `CLOSED`** in the current JVM; it is not a list of `.jfr` files on disk, nor a tool to access recordings in a remote JVM.

### `getId`, `getName`, `getStartTime`, `getStopTime`

```java
System.out.println(recording.getId());
System.out.println(recording.getName());
System.out.println(recording.getStartTime());
System.out.println(recording.getStopTime());
```

- `getId()`: unique ID of the recording within the JVM.
- `getName()`: readable name; can be set with `setName`, defaults to the string representation of the ID.
- `getStartTime()`: null if the recording has not started yet.
- `getStopTime()`: null if the recording has not stopped yet.

Do not use the recording ID as a globally unique identifier across processes or restarts. To correlate in a centralized system, attach service/instance/version/timestamps in external metadata according to policy.

### `FlightRecorder.takeSnapshot()`

API:

```java
try (Recording snapshot =
        FlightRecorder.getFlightRecorder().takeSnapshot()) {
    snapshot.dump(Path.of("all-available.jfr"));
}
```

Creates a **combined snapshot from currently available JFR data** in the JVM, which is not completely identical to `recording.copy(true)` on **one** specific Recording. Use it when you need a broad picture, while still managing permissions, PII, and storage size.

`FlightRecorder.getRecordings()` and `takeSnapshot()` should not be called in tight high-frequency loops to create hundreds of files without retention. Every snapshot/clone has overhead and can increase I/O.

## 14. Controlling Recordings in Service Applications

### 14.1. One Controller Should Manage a Clear Lifecycle

Minimal **design** pattern:

```text
Admin request "start diagnostics"
   |
   +--> check operator authorization
   +--> check no recording owned by controller is currently RUNNING
   +--> create new Recording from safe settings
   +--> setMaxAge / setMaxSize / setName
   +--> start() and store handle in controller

Admin request "snapshot diagnostics"
   |
   +--> verify recording belongs to controller
   +--> validate export directory / file name
   +--> dump(path) or copy(true)+dump(path)
   +--> return metadata/path, do not return raw secrets

Admin request "stop diagnostics"
   |
   +--> stop() if state is valid
   +--> dump(path) if no setDestination and file should be kept
   +--> close()
   +--> release handle, update controller state
```

**Do not expose unauthenticated endpoints like `POST /jfr/start` or `GET /jfr/dump` to the public Internet**. JFR can contain stack traces, class names, file paths, exception messages, user data in custom fields, and process metadata. Enabling profiling also consumes CPU/memory/disk; require admin authorization, auditing, rate limiting, timeouts, and quotas.

### 14.2. Avoid Unsynchronized Control of the Same Recording from Multiple Threads

For example, two concurrent HTTP admin requests:

- request A: `stop`;
- request B: `dump`;
- request C: `close`.

Without synchronization, `dump` can arrive after `close`, causing `IOException`/state errors or losing data you wanted to keep. Use a controller with serialized commands/locks or a dedicated lifecycle executor; avoid non-atomic "check `getState` then act" patterns when multiple threads contend.

### 14.3. Set Guardrails

Before starting, define:

- **Max duration** so recording does not run indefinitely;
- **Max age/size** of the repository;
- **Event allowlist** and thresholds/periods, avoiding capturing all ultra-detailed events;
- **Export path** in a dedicated managed directory, preventing path traversal;
- **Filesystem permissions** restricted to authorized users/services;
- **Rate limits** on starts/snapshots and concurrent recording counts;
- **File cleanup** and retention period for JFR artifacts after investigation;
- **Environment metadata** to attach alongside without containing secrets;
- **Behavior when JFR is unavailable**: degrade gracefully or report diagnostic capability unavailable.

## 15. Continuous Recording, Incident Snapshots, and Limits to Understand

### 15.1. "Flight Recorder" Pattern for Long-Running Services

A common pattern:

1. When the service starts, create a recording configured with low overhead.
2. Choose reasonable `setMaxAge(Duration.ofMinutes(...))` and `setMaxSize(...)`.
3. Enable JVM and custom events that are genuinely useful.
4. `start()` continuous recording, keeping the most recent window in the repository.
5. When a valid alert triggers, `dump(snapshotPath)` while the recording is **still RUNNING**.
6. Continue collecting data until shutdown or according to policy.
7. On shutdown: stop/dump if needed, close, and clean up files per retention.

This is more suitable than repeatedly creating a new recording per HTTP request. However, **do not treat JFR as a durable business log**: older events can be evicted by retention, some events may be dropped under heavy load, and JFR data is not a transactional audit trail.

### 15.2. "Capture Within a Window" Pattern

```java
try (Recording r = new Recording(
        Configuration.getConfiguration("default"))) {
    r.setDuration(Duration.ofSeconds(30));
    r.setMaxSize(64L * 1024 * 1024);
    r.start();

    // Application continues running work.
    // When r auto-transitions to STOPPED, dump before closing.
}
```

This is only a **design snippet** — without waiting/`dump` before exiting the try block, the recording will be closed unsaved. In a real implementation, monitor `RecordingState.STOPPED`, use an appropriate lifecycle callback/control flow, and export the file before closing.

If the requirement is "record 30 seconds and save to a file", setting `setDestination(path)` **before start** exports on auto-stop, and per the Javadoc the object may transition straight to `CLOSED` after writing succeeds.

### 15.3. Context Snapshot Pattern

`recording.copy(true)` is useful when you need to copy "what has been captured up to this moment" into a recording in a stable state to export/limit maxAge/maxSize without stopping the original. However, the copy must be closed and cannot be held indefinitely.

### 15.4. Do Not Confuse with JFR Streaming APIs in Newer JDKs

JDKs newer than Java 11 include streaming APIs in `jdk.jfr.consumer` such as `RecordingStream`. **That is a different workflow** (receiving events continuously), not something required to control recordings in Java 11.

To ensure the lesson **compiles with `--release 11`**, the main examples use `Recording` and `RecordingFile` — both present in the Java 11 baseline and still valid in current releases.

## 16. Proper Exception and Resource Handling

### 16.1. Types of Errors You May Encounter

| Issue | Symptom | How to Handle |
| --- | --- | --- |
| JVM does not support JFR | `FlightRecorder.isAvailable()` false, constructor fails | Check JDK/runtime modules and JVM capabilities |
| `default` configuration missing/unreadable | `IOException` or `ParseException` | Check `Configuration.getConfigurations()` and JDK config |
| `start()` when already RUNNING/CLOSED | `IllegalStateException` | Manage state; do not restart an instance |
| `stop()` in invalid state | `IllegalStateException` | Use proper controller/lifecycle |
| `scheduleStart` when no longer NEW | `IllegalStateException` | Schedule from a new recording |
| `setDestination` after STOPPED/CLOSED | `IllegalStateException` | Configure file before start/stop |
| `dump` fails to create file | `IOException`/security exception | Check path, filesystem, permissions, quota |
| Reading invalid/nonexistent `.jfr` file | `IOException`/`NoSuchFileException` | Ensure export finished and file is from a trusted source |
| Event type does not appear | Wrong name/threshold/no workload | Check settings and event metadata |
| Recording holds files/chunks too long | Forgot `close()` | `try-with-resources`; close copies/snapshots too |
| Repository fills disk | No retention or too many exports | Cap age/size, clean up snapshots by TTL |
| Reading full recording exhausts heap | `readAllEvents` on large files | Iterate streaming `RecordingFile.hasMoreEvents()/readEvent()` |
| JFR data contains sensitive info | Uncontrolled export | RBAC, encryption at rest, field limits, and sharing permissions |

### 16.2. Is `dump()` Inside `finally` Necessary?

A shutdown pattern might need to preserve recordings even when the workload throws an exception:

```java
Recording r = new Recording(
        Configuration.getConfiguration("default"));
try {
    r.start();
    doBusinessWork();
} finally {
    try {
        if (r.getState() == RecordingState.RUNNING) {
            r.stop();
        }
        if (r.getState() == RecordingState.STOPPED) {
            r.dump(Path.of("failure.jfr"));
        }
    } finally {
        r.close();
    }
}
```

This is an **illustrative snippet** with an application-provided `doBusinessWork()`, proper imports, and a checked path policy. It does not cover every exception/auto-closed destination case, nor does it guarantee export if the JVM is hard-killed.

In particular, **do not mask the original business exception** by throwing a new dump error that loses the root cause. Production code can record a suppressed exception or use error aggregation per your logger/exception policy.

### 16.3. Early Close and Auto-Close from Destination

If `setDestination` was set, `stop()` auto-closes on successful export; calling `close` afterward in `try-with-resources` remains valid with standard resource management idioms. However, code after stop **must not assume `getState()==STOPPED`** in this branch.

If destination is not set, `stop()` retains data for `dump`/`copy`, and `close` releases it. This is the reason for the two different results in Sections 11 and 12.

## 17. Security, Overhead, and JFR File Access Controls

### 17.1. JFR Is a Potentially Sensitive Diagnostic Data Source

Data may include:

- method/class names, stack traces;
- I/O file paths, exception messages;
- thread names, activity timestamps;
- runtime environment metadata;
- custom fields chosen by the application;
- system load info, request IDs, or account identifiers if placed into fields by the app.

**Do not** place access tokens, passwords, session cookies, raw credit card numbers, or unnecessary customer data into JFR event fields. When dumped to a file, treat the file as an internal artifact subject to access control and retention policies.

### 17.2. Do Not Assume JFR Is Zero-Overhead

JFR is designed for diagnostics with relatively low overhead in many configurations, but it is **not zero-cost**. Overhead depends on:

- enabled event types;
- stack trace depth/frequency;
- thresholds and sampling periods;
- number/size of custom event fields;
- how hot the event-emitting code path is;
- disk repository, flushing, and snapshot frequency;
- JVM/GC configuration, I/O speed, and provider.

Using `default` and selectively enabling needed events is usually a reasonable starting point. For deep investigation, `profile` can be used over an evaluated, bounded time window. Do not enable all events with threshold 0 and assume production performance will be unaffected.

### 17.3. Do Not Use a JFR File as a Legal Source of Truth

JFR is telemetry/diagnostics, **not** an immutable audit log: events can be lost due to retention/drops, delivery is not guaranteed exactly-once, it is not a database transaction, and files can be modified/deleted if filesystem permissions allow. Maintain a dedicated protected audit trail if compliance requires it.

### 17.4. Securing Export APIs and Paths

If controlling JFR from an admin HTTP endpoint:

- Authenticate operators and authorize operations.
- Audit who starts, stops, dumps, and downloads.
- Never accept a raw user-supplied absolute path to write files arbitrarily.
- Use a dedicated directory, safely generated filenames, and explicit quotas.
- Limit snapshot frequency/concurrency to prevent disk flooding.
- Encrypt stored files when policy requires, and transfer over secure channels.
- Delete data per TTL and control copies after download.

Even a JFR recording without credentials can reveal system structure; handle it according to your actual security classification.

## 18. Diagnosing with JDK Tools Alongside the API

After exporting a file, you can inspect it with compatible JDK CLI tools:

```bash
jfr print --events demo.WorkUnit final.jfr
jfr summary final.jfr
```

`jfr print` supports filtering events with `--events` by event name; `jfr summary` displays overview information if your tool version has that subcommand. **Use an actual file**: for instance, `JfrRecordingDemo` deletes files when it exits, so to run the CLI you must modify the cleanup policy or copy the file to a retained directory.

You can analyze files with JDK Mission Control or current JFR tools depending on your environment. They do not replace programmatic lifecycle control if the application must start/stop/dump based on business events.

`jcmd` provides external JFR management commands such as `JFR.start`, `JFR.stop`, and `JFR.dump` depending on the JDK release; this topic focuses on the public `Recording` API called **inside the JVM itself**, so it does not require JMX/process-attach or shell permissions to run the examples.

### How to Cross-Check File and Code

1. Run the program and keep a `.jfr` file.
2. Open the file with `RecordingFile` or the `jfr print` CLI.
3. Filter `demo.WorkUnit` to see only the custom event.
4. Check `taskId`/`result`, timestamps, and duration.
5. Check whether other JVM events are present if `default.jfc` was used.
6. Compare the span between `getStartTime()/getStopTime()` and custom event timestamps.
7. Log errors if I/O, parsing, or unsupported JFR occurs; do not expose sensitive raw data.

## 19. Common Misconceptions

| Misconception | Fact |
| --- | --- |
| `new Recording()` starts running immediately | No; state is `NEW` until `start()` or scheduled start |
| `new Recording()` equals `new Recording(default)` | No; the first constructor provides no predefined settings |
| `dump()` is also `stop()` | No; you can dump while `RUNNING` and continue capturing |
| `stop()` always saves a `.jfr` file | No; you must call `dump` or have a destination set |
| `stop()` always leaves state as `STOPPED` | With destination export succeeding, the recording may become `CLOSED` |
| `close()` automatically creates a backup file | No; it releases data/resources |
| A `STOPPED` recording can be `start()`ed again | No; create a new Recording |
| `copy(true)` stops the original recording | No; the clone is stopped, the original continues if running |
| `setMaxSize` guarantees the exact maximum exported file size | No; retention applies to disk chunks, plus overhead/chunk granularity |
| `getSize()==0` means there are no events | No; in-memory recordings return 0 by contract |
| Event enabled means events were definitely emitted | No; depends on workload, threshold, timing |
| `withoutThreshold()` implies stack traces are included | No; threshold and stackTrace are separate settings |
| `withPeriod` applies to every event | No; only meaningful for periodic settings supported by the event |
| `getSettings().put(...)` updates the Recording directly | No; you must call `setSettings(...)` |
| `setSettings` merges with old settings | No; it **replaces all** |
| `readAllEvents` is ideal for huge files | No; it loads all events into memory |
| Total events in `default.jfc` equals custom events emitted | No; the JVM can emit many other events |
| JFR is a durable audit log that never loses data | No; subject to retention/drops and not transactional |
| Dump files can be downloaded by any user | No; JFR may contain sensitive diagnostic metadata |
| `FlightRecorder.getRecordings()` lists remote JVMs | No; only recordings in the current JVM |
| `scheduleStart` is valid after stopping | No; only from `NEW` |
| `setDumpOnExit` guarantees data recovery on JVM crash | Not guaranteed on kill/crash/disk failure |
| `RecordingStream` is required to use Recording on Java 11 | No; `Recording`/`RecordingFile` suffice for this workflow |
| More recorded events are always better | No; overhead, noise, and data disclosure risk increase |
| JFR is always present in every custom `jlink` runtime | Not necessarily; check module/JVM capability |

## 20. Self-Practice Questions with Answers

**1.** Does `new Recording(Configuration.getConfiguration("default"))` create a running recording?

**Answer:** No. The initial state is `NEW`; you must call `start()` or `scheduleStart(...)` to start capturing.

**2.** When should you choose `new Recording()` vs `new Recording(default)`?

**Answer:** `new Recording()` fits when you want to build settings yourself; `new Recording(default)` loads the JVM's predefined JFR settings set, which you can then fine-tune.

**3.** If a recording is `RUNNING`, does `dump(path)` stop event collection?

**Answer:** No. It exports currently available data and the recording remains `RUNNING` unless another action/condition changes its state.

**4.** What does `copy(true)` do?

**Answer:** Creates a clone with its own ID and stops the clone immediately. It does not stop the original; the clone should be `close`d after dumping.

**5.** After `stop()` without `setDestination`, what must you do to save the file?

**Answer:** Call `dump(path)` while the recording still retains data in `STOPPED`, then `close()`.

**6.** Why can `stop()` after `setDestination(path)` result in the `CLOSED` state?

**Answer:** The API automatically copies data to the destination and closes the recording after export succeeds.

**7.** Is calling `scheduleStart(Duration.ofSeconds(5))` on a `STOPPED` recording valid?

**Answer:** No. Per the API, it can only be called when the recording is still in the `NEW` state.

**8.** Does `setDuration(Duration.ofSeconds(30))` measure 30 seconds from constructor time?

**Answer:** No. It is the active duration after the recording starts, distinct from any delay before start.

**9.** Why should you set `setMaxAge` and `setMaxSize`?

**Answer:** To limit the history and volume of retained disk-backed data, preventing the repository from growing uncontrollably during long recordings.

**10.** Does `getSize()==0` prove the recording has no events?

**Answer:** No. Recordings not using disk can return 0 regardless of data in memory buffers; the value updates on flush.

**11.** Does `recording.enable("jdk.CPULoad")` immediately generate a CPU event?

**Answer:** No. It enables capturing that event type; event timing/count depends on the emitter and sampling configuration.

**12.** Why use `withoutThreshold()` for very short custom events?

**Answer:** So events shorter than a threshold are not filtered out, helping simple fixtures observe explicitly emitted events.

**13.** Can you mutate the map returned by `getSettings()` and consider the recording updated?

**Answer:** No. You must call `setSettings(map)`, and remember `setSettings` replaces all settings.

**14.** Why is `RecordingFile.readAllEvents(path)` unsuitable for multi-GB files?

**Answer:** It materializes all events into a `List` and creates heap pressure. Use the `RecordingFile` iterator for large files.

**15.** Can you read the custom field `taskId` with `RecordedEvent.getInt("taskId")` when the event is defined as in the example?

**Answer:** Yes. The field name and type must match the `demo.WorkUnit` schema.

**16.** Does `Recording.close()` allow restarting a closed object?

**Answer:** No. After `CLOSED`, resources are released; create a new recording.

**17.** If you need to record data for 30 seconds and auto-stop, which API fits?

**Answer:** `setDuration(Duration.ofSeconds(30))` before `start()`; to auto-export on stop, set `setDestination(path)` beforehand.

**18.** When you want to see all recordings in the same JVM, which API do you use?

**Answer:** `FlightRecorder.getFlightRecorder().getRecordings()`; it does not access recordings in another JVM.

**19.** Why must an admin endpoint with permission to dump JFR files be authenticated?

**Answer:** Files can contain sensitive runtime/application info and exporting/capturing events consumes resources; authentication, authorization, auditing, and quotas are required.

**20.** Do all Java 11 builds contain the JFR runtime?

**Answer:** Do not assume every custom image/JVM includes the module and capability. Use `FlightRecorder.isAvailable()` and handle unsupported states.

**21.** Does `setToDisk(false)` guarantee `getStream(start,end)` always provides a JFR stream?

**Answer:** No. The Javadoc states the stream may be `null` when the recording is not disk-backed.

**22.** Is `RecordingFile` where you manage a live recording lifecycle?

**Answer:** No. `RecordingFile` reads exported files; `Recording` manages capture/dump/close inside the JVM.

**23.** Can two recordings in the same JVM have different enabled event settings?

**Answer:** Yes. Each recording has its own settings despite shared JFR runtime infrastructure. Do not assume disabling an event in recording A means no recording B captures it.

**24.** Is `setDumpOnExit(true)` a guaranteed way to save JFR data if the app loses power?

**Answer:** No. It is a policy to dump on JVM exit on a runtime best-effort basis; crashes, forced termination, or disk failures can lose the artifact.

## 21. Extended Practice

### Exercise A: Capture Only Business Events

Change the constructor in Program 1 from `new Recording(Configuration.getConfiguration("default"))` to `new Recording()`, keeping `recording.enable(WorkUnit.class)`. Observe the difference in total events in the file while still filtering `demo.WorkUnit` to verify business data.

**Purpose:** See the difference between explicitly declared event settings and a predefined JFR configuration. Do not interpret results from a single JVM as a "mandatory event list for all versions."

### Exercise B: Change the Threshold

Modify:

```java
recording.enable(WorkUnit.class)
        .withThreshold(Duration.ofSeconds(1));
```

In the current fixture, `recordTask` has a nearly instantaneous duration, so the custom event count may drop to 0. Then switch back to `withoutThreshold()` to observe again. Do not add long `Thread.sleep` calls into production code just to force JFR events; use a fixture with real work.

### Exercise C: Keep the Final File Instead of Deleting It

Modify the program's cleanup block to delete files only according to a chosen policy. Name the file with the service and timestamp **without secrets**. Use `jfr print --events demo.WorkUnit final.jfr` to inspect event fields. Then safely delete the artifact when the exercise is complete.

### Exercise D: Export a Snapshot on Alert

Simulate a latency alert and call `recording.dump(snapshotPath)` while the recording is still `RUNNING`. Check the state before and after. Keep the number of snapshots bounded and avoid dumping every few milliseconds.

### Exercise E: Check State/Return Value After Destination

In Program 2, try calling `r.dump(otherPath)` right after `r.stop()` when `setDestination(file)` was set. Observe the error condition per Javadoc/runtime, then fix the code by choosing **one of the two export strategies**. Run only in a test environment.

## 22. Official Still-Applicable Documentation

- [Oracle Java SE 11 — `jdk.jfr.Recording`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html): constructors, lifecycle, `start`, `stop`, `close`, `dump`, `copy`, `setDestination`, `setDuration`, `setMaxAge`, `setMaxSize`, and getters.
- [Oracle Java SE 25 — `jdk.jfr.Recording`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html): confirms Recording operations remain supported on current JDKs.
- [Oracle Java SE 11 — `RecordingState`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/RecordingState.html): `NEW`, `DELAYED`, `RUNNING`, `STOPPED`, `CLOSED`.
- [Oracle Java SE 11 — `Configuration`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Configuration.html): `default`/`profile` configurations, `getConfigurations`, and reading `.jfc` files.
- [Oracle Java SE 11 — `EventSettings`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): threshold, period, stack trace, and custom settings.
- [Oracle Java SE 11 — `Event`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html): `begin`, `end`, `commit`, `shouldCommit`.
- [Oracle Java SE 11 — `FlightRecorder`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/FlightRecorder.html): `isAvailable`, `getRecordings`, `takeSnapshot`, and recorder management.
- [Oracle Java SE 11 — `RecordingFile`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): `readAllEvents`, `readEvent`, `hasMoreEvents`, warning to read files only from trusted sources.
- [Oracle Java SE 11 — `RecordedEvent`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): accessing fields, duration, thread, and metadata.
- [Oracle JDK 17 — `jfr` command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jfr.html): inspecting recordings with `jfr print`/`jfr summary` from JDK tools without needing another runtime API in this lesson.
- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): introduces Flight Recorder in OpenJDK 11 and describes the diagnostic mechanism still present in newer releases.

**Practical summary:** create `Recording` → configure events and retention → `start()`/`scheduleStart()` → emit/workload events → `dump()` when snapshots are needed → `stop()` → `dump()` if not auto-exported via `setDestination` → `close()`. JFR can be controlled directly in Java code; for long-term deployment, manage state, avoid losing data via early close, prevent unbounded repository growth, and protect `.jfr` files as sensitive diagnostic artifacts.