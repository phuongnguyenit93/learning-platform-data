# Duration, Max Age, Max Size, and Saving Data in Java Flight Recorder (JFR) — Java 11+

## 1. Objectives and Meaning of Bounding a Recording

**Java Flight Recorder (JFR)** is a performance and JVM activity diagnostic event-collection system supporting profiling and investigation of CPU, GC, memory, threads, exceptions, and application events. Since **Java 11**, JFR has been available in OpenJDK under **JEP 328**; the standard API resides in module `jdk.jfr`. This technology **continues to be used in modern JDKs**.

A recording can generate substantial data. For long-running services, three settings are easily confused:

- **Duration:** how long does the recording **run** before stopping automatically?
- **Max age:** how far back in time does JFR **retain collected data** inside the *disk repository*?
- **Max size:** how many bytes of data does JFR **retain** inside the *disk repository*?

These are **three independent axes**. Duration controls the **collection lifecycle**; max age and max size control the **retained data window**. **Saving a `.jfr` file** is yet another action, performed via `dump(Path)`, `setDestination(Path)`, or `jcmd`.

For example: a recording can run for **2 hours** while retaining only the **most recent 15 minutes** (max age) and **no more than roughly 100 MiB via chunk rotation** (max size). It does not automatically keep all 2 hours just because duration is long. Conversely, setting max age = 1 hour **does not make the recording auto-stop after 1 hour**.

Lesson objectives:

1. Configure and inspect `setDuration`, `setMaxAge`, and `setMaxSize` on `jdk.jfr.Recording`.
2. Understand how the JVM deletes older **chunks** when retention limits are exceeded.
3. Distinguish `setToDisk(true)` from saving an output file, and when data stays solely in memory buffers.
4. Use `dump` to take a **snapshot while the recording continues running**.
5. Use `setDestination` and duration to automatically write a file when the recording finishes.
6. Operate via `jcmd JFR.start/JFR.dump/JFR.stop` and inspect files using `jfr summary` or `RecordingFile`.
7. Avoid data loss from overly tight limits, unwritable paths, premature recording close, or uncontrolled storage of sensitive data.

## 2. Data Model: Buffers, Repository, and Exported Files

A simplified view:

```text
Application / JVM emits JFR events
            |
            v
     Thread / global buffers
            |
            +-- setToDisk(false) --> kept in memory buffers
            |                        (bounded capacity)
            |
            +-- setToDisk(true)  --> disk repository (temporary)
                                         |
                                         | maxAge/maxSize
                                         v
                                retain/evict old chunks
                                         |
                       +-----------------+------------------+
                       |                                    |
                  dump(Path)                           stop + destination
                  take snapshot                        export final recording
                       |                                    |
                       v                                    v
                snapshot.jfr                          final.jfr
                       |
                       v
           jfr summary / RecordingFile
```

The **disk repository** is temporary storage used by JFR when a recording is configured to write to disk. It is **not the same** as the `.jfr` file you explicitly save for analysis or sharing.

- **Repository chunks:** lifecycle managed by the JVM, which may purge old data per `maxAge`/`maxSize` and release them when the recording closes.
- **Dump/final file:** file requested by the user at a specific `Path`, which persists after the recording closes. It requires retention, permissions, and storage management at the **system operations level**.
- **Memory-only recording:** uses `setToDisk(false)`; retained data depends on memory buffers and older events can be lost if too much is written before dumping.

**Key note:** `maxSize` **is not an exact quota across all exported `.jfr` files**, and `maxAge` **does not automatically delete old dump files** after that time. Cleaning up exported files requires policies outside JFR.

## 3. Duration — Collection Runtime, Not Data Age

Java 11 API:

```java
import java.time.Duration;
import jdk.jfr.Recording;

Recording recording = new Recording();
recording.setDuration(Duration.ofMinutes(10));
```

This is a **code fragment**; the application must call `start()`/`close()` properly. `setDuration(Duration)` specifies **how long the recording runs after starting**, after which JFR stops it automatically. Use a sensible positive duration to capture events over the desired window.

Key points:

- `getDuration()` returns the configured `Duration`; default is **`null`**, meaning **no auto-stop duration**.
- Setting duration **before `start()`** is clear, predictable, and portable.
- When the duration expires, the recording leaves `RUNNING`; if `setDestination(path)` is set, JFR writes the file and **closes the recording** after copying succeeds.
- A long duration **does not guarantee all data from the start** remains in the final file, because `maxAge`/`maxSize` may have evicted older chunks.
- **`Thread.sleep(duration)` does not replace `setDuration`:** sleep only pauses one thread; it does not configure the recording's lifecycle policy.

### 3.1. Duration and Start Time

`Recording.start()` begins immediately. To start after a delay:

```java
recording.scheduleStart(Duration.ofSeconds(5));
```

This is a code fragment; `scheduleStart` sets the state to `DELAYED` and requires the recording to be in `NEW` state. **Delay** is the wait time **before starting**, whereas **duration** is how long the recording runs. Do not accidentally add the two numbers together when estimating the observation window.

On the CLI, duration strings typically take suffixes `s`, `m`, `h`, `d` depending on the command; the Java API takes `java.time.Duration` and does not parse `"10m"` directly.

### 3.2. Stopping Manually

```java
try (Recording recording = new Recording()) {
    recording.start();
    // Perform work to observe.
    recording.stop();
}
```

`stop()` is only valid while the recording is running; a stopped recording **cannot be restarted**. `close()` releases data/resources attached to the recording. To keep data as an exported file, `dump` or configure a destination **before the data is released**.

## 4. Max Age — Maximum Age of Retained Data

API:

```java
recording.setMaxAge(Duration.ofMinutes(15));
```

When writing to the **disk repository**, JFR discards older data/chunks exceeding the age limit. Conceptually, at any moment, it prioritizes keeping the **most recent window** rather than storing everything since startup.

| Java API Value | Meaning |
| --- | --- |
| `setMaxAge(Duration.ofMinutes(15))` | Keeps roughly the last 15 minutes of data, subject to chunk boundaries and flushes |
| `setMaxAge(null)` | **No age limit** via maxAge |
| `getMaxAge()` | Returns current Duration or `null` |

**Do not expect millisecond-exact retention.** JFR writes data in **chunks**, flushes periodically, and evicts/retains chunks using internal rules. An event near a boundary may be kept or dropped based on chunk timestamps, not a promise that "every event newer than 15 minutes is guaranteed kept and every older event is cut off exactly."

### 4.1. Max Age Does Not Auto-Stop the Recording

```java
recording.setDuration(Duration.ofHours(2));
recording.setMaxAge(Duration.ofMinutes(10));
```

This is a configuration fragment. The recording is still scheduled to run for **2 hours**, yet when dumped at the end, the dataset may contain only **roughly the last 10 minutes** (or even less if max size evicts more chunks).

If you need a **full two-hour** recording, do not set max age shorter than the required window. If you want a **continuous last 10 minutes** for service diagnostics, max age helps bound the repository.

### 4.2. Invalid Values and Wrong Expectations

- `setMaxAge(Duration.ofSeconds(-1))` is invalid; the API throws `IllegalArgumentException`.
- `null` represents no age limit in the Java API; do not assume `Duration.ZERO` means "disable limit" across every API/tool.
- `maxAge` primarily controls **disk repository retention**; with `setToDisk(false)`, do not rely on max age to guarantee data remains in memory.
- Once data older than max age has been evicted, you cannot "raise max age afterward" to recover lost events.

## 5. Max Size — Limiting Data Retained in the Repository

API:

```java
recording.setMaxSize(64L * 1024 * 1024);
```

`maxSize` is specified in **bytes** in the Java API. The example above is **64 MiB = 67,108,864 bytes**. When the repository exceeds the limit, the JVM **discards older chunks** to make room for new data. It **does not** stop the recording.

| Java API Value | Meaning |
| --- | --- |
| `setMaxSize(64L * 1024 * 1024)` | Target keeping at most ~64 MiB via chunk retention |
| `setMaxSize(0)` | **No size limit** via maxSize |
| `getMaxSize()` | Returns configured bytes; `0` means unlimited |

Things to remember:

1. **This is not a strict byte-by-byte cap.** JFR stores data in chunks; an active chunk or minimum chunk size can allow usage to temporarily exceed the configured value. Never use `maxSize` as the host's sole disk quota.
2. **Not the dump file size:** an output file includes headers, metadata, and the chunk set at snapshot time. A dump may have a size different from `getSize()` of the repository. Do not treat `maxSize=64M` as a promise that files are always `<=64M`.
3. **Not a RAM limit:** memory buffers are configured via separate parameters such as `-XX:FlightRecorderOptions=memorysize=...`; `setMaxSize` does not precisely cap RAM used by JFR.
4. **Not an event count:** event size varies with JFR settings, sampling, stack traces, payloads, and metadata.
5. **Older data can be lost:** if collection rate is high, max size can shrink actual retention well below max age.

The Javadoc states `setMaxSize` rejects negative values with `IllegalArgumentException`. Setting `0` removes the size limit; if `maxAge=null` at the same time, a disk recording can **grow its repository unbounded by either parameter** until hitting external constraints. Long-running services need sensible bounds and disk space monitoring.

### 5.1. When Both Max Age and Max Size Are Set

```java
recording.setMaxAge(Duration.ofMinutes(10));
recording.setMaxSize(64L * 1024 * 1024);
```

JFR enforces **both** retention limits; if either forces eviction of old chunks, retained data can be smaller than the other limit allows. Practically speaking:

```text
Retained data ~= newest portion
                 satisfying maxAge window
                 AND maxSize limit (per chunk)
```

For example: generating 100 MiB per minute with max size 64 MiB makes the effective data window much shorter than a 10-minute max age. Conversely, a quiet system with few events might use only 2 MiB despite a 64 MiB max size.

**You cannot confirm actual retention solely from the two configuration values**; inspect the sizes and timestamps of exported data.

## 6. Disk vs. Memory: What Does `setToDisk` Control?

`Recording.setToDisk(boolean)` controls whether JFR **continuously flushes data to the disk repository** or relies solely on memory buffers:

```java
recording.setToDisk(true);   // Write data to disk repository.
```

In the Java API `new Recording()`, `isToDisk()` **defaults to `true`** if unset. However, **do not assume every JFR entry point shares the same default**: JVM flags and `jcmd` commands may have different defaults or conditions depending on tool and JDK version. When a program relies on max age/size retention, **set `setToDisk(true)` explicitly**.

### 6.1. `disk=true` Mode

- Events are buffered in memory and flushed to the **temporary disk repository**.
- `maxAge`/`maxSize` control retention of data in the disk repository.
- `Recording.getSize()` returns the current size in the repository in bytes, updated as buffers flush.
- `dump(path)` creates a snapshot file from remaining recording data.
- After `stop()`, a non-closed disk-based recording can still be dumped; `close()` frees temporary data.

### 6.2. `disk=false` Mode

```java
recording.setToDisk(false); // Keep only what memory buffers still hold.
```

- No long-term retention in a disk repository; data is limited by **in-memory buffers**.
- `getSize()` **returns `0`** per the Java 11 Javadoc, even when events are in buffers; it is not a count of "bytes of events collected."
- `maxAge`/`maxSize` **do not manage memory buffers** the way they manage the disk repository.
- You can call `dump(path)` while the recording is **running** to capture current data, with no guarantee every event since startup remains.
- Do not assume a stopped memory-only recording still retains data to dump across all versions. To keep full history or dump after stopping, use `disk=true` or export while running.

**Practical choice:** when you need "rolling history" for a long-running service, choose `disk=true` with appropriate retention. For short snapshots with minimal disk I/O, memory-only can be considered while accepting event loss risk and buffer limits.

## 7. Saving Files: How `dump`, `stop`, `destination`, and `close` Differ

### 7.1. `dump(Path)` — Export Snapshot, Do Not Stop Recording

```java
Path snapshot = Path.of("snapshot.jfr");
recording.dump(snapshot);
```

`dump(Path)` writes currently retained data to a `.jfr` file. For a running recording with data, **dump does not mean stop**. You can continue collecting events afterward and dump another snapshot later.

If the target file is unwritable, disk is full, permissions are missing, or recording state is invalid, the call fails (`IOException`, `SecurityException`, or state exception per API). Handle errors properly and never assume a file was saved just because a `Path` was constructed.

### 7.2. `stop()` — End Collection; Does Not Guarantee an Output File

```java
recording.stop();
```

`stop()` terminates a running recording. **If no destination was set**, the recording enters `STOPPED` and disk repository data can still be dumped before `close()`. **If a destination was set**, `stop()` writes data to the destination file and **automatically closes the recording** once copying succeeds.

Do not assume `stop()` alone always creates `recording.jfr` in the current directory—configure `setDestination`, call `dump`, or use the right CLI options.

### 7.3. `setDestination(Path)` — Auto-Export on Stop

```java
Path finalFile = Path.of("final.jfr");
recording.setDestination(finalFile);
```

This method sets the **file path to write when the recording stops**; it does not stream events continuously into `final.jfr` while the recording is running. JFR still manages its internal repository and buffers separately.

If a destination is set, after copying succeeds the recording **transitions to `CLOSED`**, so **do not** call `dump` afterward on the `CLOSED` object expecting to read temporary data again. The exported file sits at `Path` and can be analyzed independently.

`setDestination(null)` disables auto-dump on stop. With a relative path like `final.jfr`, the actual location depends on the process's **working directory**. For production services, use an **explicit permission-checked absolute path**, never writing carelessly into source or public directories.

### 7.4. `close()` — Release Data and Resources

`Recording` implements `AutoCloseable`, so:

```java
try (Recording recording = new Recording()) {
    recording.start();
    // Dump/stop according to your saving strategy.
} // recording.close() runs automatically.
```

`close()` releases data attached to the recording. To keep a file, **dump or set a destination before closing**. **Do not rely on `close()` to write a file automatically if none was configured.** An already-saved `.jfr` file is not deleted merely because the `Recording` object closes.

### 7.5. `setDumpOnExit(boolean)`

```java
recording.setDumpOnExit(true);
```

This option asks JFR to dump when the JVM exits via JFR's shutdown mechanism. It helps for some long-running diagnostics, but **does not replace file backup/retention** and is not guaranteed on crashes, power loss, or forced kills.

To get a predictable output file, verify the combination of `setDestination`, write permissions, and how the JVM exits. Avoid relying on shutdown hooks when data retention is mandatory; use periodic snapshots or an out-of-process collector.

## 8. Java API: Reasonable Configuration in a Recording

Conceptual configuration example:

```java
import java.nio.file.Path;
import java.time.Duration;
import jdk.jfr.Configuration;
import jdk.jfr.Recording;

try (Recording recording =
        new Recording(Configuration.getConfiguration("default"))) {

    recording.setName("service-sample");
    recording.setToDisk(true);
    recording.setDuration(Duration.ofMinutes(3));
    recording.setMaxAge(Duration.ofMinutes(2));
    recording.setMaxSize(64L * 1024 * 1024);
    recording.setDestination(Path.of("service-sample.jfr"));

    recording.start();
    // Application work runs here.
    // If not manually stopped, the recording can auto-stop at duration.
}
```

**This is an illustrative snippet, not a complete runnable program.** Note: when `try-with-resources` exits, `close()` runs. If the work inside the block finishes **sooner than 3 minutes**, the recording **closes early** rather than staying open for 3 minutes. To wait for the full duration, keep the recording object and process alive long enough or call `stop` once enough data is collected. The program in Section 10 tests the auto-stop path directly.

`Configuration.getConfiguration("default")` loads the JDK's default JFR event configuration. For richer events or a different profile, use `Configuration.getConfiguration("profile")` if available in your JDK and its higher overhead is acceptable. **Duration/age/size do not automatically enable disabled event types.**

### 8.1. Inspecting Configuration via Getters

```java
Duration duration = recording.getDuration();
Duration age = recording.getMaxAge();
long bytes = recording.getMaxSize();
boolean disk = recording.isToDisk();
Path destination = recording.getDestination();
long repositoryBytes = recording.getSize();
```

Each getter has a distinct meaning:

- `getDuration()` / `getMaxAge()` may return `null` when unlimited.
- `getMaxSize() == 0` means no size limit.
- `isToDisk()` checks the chosen storage mode.
- `getDestination()` may return `null` if no export file is set.
- `getSize()` is the **current size in the disk repository**, updated when buffers flush; it is not the output file size and does not measure JFR's RAM usage.

Use getters to verify **configuration**, but still inspect the actual file and events to confirm what the recording captured.

## 9. Controlling JFR via JDK Tools: `java`, `jcmd`, `jfr`

The following commands are **usage templates for JVMs you have permission to administer**. PIDs, paths, and durations are illustrative. Path separators differ between Windows and Linux; `jcmd`/`jfr` must come from a JDK compatible with the target process.

### 9.1. Starting JFR at JVM Launch

The `-XX:StartFlightRecording` JVM option exists in Java 11:

```bash
java -XX:StartFlightRecording=name=service,disk=true,duration=60s,maxage=30s,maxsize=64m,filename=service.jfr -cp . MyApplication
```

This is a **command template**; `MyApplication` is a class **supplied by your application**, not a sample class bundled here. Per Java 11 documentation:

- `duration=60s`: recording is scheduled to run for 60 seconds.
- `maxage=30s`: retains only the most recent data window in the repository.
- `maxsize=64m`: retention cap in units accepted by the launcher, **not an exact final file size quota**.
- `disk=true`: enables the disk repository so age/size limits take effect.
- `filename=service.jfr`: output path when the recording finishes.

**Do not set duration shorter than 60 seconds and expect to catch rare events;** pick a duration fitting your goal. **Do not assume `maxage=30s` still keeps all 60 seconds of data**: it may retain only the trailing window.

Depending on the entry point, the `disk` default can differ. For example, Java 11 `java` documentation lists `disk=false` as the default for `-XX:StartFlightRecording`, whereas the Java API `Recording.isToDisk()` defaults to `true`. Therefore **specify `disk=true` explicitly** when disk retention is needed.

### 9.2. Start/Dump/Stop on a Running JVM with `jcmd`

Once you know the application JVM's PID, you can create a recording:

```bash
jcmd <PID> JFR.start name=rolling settings=default disk=true maxage=10m maxsize=64m
```

In this template, replace `<PID>` with the real PID; `<PID>` is a **CLI documentation placeholder**, not literal angle-bracket syntax or shell redirection.

Then take a snapshot **while the recording keeps running**:

```bash
jcmd <PID> JFR.dump name=rolling filename=rolling-snapshot.jfr
```

Finally, stop the recording when collection is no longer needed:

```bash
jcmd <PID> JFR.stop name=rolling
```

**`JFR.dump` and `JFR.stop` are two distinct actions.** Dumping a snapshot for analysis **does not replace stopping**; stopping ends new data capture and cleans up per recording lifecycle. If you need a file on stop, pass `filename`/destination per tool parameters or dump **before** stopping rather than assuming "stop creates a file automatically."

`jcmd` supports `JFR.check`, `JFR.start`, `JFR.dump`, and `JFR.stop` on JFR-enabled JDKs. Exact output and accepted suffixes can differ across JDK lines; for a running process, check:

```bash
jcmd <PID> help JFR.start
jcmd <PID> help JFR.dump
jcmd <PID> JFR.check
```

`jcmd` attach may be blocked by OS/container permissions, attach mechanisms, or process policies; do not mistake that for a bug in your Java recording code.

### 9.3. Reading `.jfr` Files with the `jfr` Command

Once you have the file:

```bash
jfr summary rolling-snapshot.jfr
jfr print --events demo.RetentionEvent rolling-snapshot.jfr
```

`jfr summary` displays file info and event count statistics; `jfr print` prints selected events. The name `demo.RetentionEvent` exists only in the demo program in Section 10; for real application recordings, pick an event name present in the file or check `summary` first.

Do not send raw `jfr print` output containing paths, thread names, stack traces, or sensitive operational details to public logs.

## 10. Real Runnable Java 11 Program: `duration`, `maxAge`, `maxSize`, and File Export

The program below **compiles with `javac --release 11`** and needs no external libraries. It defines a **JFR custom event** so verification does not depend on whether the JVM happens to emit GC, JIT, or CPU sampling events.

The program tests two cases:

**Case 1 — Manual snapshot and stop:**

- Create a `Recording` with `disk=true`, `maxAge=10s`, `maxSize=32 MiB`.
- Enable `demo.RetentionEvent` and emit **3 events**.
- `dump(snapshot.jfr)` while the recording is still running.
- Verify `RecordingState.RUNNING` immediately after `dump`.
- `stop()` then `dump(stopped.jfr)` while disk repository data is still available.
- Read both files and verify exactly **3 custom events**.

**Case 2 — Duration and destination:**

- Create a new recording with `duration=2s` and `setDestination(automatic.jfr)`.
- Emit **1 custom event** while the recording is running.
- Wait with a bounded deadline for the recording to finish automatically and transition to `CLOSED` once the destination is written.
- Verify the file is non-empty and contains exactly **1 event**.

Save **`JfrRetentionDemo.java`**:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.RecordingState;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrRetentionDemo {
    @Name("demo.RetentionEvent")
    @Label("Retention demo event")
    public static class RetentionEvent extends Event {
        @Label("Sequence")
        public int sequence;
    }

    private static void emit(int sequence) {
        RetentionEvent event = new RetentionEvent();
        event.sequence = sequence;
        event.commit();
    }

    private static long eventCount(Path path) throws Exception {
        List<RecordedEvent> all = RecordingFile.readAllEvents(path);
        return all.stream().filter(e ->
                e.getEventType().getName()
                        .equals("demo.RetentionEvent")).count();
    }

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Pass output directory");
        }
        Path dir = Path.of(args[0]);
        Files.createDirectories(dir);
        Path snapshot = dir.resolve("snapshot.jfr");
        Path stopped = dir.resolve("stopped.jfr");
        Path automatic = dir.resolve("automatic.jfr");

        try (Recording r = new Recording()) {
            r.setName("bounded-buffer");
            r.setToDisk(true);
            r.setMaxAge(Duration.ofSeconds(10));
            r.setMaxSize(32L * 1024 * 1024);
            r.enable(RetentionEvent.class)
                    .withThreshold(Duration.ZERO);

            check(r.isToDisk()
                    && r.getMaxAge()
                            .equals(Duration.ofSeconds(10))
                    && r.getMaxSize() == 32L * 1024 * 1024,
                    "Unexpected recording retention");

            r.start();
            for (int i = 1; i <= 3; i++) emit(i);

            r.dump(snapshot);
            check(r.getState() == RecordingState.RUNNING,
                    "Dump must not stop a running recording");
            check(Files.size(snapshot) > 0
                            && eventCount(snapshot) == 3,
                    "Snapshot event count mismatch");

            r.stop();
            r.dump(stopped);
            check(Files.size(stopped) > 0
                            && eventCount(stopped) == 3,
                    "Stopped recording event count mismatch");

            System.out.println("disk mode = " + r.isToDisk());
            System.out.println("retention limits = true");
            System.out.println("snapshot saved = true");
            System.out.println("snapshot event count = "
                    + eventCount(snapshot));
            System.out.println(
                    "dump keeps recording running = true");
            System.out.println("stopped file saved = true");
        }

        try (Recording r = new Recording()) {
            r.setName("automatic-stop");
            r.setToDisk(true);
            r.setDuration(Duration.ofSeconds(2));
            r.setDestination(automatic);
            r.enable(RetentionEvent.class)
                    .withThreshold(Duration.ZERO);

            r.start();
            emit(4);

            long deadline = System.nanoTime()
                    + Duration.ofSeconds(7).toNanos();
            while (r.getState() == RecordingState.RUNNING
                    && System.nanoTime() < deadline) {
                Thread.sleep(100);
            }

            check(r.getState() == RecordingState.CLOSED,
                    "Timed recording with destination must close");
            check(Files.size(automatic) > 0
                            && eventCount(automatic) == 1,
                    "Timed destination file mismatch");

            System.out.println("duration auto stop = true");
            System.out.println("destination saved = true");
            System.out.println("destination event count = "
                    + eventCount(automatic));
        }
        System.out.println("ALL CHECKS PASSED");
    }
}
```

**Compile and run on JDK 11 or later:**

```bash
javac --release 11 JfrRetentionDemo.java
java JfrRetentionDemo .
```

The trailing `.` is the **current output directory**. Run in a fresh writable test directory; the program creates `snapshot.jfr`, `stopped.jfr`, and `automatic.jfr` there. Avoid running directly inside a source repository if you do not want temporary files added; delete them after verification. If the JVM omits the `jdk.jfr` module or blocks JFR, use a JDK with JFR support.

**Output verified by actual compilation and execution:**

```text
disk mode = true
retention limits = true
snapshot saved = true
snapshot event count = 3
dump keeps recording running = true
stopped file saved = true
duration auto stop = true
destination saved = true
destination event count = 1
ALL CHECKS PASSED
```

### 10.1. Explanation of Checks

- `disk mode = true`: `setToDisk(true)` took effect per `isToDisk()`.
- `retention limits = true`: `getMaxAge() == 10s` and `getMaxSize() == 32 MiB` after configuration. **This only checks the configuration**, not that the repository was pushed past its limits.
- `snapshot saved = true`: `Files.size(snapshot) > 0` and `RecordingFile` reads events from the snapshot file.
- `snapshot event count = 3`: all three `RetentionEvent.commit()` calls appear in the snapshot, filtered by event type name.
- `dump keeps recording running = true`: right after `dump`, state remains `RUNNING`; a snapshot **is not a stop**.
- `stopped file saved = true`: `stop()` followed by `dump(stopped)` succeeds on an unclosed disk-based recording.
- `duration auto stop = true`: in Case 2, the recording with `setDuration(2s)` leaves `RUNNING` and transitions to `CLOSED` after writing its destination.
- `destination saved = true` and `destination event count = 1`: the auto-exported file exists and `RecordingFile` reads back the emitted event.
- `ALL CHECKS PASSED`: all assertions succeeded. In testing, `jfr summary snapshot.jfr` also confirmed `demo.RetentionEvent` with count **3**.

### 10.2. What Does This Test Not Prove?

- The demo **does not wait past 10 seconds** or generate over 32 MiB of events, so **it does not test actual eviction of old events**. `maxAge`/`maxSize` eviction behavior in theory is taken from the **official Javadoc**.
- Both `snapshot.jfr` and `stopped.jfr` may contain other **JDK events** emitted by the runtime. The program counts only the **custom event** by name; do not assume total file events equal 3.
- `.jfr` files include metadata and multiple event types, so **`Files.size()` does not equal 3 times a single event's size**.
- Execution timing and file sizes vary across machines/JDKs. The program prints boolean checks and custom counts, not byte sizes or absolute timestamps.
- For real workloads, choose duration/maxage/maxsize based on event volume, disk space, and analysis needs; do not copy 10s/32MiB as production defaults.

### 10.3. Inspecting Files with the JFR CLI

After running in the directory containing the three files:

```bash
jfr summary snapshot.jfr
jfr print --events demo.RetentionEvent snapshot.jfr
jfr summary automatic.jfr
```

When using `jfr print`, open only trusted files and note that stack traces, thread names, or application event fields may appear. `RecordingFile.readAllEvents` is convenient for **small files**; for large files, iterate event by event with `RecordingFile` to avoid loading everything onto the heap at once.

## 11. Relationship Between Retention, Event Settings, and Performance

**Duration and retention do not decide which event types are recorded.** The event list, sampling periods, stack traces, and thresholds reside in the **recording configuration**:

```java
Configuration config =
        Configuration.getConfiguration("default");
Recording recording = new Recording(config);
```

Or enable specific events as in the demo program:

```java
recording.enable(RetentionEvent.class)
        .withThreshold(Duration.ZERO);
```

These snippets require the appropriate imports inside a valid program.

If event settings are dense, carry large stack traces, or the app emits custom events continuously:

- The repository fills faster, causing **`maxSize`** to keep a shorter time window.
- Dump files grow and add disk I/O; shortening `duration` does not help if the event rate is extreme even over a short span.
- Memory-only buffers can overwrite or drop old events if dumps cannot keep up.
- Heavy profiling can impact latency and throughput; choose `default`/`profile` by goal and measure overhead.

A sound policy coordinates **event settings + duration + age + size + disk + dump timing**.

## 12. Configuration Patterns by Scenario

| Goal | Duration | Max Age | Max Size | Disk / File Saving |
| --- | --- | --- | --- | --- |
| Diagnose an error spanning a few minutes | Perhaps `2m`–`5m` | At least the window to retain if all data is needed | Large enough for data at event rate | `disk=true`; destination on stop |
| Long-term service observation, recent window only | Unlimited or very long | E.g., `15m` | E.g., `128m` | `disk=true`; dump periodically / on incident |
| Quick on-demand snapshot | Recording stays running | Keep last few minutes | Ensure enough data for analysis | `JFR.dump`; stop when no longer needed |
| Disk-I/O-constrained environment | Usually short | Max age does not manage RAM | Max size does not manage RAM | `disk=false`; dump while running, accept event loss risk |
| Retain incident records per compliance | Long enough to cover incident | Prevent eviction earlier than required | Avoid limits dropping mandatory data | Export file, access control, backup, and separate system retention |

**Numbers are examples**, not universal configs for every workload. If production events contain sensitive info or high volume, validate policies before recording. In particular, do not pick `disk=false` just to "avoid writing files." JFR may still need dumps to preserve data, and in memory-only mode history can vanish before you notice.

### 12.1. Should Both `duration` and `maxAge` Be Enabled Together?

Yes, if you intentionally want only the **trailing portion** of a long diagnostic session. For instance, a 1-hour duration with a 10-minute maxAge works when you only care about state right before the recording stops. But if a bug might occur **anytime within that hour**, a 10-minute retention window risks erasing evidence of an early failure.

### 12.2. Should `maxSize` Be Set Very Small?

Do not set it lower than the actual chunk size JFR uses. Per Java 11 launcher documentation, `maxsize` with `-XX:StartFlightRecording` must not be smaller than `maxchunksize`. Because storage uses chunks, an overly small size can cause configuration errors or fail retention expectations. Pick a large enough value, verify on your real runtime, and monitor disk usage.

### 12.3. Multiple Recordings in the Same JVM

JFR allows **multiple recordings** with separate configs and lifecycles. Do not sum the `maxSize` values of individual recordings and treat that as a guaranteed total JVM/OS quota: the repository can share data/chunks across recordings, and overhead, metadata, and dump files consume extra disk. **Monitoring actual disk usage and system limits** is an operational responsibility.

## 13. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Recording runs forever | `setDuration(null)` or duration unset | Set a duration to auto-stop, or call `stop()` manually |
| Recording stops but no file exists | Neither `setDestination` nor `dump` used | Set destination before stop or dump while data remains |
| Calling `dump` after `close()` | Recording data already released | Dump before closing; order `try-with-resources` properly |
| Thinking `dump()` stopped the recording | Dump only takes a snapshot | Check `Recording.getState()`, call `stop()` to end |
| Dump file has only the trailing window | `maxAge`/`maxSize` evicted old chunks | Raise limits or take snapshots earlier |
| Repository still grows despite duration | Recording hasn't ended or another recording is active | Check states, recording list, and disk usage |
| `.jfr` file larger than expected `maxSize` | `maxSize` governs chunk-based repository retention, not an exact dump quota | Check `Files.size()`, `jfr summary`, and disk limits |
| Old data missing even after raising `maxAge` | Chunks were already deleted earlier | Cannot recover via config change; dump/backup sooner |
| `getSize() == 0` in memory-only mode | API reports disk repository size only | Inspect snapshots with `RecordingFile`, not `getSize()` for memory |
| Expected event missing | Event disabled, high threshold, sampling, or too short a window | Check `Configuration`, `enable`, time window, and `jfr summary` |
| File cannot be written | Bad path, missing permissions, disk full, missing destination directory | Create directory, check path/permissions and `IOException` |
| `IllegalArgumentException` setting age/size | Negative `Duration` or negative `maxSize` | Use non-negative `Duration` and `maxSize >= 0` per API |
| `IllegalStateException` on restart | Recording already `STOPPED`/`CLOSED` | Create a new `Recording` |
| Using `Thread.sleep` to "schedule auto-stop" | Sleep only pauses an app thread | Use `setDuration`/`stop` for clear lifecycle control |
| `jcmd` script cannot attach | Missing permissions or OS/container attach policy | Verify PID, user, JDK tools, and attach policy |
| Using memory-only when full history is required | Buffers may overwrite old data | Set `disk=true` with sufficient retention |
| Writing files to an unprotected directory | JFR may contain sensitive operational data | Save in restricted directories; encrypt/expire per policy |
| Reading huge JFR files via `readAllEvents` causes OOM | Method loads all events into a `List` | Stream events sequentially with `RecordingFile` |

## 14. Data Safety and Operational Policy

JFR can store sensitive data such as **class/method names, call stacks, file paths, thread names, runtime info, hostnames, or application-populated event fields**. Therefore:

1. **Use secure output directories:** pick paths outside public web directories with read/write restricted to operational users.
2. **Never put credentials/secrets in custom events:** keep tokens, passwords, PII, and raw payloads out of JFR fields; redact at the event source if needed.
3. **Design retention outside the repository:** clean/rotate/archive dumped `.jfr` files, since `maxAge` does not auto-delete them.
4. **Bound storage at the OS/container level:** JFR `maxSize` does not replace filesystem quotas, disk usage alerts, or volume retention.
5. **Protect file transfer channels:** when uploading `.jfr` files to diagnostic systems, use authenticated/encrypted channels and restrict sharing.
6. **Test under real load:** event generation rates and chunk sizes vary with workload/JDK/settings; observe actual disk consumption.
7. **Never rely solely on `dumponexit`:** crashes, forced kills, or power loss can prevent writing; periodic snapshots reduce history loss.
8. **Maintain JDK compatibility:** use Java 11+ `jdk.jfr` APIs, verify `jcmd`/`jfr` on the deployed JDK, and keep security updates current.

## 15. Self-Check Questions

**1.** Does `setDuration(Duration.ofMinutes(5))` mean "keep only the last 5 minutes"?  
**Answer:** No. It makes the recording run for **5 minutes** and then stop. Repository retention is controlled by `maxAge`/`maxSize`.

**2.** Does `setMaxAge(Duration.ofMinutes(10))` automatically stop a recording after 10 minutes?  
**Answer:** No. It primarily limits **the age of data retained in the disk repository**; the recording can keep running.

**3.** Does `setMaxSize(64L * 1024 * 1024)` guarantee every dump file is strictly under 64 MiB?  
**Answer:** No. Retention operates by **chunks**; exported files and total system usage are not strictly capped at that exact byte count.

**4.** How do you set unlimited age and size in the Java API?  
**Answer:** `setMaxAge(null)` and `setMaxSize(0)`. However, monitor disk usage if a disk recording runs long-term.

**5.** With `setToDisk(false)`, do `maxAge` and `maxSize` manage memory buffers?  
**Answer:** Not via the disk repository mechanism. `getSize()` returns `0` and retention depends on bounded memory buffers.

**6.** Does `dump(snapshot)` stop a `RUNNING` recording?  
**Answer:** No. The demo proves the state remains `RUNNING` after taking a snapshot.

**7.** Does `stop()` without a destination guarantee a `.jfr` file was created?  
**Answer:** No. Call `dump(Path)` while data remains or set `setDestination(Path)` before stopping.

**8.** Why does a recording with `setDuration(2s)` and `setDestination(path)` become `CLOSED` after expiring?  
**Answer:** Duration triggers auto-stop; destination causes JFR to export the file and automatically close once copying succeeds.

**9.** If JFR uses a disk repository and `getSize()` is `0` right after starting, does that guarantee no events occurred?  
**Answer:** No. Size updates when buffers flush; inspect the dump file and actual events rather than relying solely on `getSize()`.

**10.** Why can a snapshot have 3 custom events while `jfr summary` shows more than 3 total events?  
**Answer:** JFR/JDK can emit other events as well. The demo filters specifically for `demo.RetentionEvent`.

**11.** Which `jcmd` command takes a snapshot of a running recording?  
**Answer:** `jcmd PID JFR.dump name=rolling filename=rolling-snapshot.jfr`; use `JFR.stop` only when stopping collection.

**12.** If `maxAge` is 15 minutes, `duration` is 1 hour, and `maxSize` is very small, will the final data definitely cover 15 minutes?  
**Answer:** No. The size cap can evict data much sooner depending on event rate and chunk size.

## 16. Summary

```text
setDuration(Duration)    = how long the recording runs before auto-stopping
setMaxAge(Duration)      = maximum age of data retained in the disk repository
setMaxSize(long bytes)   = retained data capacity in the disk repository
setToDisk(true/false)    = disk repository vs. memory-only buffers

dump(Path)               = export snapshot; does not auto-stop
stop()                   = stop recording
setDestination(Path)     = file written when the recording stops
close()                  = release data/resources of the recording
getSize()                = repository size, NOT dump file size
```

For a long-term recording with rolling history, combine **`disk=true`**, **`maxAge`**, **`maxSize`**, and snapshots as needed. For short measurement reports, use **`duration` + `destination`** or explicit **`stop` + `dump`**. Always verify **the file was actually written and contains the needed events**, and protect `.jfr` files under your application's security and retention policies.

### Current Official Resources

- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328)
- [Java SE 11 — `jdk.jfr.Recording`: `setDuration`, `setMaxAge`, `setMaxSize`, `setToDisk`, `dump`, `setDestination`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Recording.html)
- [Java SE 11 — `jdk.jfr.RecordingState`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/RecordingState.html)
- [Java SE 11 — `jdk.jfr.Configuration`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Configuration.html)
- [Java SE 11 — `jdk.jfr.Event`, custom events](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/Event.html)
- [Java SE 11 — `jdk.jfr.consumer.RecordingFile`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html)
- [Java SE 11 — `java` launcher: `-XX:StartFlightRecording`, `maxage`/`maxsize`/`duration`/`disk`](https://docs.oracle.com/en/java/javase/11/tools/java.html)
- [Java SE 11 — `jcmd`: `JFR.start`, `JFR.dump`, `JFR.stop`](https://docs.oracle.com/en/java/javase/11/tools/jcmd.html)
- [Java SE 25 — Current `jdk.jfr.Recording` API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html)
