# Aggregating Metrics from a JFR Repository or File

## 1. Comprehensive Hands-On Problem Statement

**Java Flight Recorder (JFR)** records structured events about the JVM and the application: garbage collection, CPU load, threads, I/O, allocations, exceptions, lock contention, and developer-defined business events.

Suppose you want to compile a summary report answering:

- How many requests were recorded during the observation window?
- How many succeeded or failed, and what is the error rate?
- What is the total bytes processed and the average per request?
- Which endpoint appeared most frequently?
- How many GC events occurred, what was the total GC pause duration, and what is the duration distribution?
- Did the metrics come from a **completed `.jfr` file** or a **repository actively producing chunks**?
- When does a statistic of 0 genuinely mean "no activity", and when might it mean "event not enabled/not flushed/sampled out"?

In this lesson, the term **repository** primarily refers to a **JFR disk repository**: where the JVM stores **recording chunks** for JFR. It **differs from a Git/source-code repository**. A source-code repository might contain an attached `.jfr` file, but a source directory does not automatically become a JFR repository.

Goal: build a Java tool with **the same aggregation logic** usable on:
1. A collected **`recording.jfr` file** (offline analysis).
2. The **current JVM's repository** (near-real-time event consumption).
3. **A repository specified by `Path`** (monitoring a trusted disk repository).

This lesson provides a **runnable Java 17+ program**, verified exact stdout for a sample event set, and guidance for scaling to production metrics. The Special Note requires using only still-applicable knowledge: the lesson uses **`jdk.jfr.consumer.EventStream`**, `Recording`, `RecordedEvent`, `RecordingFile`, and the current `jfr` CLI; it avoids obsolete JVM flags or legacy JFR tools.

## 2. Why Is Java 14 an Important Milestone?

**JEP 349 – JFR Event Streaming**, released in **Java 14**, introduced the ability to **consume JFR events as the JVM writes them**, rather than only collecting a recording file and opening it in an analysis tool after the application exits.

Two data paths:

~~~text
                      Java application / JVM
                               |
                      JFR events are committed
                               |
               +---------------+----------------+
               |                                |
       JFR disk repository                 Recording / dump
       (chunks change over time)           creates a .jfr file
               |                                |
               v                                v
   EventStream.openRepository()       EventStream.openFile(path)
   EventStream.openRepository(path)    or RecordingFile(path)
               |                                |
               +---------------+----------------+
                               |
                        RecordedEvent
                               |
                 filter, count, sum, group, measure
                               |
                       Report / metrics
~~~

### 2.1. Concepts not to conflate

| Concept | Nature | How to access |
| --- | --- | --- |
| **JFR disk repository** | Storage area for JFR chunks during recording/streaming | `EventStream.openRepository()` or `openRepository(Path)` |
| **`recording.jfr`** | A JFR file for offline reading; may hold multiple chunks | `EventStream.openFile(Path)`, `RecordingFile`, `jfr` CLI |
| **Live recording** | A `Recording` actively capturing events; can write to disk | `Recording` API, `RecordingStream`, `jcmd` |
| **Java source repository** | Git/SVN/directory holding source code | Version control tools; not a JFR API |
| **JDK Mission Control (JMC)** | Visual desktop tool for analyzing JFR | Open a recording and inspect charts/statistics |
| **`jfr summary`** | Command summarizing event counts and sizes by type | Run against a JFR file |

**Core insight:** `EventStream` provides a unified abstraction for receiving `RecordedEvent`s. Whether the source is a file or a repository, you can reuse **the exact same aggregation callback**.

## 3. Current APIs to Know

JFR lives in the JDK's **`jdk.jfr`** module. The streaming API resides in package **`jdk.jfr.consumer`**.

| API | Purpose |
| --- | --- |
| `EventStream.openFile(Path)` | Creates a stream reading a `.jfr` file |
| `EventStream.openRepository()` | Creates a stream reading the **current JVM's** JFR repository |
| `EventStream.openRepository(Path)` | Creates a stream from a **disk repository** at a given path |
| `EventStream.onEvent(String, Consumer<RecordedEvent>)` | Registers a callback for **one event type name** |
| `EventStream.onEvent(Consumer<RecordedEvent>)` | Callback for **all events** |
| `EventStream.onFlush(Runnable)` | Callback after a JFR batch is flushed/consumed |
| `EventStream.onError(Consumer<Throwable>)` | Handles errors during stream operation |
| `EventStream.setStartTime(Instant)` | Sets the starting timestamp before `start` |
| `EventStream.setEndTime(Instant)` | Sets the stopping timestamp |
| `EventStream.start()` | Starts **synchronous** processing on the calling thread |
| `EventStream.startAsync()` | Processes **asynchronously** on a dedicated thread |
| `EventStream.awaitTermination(Duration)` | Waits for the stream to end or time out |
| `EventStream.close()` | Requests closing and releasing resources |
| `RecordedEvent.getEventType().getName()` | Event type name, such as `jdk.GarbageCollection` |
| `RecordedEvent.getLong/getString/getBoolean/...` | Reads typed event fields |
| `RecordedEvent.getDuration()` | Event duration |
| `RecordingFile` | Sequentially reads a `.jfr` file via `hasMoreEvents()/readEvent()` |
| `RecordingFile.readAllEvents(Path)` | Loads all events into memory — suitable only for small files |
| `Recording` | Creates, configures, starts/stops, and dumps a recording |

These methods **do not force an application to run strictly on Java 14**. They remain present in modern JDKs. The main example uses `--release 17` to avoid depending on preview or historical APIs.

### 3.1. Choosing `openFile` vs. `openRepository`

- For a **finished/dumped file**, choose **`openFile`**: defaults to reading from the first event in the file and terminates once finished.
- For a **repository actively written by a JVM**, choose **`openRepository`**: defaults to starting from **the next flushed event**, and may wait for new data. It is **not a closed file**.
- For **another JVM's repository**, you need its **actual directory path** and read permissions. `openRepository(Path)` does not resolve PIDs or connect to a JVM over a network.
- For **post-incident analysis**, prefer dumping/assembling chunks into a stable `.jfr` file and analyzing offline, rather than relying on a transient repository.

**Warning:** Modern `EventStream` documentation emphasizes opening **only recording files and repositories from trusted sources**. JFR data can contain sensitive information and must not be accepted blindly from untrusted parties without safeguards.

## 4. Defining Metrics Before Writing Code

A summary table is meaningful only when you know **exactly what is being counted**.

| Metric | Definition | Unit/formula |
| --- | --- | --- |
| **Events / Requests** | Number of `demo.Request` events received by the callback | count |
| **Success** | Number of events with field `success=true` | count |
| **Errors** | Number of events with `success=false` | count |
| **Bytes** | Sum of field `bytes` across observed events | bytes |
| **Average bytes** | Total bytes / observed request count | bytes/request |
| **Error rate** | Errors / Requests × 100% (when count is non-zero) | % |
| **Per-endpoint count** | Grouped by field `endpoint`, count per group | count |
| **GC count** | Number of `jdk.GarbageCollection` events recorded | events |
| **Total GC duration** | Sum of `getDuration()` for matching GC events | nanoseconds/milliseconds |
| **CPU load** | Sampled value from `jdk.CPULoad`, e.g., `machineTotal` | ratio [0,1], displayable as % |

**Do not conflate:** "JFR event count" is **not always the exact number of times an action occurred in the application**. An event type may be:
- Disabled in the recording configuration.
- Thresholded, omitting overly brief events.
- Sampled by time or rate.
- Not yet flushed before the aggregator stops.
- Emitted only when the corresponding JVM subsystem runs.

For the custom event in our example, we explicitly enable `demo.Request` with threshold 0 and commit **exactly five events**, so the expected count is **5**. For sampled JDK events, never assume "event count = actual operation count" without checking event settings.

### 4.1. Denominators and the "no data" condition

If `requests == 0`, never divide `bytes / requests`. The example displays **`n/a`** instead of **0**, because "no observations yet" differs from "true average is 0".

If a window has **0 events**, report:
- No matching events were observed.
- Possibly the event type is disabled or filtered by threshold/sampling.
- For a repository, possibly **no flush occurred yet** or the stream started too late.
- For a file, possibly the wrong source or event type name was selected.

Never conclude a server was completely idle solely because one event count is 0.

### 4.2. A useful summary report

~~~text
Requests=5
Success=4
Errors=1
Bytes=1000
AverageBytes=200
Endpoint /a=3
Endpoint /b=2
~~~

The report above is the concrete outcome of the test data generated in Section 7. Do not mistake it for production system figures.

## 5. Collecting an Actual JFR File Before Aggregating

### 5.1. Recording at application startup

Example command (`app.jar` must exist):

~~~bash
java -XX:StartFlightRecording=filename=app.jfr,duration=60s,settings=profile -jar app.jar
~~~

Meaning:
- `-XX:StartFlightRecording` instructs the JVM to start recording.
- `filename=app.jfr` sets the output file path when the recording is written.
- `duration=60s` sets the recording length in this example.
- `settings=profile` is a JFR profiling configuration that may incur higher overhead than default settings; choose based on measurement goals.

**This command is a practical example**, not verified stdout for an arbitrary `app.jar`. In real systems, evaluate CPU/memory overhead, write permissions, and data policies before enabling recordings.

### 5.2. Enabling JFR on a running JVM

When you know the exact JVM PID and have permission:

~~~bash
jcmd <pid> JFR.start name=metrics settings=profile disk=true
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=metrics filename=app.jfr
jcmd <pid> JFR.stop name=metrics
~~~

This is a **sample command sequence**, where `<pid>` is a **placeholder for the JVM PID**—do not type the angle brackets literally. Call `JFR.dump` when you want a file **snapshot** without terminating the JVM; `JFR.stop` stops the named recording.

Do not run these commands unless authorized and after understanding security and storage impacts on production processes.

### 5.3. Choosing how to inspect a collected file

~~~bash
jfr summary app.jfr
jfr print --events jdk.GarbageCollection app.jfr
jfr print --events jdk.CPULoad app.jfr
jfr metadata app.jfr
~~~

- `jfr summary`: summarizes **count and size** by event type—ideal for checking whether data exists.
- `jfr print`: prints events with fields and timestamps; filterable by name.
- `jfr metadata`: inspects field/type definitions; useful when field names differ from expectations.
- On supporting modern JDKs, `jfr view` provides summary tables/charts; check `jfr help view` or `jfr view types app.jfr` on your exact tool version.

**You do not need to read raw bytes with `Files.readAllBytes`** to manually parse the binary JFR format. Use `EventStream`, `RecordingFile`, or the official CLI.

## 6. JFR Repositories: How Data Is Written and Consumed

JFR writes data as **chunks** inside a repository. Chunks have their own lifecycle and may be rotated or cleaned up when recordings stop or the JVM exits. A repository is an **intermediate JFR work area**, not an immutable backup directory.

### 6.1. Current JVM repository

~~~java
try (EventStream stream = EventStream.openRepository()) {
    stream.onEvent("jdk.GarbageCollection", event -> {
        System.out.println(event.getDuration());
    });
    stream.start();
}
~~~

This is a **snippet**, not a program with `main`. `start()` can wait indefinitely while the repository is active; a stop/close mechanism is required. If no `jdk.GarbageCollection` events have been written or flushed yet, the callback will not run.

### 6.2. Repository specified by `Path`

~~~java
Path repository = Path.of("C:/jfr-repository");
try (EventStream stream = EventStream.openRepository(repository)) {
    stream.onEvent("jdk.CPULoad", event -> {
        float machine = event.getFloat("machineTotal");
        System.out.println("Machine CPU %=" + (machine * 100.0f));
    });
    stream.start();
}
~~~

This is an **API usage pattern**; it works only when the specified directory **is actually a valid JFR repository containing data**, and the producer JVM emits `jdk.CPULoad` events. `machineTotal` is a ratio that must be multiplied by 100 for percentage display; do not append `%` to the raw float.

### 6.3. Configuring JFR's repository directory

Location can be configured via VM tools:

~~~bash
jcmd <pid> JFR.configure repositorypath=/path/to/jfr-repository
~~~

Or on supporting HotSpot/JDK versions:

~~~bash
java -XX:FlightRecorderOptions=repository=/path/to/jfr-repository -jar app.jar
~~~

These are **deployment configuration examples**; substitute real PIDs/paths and verify `java -XX:FlightRecorderOptions=help`/`jcmd <pid> JFR.configure` for your JDK. The repository must reside where the JVM has write permission, adequate disk space, and proper access control.

### 6.4. Opening a repository does not replay all history by default

`EventStream` documentation specifies that **by default a repository stream starts from the next flushed event**. Consequently:
- An event may have been committed, yet **not flushed**, so the callback has not received it.
- The stream may start **after** the target events occurred.
- `close()` may stop the stream before final events are processed by callbacks.
- Older data may already have been cleaned up by the repository and unavailable for replay.

If you need a **specific start time**, call `setStartTime(Instant)` **before `start()`**. Understand, however, that requesting a past timestamp cannot recover chunks **already deleted**. Interpret results strictly as **events actually observed**, not a guarantee of complete historical coverage.

### 6.5. Do not confuse snapshots with live reports

- **Offline file:** waits until the stream finishes reading the file before aggregating; usually represents a **stable dataset**.
- **Live repository:** reports represent a **point-in-time processing snapshot**; un-flushed or unreceived events are **excluded**.
- When a complete window report is required, **dump the recording** at the cutoff time and analyze offline, or build a monitoring protocol with explicit flushes, windows, watermarks, and late-event handling.

## 7. Complete Java 17+ Program: Both File and Repository

To verify systematically and keep the demo runnable as-is, the program defines a custom JFR event **`demo.Request`** with three fields:
- `endpoint` (`String`).
- `bytes` (`long`).
- `success` (`boolean`).

The program supports four modes:
- `generate <file>`: creates a `.jfr` file containing exactly five sample requests.
- `file <file>`: reads the file and aggregates metrics.
- `live-current <dump>`: listens to the **current JVM's** repository while emitting sample data.
- `live-path <repo> <dump>`: listens to a repository at the `Path` configured for the JVM.

**File: `JfrSummaryDemo.java`**

~~~java
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.EventStream;
import jdk.jfr.consumer.RecordedEvent;

public final class JfrSummaryDemo {
    @Name("demo.Request")
    @Label("Demo Request")
    @Category({"Demo", "Requests"})
    static final class RequestEvent extends Event {
        @Label("Endpoint") String endpoint;
        @Label("Bytes") long bytes;
        @Label("Success") boolean success;
    }

    static final class Summary {
        long count, successes, failures, bytes;
        final Map<String, Long> byEndpoint = new TreeMap<>();

        void add(RecordedEvent event) {
            count = Math.addExact(count, 1);
            if (event.getBoolean("success")) successes++;
            else failures++;
            bytes = Math.addExact(bytes, event.getLong("bytes"));
            byEndpoint.merge(event.getString("endpoint"),
                    1L, Math::addExact);
        }

        void print() {
            System.out.println("Requests=" + count);
            System.out.println("Success=" + successes);
            System.out.println("Errors=" + failures);
            System.out.println("Bytes=" + bytes);
            System.out.println("AverageBytes="
                    + (count == 0 ? "n/a"
                            : Long.toString(bytes / count)));
            byEndpoint.forEach((name, value) ->
                    System.out.println("Endpoint " + name + "=" + value));
        }
    }

    static Recording recording() {
        Recording r = new Recording();
        r.setToDisk(true);
        r.enable(RequestEvent.class)
                .withThreshold(Duration.ZERO)
                .withoutStackTrace();
        return r;
    }

    static void emit() {
        String[] endpoints = {"/a", "/b", "/a", "/b", "/a"};
        long[] sizes = {100, 200, 150, 300, 250};
        for (int i = 0; i < endpoints.length; i++) {
            RequestEvent e = new RequestEvent();
            e.endpoint = endpoints[i];
            e.bytes = sizes[i];
            e.success = i != 3;
            e.commit();
        }
    }

    static void generate(Path output) throws Exception {
        try (Recording r = recording()) {
            r.start();
            emit();
            r.stop();
            r.dump(output);
        }
        System.out.println("Recording created");
    }

    static void readFile(Path path) throws Exception {
        Summary summary = new Summary();
        try (EventStream stream = EventStream.openFile(path)) {
            stream.onEvent("demo.Request", summary::add);
            stream.start();
        }
        summary.print();
    }

    static void readRepository(Path repo, Path dump)
            throws Exception {
        Summary summary = new Summary();
        CountDownLatch received = new CountDownLatch(5);
        try (Recording r = recording();
                EventStream stream = repo == null
                        ? EventStream.openRepository()
                        : EventStream.openRepository(repo)) {

            stream.setStartTime(Instant.EPOCH);
            stream.onEvent("demo.Request", event -> {
                summary.add(event);
                received.countDown();
            });

            r.start();
            stream.startAsync();
            Thread.sleep(1500);
            emit();
            r.dump(dump);
            boolean complete =
                    received.await(5, TimeUnit.SECONDS);
            r.stop();
            stream.close();
            stream.awaitTermination(Duration.ofSeconds(3));
            System.out.println("LiveComplete=" + complete);
        }
        summary.print();
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 2 && args[0].equals("generate")) {
            generate(Path.of(args[1]));
        } else if (args.length == 2 && args[0].equals("file")) {
            readFile(Path.of(args[1]));
        } else if (args.length == 2
                && args[0].equals("live-current")) {
            readRepository(null, Path.of(args[1]));
        } else if (args.length == 3
                && args[0].equals("live-path")) {
            readRepository(Path.of(args[1]), Path.of(args[2]));
        } else {
            throw new IllegalArgumentException(
                    "generate <file> | file <file>"
                    + " | live-current <dump>"
                    + " | live-path <repo> <dump>");
        }
    }
}
~~~

### 7.1. Notable design points of the example

- The event carries **`@Name("demo.Request")`** so consumers filter accurately by name.
- `Recording.setToDisk(true)` allows JFR to store events in the repository while the recording runs.
- `enable(RequestEvent.class).withThreshold(Duration.ZERO)` enables all sample events, even instantaneous ones.
- `TreeMap` sorts endpoints deterministically by name, making stdout easy to verify.
- `Math.addExact` prevents silent `long` overflow in counts and byte sums; on overflow the demo fails loudly rather than reporting wrong totals.
- Integer division `bytes / count` gives a **truncated integer average**, not a full-precision floating-point mean.
- `getBoolean("success")`, `getLong("bytes")`, and `getString("endpoint")` access fields **by exact name and type** defined on the event.
- `CountDownLatch(5)` is appropriate only because **this lab fixture knows it emits exactly five events**. A production collector must never hardcode 5; use observation windows, timers, or explicit stop protocols.

### 7.2. File-reading section

~~~java
try (EventStream stream = EventStream.openFile(path)) {
    stream.onEvent("demo.Request", summary::add);
    stream.start();
}
~~~

**`openFile`** reads a recording file; `start()` dispatches callbacks synchronously and returns at EOF. Statistics are printed afterward—no race condition with background stream callbacks.

### 7.3. Repository-reading section

~~~java
stream.setStartTime(Instant.EPOCH);
stream.onEvent("demo.Request", event -> {
    summary.add(event);
    received.countDown();
});
r.start();
stream.startAsync();
Thread.sleep(1500);
emit();
r.dump(dump);
boolean complete = received.await(5, TimeUnit.SECONDS);
~~~

This snippet is **extracted from the runnable program**. In the lab:
- `setStartTime(Instant.EPOCH)` permits reading historical data **still present in the repository**.
- `Thread.sleep(1500)` gives the async stream time to start up; that is an **empirical fixture delay**, not a production synchronization mechanism.
- `r.dump(dump)` writes a **`.jfr` snapshot** and forces data flush for observation; **do not call dump repeatedly just to force every metric out** in production systems.
- `CountDownLatch.await(...)` confirms the lab saw **all five events** before printing.
- `stream.close()` and `awaitTermination(...)` stop and await callbacks, though **close does not guarantee every un-flushed event was delivered**.

**Why doesn't the lab simply call `openRepository()`, sleep 1 second, and print?** Because in initial testing, a short-lived stream **missed events before closing**, resulting in `Requests=0` even though the producer committed. With proper start time and flush handling, both repository modes receive all events. This reflects a real property of live streams, never to be masked with unverified sample output.

### 7.4. Note on `Instant.EPOCH`

`Instant.EPOCH` in the demo demonstrates requesting reads **from a very early timestamp**. In a long-running production repository, this can:
- Re-read lots of old **still-retained data**, causing double counting on collector restarts.
- Significantly increase processing cost.
- Still fail to recover chunks already deleted/rotated out of the repository by the JVM.

A real collector should use:
- An explicit **window start timestamp**.
- **Start from next flushed event** mode when replay is undesired.
- Idempotency/deduplication or checkpoints if final reports require "exactly-once" semantics.
- Well-defined **end time** and late-event handling.

Never blindly put `setStartTime(Instant.EPOCH)` into every production collector.

## 8. Compiling and Running in Practice

Requires **JDK 17+** with the `jdk.jfr` module. The example was verified with `javac --release 17` on **JDK 24**.

### 8.1. Compile

~~~bash
javac -encoding UTF-8 --release 17 JfrSummaryDemo.java
~~~

### 8.2. Generate and read a JFR file

~~~bash
java JfrSummaryDemo generate requests.jfr
java JfrSummaryDemo file requests.jfr
~~~

**Stdout of `generate`:**

~~~text
Recording created
~~~

**Exact stdout of `file`:**

~~~text
Requests=5
Success=4
Errors=1
Bytes=1000
AverageBytes=200
Endpoint /a=3
Endpoint /b=2
~~~

Results come from the five events in order:

| Request | Endpoint | Bytes | Success |
| --- | --- | ---: | --- |
| 1 | `/a` | 100 | true |
| 2 | `/b` | 200 | true |
| 3 | `/a` | 150 | true |
| 4 | `/b` | 300 | false |
| 5 | `/a` | 250 | true |

Calculations:
- `count = 5`.
- `successes = 4`.
- `failures = 1`.
- `bytes = 100 + 200 + 150 + 300 + 250 = 1000`.
- `average bytes = 1000 / 5 = 200`.
- `/a = 3`, `/b = 2`.
- Computed error rate would be `1 / 5 × 100 = 20%`, though the demo intentionally omits it to keep output concise.

### 8.3. Aggregating the current JVM's repository

~~~bash
java JfrSummaryDemo live-current live-current.jfr
~~~

In a **verified successful run**, output:

~~~text
LiveComplete=true
Requests=5
Success=4
Errors=1
Bytes=1000
AverageBytes=200
Endpoint /a=3
Endpoint /b=2
~~~

**Limitation:** `LiveComplete=true` here means **`CountDownLatch` observed all five sample events within the lab timeout**, not that an entire production repository has been drained to its final event. On a slow machine, events might not arrive within the timeout; the program then prints `LiveComplete=false` along with whatever counts were observed.

### 8.4. Aggregating a repository by `Path` on Windows PowerShell

From the directory containing `JfrSummaryDemo.class`:

~~~powershell
New-Item -ItemType Directory -Force -Path repo | Out-Null

$repositoryPath = (Resolve-Path repo).Path
java "-XX:FlightRecorderOptions=repository=$repositoryPath" JfrSummaryDemo live-path $repositoryPath live-path.jfr
~~~

The command uses a Java VM option to set the **repository** location, then passes that same directory to `EventStream.openRepository(Path)`.

**Verified stdout in the test environment:**

~~~text
LiveComplete=true
Requests=5
Success=4
Errors=1
Bytes=1000
AverageBytes=200
Endpoint /a=3
Endpoint /b=2
~~~

### 8.5. Independent verification using the JFR CLI

~~~bash
jfr summary requests.jfr
~~~

In the `jfr summary` table for the test file, the custom event type appears as:

~~~text
demo.Request                                5            79
~~~

This line is quoted from the **Event Type / Count / Size (bytes)** table of the `jfr` tool on the test machine. **79** is the byte size assigned by the tool to that event type inside the demo file, **not the sum `bytes=1000` of the business field**. Distinguishing these two numbers is critical:

- `jfr summary` counts **event records** and **JFR encoded data size** for that event type in the recording.
- Our program sums the **application-emitted `bytes` field**.

**Never mistake the `Size (bytes)` column of `jfr summary` for the application's total "response bytes".**

## 9. Building a Real-World Aggregator Beyond the Example

Once the demo runs, split the architecture into two layers:

~~~text
                  +----------------------+
  .jfr ---------> | Event source adapter |
                  | openFile              | ---+
                  +----------------------+    |
                                                v
                  +----------------------+  RecordedEvent
  repository ----> | Event source adapter |    |
                  | openRepository        | ---+
                  +----------------------+    |
                                                v
                                 +-------------------------+
                                 | Metric aggregator       |
                                 | type filters            |
                                 | counters / sums / groups|
                                 | time windows            |
                                 +-------------------------+
                                                |
                               +----------------+----------------+
                               v                                 v
                       JSON/CSV/DB/report                Dashboards/alerts
~~~

### 9.1. Define the data schema first

In the example, `demo.Request` has fields `endpoint`, `bytes`, and `success`. If an event lacks `bytes` or `bytes` has a different type, `getLong("bytes")` can fail.

In a production tool:
- Check the event name with `event.getEventType().getName()`.
- Check field presence, e.g., `event.hasField("bytes")`, when handling multiple schema versions.
- Verify field types before extracting values.
- Define a policy for missing fields: log and skip, flag a data error, or apply a documented default.
- Version custom event schemas and test compatibility across JDK versions.
- **Never silently turn missing data into 0** if doing so skews reports.

### 9.2. Prefer `onEvent(String, ...)` over `onEvent(e -> ...)`

When only a few event types are needed:

~~~java
stream.onEvent("jdk.GarbageCollection", event -> {
    // Count GCs and sum durations.
});
~~~

Advantage: the consumer avoids decoding and dispatching unrelated event types. Using a catch-all `onEvent(Consumer)` over a large file and manually checking `getEventType().getName()` incurs higher overhead.

Use a global `onEvent(Consumer)` only when genuinely needed:
- Discovering all present event types.
- Aggregating counts across every event name.
- Inspecting schemas or unexpected event kinds.

### 9.3. Keep only aggregated metrics, never accumulate every event

A program reading millions of events that writes:

~~~java
List<RecordedEvent> all = new ArrayList<>();
stream.onEvent(all::add);
~~~

retains every object in memory; moreover, **`EventStream` can reuse the same `RecordedEvent` instance** across callbacks per the API. That causes two hazards:
1. **Memory exhaustion** proportional to event count.
2. Stored references pointing to **reused** objects, corrupting reports.

**What to do instead:** extract needed fields **inside the callback** and update counters/aggregates immediately, as in the demo's `Summary.add`.

When retaining `RecordedEvent` past callback return is truly necessary, understand and configure `setReuse(false)` before `start`, while still bounding memory. Even with reuse off, holding all events is unsuitable for unbounded streams.

## 10. Aggregating Standard JDK Events

Custom events are easy to test, whereas production systems typically also aggregate metrics from **`jdk.*` events**. The examples below are **snippets**, not part of the main demo program; they assume an `EventStream stream` exists.

### 10.1. Counting GC events and summing durations

~~~java
final long[] gcCount = {0};
final long[] gcNanos = {0};

stream.onEvent("jdk.GarbageCollection", event -> {
    gcCount[0] = Math.addExact(gcCount[0], 1);
    gcNanos[0] = Math.addExact(
            gcNanos[0],
            event.getDuration().toNanos());
});
~~~

After the stream finishes:

~~~java
double gcMillis = gcNanos[0] / 1_000_000.0;
~~~

Does this need `import java.time.Duration`? The snippet does not require importing it directly when only calling `getDuration()`. **Caution:** `getDuration()` returns the event's duration; depending on the GC event type and configuration, its meaning is the **JFR event duration**, not automatically total application downtime where no requests were served.

### 10.2. CPU load requires unit handling

~~~java
stream.onEvent("jdk.CPULoad", event -> {
    float fraction = event.getFloat("machineTotal");
    double percent = fraction * 100.0;
    System.out.println("Machine CPU load (%)=" + percent);
});
~~~

`machineTotal` is a **fraction**, not 80 when CPU is at 80%. Do not take `0.80` and report `0.80%`.

CPU load is a **sampled metric**, so:
- Simple sample averages may not match true time-weighted averages.
- A recording missing samples does not imply CPU = 0%.
- Inspect event settings, sampling intervals, and duration windows for accurate reporting.

### 10.3. Analyzing contention and I/O

Commonly used events:
- `jdk.JavaMonitorEnter`: time a thread waited on a monitor under configured thresholds.
- `jdk.FileRead` / `jdk.FileWrite`: file I/O subject to thresholds and settings.
- `jdk.SocketRead` / `jdk.SocketWrite`: socket I/O.
- `jdk.ExceptionThrown` / `jdk.JavaExceptionThrow`: exception events depending on JDK version and configuration; **never guess names**—check `jfr metadata` or actual event type lists.

**Never infer** "no `FileRead` events" = "the application performed no file reads". Many event types have thresholds or are disabled by default to limit overhead. Always verify exact names and fields **in your actual JDK and recording**.

### 10.4. When an event field represents duration or size

`RecordedEvent.getDuration()` and `RecordedObject.getDuration(fieldName)` read durations using JFR semantics. When a field carries timespan or data-amount annotations, base units may vary; **never guess** units from field names without checking metadata.

Examples:
- A `duration` formatted by `jfr print` may read `12.3 ms`; via the API, `Duration` provides explicit unit conversions.
- Our application event field `bytes` was explicitly defined in bytes.
- The `Size (bytes)` column in `jfr summary` measures **encoded event storage size**, not business payload bytes.

## 11. Group-By, Averages, and Error Rates

### 11.1. Counting by endpoint

~~~java
byEndpoint.merge(event.getString("endpoint"),
        1L, Math::addExact);
~~~

`Map.merge` is standard Java; with `TreeMap`, groups print alphabetically, aiding QA and reproducible reports.

In production, endpoints may be paths with dynamic IDs like `/orders/1001`, `/orders/1002`. Grouping by raw URLs can grow cardinality without bound. Normalize to **route templates** (e.g., `/orders/{id}`) when possible, while keeping sensitive data out of labels.

### 11.2. Error rate

When `requests > 0`:

~~~java
double errorRate = 100.0 * errors / requests;
~~~

Compute over **the same event set** and **the same window**. Never average the error rates of two groups if their traffic volumes differ; sum **errors and requests first**, then divide.

Example:
- Endpoint A: 10 errors / 100 requests = 10%.
- Endpoint B: 1 error / 1 request = 100%.
- Combined error rate is NOT the average `(10% + 100%) / 2 = 55%`.
- Correct rate is `11 / 101 × 100 ≈ 10.89%`.

### 11.3. Averages

`bytes / requests` in our program returns an **integer average**. To retain fractional precision:

~~~java
double average = requests == 0
        ? Double.NaN
        : (double) bytes / requests;
~~~

Define how `NaN` (or `n/a`), precision, and rounding are displayed. Do not treat casting to `double` as exact for arbitrarily large `long` values.

### 11.4. Percentiles: p50, p95, p99

For latencies, **p95** is often more informative than the mean. However:
- You cannot compute an exact p95 from count and sum alone.
- **Never average p95 values** across windows or servers and call that the overall p95.
- To approximate percentiles on long streams, use mergeable histograms or quantile sketches with known error bounds.
- Storing all durations to sort them costs RAM linearly with event count; feasible only for small datasets.

This lab intentionally **avoids fabricating fake p95 latency numbers** because the sample event does not define a real business duration.

## 12. Time Windows: Event Time vs. Processing Time

When aggregating over time, distinguish:

- **Event time:** `RecordedEvent.getStartTime()` or `getEndTime()`.
- **Processing time:** when the callback fires in the consumer.
- **Recording time/window:** the period JFR collected data, which may differ from when the consumer runs.
- **Flush time:** when JFR flushes data for consumer visibility, usually **later than event occurrence**.

### 12.1. Counting events per minute

A simple snippet-level approach:

~~~java
Instant eventTime = event.getEndTime();
long minuteBucket = eventTime.getEpochSecond() / 60;
countsByMinute.merge(minuteBucket, 1L, Math::addExact);
~~~

Requires `import java.time.Instant` and `Map<Long,Long> countsByMinute`. When using epoch-based buckets:
- Local wall-clock time and timezone for **display** must be configured explicitly.
- An event's start and end can span two buckets; pick a consistent rule.
- Late-arriving events can change a previous bucket's total if the window is not yet closed.

### 12.2. Events-per-second rate

~~~text
rate = countedEvents / windowDurationSeconds
~~~

If a stream reads a file containing 10 minutes of events in 2 seconds, **do not divide event count by 2 processing seconds** and report that as the application's real request rate; use the **10-minute recording/event window** by definition. Conversely, to measure parser throughput, processing time is the right denominator.

### 12.3. Avoiding double counting on restarts

If a collector uses `setStartTime(Instant.EPOCH)` or rewinds to an earlier timestamp, a repository stream may replay **retained** events. You need:
- Window checkpoints or event offset tracking.
- Idempotent aggregation if flushes/reports run multiple times.
- Deduplication if multiple recordings overlap.
- Producer version and source identity metadata when combining multiple JVMs.
- A policy for updating finalized windows when late events arrive.

Never promise "exactly once" solely from a single `onEvent` callback.

## 13. Reliability and Completeness of Metrics

### 13.1. JFR is designed for low-overhead observability, not an absolute audit log

JFR focuses on performance and runtime observability. Depending on event type, configuration, thresholds, and sampling:
- Not every operation is recorded.
- Events can be dropped due to memory/disk/flush limits.
- Some metrics are periodic samples rather than per-request records.
- Recordings may contain events that started before or ended after the read window.

If business logic demands **exact accounting of every transaction for billing**, the system of record must be a database, transactional log, or telemetry pipeline built for that guarantee. JFR is excellent for **investigation, profiling, and cross-checking**, not replacing a financial ledger.

### 13.2. Distinguishing `EventStream.close()` from "stream drained"

For a **file**, `start()` normally returns when the entire file has been read. For a **live repository**, `close()` may stop the stream **immediately or after the next flush**; documentation explicitly notes `close` **does not guarantee all registered callbacks have completed before returning**.

Use `awaitTermination(Duration)` to wait for the stream to finish, while understanding it still does not prove **un-flushed events were processed**. Full completeness depends on **stop timestamps, producer flush policies, and reading conditions**.

### 13.3. `onError` and `onClose`

~~~java
stream.onError(error -> {
    System.err.println("JFR stream error: "
            + error.getClass().getSimpleName());
});
stream.onClose(() -> {
    System.out.println("JFR stream closed");
});
~~~

This is a **snippet**; configure `stream` before `start`. In production, beyond logging, propagate a **failure status** to orchestration or system metrics. Never merely print an exception and still report a completely successful aggregation.

### 13.4. `onFlush` does not mean the entire recording is complete

~~~java
stream.onFlush(() -> {
    // Can snapshot current window or push accumulated counters.
});
~~~

`onFlush` runs after a batch is processed; on a live stream, **future batches will continue arriving**. Never treat a single `onFlush` as the end of JFR recording or complete coverage of all app activity.

## 14. Comparing `EventStream` and `RecordingFile`

Alongside `EventStream`, the JDK provides **`RecordingFile`** for sequential file iteration:

~~~java
try (RecordingFile file = new RecordingFile(Path.of("requests.jfr"))) {
    while (file.hasMoreEvents()) {
        RecordedEvent event = file.readEvent();
        if (event.getEventType().getName().equals("demo.Request")) {
            // Update Summary here.
        }
    }
}
~~~

This is a **snippet** requiring imports for `jdk.jfr.consumer.RecordingFile` and `RecordedEvent`. It suits situations where you want explicit loop control over file reading without callback/stream APIs.

### 14.1. When to use `RecordingFile`?

- Reading **offline files only**.
- Needing to stop early when a condition is met.
- Controlling the loop directly or making multiple passes by reopening the file.
- Inspecting recording metadata to discover event types before processing.

### 14.2. When to use `EventStream`?

- Wanting **the same callback pipeline** for files and repositories.
- Caring only about specific event types.
- Handling **asynchronous live events** and `onFlush`.
- Attaching error/close hooks and start/end time bounds.

### 14.3. Why avoid `RecordingFile.readAllEvents` on large files?

~~~java
List<RecordedEvent> events = RecordingFile.readAllEvents(path);
~~~

This method is convenient for **small recordings that fit comfortably in memory**. On multi-gigabyte files, it puts severe pressure on the heap. This exercise favors **`EventStream`**/single-event iteration so memory scales with group count and summary metrics rather than total event count.

## 15. Collecting Across Multiple JVMs, Files, or Repositories

Dashboards often aggregate across multiple JFR sources, yet counters cannot simply be summed blindly.

### 15.1. Identify source identity and scope

Suppose you have:
- `api-instance-1.jfr`.
- `api-instance-2.jfr`.
- A live repository from instance 2.

If instance 2's file and instance 2's repository cover **the same time interval**, summing both causes **double counting**.

**Solution:** For each source, record:
- `service` and `instance`, if reliably available.
- JVM/version/recording identity.
- Event start/end timestamps.
- Recording settings/thresholds.
- Whether the source is "snapshot" or "live".
- Deduplication rules or choosing a single authoritative source.

### 15.2. Merging multiple files

A practical strategy:
1. Read each file with `EventStream.openFile`.
2. Normalize schemas and filter to the target analysis time window.
3. Merge into shared counters/aggregates **only after eliminating duplicate sources**.
4. Reconcile per-file subtotals against the grand total.
5. Track files read, failed files, empty files, and coverage.

Do not open every file simultaneously with `readAllEvents` merely for convenient group-by; large datasets risk `OutOfMemoryError`.

### 15.3. Cross-checking data with built-in tools

- `jfr summary file.jfr`: do event types and event counts match expectations?
- `jfr print --events ... file.jfr`: do field names and values match?
- `jfr metadata file.jfr`: does the schema match?
- JDK Mission Control: inspect time distributions and confirm visually with charts.
- Custom aggregator: compute business metrics standard CLI flags do not understand, such as summing `demo.Request.bytes`.

Cross-checking outputs across multiple tools catches **wrong fields, wrong event types, wrong units, and wrong data scopes**.

## 16. Aggregator Performance Considerations

### 16.1. Avoid holding individual `RecordedEvent`s past the callback

Per the API, `EventStream` may **reuse a single `RecordedEvent` object**. Extract fields and update metrics immediately inside the callback. In high-throughput applications, memory then scales with the number of endpoints/tags/histogram buckets rather than total events processed.

### 16.2. Filter as early as possible

`stream.onEvent("demo.Request", ...)` is more efficient and clearer than `stream.onEvent(e -> {...})` when only one event type is needed. Never perform heavy I/O or per-event database writes inside the callback; use bounded batching/queues to avoid stalling the consumer.

### 16.3. Watch out for group-by cardinality

In real systems, grouping by raw endpoints, user IDs, stack traces, or exception messages can generate **millions of groups**:
- Exhausting memory.
- Blowing up metric backend cardinality.
- Potentially exposing sensitive data.

Group by **route templates, event types, normalized GC causes, or thread groups**, or enforce top-N/group caps by policy.

### 16.4. Disable ordering when order is unnecessary

~~~java
stream.setOrdered(false);
~~~

Must be called **before `start`**. If your counts/sums/merges are order-independent, skipping ordering can reduce overhead. For causal timelines or sequence analysis, handle timestamps and account for JFR's **batch ordering**.

### 16.5. Concurrent aggregation

An async stream runs callbacks on a dedicated thread via `startAsync()`. If concurrently:
- An HTTP endpoint reads stats,
- A scheduler periodically resets counters, or
- Multiple JFR streams update the same summary,

you must design for **thread safety**. Use `LongAdder`, `ConcurrentHashMap`, or appropriate copy-on-write snapshots; never read and write an unsynchronized `TreeMap` concurrently across threads.

In our **demo**, only one stream callback updates `Summary`, and the main thread prints **after `awaitTermination`**, so that simple model fits the verification scope.

## 17. Security, Access Control, and Data Lifecycle

### 17.1. JFR recordings can contain sensitive data

Depending on settings and custom fields, a recording may include:
- Class/method names and stack traces.
- Thread names, file paths, socket endpoints.
- Command-line arguments and VM flags.
- Application state in custom events.
- Arbitrary strings developers logged from requests or responses.

**Never embed secrets, tokens, passwords, or unapproved PII into custom events.** Never upload production JFR files to external services without reviewing contents and sharing permissions.

### 17.2. Open only trusted sources

Per modern JDK Javadocs for `EventStream.openFile` and `openRepository(Path)`, **open only trusted recordings and repositories**. Crafted or enormous files can exhaust CPU/memory, and recorded payloads can leak sensitive data in reports.

### 17.3. Never manually delete or alter a live JVM repository

The repository is JFR's active workspace:
- The JVM may be writing and rotating chunks.
- The JVM may delete files after a recording or VM exits.
- A consumer may still be reading a chunk.

Never move, rename, or manually delete files inside a live repository to "free space". To retain data, use **`Recording.dump`**, retention/size/age policies, and proper backups.

### 17.4. File paths and permissions

For files:
- Pick an output path with sufficient disk space.
- Clean up lab files when no longer needed.
- Never overwrite meaningful production files without an explicit overwrite policy.
- Record recording metadata and the JDK version used to read it.

For repositories:
- Verify the path is an actual **JFR disk repository**, not an arbitrary empty folder.
- Ensure read access for the consumer and write access for the producer JVM.
- Account for OS, container path mounts, user/group ownership, and process lifecycle.
- When reading another JVM's repository, remember filesystem sharing is required; `openRepository(Path)` itself does not open a JMX or network connection.

## 18. Common Mistakes and How to Fix Them

### Mistake A — Confusing a JFR repository with a Git repository

**Wrong:** passing `/src/my-java-repo` to `EventStream.openRepository(Path)` merely because it is a source repository.

**Fix:** the path must be a **JFR disk repository** holding chunks created by JVM/JFR. For `.jfr` files, use `openFile(Path)`.

### Mistake B — Calling `openRepository()` thinking it reads a `.jfr` file on disk

**Wrong:** `openRepository()` reads the **current JVM's** repository and takes no file path.

**Fix:** use `openFile(Path.of("recording.jfr"))` to read a completed file.

### Mistake C — Repository stream prints 0 even though producer committed 5 events

**Possible causes:** not yet flushed, stream not started, default starts from next flushed event, recording not set to disk, or stream closed too early.

**Fix:** ensure the recording is enabled and writing to disk, start the stream properly, set an appropriate `setStartTime`, allow flush time, and control wait timeouts. The demo verifies this setup.

### Mistake D — Treating `onFlush` as having read the entire repository

**Wrong:** the repository is still being written to. `onFlush` only indicates one batch was processed.

**Fix:** define reporting windows, stopping criteria, and late-event handling policies.

### Mistake E — Combining metrics from both a snapshot file and a live repo

**Wrong:** if they cover the same events, events get double-counted.

**Fix:** avoid overlap or implement deduplication/checkpoints, clearly documenting source and time window.

### Mistake F — Reading every event into an unbounded list

**Wrong:** exhausts RAM and can hold reused `RecordedEvent` instances.

**Fix:** aggregate immediately inside callbacks; retain only bounded samples or histograms. If event objects must be kept, use `setReuse(false)` within a memory budget.

### Mistake G — Using `jfr summary` `Size (bytes)` as total response bytes

**Wrong:** that is the size of **JFR event records**, not the custom event's `bytes` field.

**Fix:** read `RecordedEvent.getLong("bytes")` and sum the business values.

### Mistake H — Assuming every event is recorded

**Wrong:** thresholds, sampling, enable/disable settings, buffers/flushes, and retention all affect recording.

**Fix:** check settings, metadata, and observation duration; do not treat JFR counts as audited transaction counts without verification.

### Mistake I — Computing CPU % averages incorrectly

**Wrong:** reporting `machineTotal=0.76` as `0.76%`, or averaging unevenly spaced samples without time weighting.

**Fix:** convert ratio to percentage on display; use appropriate time-weighted/windowed sample aggregation.

### Mistake J — Dividing by 0 when there are no events

**Wrong:** `bytes / count` when count is 0.

**Fix:** report `n/a` or an explicitly designed no-data state.

### Mistake K — Combining p95 across two JVMs by averaging

**Wrong:** percentiles cannot simply be summed or averaged.

**Fix:** use mergeable distributions/histograms with appropriate algorithms and error bounds.

### Mistake L — Assuming `close()` means all events were read

**Wrong:** `close()` can stop immediately or after the next flush; un-flushed events may miss callbacks.

**Fix:** track coverage, await termination, and dump to a file for offline reading when an exact snapshot is needed.

### Mistake M — Using a different JDK's `jfr` CLI and claiming an API is missing

**Wrong:** CLI subcommands and reporting views expand across JDK releases.

**Fix:** check `jfr help` and Javadocs for your **exact JDK version**, keeping stable code APIs (`EventStream`, `RecordingFile`).

### Mistake N — Wrong or missing field names

**Wrong:** hardcoding `getLong("bytes")` on `jdk.GarbageCollection`, which lacks that field.

**Fix:** filter by event type, verify schemas with `jfr metadata`/`getFields()`/`hasField`; never mix fields across event types.

### Mistake O — Overusing `Math.addExact` without handling its exception

**Wrong:** assuming `Math.addExact` makes reports "unconditionally safe" at huge counts.

**Fix:** it **detects overflow**, rather than widening types; production code needs an overflow policy, `BigInteger`, or windowed partitioning.

### Mistake P — Seeing zero events and reporting "application had no GC"

**Wrong:** `jdk.GarbageCollection` may have been disabled, filtered, or absent during that window.

**Fix:** verify JFR settings and event types in the file; interpret results within actual observation limits.

## 19. Comprehensive Exercises with Solutions

### Exercise 1 — Computing metrics from events

Given four events:

~~~text
endpoint=/a bytes=120 success=true
endpoint=/b bytes=80  success=false
endpoint=/a bytes=200 success=true
endpoint=/b bytes=100 success=true
~~~

Find count, successes, errors, bytes, average bytes, error rate, and group-by endpoint.

**Answer:**
- Count **4**, successes **3**, errors **1**.
- Total bytes **500**.
- Average **500 / 4 = 125 bytes/event**.
- Error rate **1 / 4 = 25%**.
- Endpoint `/a = 2`, `/b = 2`.

### Exercise 2 — Choosing the API

You have a finished dumped file `incident.jfr`. Should you use `EventStream.openRepository(Path)` or `openFile(Path)`?

**Answer:** **`EventStream.openFile(Path.of("incident.jfr"))`**. `openRepository` is for disk repositories, not files.

### Exercise 3 — Repository prints nothing

A live stream opens without error, yet no callbacks run. List four hypotheses.

**Answer:** Event not enabled; event not yet committed/flushed; stream started from next flush by default and missed older events; wrong event name or wrong repository; recording not writing to disk; stream closed too soon.

### Exercise 4 — Interpreting `jfr summary` correctly

`jfr summary` shows `demo.Request Count=5, Size=79 bytes`. Our program computes `Bytes=1000`. Do these two numbers conflict?

**Answer:** **No**. `79` describes the JFR encoded record size for this event type in the recording; `1000` is the sum of the application's `bytes` field across five events.

### Exercise 5 — Computing request rate

A file holds 6,000 request events spanning 10:00 to 10:10, and the parser reads it in 2 seconds.

**Answer:** If the observation window is **600 seconds**, the request rate is **6000/600 = 10 req/s**, **not 3000 req/s** (which is parser speed).

### Exercise 6 — CPU sample

`jdk.CPULoad.machineTotal = 0.42`. How should it be displayed as a percentage?

**Answer:** `42%`. Check sampling settings before aggregating across time.

### Exercise 7 — Repository replay

A collector restarts and calls `setStartTime(Instant.EPOCH)`. Why might request totals inflate erroneously?

**Answer:** Old retained chunks may be replayed, causing previously counted events to be **counted again**. Use checkpoints, deduplication, windows, or read only new events depending on requirements.

### Exercise 8 — Why avoid storing an unbounded `List<RecordedEvent>`?

**Answer:** Memory grows linearly with event count, and `EventStream` may **reuse event objects** so stored references do not reflect individual events. Aggregate field values directly inside the callback.

### Exercise 9 — P95 across multiple sources

Server A has p95=10ms and Server B has p95=300ms. Can you average them to get an overall p95=155ms?

**Answer:** **No**. You need mergeable duration distributions/histograms with matching definitions and time windows to compute the combined percentile.

### Exercise 10 — Aggregating GC accurately

A program counts `jdk.GarbageCollection` events and sums their durations. Can it conclude all JVM application threads were paused for that exact sum?

**Answer:** **Not automatically**. A GC event's duration in the JFR schema does not automatically equal total stop-the-world pause time of all application threads. To analyze stop-the-world pauses, select the appropriate JFR event types and metrics—such as specific `jdk.GCPhasePause` events—and cross-check metadata and GC logs.

### Exercise 11 — Choosing `RecordingFile` vs. `EventStream`

You want to read a small recording sequentially and handle one event per loop iteration.

**Answer:** `RecordingFile` fits well. If you want one unified pipeline for both **files and live repositories**, choose `EventStream`.

### Exercise 12 — Protecting JFR data

A custom event could log `userId`, `authorization` header, and raw request body.

**Answer:** Never put unapproved secrets or PII into JFR; keep custom event schemas minimal and control access permissions, retention, and recording sharing. Only open trusted JFR sources.

## 20. Pre-Publication Checklist for a JFR Aggregation Report

- [ ] Confirmed **data source** is a `.jfr` file, current JVM repository, or `Path`-specified repository.
- [ ] For repositories, identified the **producer JVM**, actual path, permissions, and start timestamp.
- [ ] For files, recorded the **recording timeframe**, JDK version, and event settings.
- [ ] Confirmed event types are enabled; accounted for thresholds, sampling, or periods if present.
- [ ] Did not equate **event count** with **transaction count** if events are sampled.
- [ ] Verified field names, data types, and units.
- [ ] Defined clear **denominators and time windows** for sum/avg/error-rate formulas.
- [ ] Defined policies for **0 events**, missing fields, and overflow.
- [ ] Normalized group labels to avoid unbounded cardinality.
- [ ] Did not retain `RecordedEvent` beyond callback scope when `EventStream` reuses objects.
- [ ] Implemented time windows, source identities, checkpoints, and deduplication where needed.
- [ ] Distinguished **live snapshots** from **complete offline files**.
- [ ] Understood that `onFlush`, `close`, and `awaitTermination` do not guarantee every un-flushed event was seen.
- [ ] In production, avoided mechanically copying lab `CountDownLatch(5)` or `Instant.EPOCH`.
- [ ] For standard `jdk.*` metrics, checked schemas and units before drawing conclusions.
- [ ] Cross-checked against `jfr summary`, `jfr print`, or JMC when appropriate.
- [ ] Reviewed permissions, sensitive data, retention, and source trustworthiness.
- [ ] Report states **coverage and limitations** without claiming absolute precision when data is missing.
- [ ] Tested the pipeline on both a small file and a live repository before production use.

## 21. Conclusion

**Aggregating JFR metrics is the process of turning a stream of `RecordedEvent`s into well-defined measurements**, not merely reading file sizes or counting log lines.

- **`EventStream.openFile(Path)`** suits offline `.jfr` files.
- **`EventStream.openRepository()`** or **`openRepository(Path)`** suits monitoring a JFR disk repository as data flushes.
- **`onEvent(name, callback)`** filters by event type and updates counters, sums, and groups directly.
- **`RecordingFile`** is great for simple sequential file reading; `readAllEvents` is only for small recordings.
- **`jfr summary`** counts event records and encoded record sizes; summing business metrics requires reading **field values**.
- **Repositories are live sources**; accurate windowed reports require understanding flushing, start/end times, retention, and close semantics.
- **JFR does not guarantee exhaustive counting** for every event type; thresholds, sampling, recording config, and lifecycles determine coverage.
- **The hands-on demo is verified** on a modern JDK targeting `--release 17`: the exact same five custom events yield identical totals whether aggregated from a file, the current repository, or a path-specified repository.
- **Security and trusted sources** must be built into the design, as JFR can contain sensitive information.

**Current official documentation:**
- [Oracle JDK 25 — EventStream](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): `openFile`, `openRepository`, `onEvent`, `onFlush`, `setStartTime`, `setReuse`, `close`.
- [Oracle JDK 17 — EventStream](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): compatibility with `--release 17`.
- [Oracle JDK 25 — Recording](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html): creating, configuring, dumping recordings, and `setToDisk`.
- [Oracle JDK 25 — RecordedEvent](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordedEvent.html): typed fields, duration, and timestamps.
- [Oracle JDK 25 — RecordingFile](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): offline processing and reading API.
- [Oracle JDK 25 — jfr Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `summary`, `print`, `metadata`, `view`, and `assemble`.
- [Oracle JDK 21 — jcmd Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): `JFR.start`/`JFR.dump`/`JFR.configure`.
- [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): Java 14 feature and streaming events from repositories.
- [OpenJDK Dev.java — Configuring the JDK Flight Recorder](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/): recording settings and repository configuration.