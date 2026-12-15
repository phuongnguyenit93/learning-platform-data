# JFR Event Recording Mechanisms and Choosing Recording Configurations by Observation Goal

## 1. Goals and Context

When a Java application runs slowly, increases memory usage, or occasionally exhibits high latency, reading logs alone is often insufficient to determine the root cause. We need to know what the JVM is doing during the incident window: which threads are using CPU, which methods appear frequently on the stack, how long garbage collection lasts, whether threads are waiting on locks or I/O, which classes are being loaded, and which operations allocate many objects.

**Java Flight Recorder (JFR)** is an event recording and performance observability system built into the JDK. JFR collects events from the JVM, platform libraries, and application code; data is saved into a binary **.jfr** file or delivered via a streaming API. Tools such as **jfr** and **JDK Mission Control (JMC)** help filter, aggregate, and analyze recordings.

The lesson **JFR Event Recording Mechanisms and Choosing Recording Configurations by Observation Goal**, in the **JFR Sampling** chapter of the **JAVA_VERSION_JAVA25** path, focuses on:

1. Distinguishing event-based recording, periodic sampling, and duration events.
2. Understanding event settings such as enabled, period, threshold, and stackTrace.
3. Choosing **default.jfc**, **profile.jfc**, or creating a custom JFC based on the goal.
4. Starting, checking, dumping, and stopping a recording at startup or on a running application.
5. Analyzing recordings with the **jfr** command, JMC, and the Java API.
6. Understanding Java 25 JFR enhancements: **JEP 518 Cooperative Sampling**, **JEP 509 CPU-Time Profiling (Experimental)**, and **JEP 520 Method Timing & Tracing**.
7. Controlling overhead, disk size, sensitive data, and sample quality.

**Current scope:** JFR is already part of modern OpenJDK/JDK builds and can be used in Java 25 without unlocking legacy commercial features. Do not use historical instructions requiring **-XX:+UnlockCommercialFeatures** or **-XX:+FlightRecorder**; that workflow is not necessary for JDK 25.

## 2. How JFR Works

JFR captures events with timestamps, durations, and data fields. An event can be emitted when something happens (such as class loading), periodically (such as CPU load sampling), or over a duration (such as a garbage collection cycle).

~~~mermaid
flowchart TD
    A["Application and HotSpot JVM"] --> B["JFR event sources"]
    B --> C["Event settings: enabled / period / threshold / stackTrace"]
    C --> D["JFR recording"]
    D --> E["Repository and .jfr file"]
    E --> F["jfr CLI"]
    E --> G["JDK Mission Control"]
    D --> H["RecordingStream / EventStream API"]
    F --> I["Summary / views / filtered events"]
    G --> J["Timeline / flame graph / event analysis"]
~~~

A single recording can contain many event types simultaneously. For example, one recording may include **jdk.ExecutionSample**, **jdk.GarbageCollection**, **jdk.ThreadPark**, **jdk.FileRead**, and business events defined by the application itself.

| Component | Role |
| --- | --- |
| **Event type** | Defines the event name, data fields, and metadata. |
| **Event instance** | A single recorded event occurrence, including timestamp, thread, and corresponding fields. |
| **Event setting** | Specifies whether an event is enabled or disabled, its frequency, threshold, and stack trace. |
| **Recording** | An event collection session with a specific set of settings. |
| **JFC configuration** | An XML file defining a reusable set of settings. |
| **Repository/chunk** | Where JFR stores data during a recording; the final file typically has a .jfr extension. |
| **Consumer** | A tool or API that reads and analyzes recording data. |

JFR is an event recording system that can be used for profiling and monitoring. It is neither a text logger replacing Logback/SLF4J nor a metrics backend replacing Micrometer/Prometheus. Each tool answers a different set of questions; they can be correlated using timestamps, threads, trace IDs, or appropriate context fields.

## 3. Three Collection Types to Distinguish

### 3.1. Event-Based (Action-Triggered) Events

An event is emitted when a specific action occurs. Examples:

- **jdk.ClassLoad** when the JVM loads a class.
- **jdk.GarbageCollection** when a GC cycle runs.
- **jdk.JavaMonitorEnter** when a thread waits for a monitor.
- **jdk.FileRead** or **jdk.SocketRead** when a corresponding I/O operation occurs.

If a high-frequency event is enabled, the recording can grow rapidly in event count and file size. Select the right group of events for the hypothesis under investigation.

### 3.2. Periodic Sampling

Sampling captures execution state at sampling instants. **jdk.ExecutionSample** is a key event when analyzing methods executing Java code. JFR periodically samples thread stacks, and tools then aggregate sample counts to estimate where the program spends time.

Sampling is statistical. A method appearing in many samples likely accounts for significant execution time, but the sample count is not an exact measurement of invocation count or the absolute duration of every call.

### 3.3. Duration Events

Some events have a start time and duration, such as GC pauses, monitor waits, or file/socket operations. The **threshold** setting can discard events shorter than a specified limit, helping focus on operations likely to impact performance.

| Collection Type | Suitable Question | Risk If Configured Too Broadly |
| --- | --- | --- |
| Action-triggered event | What happened? | Large number of events when the action repeats continuously. |
| Sampling | Which stacks/methods appear frequently during execution? | Overly dense sampling increases overhead and size; overly sparse sampling may miss short segments. |
| Duration event | How long did an operation take? | Not setting a threshold can collect many unnecessary small events. |

## 4. Important Sampling Events

### 4.1. jdk.ExecutionSample

**jdk.ExecutionSample** records a stack snapshot of a thread executing Java code at the sampling instant. It is the standard choice for finding hot methods via sampling.

Key points to remember:

- Threads actively executing Java code can appear in samples.
- Threads waiting on I/O, sleeping, or waiting on locks are generally not counted as threads consuming Java CPU in this event.
- The sampling interval is determined by the JFC configuration/event setting; **default.jfc** and **profile.jfc** may use different values.
- Stack samples only indicate state at sampling instants, not a complete record of every method invocation.

### 4.2. JEP 518 — Cooperative Sampling in Java 25

JEP 518 changes how JFR samples stacks to improve stability. Instead of relying on risky heuristics to parse stacks at arbitrary locations, HotSpot records the sampling request and processes the stack at a **safepoint**, while adjusting to reduce **safepoint bias**.

Benefits:

- Reduces the risk of reading a stack at a point where metadata is not guaranteed to be valid.
- Makes sampling more stable and more scalable.
- Preserves the statistical sampling goal without requiring application source code changes.

JEP 518 also adds the **jdk.SafepointLatency** event to observe the latency for a thread to reach a safepoint. This event is useful when investigating long safepoints or threads that take a long time to respond to a safepoint request.

~~~bash
java -XX:StartFlightRecording:jdk.SafepointLatency#enabled=true,filename=safepoint.jfr -jar app.jar
jfr print --events jdk.SafepointLatency safepoint.jfr
~~~

**Cooperative sampling does not mean all bias disappears.** JEP 518 reduces risk and improves stability; sampling remains a statistical measurement and may still have limitations in certain code regions or thread states.

### 4.3. JEP 509 — CPU-Time Profiling (Experimental)

Java 25 adds the **jdk.CPUTimeSample** event as an **experimental** feature. On supported Linux systems, this event samples based on **CPU time** rather than elapsed wall-clock time alone, allowing it to reflect time spent executing both Java and native code.

Example enabling the event at startup:

~~~bash
java -XX:StartFlightRecording:jdk.CPUTimeSample#enabled=true,filename=cpu-time.jfr -jar app.jar
jfr view cpu-time-hot-methods cpu-time.jfr
~~~

This event:

- Is not enabled by default in standard configurations.
- Is an experimental feature in Java 25.
- Depends on Linux and kernel/JDK vendor support; do not assume availability on Windows or macOS.
- Supports configuring a sampling rate/throttle to regulate event volume.
- Has an accompanying **jdk.CPUTimeSamplesLost** event to record the number of lost samples.

When verifying reliability, inspect both **jdk.CPUTimeSample** and **jdk.CPUTimeSamplesLost**. Do not treat experimental CPU-time profiling as a default replacement for ExecutionSample across all platforms.

### 4.4. JEP 520 — Method Timing & Tracing

Java 25 adds **jdk.MethodTiming** and **jdk.MethodTrace** to measure durations and trace method invocations via instrumentation. This mechanism differs from periodic sampling:

- **ExecutionSample** samples stacks at specific instants.
- **MethodTiming/MethodTrace** observes selected method invocations and can record durations or traces.

Method tracing can generate massive amounts of data if applied to an entire application. Enable it only for specific classes/methods with an appropriate filter, over a short window, and under a test workload. When the question is "which methods consume most of the CPU?", starting with sampling is usually more sensible; when you need to know "how many times is a specific method called and how long does each call take?", method timing/tracing may be appropriate.

## 5. JFC Configurations: default, profile, and custom

JFR provides two built-in configurations in **JAVA_HOME/lib/jfr**:

| Configuration | Goal | Characteristics |
| --- | --- | --- |
| **default.jfc** | Continuous recording and long-term observation. | Collects useful data with low overhead; suitable for keeping continuous recordings active in production. |
| **profile.jfc** | Short-term profiling during investigations. | Collects more information than default; overhead and size may be higher. |
| **custom.jfc** | System-specific observation goals. | Enables only necessary events and settings, using default/profile as a base. |

**Practical choices:**

- Routine monitoring, keeping the last few hours of data: start with **default**.
- Short-term investigation of CPU, allocation, locks, or startup: use **profile**.
- Need a specialized event or altered period/threshold: create a **custom JFC**.
- Do not run a heavy profile long-term just to get "more data"; excess data increases recording cost and makes analysis harder.

If no settings are specified, the JVM uses **default.jfc** as JFR's default configuration. Avoid using an empty/all-events configuration as a default production choice; it can produce huge recordings and significantly increase overhead.

## 6. Understanding the Four Main Event Settings

Each event can be configured with the following settings:

| Setting | Meaning | Example |
| --- | --- | --- |
| **enabled** | Enables or disables the event. | true / false |
| **period** | Time interval between periodic event emissions. | 10 ms, 1 s, everyChunk |
| **threshold** | Records a duration event only if it meets or exceeds the threshold. | 10 ms, 100 ms |
| **stackTrace** | Whether to record a stack trace where the event is committed. | true / false |

**period** applies only to periodic events; not every event can be sampled by period. **threshold** typically applies to duration events. Enabling stack traces helps locate the call site but increases data volume and cost.

Example adjusting several settings at startup:

~~~bash
java -XX:StartFlightRecording:filename=focused.jfr,settings=profile,jdk.ExecutionSample#period=10ms,jdk.FileRead#enabled=true,jdk.FileRead#threshold=10ms -jar app.jar
~~~

In this example, the sampling period is explicitly set for ExecutionSample; FileRead is enabled and records only operations reaching the threshold. Specific values should be tested on real workloads; there is no single optimal period for all applications.

## 7. Starting a Recording at Application Launch

### 7.1. Fixed-Duration Profiling

This is convenient when the application can be restarted in a test/staging environment:

~~~bash
java -XX:StartFlightRecording:filename=profile.jfr,settings=profile,duration=60s -jar app.jar
~~~

The JVM starts recording at launch, stops automatically after 60 seconds, and writes **profile.jfr**. For applications with slow startup, use **delay** to start after an offset:

~~~bash
java -XX:StartFlightRecording:filename=after-startup.jfr,settings=profile,delay=30s,duration=60s -jar app.jar
~~~

### 7.2. Continuous Recording for Production

For long-running processes, configure default settings with age and size limits:

~~~bash
java -XX:StartFlightRecording:filename=continuous.jfr,settings=default,disk=true,maxage=6h,maxsize=500M,dumponexit=true -jar app.jar
~~~

The recording retains data within a bounded window; when limits are exceeded, older chunks can be evicted to make room for new data. When the JVM stops, **dumponexit=true** writes the recording to the specified file.

If you only need temporary in-memory recording dumped on an incident, consider a mode suited to your retention/disk settings; check repository size and dump behavior for that exact configuration. For production, set **maxage** or **maxsize** so recordings do not grow without bound.

## 8. Starting a Recording on a Running JVM with jcmd

Restarting production is not always possible. When proper diagnostic permissions exist and jcmd under the matching user/host can attach to the process:

~~~bash
# List JVMs visible to jcmd
jcmd

# Start a 2-minute profiling recording
jcmd 12345 JFR.start name=incident settings=profile duration=2m filename=incident.jfr

# Check running recordings
jcmd 12345 JFR.check verbose=true

# Dump a snapshot of current data while keeping the recording running
jcmd 12345 JFR.dump name=incident filename=incident-snapshot.jfr

# Stop the recording and write the final file
jcmd 12345 JFR.stop name=incident filename=incident-final.jfr
~~~

Replace **12345** with the PID of the target JVM. The dump and stop commands have different goals: dump captures a recording at the current moment; stop ends the recording. If you only want to capture data and continue monitoring, use dump.

For continuous recording, start a default recording:

~~~bash
jcmd 12345 JFR.start name=continuous settings=default maxage=6h maxsize=500M
~~~

After an incident occurs, dump the most recent data:

~~~bash
jcmd 12345 JFR.dump name=continuous filename=incident-last-hours.jfr
~~~

**Operational note:** attach permissions, container PID namespaces, the JVM user, file write permissions, and security policies can affect jcmd usability. Do not arbitrarily attach to processes outside your administrative authority.

## 9. Creating Custom Configurations with jfr configure

In modern JDKs, use **jfr configure** to create custom JFC files rather than editing the JDK's built-in default/profile files directly.

Example creating a configuration based on profile, sampling ExecutionSample every 10 ms and enabling FileRead with a 10 ms threshold:

~~~bash
jfr configure --input profile.jfc --output focused.jfc jdk.ExecutionSample#period=10ms jdk.FileRead#enabled=true jdk.FileRead#threshold=10ms
~~~

Verify the configuration:

~~~bash
jfr configure --input focused.jfc --output verified.jfc --verbose
~~~

Then use it:

~~~bash
java -XX:StartFlightRecording:filename=focused.jfr,settings=focused.jfc,duration=60s -jar app.jar
~~~

Options and event settings are passed as **name=value**. To view exact syntax for your installed JDK:

~~~bash
jfr help configure
~~~

You can use **--interactive** to build a configuration via prompts. If a project uses a custom JFC, store that file in version control and document its goal, owner, enabled events, and rationale for chosen periods/thresholds. Do not edit **default.jfc** or **profile.jfc** directly in the JDK directory, as JDK updates may overwrite them.

## 10. Creating Recordings via the Java API

When automated recording is needed in tests, integration harnesses, or internal tooling, use **jdk.jfr.Recording**:

~~~java
import java.nio.file.Path;
import java.time.Duration;
import jdk.jfr.Configuration;
import jdk.jfr.Recording;

public final class RecordingApiDemo {

    public static void main(String[] args) throws Exception {
        Configuration profile = Configuration.getConfiguration("profile");

        try (Recording recording = new Recording(profile)) {
            recording.setName("checkout-profile");
            recording.setMaxAge(Duration.ofMinutes(5));
            recording.setMaxSize(100L * 1024 * 1024);

            recording.enable("jdk.ExecutionSample")
                    .withPeriod(Duration.ofMillis(10));
            recording.enable("jdk.FileRead")
                    .withThreshold(Duration.ofMillis(10))
                    .withoutStackTrace();

            recording.start();

            runWorkload();

            recording.stop();
            recording.dump(Path.of("checkout-profile.jfr"));
        }
    }

    private static void runWorkload() {
        // Replace with a realistic test workload.
    }
}
~~~

This example configures events before calling **start()** so the recording begins with a consistent set of settings. **setMaxAge** and **setMaxSize** bound data retained in the repository; **dump** writes data to a file after the recording has stopped.

If using the module system, the module containing this code must declare **requires jdk.jfr;** in module-info. On the classpath, simply use a JDK that includes the JFR module.

### Defining Custom Application Events

JFR does not only record JVM events. Applications can define events to put concise business data on the same timeline:

~~~java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;

public final class OrderEvents {

    @Name("com.example.OrderProcessed")
    @Label("Order Processed")
    @Category({"Application", "Orders"})
    static class OrderProcessed extends Event {
        @Label("Order Type")
        String orderType;

        @Label("Result")
        String result;
    }

    static void record(String orderType, String result) {
        OrderProcessed event = new OrderProcessed();
        if (event.isEnabled()) {
            event.orderType = orderType;
            event.result = result;
            event.commit();
        }
    }
}
~~~

Record only fields needed for diagnostics, such as business type or high-level status. Avoid recording access tokens, passwords, full request bodies, personal data, or customer identifiers without appropriate justification and retention policies.

## 11. Reading Recordings with the jfr Tool

The JDK provides the **jfr** command to inspect metadata, statistics, filtered events, and summaries:

~~~bash
# Recording summary: duration, size, event counts
jfr summary profile.jfr

# View hot methods from sampling
jfr view hot-methods profile.jfr

# Print only execution samples
jfr print --events jdk.ExecutionSample profile.jfr

# Print a GC event category
jfr print --categories GC profile.jfr

# View event metadata contained in the recording
jfr metadata profile.jfr
~~~

Available views depend on the JDK version and the event types present in the recording. Use:

~~~bash
jfr help view
jfr view all-views profile.jfr
jfr view types profile.jfr
~~~

If machine-readable output is needed for automation:

~~~bash
jfr print --json --events jdk.ExecutionSample profile.jfr
~~~

**Do not print all events of a large recording to the terminal** unnecessarily. Use filters by event/category, stack depth, and time range to keep output manageable.

### Analyzing with JDK Mission Control

JMC provides a GUI for viewing timelines, hot methods, allocations, GC, thread states, locks, and custom events. A typical workflow:

1. Open the **.jfr** file in JMC.
2. Check the overview for duration, event count, and data quality.
3. Open **Method Profiling/Hot Methods** to find frequently appearing stacks.
4. Check **Threads** to distinguish threads running on CPU from threads waiting on locks/I/O.
5. Check **Garbage Collections/Memory** if allocation or GC issues are suspected.
6. Select a specific time range and correlate related events.

JMC is a separate analysis tool, not a component required to run inside production processes. You can use the **jfr** CLI in CI to inspect files and JMC on an analysis workstation.

## 12. Event Streaming for Continuous In-Code Observation

**RecordingStream** lets you receive events within the same JVM without waiting for a file to be written before analyzing:

~~~java
import java.time.Duration;
import jdk.jfr.Configuration;
import jdk.jfr.consumer.RecordingStream;

public final class JfrStreamDemo {

    public static void main(String[] args) throws Exception {
        Configuration config = Configuration.getConfiguration("default");

        try (var stream = new RecordingStream(config)) {
            stream.enable("jdk.CPULoad")
                    .withPeriod(Duration.ofSeconds(1));
            stream.enable("jdk.GarbageCollection");

            stream.onEvent("jdk.CPULoad", event ->
                    System.out.println("CPU load event: " + event));
            stream.onEvent("jdk.GarbageCollection", event ->
                    System.out.println("GC event: " + event));

            stream.startAsync();
            Thread.sleep(10_000);
        }
    }
}
~~~

In this example, the stream uses the default configuration, sets the CPULoad period to one second, registers callbacks for two events, and runs asynchronously for ten seconds. Exiting try-with-resources closes the stream.

Callbacks should execute quickly. If a callback performs slow I/O or heavy data processing, the consumer itself can become a bottleneck. When deep analysis is needed, write the recording to a file and process it in a separate pipeline.

**RecordingStream** suits observability tooling or integration tests. For collecting from a remote JVM over JMX, see **RemoteRecordingStream** and the **jdk.management.jfr** module; proper authentication and authorization are required on management endpoints.

## 13. Choosing Configurations by Observation Goal

No single configuration is optimal for every situation. Start from the question you need to answer:

| Goal | Starting Configuration / Event Group | How to Read Results |
| --- | --- | --- |
| Long-term monitoring needing data near an incident | **default.jfc**, continuous recording, maxage/maxsize | Dump recording after the incident, correlate timeline and events near the failure time. |
| Finding methods consuming Java CPU | **profile.jfc**, jdk.ExecutionSample | Hot methods, stack traces, sample distribution. |
| Finding CPU time including native code on Linux | **jdk.CPUTimeSample** (experimental Java 25) | CPU-time hot methods and CPUTimeSamplesLost. |
| Investigating safepoint latency | **jdk.SafepointLatency** | Stacks and time taken for threads to reach safepoints. |
| Finding GC pauses or allocation pressure | GC/allocation events in profile or custom JFC | GC timeline, allocation by site/class. |
| Finding thread contention | JavaMonitorEnter, ThreadPark, ThreadSleep, and related events | Thread states, stack traces, and wait durations. |
| Finding slow I/O | FileRead/FileWrite/SocketRead/SocketWrite with appropriate thresholds | Event durations, threads, and stack traces. |
| Measuring a specific method | JEP 520 MethodTiming/MethodTrace with narrow filter | Invocation counts, durations, and stacks for the target method. |
| Tracking custom business logic | Custom JFR Event | Correlate business timeline with JVM events. |

### Quick-Selection Questions

- If you only know the application is slow without a clear cause: start with **profile.jfc** for a short duration.
- If incidents are rare and you need data captured beforehand: enable **default.jfc** continuous recording with bounded retention.
- If high CPU is suspected: inspect ExecutionSample first; try CPUTimeSample only on Linux while accepting its experimental status.
- If CPU is low yet requests are slow: focus on thread waiting, monitors, socket/file I/O, GC pauses, and dependency latency.
- If a suspect method is already identified: consider MethodTiming/MethodTrace or a custom event with a narrow scope.

## 14. Overhead, Frequency, and Sample Quality

### 14.1. Sampling Frequency

Shorter sampling intervals yield more samples and higher visibility into short execution segments, but overhead and recording size can also increase. Too long an interval may miss short-lived methods; too short an interval can perturb the workload being measured.

Do not interpret a single sample as a method call. To read results properly:

- Look at proportions and sample counts within the same recording.
- Check the recording duration and the actual window during which the workload ran.
- Compare multiple runs under identical conditions.
- Read full stacks and thread states rather than only a single method name at the top of a table.

### 14.2. Threshold and Stack Trace

Thresholds filter out overly short duration events. If set too high, important yet brief operations disappear. If set too low or to 0 on high-frequency events, the recording can grow rapidly.

Stack traces help identify call sites but increase cost and data volume. For events where only counts or durations need to be aggregated, stack traces can be disabled. For rare events or when finding the caller is required, keeping stack traces can be worthwhile.

### 14.3. Overhead Is Not Constant

JFR is designed for production use, yet overhead depends on event settings, period, stack depth, recording duration, thread count, event rate, and workload type. **default.jfc** targets low overhead for continuous recording; **profile.jfc** collects more data and has greater impact. Measure overhead in staging under a production-like workload before enabling heavy configurations on critical systems.

## 15. Security and Privacy of Recordings

A **.jfr** file can contain:

- Class, package, and method names, as well as stack paths.
- Thread names, host/process metadata, and environment information.
- Strings or fields emitted by custom application events.
- Data from which internal structure or business behavior can be inferred.

Therefore:

1. Restrict read permissions on recording files; never upload production files to public repositories.
2. Do not log passwords, tokens, session cookies, secrets, or sensitive request payloads into custom events.
3. Use synthetic or anonymized data in training and profiling whenever possible.
4. Bound **maxage**, **maxsize**, retention duration, and deletion procedures.
5. When sharing files for support, filter events or scrub unnecessary data with appropriate JFR tools.
6. Do not enable path-to-GC-roots unless investigating a memory leak; this feature can incur significant pause time.
7. Protect jcmd/JMX/remote recordings with proper OS permissions and authentication.

Example using the scrub tool to create a filtered file:

~~~bash
jfr scrub --exclude-events "com.example.SensitiveEvent" production.jfr production-scrubbed.jfr
~~~

Scrub removes events matching filters; it does not automatically ensure all sensitive data inside remaining events is anonymized. Inspect the output recording before sharing.

## 16. Common Issues and Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| No .jfr file found after run | Recording not stopped, missing dumponexit, or unwritable path. | Use explicit duration/filename, stop/dump properly, verify directory permissions. |
| File exists but has no ExecutionSample | Profile not enabled or workload did not execute Java code during recording. | Check settings, period, duration, and workload. |
| Threads waiting on I/O missing from ExecutionSample | ExecutionSample samples threads executing Java code. | Inspect socket/file I/O events, ThreadPark, or thread states. |
| Recording is too large | Too many events enabled, overly dense sampling, or unbounded retention. | Switch to default, increase period/threshold, limit maxage/maxsize. |
| Profile lacks stack traces | Event's stackTrace setting disabled or event does not support stack traces as expected. | Check JFC and stackTrace setting for that event. |
| CPUTimeSample does not appear | Experimental event not enabled, non-Linux platform, or unsupported runtime. | Verify JDK/vendor/kernel, enable event, and check metadata. |
| CPUTimeSamplesLost increases | Sampler dropped samples under load or system limits. | Check throttle, CPU load, kernel, and reliability before interpreting profile. |
| jcmd cannot attach | Wrong PID, different user, container namespace, or attach restricted. | Run as matching user/namespace, verify PID and attach policy. |
| JMC cannot open file | File incomplete, corrupted, or JMC too old. | Inspect with jfr summary, update to a compatible JMC version. |
| Custom JFC is not applied | Incorrect path or invalid event setting name/value. | Use jfr configure --verbose, jfr help configure, and JFR logs. |
| Recording noticeably slows application | Heavy profile configuration, many stack traces, or high event rate. | Narrow events, raise threshold/period, shorten duration, and re-measure. |
| Expected method missing from hot methods | Workload did not invoke method or sampling duration too short. | Send representative workload and record longer; consider filtered method timing if appropriate. |

### Quick Investigation Workflow

1. State the question to answer clearly: CPU, allocation, GC, locks, I/O, or a specific method.
2. Choose **default** or **profile** appropriately; set duration and size limits.
3. Verify the recording contains expected events using **jfr summary** and **jfr print**.
4. If data is missing, check enabled/period/threshold/stackTrace settings and the workload.
5. If overhead is suspected, compare against a default recording or reduce event rates.
6. When using new JDK 25 features, confirm JDK vendor/platform and stable vs. experimental status.
7. Record JDK version, OS/CPU, JVM options, JFC file, and incident timestamp for reproducibility.

## 17. Practical Exercises and Self-Check Questions

### Exercise A — Profile a Small Application

1. Run a Java application containing a CPU loop and an I/O operation.
2. Start a recording using **profile.jfc** for 60 seconds.
3. Open the file in JMC or inspect with **jfr summary**, **jfr view hot-methods**, and **jfr print**.
4. Identify the hot method and corresponding I/O events.

**Pass criteria:** explain the difference between stack samples and duration events; do not treat sample counts as exact invocation counts.

### Exercise B — Continuous Recording

Launch a long-running process with **default.jfc**, setting maxage and maxsize. Use jcmd to check, dump a snapshot while keeping the recording active, then stop it and compare the two files.

**Pass criteria:** manage the recording lifecycle without restarting the application.

### Exercise C — Create a Custom JFC

Create a configuration based on **profile.jfc**, modifying ExecutionSample's period and FileRead's threshold. Re-run the same workload and compare file size and detail level.

**Pass criteria:** explain the impact of each setting without modifying the JDK's original configuration files.

### Exercise D — Compare Sampling and Method Timing

Use ExecutionSample to locate hot methods. After selecting a specific method, create a separate recording with MethodTiming/MethodTrace and a narrow filter for that method.

**Pass criteria:** distinguish statistical sampling from instrumented invocation data, and explain overhead and appropriate scope.

### Exercise E — CPU-Time Profiling on Linux

On a supported JDK 25/Linux environment, enable **jdk.CPUTimeSample**, inspect **cpu-time-hot-methods**, and check **jdk.CPUTimeSamplesLost**. Compare with ExecutionSample under the same workload containing both Java and native code.

**Pass criteria:** document the experimental status and platform constraints; do not generalize Linux results to Windows/macOS.

### Exercise F — Custom Application Event

Create an **OrderProcessed** event with fields for business type and general outcome. Record events under a test workload, open the JFR file, and verify the event appears alongside GC/ExecutionSample on the timeline.

**Pass criteria:** avoid recording personal data or secrets; know how to correlate application activity with JVM activity.

### Self-Check Questions

1. How does JFR differ from text logs and metrics in purpose and data structure?
2. How does event-based recording differ from periodic sampling?
3. Why does ExecutionSample not directly reflect time spent waiting on I/O?
4. What two scenarios are default.jfc and profile.jfc best suited for?
5. How do period, threshold, and stackTrace affect event count and cost?
6. How does JEP 518 improve stack sampling, and what does safepoint bias still mean?
7. What limitations does JDK 25's jdk.CPUTimeSample have compared to ExecutionSample?
8. Why is it important to check CPUTimeSamplesLost?
9. When are MethodTiming/MethodTrace more suitable than sampling?
10. Why does a continuous recording need maxage or maxsize?
11. When should you use jcmd instead of StartFlightRecording?
12. Why should sensitive tokens or request bodies not be written into custom JFR events?

## 18. Official References

- [JFR Diagnostic Tools — Java SE 25](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): continuous recordings, timed recordings, and diagnostic tools.
- [The java Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): StartFlightRecording options and settings configuration.
- [The jcmd Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): JFR.start, JFR.check, JFR.dump, and JFR.stop.
- [The jfr Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): configure, summary, view, print, metadata, and scrub.
- [JFR Configuration and Event Settings — Java SE 25](https://docs.oracle.com/en/java/javase/25/jfapi/configuration.html): enabled, period, threshold, stackTrace, and JFC.
- [EventSettings — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): configuring events via the Java API.
- [Recording — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html): creating, running, stopping, and dumping recordings.
- [RecordingStream — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): receiving event streams in-process.
- [JEP 518 — JFR Cooperative Sampling](https://openjdk.org/jeps/518): improving stack sampling stability and scalability.
- [JEP 509 — JFR CPU-Time Profiling (Experimental)](https://openjdk.org/jeps/509): CPU-time sampling events in Java 25.
- [JEP 520 — JFR Method Timing & Tracing](https://openjdk.org/jeps/520): new method timing/tracing events.
- [What's New for JFR in JDK 25 — Inside Java](https://inside.java/2025/06/03/new-jfr-jdk25/): overview of JFR changes in Java 25.

**Currency note:** JFR, JFC configurations, jcmd, the jfr CLI, and the Recording API are actively maintained mechanisms in Java 25. JEP 518 and JEP 520 are Java 25 enhancements; JEP 509 CPU-time profiling remains experimental and Linux-only in Java 25. When deploying on other JDK vendors, verify actual event availability and support before relying on experimental features.

**Deliverables:** a JFR file generated using default/profile or a custom JFC; the start/check/dump/stop commands used; summary and hot-method/event filter results; a table explaining the rationale for each chosen setting; plus notes on overhead, JDK/platform, and removed sensitive data. These artifacts demonstrate your ability to choose recording settings by observation goal and interpret JFR data in a Java 25 environment.
