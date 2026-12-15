# JFR Events and Their Role in Observing JVM Behavior

## Objectives

**Java Flight Recorder (JFR)** is a diagnostics and profiling collection mechanism built into modern JVMs and JDKs. JFR represents observations as **events**: when an activity occurred, its duration if applicable, the involved thread, additional data fields, and sometimes a stack trace. These events help engineers understand what the JVM is doing while an application is running, rather than merely guessing from source code or waiting for a failure to occur.

After this lesson, you will be able to:

- Explain what a **JFR event** is and how it differs from Java event listeners, application logs, metrics, and exceptions.
- Classify events for CPU, garbage collection (GC), memory allocation, thread synchronization, I/O, and application-defined custom events.
- Understand the relationship **event type → event instance → recording/stream → `.jfr` file → analysis**.
- Know the roles of timestamp, duration, threshold, period, sampling, thread, and stack trace when interpreting data.
- Use current tools `jcmd`, `jfr`, and **JDK Mission Control (JMC)** to gather evidence before optimizing the JVM.
- Create a custom event using `jdk.jfr.Event`, record it into a recording, and read it back with `RecordingFile`; know when to use `RecordingStream` for near-real-time observation.
- Recognize limitations: events may be filtered, sampling does not record every operation, overhead depends on configuration, and data may contain sensitive information.
- Compile and run a Java 17+ program with verifiable results.

**Version scope:** JFR has been part of OpenJDK since Java 11 (JEP 328). A notable milestone in the **Java 14** release is **JFR Event Streaming** (JEP 349), which provides an API to consume a stream of events while the JVM is running. The `jdk.jfr`, `jdk.jfr.consumer`, and `RecordingStream` APIs and tools used here remain valid in modern Java. Examples run on **JDK 17 or later**, without requiring preview features.

## 1. What is a JFR event?

An **event type** describes a kind of phenomenon that can be recorded. For example:

- `jdk.GarbageCollection`: a GC activity.
- `jdk.CPULoad`: a CPU statistical sample.
- `jdk.ExecutionSample`: a thread stack/state observed by the sampling mechanism.
- `jdk.JavaMonitorEnter`: information related to waiting for or entering a Java monitor, depending on threshold/configuration.
- `jdk.ThreadPark`: a thread parking/waiting via the relevant APIs.
- `jdk.SocketRead`, `jdk.FileRead`: I/O operations that satisfy event recording conditions.

When a phenomenon occurs and the event type is enabled in a recording, the JVM/JFR can create an **event instance** containing the observed data. An event name such as `jdk.CPULoad` is the logical name of the event type, **not** a call to a function in the program.

An event typically has:

| Property | Role | How to read correctly |
|---|---|---|
| **Event type/name** | Identifies the kind of phenomenon | For example, `jdk.GarbageCollection` differs from `jdk.ExecutionSample`. |
| **Start time / timestamp** | Relative position on the timeline | Correlate with latency trends, traffic, and deployments; check precision and tool timezone. |
| **Duration** | Duration if the event represents an activity with a start/end interval | Not every event has a meaningful duration; an instant event may have a duration near 0. |
| **Event thread** | Thread associated with the event, when the event type records this field | Helps locate context, though not every event type has the same thread information. |
| **Stack trace** | Call-path context at the collection point, when enabled/available | Not all events include a stack trace by default. |
| **Payload fields** | Business or JVM parameters: bytes, class, GC name, IDs, etc. | Each event type has its own schema; inspect metadata. |
| **Category/label** | Metadata to help search and present events in tools | Does not indicate that the event is automatically enabled. |

**Mental model example:** `jdk.GarbageCollection` indicates that a GC occurred during the observation interval; `jdk.ExecutionSample` indicates that a stack was **sampled** at a point in time. These two event types differ in nature: a GC event can represent an activity, whereas a CPU/execution sample is not a log of every CPU instruction.

## 2. JFR "Events" Are Not Application Notification Mechanisms

### 2.1. Not a Java event listener

In Swing/AWT, the word "event" is typically associated with handling clicks, keypresses, and callbacks. In an event-driven application, domain events may be sent through a message broker. A **JFR event** serves primarily for **observability/diagnostics**, not as a business orchestration mechanism.

For example, creating `OrderProcessed extends jdk.jfr.Event` and calling `commit()` does **not** send an email, publish a Kafka message, or guarantee that a business consumer receives a notification. It produces diagnostic data for appropriately configured JFR recordings.

### 2.2. Not an application log

Logs can say "request A failed because X", but they usually do not fully describe the JVM: GC, contention, JIT, heap allocation, and methods consuming CPU. JFR can provide JVM data along the same timeline without requiring log statements in every code path.

Conversely, JFR **does not replace** business logs: error messages, correlation IDs, trace IDs, request statuses, and business rule reasons still require appropriate observability tools.

### 2.3. Not an aggregated metric

A metric such as "average CPU 65% over 5 minutes" is an **aggregation**. A JFR event is a data unit with a timestamp, metadata, and fields that allow investigating **why** the metric changed.

A dashboard might show increasing GC pauses. JFR lets you investigate the corresponding timestamps and GC/heap/thread event patterns, with the level of detail depending on collection configuration.

### 2.4. Not full tracing of every operation

Many events are constrained by **threshold**, **sampling**, **period**, or **enabled** status. A time interval with no events **does not prove** that no activity occurred. The activity may have been too short, disabled, outside the recording window, skipped by sampling, or rotated out of retention.

**Remember:** JFR provides JVM-level observational evidence, but you must understand **how the data is sampled/filtered** before drawing conclusions.

## 3. What Does JFR Help Observe in the JVM?

### 3.1. CPU and time-consuming methods

Events such as `jdk.CPULoad` describe CPU load over time; `jdk.ExecutionSample` shows stacks sampled while the program runs.

When many samples appear along the same call path, that is a **signal** of a hot path worth investigating. It does not mean "one occurrence = one method invocation" or "sample percentage = exact CPU percentage" in all situations.

Check by thread, system load, recording duration, and sample configuration. If the application is slow while CPU is low, the cause may be I/O, lock contention, or waiting on another service, rather than a slow computation loop.

### 3.2. Garbage collection and memory

JFR has events for GC, heap, allocation, and memory structures. The data can help:

- Determine whether GC pauses coincide with latency spikes.
- Observe GC frequency and heap usage over time.
- Find call paths that tend to allocate many objects.
- Investigate allocation pressure, retention, and potential memory leaks when combined with appropriate tools.

**Distinction:** Allocation events alone do not tell you all objects that remain live; allocation profiling and retention/leak analysis are two different perspectives. When GC roots are needed, deeper collection operations can incur significantly higher overhead.

### 3.3. Lock contention and thread waiting

Events such as `jdk.JavaMonitorEnter` or `jdk.ThreadPark` can point to places where threads wait for locks or park. Inspect stack, thread, and duration to distinguish:

- Prolonged **lock contention**.
- **Intentional waiting** in a worker queue or scheduler.
- **Threads waiting on I/O** or a dependency.

Do not conclude "every waiting thread is a bug." A healthy thread pool may spend much of its time waiting for work.

### 3.4. I/O and external dependencies

`jdk.SocketRead`/`jdk.FileRead` and related events help investigate read waits, byte counts, duration, and stack traces when recorded. If the system experiences high request latency without a CPU spike, checking I/O events and external system traces can identify the bottleneck.

JFR does not provide full network context by itself: for example, a slow socket read does not prove the remote server is faulty; you still need to correlate network telemetry, request traces, logs, and infrastructure information.

### 3.5. JVM runtime, threads, and environment

A recording can contain JVM/version info, flags, Java threads, class loading, JIT/compilation, and host status. This is very useful when a bug occurs only in a specific deployment environment or after a configuration change.

**Limitation:** The available event set and detailed names/fields depend on the JDK, platform, and configuration. Run `jfr metadata` on the `.jfr` file itself to confirm the schema; do not hardcode an event list copied from another JDK version.

## 4. Data Flow: Event Type → Recording → Analysis

Picture the pipeline:

~~~text
JVM Activity / Java Application
            |
            v
   Event types and event instances
            |
            v
 Settings: enabled / threshold / period / stackTrace
            |
            v
      JFR recording buffer/repository
            |
           / \
          v   v
     .jfr File  RecordingStream/EventStream
          |             |
          v             v
   jfr CLI, JMC      Consumer processing events
      or API          in near real time
            \         /
             v       v
      Evidence-based diagnostics
~~~

This is a **conceptual diagram**, not a claim that every event appears simultaneously in every recording or stream. A JVM can have multiple recordings with different configurations; the observed event set depends on each recording and runtime conditions.

### 4.1. Event type and event instance

- **Event type**: defines the schema, name, metadata, and settings.
- **Event instance**: a recorded occurrence of that type, with specific field values and timestamp.
- **Recording**: a collection session over a time interval, based on enabled/configured event types.
- **`.jfr` file**: binary format storing flight recording data; not readable like a plain text log file.
- **Consumer**: `RecordingFile` reads files; `RecordingStream`/`EventStream` receives events during collection.

### 4.2. Data is only present when recording conditions are met

An event may not be recorded if:

1. No suitable recording is actively collecting.
2. The event type is not enabled.
3. Its duration is shorter than the configured event threshold.
4. It is a sampled/periodic event and did not fall on a collection point.
5. Data was bounded by max age/size, rotation, or dump intervals.

Therefore, **not finding an event** must be interpreted as **"no evidence was recorded within this scope"**, not **"the phenomenon did not happen."**

## 5. Event Configuration: `enabled`, `threshold`, `period`, and `stackTrace`

An event type has common settings:

| Setting | Purpose | Effect of changing it |
|---|---|---|
| `enabled` | Determines whether to collect the event type | Disabling reduces data, but you cannot analyze the phenomenon via that event. |
| `threshold` | Filters out events shorter than the threshold duration | Reduces event volume; setting too high may miss many short operations that add up. |
| `period` | Specifies the cadence for periodic events | Higher frequency provides finer resolution but increases data/overhead. |
| `stackTrace` | Whether to record a stack trace at the appropriate point | Stacks help find root causes but generate more data and overhead. |

**Example:** A recording with a contention threshold of `20 ms` may not record `5 ms` lock waits, even though many repeated short waits can still degrade performance. When suspecting short, repeated issues, consider lowering the threshold during a **short, controlled recording session** and monitoring overhead.

### 5.1. Two built-in configurations

In the JDK, two commonly used configurations are:

- **`default.jfc`**: a balanced set of events and settings trading off diagnostic capability and overhead, better suited for prolonged or continuous collection.
- **`profile.jfc`**: typically enables more detailed data, suitable for **short, targeted investigations**, with potentially higher overhead.

Oracle describes the default configuration as having **low overhead in typical scenarios**, but this is **not a guaranteed performance bound** for every application, JVM, or custom configuration. When tuning sampling, stack traces, and thresholds, measure overhead in a production-like environment.

## 6. Complete Java 17+ Example: Defining, Recording, and Reading a Custom JFR Event

The hands-on exercise below creates a custom application event to record "order processed", then reads the exact data back from a `.jfr` file. We use only the **built-in JFR API in the JDK**, with no external libraries.

### 6.1. Create `JfrEventObservationDemo.java`

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.Recording;

import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

public class JfrEventObservationDemo {
    @Name("demo.OrderProcessed")
    @Label("Order processed")
    @Category({"Demo", "Orders"})
    static class OrderProcessed extends Event {
        @Label("Order ID")
        String orderId;

        @Label("Units")
        int units;
    }

    public static void main(String[] args) throws Exception {
        Path path = Files.createTempFile("jfr-order-", ".jfr");
        try {
            try (Recording recording = new Recording()) {
                // Enable the specific event and allow even very short events.
                recording.enable(OrderProcessed.class)
                         .withThreshold(Duration.ZERO);
                recording.start();

                OrderProcessed event = new OrderProcessed();
                event.orderId = "A-17";
                event.units = 3;

                event.begin();
                int total = event.units * 100;
                event.end();

                if (event.shouldCommit()) {
                    event.commit();
                }

                recording.stop();
                recording.dump(path);
                System.out.println("total=" + total);
            }

            int count = 0;
            try (RecordingFile file = new RecordingFile(path)) {
                while (file.hasMoreEvents()) {
                    RecordedEvent event = file.readEvent();

                    if ("demo.OrderProcessed".equals(
                            event.getEventType().getName())) {
                        count++;
                        System.out.println("event="
                                + event.getString("orderId")
                                + ", units=" + event.getInt("units"));
                    }
                }
            }
            System.out.println("matchedEvents=" + count);
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
~~~

Run with JDK 17 or later:

~~~bash
javac --release 17 -encoding UTF-8 JfrEventObservationDemo.java
java JfrEventObservationDemo
~~~

**Output verified by compiling and running:**

~~~text
total=300
event=A-17, units=3
matchedEvents=1
~~~

Part-by-part explanation:

1. `@Name("demo.OrderProcessed")` creates the **event type name** for identification when reading. Choose a stable name with its own namespace to avoid confusion with `jdk.*`.
2. `@Label` and `@Category` add metadata for display in tools.
3. `OrderProcessed extends Event` creates a custom event type. The two fields `String` and `int` are data types supported by JFR for recording payloads.
4. `Recording.enable(...).withThreshold(Duration.ZERO)` enables this event type for the recording and does not filter out very short occurrences due to duration threshold.
5. `recording.start()` starts the collection session before the event is committed.
6. `event.begin()` and `event.end()` mark the time interval for the event; `shouldCommit()` checks whether the event currently qualifies to be recorded.
7. `event.commit()` submits the event values into the JFR mechanism. Without an appropriate recording, the event does not automatically create a standalone file.
8. `recording.stop()` followed by `recording.dump(path)` writes the data to a `.jfr` file.
9. `RecordingFile` iterates over saved events, filters by the exact name `demo.OrderProcessed`, and reads typed payload fields with `getString` and `getInt`.
10. `Files.deleteIfExists(path)` cleans up the temporary file after the example. If you want to open the file with JMC or the `jfr` command, save it to a controlled fixed path and **do not delete it** until analysis is finished.

**Why is only one custom event seen?** The program called `commit()` exactly once for that event, enabled the type in the recording, and set the threshold to 0. The `.jfr` file may contain other JVM event types; the program **filters** so it only counts `demo.OrderProcessed`. The sum `total=300` is an illustrative business calculation and is **not** automatically measured or written into the event by JFR.

### 6.2. Custom payload limitations

According to the `jdk.jfr.Event` API, recorded event fields support primitive types (`boolean`, `char`, `byte`, `short`, `int`, `long`, `float`, `double`) and certain reference types (`String`, `Thread`, `Class`).

Do not assume that declaring fields of type `List<Order>`, `Map`, or arbitrary DTOs will cause JFR to serialize them automatically. Unsupported reference types may be **ignored** in the payload. If you need to represent complex data, choose flat fields with diagnostic value—preferring appropriate IDs/counters/durations—and avoid putting sensitive data into recordings.

### 6.3. `isEnabled()` and `shouldCommit()`

These two methods are not synonymous:

- `event.isEnabled()`: checks whether at least one recording is interested and the type is enabled. Useful before collecting expensive data.
- `event.shouldCommit()`: checks whether the event can actually be recorded, including the threshold condition. When an event measures duration, it is typically called after ending the measurement.

Illustrative example when the payload requires expensive computation:

~~~java
// Illustrative snippet inside a method.
OrderProcessed event = new OrderProcessed();
if (event.isEnabled()) {
    event.begin();
    // Collect data for the event if it is actually worthwhile.
    event.orderId = orderId;
    event.units = units;
    event.end();

    if (event.shouldCommit()) {
        event.commit();
    }
}
~~~

This snippet requires `OrderProcessed` and variables `orderId` and `units` from real program context. Do not put critical business logic inside the `isEnabled()` condition: **only the extra instrumentation work** should be skipped when recording is off. If the program only processes orders when JFR is enabled, that is a bug.

## 7. Observing a Running JVM with `jcmd` and Analyzing Files with `jfr`

You do not necessarily have to modify code to obtain many built-in JVM event types.

Suppose you have a running JVM and appropriate diagnostic permissions. Run the following commands in a terminal with a compatible JDK:

~~~bash
# List Java processes visible from the current environment.
jcmd -l

# Replace 12345 with the actual PID of the JVM you want to observe.
jcmd 12345 JFR.start name=observe settings=profile maxage=10m maxsize=256m

# Check active recordings.
jcmd 12345 JFR.check

# Dump currently available data to a file while the recording keeps running.
jcmd 12345 JFR.dump name=observe filename=observe.jfr

# Stop the recording when no longer needed.
jcmd 12345 JFR.stop name=observe

# Summarize event counts and types in the file.
jfr summary observe.jfr

# Print specific event types of interest.
jfr print --events jdk.GarbageCollection,jdk.JavaMonitorEnter observe.jfr

# View metadata and type schemas in the file.
jfr metadata observe.jfr
~~~

These commands are an **illustrative operational workflow** with no fixed stdout: PIDs, runtime data, permissions, and recording configurations vary by environment.

**Distinguish the two groups of tools:**

- `jcmd <pid> JFR.start/check/dump/stop` controls recordings on a **running JVM**. `JFR.dump` **does not automatically stop** the recording.
- `jfr summary/print/metadata <file>` operates on an **already created `.jfr` file**. `summary` provides event statistics, `print` outputs filtered data, and `metadata` describes event types/fields.

If you want a recording to finish automatically after a specified duration, you can use:

~~~bash
jcmd 12345 JFR.start name=short settings=profile duration=60s filename=short.jfr
~~~

If starting a new JVM with the `java` command, the JDK also supports configuring collection at startup, for example:

~~~bash
java -XX:StartFlightRecording=filename=startup.jfr,settings=profile,duration=60s -jar app.jar
~~~

**Operational notes:** `app.jar` is an example application; output paths must have write permissions and sufficient disk space. Attaching with `jcmd` requires a running JVM and appropriate OS/environment permissions, typically on the same host and under the operating account. Do not assume `jcmd -l` can see every JVM in another container or JVMs with restricted attach permissions.

**Notes on `maxage` and `maxsize`:** These are time/size retention limits for the recording; choose values appropriate for disk capacity and investigation needs. Even with these limits, a dumped file may contain only the **remaining history**, not the entire timeline since JVM startup.

## 8. Near-Real-Time Observation with `RecordingStream` (Java 14+)

A key capability of JFR in Java 14+ is **consuming event streams while the JVM is still running**, rather than always having to stop the recording and open a file afterward.

The `jdk.jfr.consumer.RecordingStream` API has been available since Java 14. The following Java 17 snippet receives `jdk.CPULoad` for about 10 seconds:

~~~java
import java.time.Duration;
import jdk.jfr.consumer.RecordingStream;

// Illustrative snippet inside a method that throws InterruptedException.
try (RecordingStream stream = new RecordingStream()) {
    stream.enable("jdk.CPULoad")
          .withPeriod(Duration.ofSeconds(1));

    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println(event);
    });

    stream.startAsync();
    Thread.sleep(10_000);
}
~~~

**How to understand it:**

1. `enable("jdk.CPULoad")` enables an event type already present in the current JVM.
2. `withPeriod(Duration.ofSeconds(1))` configures an appropriate event period.
3. `onEvent(...)` registers a callback to process arriving events.
4. `startAsync()` starts the consumer on another thread, allowing the method to continue working.
5. Exiting `try-with-resources` closes `RecordingStream` and releases resources.

Sample output is intentionally **not hardcoded** because CPU load, callback count, and event contents depend on the real system. Do not use fabricated stdout to claim that JFR always emits exactly ten events in ten seconds. This is an **observation** API, not an exact periodic timer.

**Practical note:** Callbacks execute on the event-processing path; avoid expensive computations or heavy logging inside every callback if you do not want to affect observation itself. If the consumer processes slowly, consider buffering, latency, and sampling policies. `RecordingStream` does not replace a message broker for transactions.

## 9. Interpreting Data Properly Instead of Viewing a Single Event in Isolation

### Scenario A — API latency increases after deployment

Suppose a dashboard shows p95 latency increasing after a release.

Reasonable investigation steps:

1. Confirm when the issue occurred and the traffic level.
2. Capture a recording long enough during the symptomatic period.
3. Compare `jdk.CPULoad` and execution samples: is the JVM CPU-busy?
4. Check GC pauses, allocation pressure, and heap fluctuations near latency peaks.
5. Inspect contention/I/O events and stack traces to find waiting points or common call paths.
6. Correlate with corresponding request logs/traces before concluding root cause.

**Example of a supported conclusion:** "During the p95 increase, recording samples clustered on the image-processing call path and no large GC pauses coincided with that time" is an **evidence-backed hypothesis** for further profiling, not logical proof that only a single cause exists.

### Scenario B — Application has high CPU but no exceptions

JFR can help observe CPU-consuming call paths via execution samples. Check:

- Are many samples concentrated in the same thread/call tree?
- Is it business logic, serialization, regex, logging, or a library dependency?
- Is the recording long enough and is the workload representative?
- Might a very slow but rare request be missed by sampling?

Then run deeper benchmarks/profiling if needed. **Do not** divide event count by total requests to infer CPU without knowing the sampling model.

### Scenario C — Occasional stalls due to GC or locks

A series of pauses and lock waits can explain brief interruptions. However, conclusions must consider **timestamp, duration, threshold, and stack trace**; if the threshold is too high, JFR will not show many short waits.

You can repeat a short recording with a more detailed configuration, measure overhead, and then return to the default configuration. You should not leave every event enabled at high frequency indefinitely in production just to "avoid missing anything."

## 10. Understanding Accuracy Limits and Overhead

### 10.1. No events does not mean no activity

An event may be absent because it was disabled, below threshold, skipped by sampling, the recording ended early, the file rotated, or the activity happened outside the observation window. When finer detail is needed, adjust settings **targetedly** and re-verify.

### 10.2. JFR overhead is usually low, but not free

The default configuration is designed for low overhead; Oracle documentation states that overhead is **typically low in typical cases**, not a hard guarantee. Events with stack traces, dense sampling, extremely low thresholds, or very large payloads can increase CPU, memory, disk I/O, and recording size.

**Operational principle:** Collect only the event types and duration needed. Measure overhead on a representative workload, set size limits, and do not keep a profile recording running indefinitely without reason.

### 10.3. Privacy- and security-sensitive events

JFR files can contain:

- Class names, method names, and stack traces.
- Thread names, JVM properties, and runtime/host information.
- File/socket paths or operational metadata depending on enabled events.
- Application-defined **custom fields**, which might accidentally contain IDs, user data payloads, or secrets.

**Do not** put passwords, tokens, personal information, or sensitive payloads into custom events. Restrict access to `.jfr` files, manage retention periods, follow proper sharing and deletion workflows, and inspect contents before sending files to third parties. When external analysis is required, prefer filtering/anonymizing data per organizational policy.

### 10.4. JFR does not replace other observability systems

JFR is one piece of the **observability stack**. Combine it with metrics, distributed traces, logs, thread dumps, and heap analysis when the problem requires them. JFR data is typically strongest for answering **how the JVM is executing**, while business behavior and distributed dependencies require higher-level data.

## 11. Common Mistakes

| Mistake | Consequence | How to understand / fix |
|---|---|---|
| Treating a JFR event as a business event bus | Expecting transactional processing via `commit()` | JFR events serve recording/diagnostics, with no business delivery guarantee |
| Calling `commit()` without an active recording and expecting a `.jfr` file | No data to read | Start and enable the event in a recording at the right time |
| Checking only event names while ignoring threshold/period | Misinterpreting how many times an operation occurred | Inspect event settings and file metadata |
| Treating `jdk.ExecutionSample` as every method call | Wrong conclusions about call count / exact CPU | Understand it is sampled data; aggregate and verify further |
| Seeing no lock events and concluding there is no contention | Short waits may be below threshold | Configure the recording appropriately and examine symptoms |
| Enabling `profile` continuously without monitoring | Increased overhead and storage usage | Use `default` where appropriate; keep `profile` targeted and brief |
| Leaving `maxage`/`maxsize` unbounded | Data accumulates or history is lost unexpectedly | Set appropriate retention and monitor disk space |
| Assuming every JFR event has a stack trace | Unable to locate call sites | Check the type/schema and `stackTrace` setting |
| Assuming custom events with arbitrary `List`/DTO fields are recorded | Payloads may be ignored | Use JFR-supported field types |
| Calling `shouldCommit()` before measuring duration and assuming it will commit | Threshold/duration evaluated at the wrong point | Evaluate after `end()` when measuring duration |
| Treating `JFR.dump` as a stop command | Recording continues running | Use `JFR.stop` when you want to end it |
| Reading only `jfr summary` and concluding root cause | Summary gives event counts, not stack/time correlation | Use `jfr print`/JMC and inspect detailed events |
| Treating `.jfr` as a "harmless log" | Leaks stacks, paths, or custom payloads | Protect access permissions, filter data, enforce retention |
| Comparing two recordings with different settings as equivalent | Different sample counts/thresholds skew conclusions | Record configuration, time window, and workload when comparing |
| Expecting fixed stdout from `RecordingStream` `jdk.CPULoad` | Events/values depend on the environment | Use demos without fixed stdout; test callback logic separately |

## 12. Short Workflow for Applying JFR Effectively

1. **Ask a specific question**: Where is CPU spent? Do GC pauses coincide with latency? Is there lock contention? Which I/O is waiting?
2. **Choose the collection window** aligned with when symptoms appear; identify the PID/JVM.
3. **Choose appropriate settings**: `default` for low-overhead observation or `profile` for a bounded investigation.
4. **Capture data via `jcmd` or the API**, confirming the recording is actually running.
5. **Use `jfr summary` and `jfr metadata`** to see what event types and schemas are in the file.
6. **Inspect events deeply** with `jfr print`/JMC, examining timestamps, durations, threads, stacks, and payloads relevant to the issue.
7. **Correlate with logs/metrics/traces**; avoid concluding from a single event out of context.
8. **Tune thresholds or sampling if needed**, weighing overhead and re-measuring on a representative workload.
9. **Document evidence-backed findings**: recording name, JDK, settings, time range, symptoms, observed event types, and verified hypotheses.
10. **Clean up recordings and protect data**, avoiding keeping diagnostic files containing sensitive information for too long.

## 13. Self-Check Questions

**Question 1.** A recording has no `jdk.JavaMonitorEnter` events. Can we conclude the application has zero monitor contention?

**Answer:** No. The event type may be disabled, have a threshold, contention may have occurred outside the recording window, or it may not have lasted long enough to be recorded. Check settings and collection duration.

**Question 2.** An engineer calls `new OrderProcessed().commit()` without starting a recording, then looks for a `.jfr` file. What is wrong?

**Answer:** `commit()` only submits an event to JFR when an appropriate collection mechanism is active; it does not create a file by itself. You must start/enable a recording, commit while the recording is active, and dump/stop according to workflow.

**Question 3.** What does `jdk.ExecutionSample` mean if a function appears in many samples?

**Answer:** It is a signal that the function/call path appears frequently at sampled points in time, making it a potential hot path. Individual samples must not be treated as exact invocation counts or absolute CPU time.

**Question 4.** Are `JFR.dump` and `JFR.stop` the same?

**Answer:** No. Dump writes data from an active recording to a file while the recording can continue running; stop terminates the recording.

**Question 5.** Why are `@Label` and `@Category` helpful yet insufficient for a custom event to appear in a file?

**Answer:** They are metadata for readability and display. A recording must still be active and enabled for the event type, settings/thresholds must be satisfied, and the event must be committed at the proper time.

**Question 6.** When should you use `RecordingFile` vs. `RecordingStream`?

**Answer:** `RecordingFile` reads events from an existing `.jfr` file; `RecordingStream` lets you receive events from the current JVM in near real time. `RecordingStream` was introduced in Java 14 and remains a current API.

**Question 7.** Seeing that `profile.jfc` collects more events than `default.jfc`, should we enable `profile` continuously on all JVMs?

**Answer:** Not by default. Finer collection can increase overhead, storage size, and sensitive data exposure. Use `profile` purposefully, measure impact, and limit retention.

**Question 8.** For a custom event needing to store a `List<Order>`, should you add such a field and expect JFR to serialize every element?

**Answer:** No. The `Event` API only supports a specific set of field types; arbitrary reference types are not automatically serialized by JFR. Store flat fields as needed, such as non-sensitive transaction IDs, counters, and durations.

## Official Reference Documentation

- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): Flight Recorder foundation in OpenJDK (JDK 11).
- [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): introduces event stream processing in JDK 14.
- [Oracle Java 17 — Flight Recorder API Programmer's Guide](https://docs.oracle.com/en/java/javase/17/jfapi/index.html): overview of APIs, events, recordings, configuration, and streaming.
- [Java SE 17 API — `jdk.jfr.Event`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Event.html): creating, timing begin/end, committing, and supported field types.
- [Java SE 17 API — `jdk.jfr` package](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/package-summary.html): event metadata and `enabled`, `threshold`, `period`, `stackTrace` settings.
- [Java SE 17 API — `Recording`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/Recording.html): lifecycle, event configuration, and dump.
- [Java SE 17 API — `RecordingFile`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingFile.html): reading and iterating events from a file.
- [Java SE 17 API — `RecordingStream`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): near-real-time event consumption; `Since: 14`.
- [Oracle Java 17 — `jcmd`](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html): `JFR.start`, `JFR.check`, `JFR.dump`, and `JFR.stop` commands.
- [Oracle Java 17 — `jfr`](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jfr.html): `summary`, `print`, and `metadata` for file analysis.
- [Oracle Java 17 — Troubleshoot Performance Issues Using JFR](https://docs.oracle.com/en/java/javase/17/troubleshoot/troubleshoot-performance-issues-using-jfr.html): investigating CPU, memory, GC, locks, and I/O from recordings.

**Remember:** A **JFR event** is **structured observational evidence of JVM or application behavior**. The value of JFR lies not in the sheer number of events collected, but in combining **event type, timestamp, duration, stack, sampling, configuration, and other system data** to test hypotheses. Collect purposefully, interpret within recording limits, and protect diagnostic data.