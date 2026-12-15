# Recording, Repository, and Disk Data Chunks in Java Flight Recorder (JFR)

## 1. The Big Picture

**Java Flight Recorder (JFR)** is a system for recording performance diagnostic events and JVM behavior with relatively low collection overhead. A **recording** is a recording session with configuration, start/end times, and a retention policy. A **repository** is the location JFR uses to temporarily store data on disk. Data in the repository is organized into **chunks** (blocks of data), rather than being written by default straight into a single user-named `.jfr` file.

Three concepts that are easily confused:

- **Recording:** the logical scope of collection; can enable/disable events, limit history, choose disk vs. memory-buffer-only storage, stop, and export data.
- **Repository:** a **temporary** storage area managed by JFR during disk-backed collection. Do not treat it as a long-term archive directory, and never manually delete files currently in use by the JVM.
- **Chunk:** JFR's unit of data on disk, containing the information JFR tools need to parse and analyze it. An exported `.jfr` recording file may consist of multiple chunks concatenated in chronological order.

Conceptual flow:

~~~text
Application/JVM produces JFR events
                 |
                 v
           JFR buffers
      (thread/global buffers)
                 |
          +------+------+
          |             |
    disk=true       disk=false
          |             |
          v             v
 Temporary repository   Data in memory
   holding chunks          buffers
          |             |
          +------+------+
                 |
          When dumped/exported
                 |
                 v
       .jfr recording file
                 |
                 v
     jfr summary/print, JMC
~~~

This is a learning model, not a guarantee that every event is synchronously written straight to a file at the moment it occurs: buffers, flush operations, and chunk rotation affect when data appears on disk. **`disk=false` does not mean JFR is inactive**; in that mode, available history is bounded by memory buffers.

**Currency:** JFR is part of modern OpenJDK/JDK; `jdk.jfr.Recording` and the `jcmd` and `jfr` tools are stably used from Java 17 onward. This lesson covers only currently applicable APIs and operations, without relying on commercial unlock flags from older JDK/JFR versions.

## 2. What is a Recording in the Java API?

The `jdk.jfr.Recording` class provides the API to configure and manage a recording session. You can create a recording from a predefined configuration:

~~~java
import jdk.jfr.Configuration;
import jdk.jfr.Recording;

Recording recording =
        new Recording(Configuration.getConfiguration("default"));
~~~

This is an **illustrative snippet** placed inside a method that declares or handles the exceptions thrown by the API. The `default` configuration suits normal continuous observation; `profile` may enable more data types for deep analysis, but requires considering overhead and data volume.

A typical lifecycle:

~~~text
NEW --start()--> RUNNING --stop()--> STOPPED --close()--> CLOSED
                       |                  |
                       +------dump()------+
                              (export .jfr)
~~~

- **`NEW`:** the recording is created and can be configured.
- **`RUNNING`:** collects data according to the recording's event settings.
- **`STOPPED`:** stops recording new events; retained data can still be exported if the recording has not been closed.
- **`CLOSED`:** releases data and resources associated with the recording. After closing, that object can no longer be used to dump.
- **`DELAYED`:** a state that can occur when using `scheduleStart(Duration)`; not every application needs it.

**Distinguishing `stop()`, `dump(Path)`, and `close()`:**

1. `stop()` stops the recording; a stopped recording **cannot be restarted**. If a destination was set via `setDestination(Path)`, data is written to the destination and the recording is closed per the API contract.
2. `dump(Path)` writes available data to a `.jfr` file; the recording must have been started, though **not necessarily stopped**. This is how you take a snapshot while still recording.
3. `close()` releases data associated with the recording. Do not call `close()` before dumping data you need to keep.
4. `setDestination(Path)` sets the **export target file on stop**, which is **different** from the temporary repository directory. Do not assume setting a destination redirects all chunk writing there.

If you only call `stop()` without setting a destination or calling `dump()`, **do not expect a `.jfr` file with your desired name to appear automatically**. Writing recording data to the temporary repository does not replace exporting the recording.

## 3. What is the Disk Repository For?

The repository is where the JVM/JFR manages temporary files holding flushed data during disk-backed collection. The default location is typically based on the **system temporary directory**; a different location can be configured at JVM startup using a JDK-supported option.

Key points:

- The repository is not always a directory holding a single `.jfr` file corresponding one-to-one with a recording.
- Temporary/chunk files managed by JFR may have naming, subdirectories, and lifecycles that depend on the JDK version, JVM state, and configuration. **Do not write application code that depends on internal repository filenames.**
- Concurrent recordings may share the JVM's common collection infrastructure; do not assume each recording exclusively owns a separate chunk system or that copying a single temporary file yields that recording's exact data.
- The repository may contain data currently in use. **Do not manually delete, modify, compress, rename, or move chunks of a running JVM.**
- When you need a file for analysis/sharing, export it with `Recording.dump(...)` or `jcmd ... JFR.dump`. A dumped `.jfr` file is a separate artifact from temporary operational files.

### Choosing the repository directory

Illustrative example of configuring at application startup (on a system where `/var/tmp/jfr-repository` already exists and is writable):

~~~bash
java -XX:FlightRecorderOptions=repository=/var/tmp/jfr-repository -XX:StartFlightRecording=name=service,disk=true,settings=default,maxage=1h,maxsize=128m -jar my-app.jar
~~~

This command is a **deployment template**, not runnable without `my-app.jar` and the corresponding directory. Notable parameters:

- `-XX:FlightRecorderOptions=repository=...`: specifies the **temporary storage location** for the repository.
- `-XX:StartFlightRecording=...`: instructs the JVM to start a recording at launch.
- `disk=true`: allows writing data to the disk repository while the recording runs.
- `maxage=1h` and `maxsize=128m`: bound the retained history and data size instead of letting a long-running recording grow without limit.
- `settings=default`: uses the default event collection configuration.

The path above is only a POSIX/Linux example. In container environments, choose an appropriate volume and disk/quota policy. Do not place the repository in a directory where the OS aggressively cleans temporary files while the application is running.

### How does the repository differ from the destination?

| Criterion | JFR repository | Dump/destination `.jfr` |
|---|---|---|
| Purpose | Temporarily stores chunks when a recording uses disk | Output for analysis, archival, or handoff |
| Management | JVM/JFR | Application or operator owns the output file |
| When created | During collection/flushing | On dump, on recording stop with destination, or on dump-on-exit policy |
| Lifetime | Depends on JVM, recordings, retention, cleanup | Follows the application's artifact retention policy |
| Read directly? | Only for special recovery tasks when chunk state is well understood | Yes: use `jfr`, JDK Mission Control, or the JFR consumer API |
| Same file? | **No** | **No** |

A recording can use the repository over a long period and produce multiple dumps without stopping the recording.

## 4. What is a Chunk and Why Does JFR Split Data?

JFR does not necessarily keep every event in a single giant open file. Data on disk is divided into **chunks**:

- Each chunk contains the information JFR tools need to read and analyze it; chunks store event data, metadata, and structures for decoding.
- Chunks are finalized/rotated as recording progresses; size and rotation frequency depend on workload and JVM configuration.
- An exported `.jfr` recording file may contain **multiple chunks**, not just one.
- Events are not necessarily ordered line-by-line in strict chronological order: analysis tools use timestamps to reconstruct timelines; collection originates from multiple threads and buffers.

**Do not guess chunk size from dump size.** JFR has a `maxchunksize` option at the Flight Recorder configuration level; defaults and detailed limits depend on the JDK. For example, some JDK 17 documentation describes a default of around **12 MB** for `maxchunksize`, but this is **not a guarantee** that every chunk will be exactly 12 MB or that every dump file will be a multiple of 12 MB.

### Why is chunking useful?

1. **Retention management:** when a recording exceeds a size threshold, JFR can discard older chunks to make room for new data.
2. **Bounding data processed at once:** tools can work on individual blocks of data.
3. **Crash recovery:** completed chunks may still be available after a JVM crash, even though the very latest buffered data might not have been written to disk.
4. **Separating temporary storage from file export:** JFR can manage chunks in the repository and build a dump without requiring users to concatenate files manually.

Think of a chunk as a **JFR storage unit**, not a text log file with one event per line. Do not use `cat` or a text editor to inspect binary chunk contents.

## 5. `disk=true` vs. `disk=false`

JFR offers two storage modes with different operational implications:

| Property | `disk=true` | `disk=false` |
|---|---|---|
| Where data is kept | Buffers and disk repository | Bounded by in-memory buffers |
| Long history retention | Better suited when retention is configured | Limited by buffers; older data may be overwritten |
| I/O cost | Involves disk writes | Avoids frequent recording writes to the disk repository |
| Exporting data when needed | Can dump retained data | Can dump data still available in buffers; history may be short |
| `Recording.getStream(...)` | Can create a stream over retained time ranges | API returns `null` if the recording does not use disk |
| Use cases | Continuous recording, diagnostics needing history | Short-term observation / ring buffer when avoiding frequent disk writes |

On `jdk.jfr.Recording`:

~~~java
recording.setToDisk(true);
boolean usingDisk = recording.isToDisk();
~~~

This is an illustrative snippet with an already initialized `Recording recording` object. Per the Java 17 API, unless configured otherwise, a recording **uses disk by default** (`isToDisk()` returns `true`). Still, configure it explicitly so reviewers clearly see the history-retention intent.

**Important:** `disk=false` does not mean "keep all events in RAM infinitely." Buffers are bounded; as new data arrives, older history may disappear. Nor does `disk=true` guarantee zero event loss under all conditions: high load, buffer limits, disk full, or slow I/O can cause missing data.

## 6. Retention Limits: `maxAge`, `maxSize`, and Chunk Rotation

A long-running recording with `disk=true` needs a retention policy. Two main settings:

~~~java
recording.setMaxAge(java.time.Duration.ofMinutes(30));
recording.setMaxSize(128L * 1024 * 1024);
~~~

This Java snippet assumes a `Recording recording` variable:

- `setMaxAge(Duration)` limits the **time span of history** retained in the disk repository for the recording.
- `setMaxSize(long)` limits the **bytes of data** retained in the repository for the recording.
- When limits are exceeded, JFR can discard the **oldest chunks**, rather than deleting random individual events.
- Without age or size limits, disk history can **grow unboundedly from a configuration standpoint** until it hits environment limits or causes operational issues.
- Retention operates at the chunk level; age/size limits should not be assumed to enforce "strict byte-exact and millisecond-exact boundaries at every instant."
- These limits govern history **currently held by the recording**, not an automatic expiration mechanism for `.jfr` files already dumped into a user archive directory.

### Two similarly named parameters with different roles

- **Recording's `maxsize`:** total amount of data the recording aims to retain (subject to retention mechanics).
- **Flight Recorder's `maxchunksize`:** configured maximum size for each individual chunk in the recording infrastructure.

Do not use `maxsize` to infer the size of a single chunk, or use `maxchunksize` as the total capacity limit of the entire repository.

Operational strategy example: keep the **last 1 hour** with a **128 MB** budget for a continuous recording. When an incident occurs, dump the retained data for analysis. If the process generates events at a very high rate, both age and size boundaries will affect how much actual history can be recovered.

## 7. Runnable Java 17+: Disk Recording, Dump, and Read-Back

The following example creates **three explicitly enabled custom JFR events**, records in disk mode, exports to `jfr-pulse-demo.jfr`, and uses `jdk.jfr.consumer.RecordingFile` to read back and count the recorded events.

Run in a fresh, writable directory with a JDK that supports JFR. Create **`JfrDiskRepositoryDemo.java`**:

~~~java
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordingFile;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

public class JfrDiskRepositoryDemo {
    @Name("demo.Pulse")
    @Label("Pulse")
    static class Pulse extends Event {
        @Label("Sequence")
        int sequence;
    }

    public static void main(String[] args) throws Exception {
        Path file = Path.of("jfr-pulse-demo.jfr");

        try (Recording recording = new Recording()) {
            recording.setName("jfr-pulse-demo");
            recording.setToDisk(true);
            recording.setMaxAge(Duration.ofMinutes(10));
            recording.setMaxSize(64L * 1024 * 1024);
            recording.enable(Pulse.class)
                    .withThreshold(Duration.ZERO)
                    .withoutStackTrace();

            recording.start();
            for (int i = 1; i <= 3; i++) {
                Pulse pulse = new Pulse();
                pulse.sequence = i;
                pulse.commit();
            }
            recording.stop();
            recording.dump(file);

            long pulseCount = RecordingFile.readAllEvents(file).stream()
                    .filter(event -> event.getEventType().getName()
                            .equals("demo.Pulse"))
                    .count();

            System.out.println("toDisk=" + recording.isToDisk());
            System.out.println("events=" + pulseCount);
            System.out.println("file=" + file.getFileName());
            System.out.println("bytesPositive=" + (Files.size(file) > 0));
        }
    }
}
~~~

Compile and run (tested with a compiler supporting `--release 17`):

~~~bash
javac --release 17 JfrDiskRepositoryDemo.java
java JfrDiskRepositoryDemo
~~~

**Standard output of the program:**

~~~text
toDisk=true
events=3
file=jfr-pulse-demo.jfr
bytesPositive=true
~~~

**Explanation:**

1. `Recording` is created from the `jdk.jfr` API. `setToDisk(true)` indicates the recording uses a disk repository.
2. `setMaxAge` and `setMaxSize` cap the historical data retained in the repository.
3. `enable(Pulse.class).withThreshold(Duration.ZERO)` enables the custom event with no positive duration threshold; three `commit()` calls create three `demo.Pulse` events.
4. `stop()` stops collection. `dump(file)` afterward exports the data into a **program-named `.jfr` file**, independent of the internal repository path.
5. `RecordingFile.readAllEvents(file)` reads the dumped file and filters specifically for events named `demo.Pulse`. In this example, there are exactly three such events.
6. `Files.size(file) > 0` verifies the file contains written data; however, exact file size, chunk count, metadata, and background JVM events **are not fixed**, so the program prints only a stable boolean.
7. `try-with-resources` calls `close()` when exiting the block. The dumped file remains in the working directory because it is an exported artifact, not a repository resource of `Recording`.

This example was compiled with `--release 17` and ran successfully on a modern JDK with JFR; real-world results still depend on write permissions and JVM JFR support.

### Inspecting the file after running

~~~bash
jfr summary jfr-pulse-demo.jfr
jfr print --events demo.Pulse jfr-pulse-demo.jfr
~~~

These two commands use the **`jfr` tool bundled with the JDK**, run outside the program. `jfr summary` displays summary details such as chunk count and event counts by type; `jfr print` filters `demo.Pulse` events. **No fixed output is shown for these two commands** because timestamps, recording duration, metadata, and any additional events vary across runs.

## 8. Using `jcmd` with a Running JVM

Modifying application code to use `jdk.jfr.Recording` is not always possible. The `jcmd` tool allows managing JFR on a running JVM process (when attach is possible and permissions allow).

### Starting and taking a dump without stopping the recording

First identify the Java PID:

~~~bash
jcmd -l
~~~

Replace `<PID>` below with the actual PID:

~~~bash
jcmd <PID> JFR.start name=service-diagnostics settings=default disk=true maxage=1h maxsize=128m
jcmd <PID> JFR.check
jcmd <PID> JFR.dump name=service-diagnostics filename=/var/tmp/service-diagnostics.jfr
jcmd <PID> JFR.stop name=service-diagnostics
~~~

This is an **illustrative command sequence for an already running JVM**, not a standalone program. The file `/var/tmp/service-diagnostics.jfr` is the **recording export destination**, not the repository. You must have write permissions to that directory.

Meaning of each command:

1. `JFR.start` creates a recording named `service-diagnostics`, enabling disk storage and bounding history.
2. `JFR.check` displays information about active recordings.
3. `JFR.dump` exports retained data to a file **without necessarily stopping** the recording. Thus it can capture a snapshot while the application continues serving traffic.
4. `JFR.stop` stops the recording; afterward, that recording collects no further events.

Run `jcmd <PID> help JFR.start` and `jcmd <PID> help JFR.dump` to check the exact syntax supported by the target JVM. Attach capability and option names may vary across environments/JDK vendors.

### When should you dump without stopping?

If diagnosing an intermittent error and wanting to save evidence **at the moment of the incident**, you can use `JFR.dump` to export a file and keep recording. However, old history already evicted by `maxage`/`maxsize` **cannot be recovered** by dumping late.

## 9. Running Multiple Recordings Simultaneously

A JVM can have multiple active recordings at once, with different names, durations, and event settings. Logically, each recording describes the data the user wants to keep. In implementation, JFR uses shared internal collection and data management infrastructure inside the JVM.

This leads to several principles:

- Do not assume each `Recording` maps to **its own file-writing thread** or **its own chunk file** in the repository.
- Do not count files in the repository and infer that it equals the **number of recordings**.
- To retrieve data for a specific interval/session, use `dump`/APIs on that specific recording rather than copying a random file from the repository.
- Account for cumulative overhead when enabling many event settings simultaneously; adding another recording does not exempt JFR from collecting additional event types.

Example scenario: a continuous `baseline` recording retaining 1 hour with `settings=default`, alongside a short `investigation` recording using `settings=profile` for diagnostics. When dumping, specify the exact **recording name** and a clear artifact storage policy.

## 10. Recovery After a JVM Crash: Completed Chunks and `jfr assemble`

If the JVM exits abnormally before a dump is taken, the repository may still hold **completed chunks**. The `jfr assemble` tool is designed to combine valid chunks chronologically into a `.jfr` file for post-crash recovery.

Syntax:

~~~bash
jfr assemble /path/to/repository /path/to/recovered.jfr
~~~

This is a syntax example; replace both paths with where chunks reside and where you want to write the output file. Per the `jfr` manual, **incomplete chunks**, such as files ending in `.part`, **are excluded from the assembled output**.

**Limits of recovery:**

- Only chunks that still exist, have been written to disk, and are sufficiently valid can be recovered.
- Data still in memory buffers when the JVM crashed or lost power is **not guaranteed** to be present in the repository.
- `jfr assemble` cannot repair every corrupted chunk, nor can it recreate data already evicted by retention.
- If the repository resides in a temporary directory wiped upon restart, recoverable chunks may vanish.
- Work on a **copy** of recovered data when appropriate; never modify or delete the repository of a still-running JVM.

After assembling, run:

~~~bash
jfr summary /path/to/recovered.jfr
jfr print /path/to/recovered.jfr
~~~

If you need to inspect the multi-chunk structure of a complete dump file, `jfr disassemble` can **split a recording file into chunk files** for inspection or special processing:

~~~bash
jfr disassemble --output /path/to/chunks /path/to/recording.jfr
~~~

This option is unnecessary for normal event reading; `jfr summary`, `jfr print`, or JDK Mission Control are usually more convenient. Do not view disassembling and reassembling as a way to improve quality or recover lost events.

## 11. Safe Operations: Disk Space, Retention, Permissions, and Sensitive Data

### 11.1. Budget storage before running continuously

An unbounded retention configuration in the repository can put pressure on disk space. Consider:

- `maxage` and `maxsize` limits for the recording.
- Actual event throughput, detail level of event settings, and how long the recording stays active.
- Ensuring the storage volume has enough space, write permissions, and is not unexpectedly purged by temp cleanup policies.
- A strategy for moving **dump files** to long-term storage and deleting artifacts under their own lifecycle.
- The difference between bytes in the temporary repository and bytes in exported `.jfr` files.

**Do not treat `maxsize` as an absolute total limit across every file on the system**: one JVM can have multiple recordings, and dump files and the repository are two distinct types of data.

### 11.2. Events can be lost under pressure

Because JFR collects via buffers and writes asynchronously using its own mechanisms, never promise that "setting `disk=true` guarantees every event survives on disk." Situations such as disk full, slow I/O, JVM crashes, and buffer limits can lead to missing data. When investigating incidents, check JVM logs/warnings and the time range actually covered in the recording.

### 11.3. Securing recording files

A JFR file can contain significant operational details: class/method names, thread names, stack traces, allocation profiles, I/O details, and application custom events. **Do not place passwords, tokens, customer data, or sensitive payloads into custom events without a clear need and explicit safeguards.**

- Restrict permissions on the repository directory and dump destinations.
- Use paths with appropriate backup and retention policies.
- Never automatically publish dumps to public monitoring systems or chat channels.
- When transferring files for incident support, consider filtering or reviewing sensitive data before sharing.
- Do not run multiple very detailed `profile` recordings without evaluating cost and diagnostic need.

## 12. Comparing Commands and APIs in One Table

| Task | API / tool | Key point to remember |
|---|---|---|
| Create a recording session in code | `new Recording(...)` | Does not start until `start()` is called |
| Write via repository | `recording.setToDisk(true)` | Data is managed in a temporary repository |
| Use memory buffers only | `recording.setToDisk(false)` | History may be short due to buffer limits |
| Limit history | `setMaxAge(...)`, `setMaxSize(...)` | May delete old chunks; does not delete exported dump files |
| Stop collection | `recording.stop()` | A stopped recording cannot be restarted |
| Export while running or after stop | `recording.dump(path)` | Creates a `.jfr` file from available data |
| Auto-export on stop | `recording.setDestination(path)` | Distinct from repository path; closes automatically after successful export |
| Release resources | `recording.close()` | Cannot use a closed recording to dump |
| Inspect running sessions | `jcmd PID JFR.check` | Better than manually inspecting the repository |
| Take a dump externally | `jcmd PID JFR.dump ...` | Can dump without stopping the recording |
| View file summary | `jfr summary file.jfr` | Event/chunk counts depend on actual captured data |
| View events | `jfr print file.jfr` | Supports filtering events |
| Rescue completed chunks after crash | `jfr assemble repository output.jfr` | Excludes incomplete `.part` files |

## 13. Common Misconceptions and Corrections

**Misconception 1 — "`disk=true` immediately creates `service.jfr` in the repository."**  
False. The repository is a JFR-managed temporary area. If you need a specifically named file for analysis, call `dump` or configure `destination/filename` properly. Do not infer export paths from the repository.

**Misconception 2 — "`stop()` guarantees a dump file already exists."**  
Not by default. Without a configured destination or explicit `dump`, data may only remain managed internally until closed.

**Misconception 3 — "Each recording is one chunk."**  
False. A recording can have multiple chunks; the count depends on data volume, duration, and configuration.

**Misconception 4 — "`maxsize` is the maximum size of each chunk."**  
False. `maxsize` bounds retained data for the recording; `maxchunksize` controls chunk size at the JFR configuration level.

**Misconception 5 — "Because `disk=true`, every event is immediately durable even on power loss."**  
No. Buffering and flushing introduce lag; data not yet flushed to disk or inside incomplete chunks may not be recoverable.

**Misconception 6 — "`.part` files can just be assembled with `jfr assemble` too."**  
No. According to tool documentation, incomplete chunks with the `.part` suffix are excluded from the assembled file. Accept that the final trailing data segment may be lost.

**Misconception 7 — "Chunks can be deleted while a recording is running if the folder gets full."**  
Do not do this. Doing so can corrupt JFR data actively used by the JVM. Set retention upfront, inspect event collection volume, adjust storage capacity, and follow supported operational procedures.

**Misconception 8 — "`close()` also deletes the `.jfr` file created by `dump()`."**  
False. `close()` releases data associated with the recording; an already created dump file is a separate artifact that the application or operator must manage.

**Misconception 9 — "With `disk=false`, data cannot be exported."**  
Inaccurate. Available data in memory buffers can still be exported with an appropriate dump operation, though older data may have been overwritten; `getStream(...)` for a non-disk recording returns `null` per the API contract.

**Misconception 10 — "Counting files in the repository tells you how many recordings are running."**  
False. Use `JFR.check` or status APIs instead of inferring from internal files.

## 14. Self-Check Exercises

**Question 1.** An app has a `disk=true` recording and you see several temporary files in the repository. Which file should you send a colleague for analysis?

**Answer:** Export a `.jfr` file using `Recording.dump(path)` or `JFR.dump filename=...`. Do not pick a live chunk and treat it as the entire recording.

**Question 2.** What do `maxage=30m` and `maxsize=64m` govern?

**Answer:** They control the history and amount of data **retained in the disk repository** for the recording; older data may be evicted per chunk. They do not set individual chunk size and do not automatically delete already dumped files.

**Question 3.** After `recording.stop()`, can you call `recording.start()` again?

**Answer:** No. A stopped recording cannot be restarted; you must create a new recording. If it has not been closed and data remains available, you can still dump a stopped recording.

**Question 4.** Why can't we guarantee that data emitted right before a crash is in the repository?

**Answer:** Events may still reside in buffers or incomplete chunks; flushing is not a synchronous per-event disk commit guarantee. Only existing, valid chunks have a chance of recovery.

**Question 5.** Do `setDestination(path)` and `-XX:FlightRecorderOptions=repository=path` do the same thing?

**Answer:** No. Destination is the **target output file when exporting/stopping the recording**; repository is the **temporary storage directory** while a disk-backed recording runs.

**Question 6.** If `disk=false`, what does `Recording.getStream(...)` return?

**Answer:** According to the Java 17 API, `getStream(...)` returns `null` if the recording is not written to disk. This differs from `dump(...)`, which can export data still available in memory buffers.

**Question 7.** After successfully calling `dump(...)`, can you run `jfr summary` on the new file?

**Answer:** Yes, that reads a `.jfr` file. Chunk count, timestamps, event types, and counts in the summary depend on the actually collected data.

**Question 8.** What is the risk of a recording running for many hours without `maxAge` and `maxSize`?

**Answer:** Data size in the repository can grow continuously without recording-configured retention bounds. You must budget disk space and set an appropriate retention policy.

## 15. Checklist for Deploying Long-Running JFR Collection

1. **Define the goal:** do you want continuous history or an incident snapshot?
2. **Choose settings:** `default` for continuous observation; `profile` for targeted investigations.
3. **Choose storage mode:** `disk=true` when repository history is needed; `disk=false` when short in-memory buffering is acceptable.
4. **Set retention:** `maxage` and `maxsize` aligned with diagnostic needs, while monitoring actual disk usage.
5. **Choose repository:** a path with sufficient space, write permissions, and no temp-cleanup deleting active JVM files.
6. **Separate dump paths:** pick an independent location for `.jfr` files with a clear artifact lifecycle.
7. **Verify the recording:** use `JFR.check` or `Recording.getState()`; do not rely on file counts in the repository.
8. **Test live dumping:** verify the system can extract data during an incident without stopping the JVM.
9. **Inspect dumped files:** `jfr summary`, `jfr print`, or JDK Mission Control.
10. **Plan crash recovery:** know the repository path, recover only from valid chunks, and accept possible loss of trailing data right before a crash.
11. **Protect data:** restrict file permissions and avoid embedding sensitive information in custom events.
12. **Document limits:** never promise zero event loss or fixed chunk sizes in every scenario.

## Official References

- [Java SE 17 API — jdk.jfr.Recording](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Recording.html): `start`, `stop`, `dump`, `close`, `setToDisk`, `setMaxAge`, `setMaxSize`, `setDestination`, and `getStream`.
- [Java SE 17 API — jdk.jfr.consumer.RecordingFile](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading events from `.jfr` files.
- [JDK 17 Tool Guide — jcmd](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html): `JFR.start`, `JFR.check`, `JFR.dump`, `JFR.stop`.
- [JDK 17 Tool Guide — jfr](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jfr.html): `summary`, `print`, `assemble`, `disassemble`.
- [dev.java — Configuring JDK Flight Recorder](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/): `disk`, `maxage`, `maxsize`, `maxchunksize`, and `repository`.
- [Oracle Java SE 17 — Flight Recorder API Programmer's Guide](https://docs.oracle.com/en/java/javase/17/jfapi/flight-recorder-api-programmers-guide.pdf): configuration, API usage, and collection model.

**Summary:** **A recording is a logical recording session; a repository is a JVM-managed temporary area; a chunk is the on-disk data unit; a `.jfr` file is an exported artifact for analysis.** Do not conflate them. To use JFR reliably in incident investigations, configure disk/retention sensibly, capture dumps via official APIs/tools, and treat chunk assembly as a special post-crash recovery measure.