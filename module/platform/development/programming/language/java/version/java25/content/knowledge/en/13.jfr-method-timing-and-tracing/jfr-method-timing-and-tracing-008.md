# Designing a Workflow to Enable Short-Term Diagnostics, Gather Evidence, and Disable Configurations

## 1. Objective: Time-Bounded Diagnosis Leaving Verifiable Evidence

When a Java service experiences rising latency, high CPU, lock contention, or abnormal I/O, operations teams need sufficiently detailed data to find the root cause. Enabling every event, keeping recordings open indefinitely, or adding dense logging can elevate overhead, generate sensitive data, and turn diagnostics itself into an operational risk.

**JDK Flight Recorder (JFR)** is the event collection framework built into the JVM. JFR can start a recording at JVM launch or while an application is running, record timestamped events, cap duration and size, and write a file for post-mortem analysis. A sound workflow must answer four questions:

1. Which types of data need to be enabled to test the hypothesis?
2. Where should it be enabled, for how long, and under what resource limits?
3. How is evidence stored, verified, and shared?
4. How do we confirm the recording has stopped and temporary configurations have been reverted?

The lesson **Designing a Workflow to Enable Short-Term Diagnostics, Gather Evidence, and Disable Configurations** belongs to the **JFR Method Timing and Tracing** chapter in the **JAVA_VERSION_JAVA25** module. It uses JFR, `jcmd`, `jfr`, JDK Mission Control (JMC), and the official Java 25 JFR API. The guidance prioritizes per-recording configuration, fixed-duration collection, and recording sufficient metadata to verify outcomes.

### After This Lesson, You Can

1. Distinguish JFR recordings, event settings, recording templates, and JVM flags.
2. Choose `default.jfc` or `profile.jfc` according to goal and overhead budget.
3. Start short-lived recordings at JVM launch or attach to a running JVM.
4. Use `JFR.check`, `JFR.dump`, and `JFR.stop` with their exact semantics, avoiding accidental data loss.
5. Collect method samples, duration events, lock, thread, allocation, GC, and I/O events tailored to the investigative question.
6. Create selective custom JFR duration events for key business operations.
7. Save `.jfr` files, verify integrity, analyze via CLI/JMC, and log metadata.
8. Stop the exact target recording, inspect remaining active recordings, and revert all temporary diagnostic settings.
9. Manage overhead, access permissions, sensitive data, and evidence file lifecycle.

> **Version Scope:** this lesson uses JFR and diagnostic tools from HotSpot JDK 25. JFR is a standard technology in the JDK. Examples require no preview APIs, do not rely on legacy profiler flags, and do not replace framework distributed tracing tools. Event names and overhead levels must be verified against the actual JDK distribution, event metadata, and real workload.

## 2. How Do JFR Recordings, Events, and Settings Differ?

JFR is the event collection framework built into the JVM. A **recording** is a collection session with its own configuration and lifecycle. Within a recording, JFR records only events enabled by its settings.

| Component | Meaning | Example |
| --- | --- | --- |
| JFR runtime | In-JVM event recording engine | HotSpot Flight Recorder |
| Recording | A named collection session with duration, limits, and state | `incident-2026-11-27` |
| Event | Recorded data with timestamp, duration, or payload | `jdk.ExecutionSample`, `jdk.JavaMonitorEnter` |
| Event setting | Controls whether event is recorded, threshold, period, stack trace | `jdk.JavaMonitorEnter#threshold=10ms` |
| JFC configuration | Named collection of event settings | `default.jfc`, `profile.jfc` |
| Recording file | File holding captured data | `incident.jfr` |
| JFR CLI/JMC | Tools to read, view, and analyze files | `jfr summary`, JDK Mission Control |

One recording can run concurrently with other recordings. When one recording stops, remaining recordings continue collecting their own events. Always assign distinct names and stop only the recording you created.

### 2.1. Events Have Three Common Timing Shapes

| Event Shape | How It Records | Example Question |
| --- | --- | --- |
| Instant event | Records a point in time | When did a thread park, exception, or state transition occur? |
| Duration event | Has start and end timestamps | How long did a lock wait, socket read, or operation take? |
| Sample event | Captures periodic snapshots | Which methods were threads executing at sampled points? |

Do not confuse **samples** with **method timing**. `jdk.ExecutionSample` shows stacks observed at sample points; it does not accurately measure the duration of individual invocations. If you need to measure the duration of a business operation, use an appropriate duration event or create a custom event at selective boundaries.

### 2.2. Recording Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> New
    New --> Running: start / JFR.start
    Running --> Stopped: stop / JFR.stop
    Running --> Stopped: duration expires
    Stopped --> Closed: close / release
    Closed --> [*]
~~~

For recordings managed by `jcmd`, each control command has specific semantics:

- `JFR.start`: creates and starts a recording.
- `JFR.check`: inspects status and settings.
- `JFR.dump`: writes a snapshot of current data; the recording keeps running.
- `JFR.stop`: stops the recording and writes a file if a destination path is supplied; if no file is specified per stop syntax, data may be discarded.
- `JFR.configure`: changes certain global JFR parameters; many parameters can only be set before JFR is initialized.

The operational sections below rely on `JFR.start`, `JFR.check`, `JFR.dump`, and `JFR.stop` as the primary steps.

## 3. Choosing the Right Configuration Before Enabling

The JDK provides two common recording templates inside `JAVA_HOME/lib/jfr`:

| Template | Purpose | Characteristics |
| --- | --- | --- |
| `default.jfc` | Continuous recording or long-term monitoring | Collects a useful set of events with low overhead |
| `profile.jfc` | Short-term profiling when deep detail is needed | Collects more events and may incur higher overhead |

**Choose `default.jfc`** when retaining background telemetry over long periods or when the exact time of an incident is unknown. **Choose `profile.jfc`** when you already have a hypothesis and need a short profiling window to observe methods, allocations, locks, or I/O in greater detail.

There is no fixed overhead figure for every application. Actual cost depends on enabled events, thresholds, call frequency, stack traces, workload, JDK build, and runtime environment. Measure in staging or canary before using dense configurations in production.

### 3.1. Settings Selection Matrix by Question

| Question | Data to Inspect First | Notes |
| --- | --- | --- |
| High CPU, hot methods unknown | `jdk.ExecutionSample` | Sampling is statistical, not an invocation counter |
| How long a specific method takes | Custom duration event or suitable instrumentation | Instrument only necessary boundaries |
| Threads waiting on locks | `jdk.JavaMonitorEnter` | Pick a suitable threshold to avoid excessive events |
| Threads parked or waiting on sync | `jdk.ThreadPark` | Correlate thread state and call stack |
| Slow socket I/O | `jdk.SocketRead`, `jdk.SocketWrite` | Check thresholds and event payloads |
| Slow file I/O | `jdk.FileRead`, `jdk.FileWrite` | Separate filesystem latency from post-I/O processing |
| GC pauses | GC events, e.g., `jdk.GCPhasePause` | Correlate heap, allocation, and throughput |
| Allocation pressure | `jdk.ObjectAllocationSample` and suitable allocation events | Allocation sampling does not count every object |
| Virtual thread pinned | `jdk.VirtualThreadPinned` if supported by runtime | Verify actual JDK and settings |

This list is a starting point. Confirm available events in your running JDK with `jfr metadata` or JMC; never assume every distribution and configuration shares identical event settings.

### 3.2. Enable Only Needed Events

Do not enable every event with a zero threshold just to “have as much data as possible”. High-frequency events or deep stack traces can bloat recordings and impact the workload.

For example, if your hypothesis is long lock contention, start with `jdk.JavaMonitorEnter` and an appropriate threshold. If slow socket reads are suspected, enable the corresponding socket events and collect only across a representative window.

You can add settings to a recording without editing templates installed in the JDK. With `jcmd`, event settings take the form:

~~~text
<event-name>#<setting-name>=<value>
~~~

To add a setting for an event not present in the template, prefix the event name with `+` in `jcmd` syntax:

~~~text
+com.example.OrderOperation#enabled=true
~~~

Do not edit `default.jfc` or `profile.jfc` directly inside `JAVA_HOME/lib/jfr`. If a custom template is needed, create a versioned copy and review it properly.

## 4. Preparation Before Enabling Diagnostics

A useful recording ties to a concrete incident or hypothesis. Before running commands, record:

- Incident/ticket ID or investigation title.
- Service, environment, instance/pod, and process ID.
- JDK version, application build, and runtime configuration.
- Timezone and planned start/end times.
- Observed symptoms: CPU, latency, error rate, lock waits, or I/O.
- Workload that needs to appear within the recording window.
- Event settings to enable and rationale.
- Recording owner, storage location, and retention period.

### 4.1. Ensuring Tools Target the Right JVM

On the same host as the JVM, run:

~~~bash
java -version
jcmd -l
jcmd <pid> VM.version
jcmd <pid> help JFR.start
~~~

Replace `<pid>` with the actual PID. `jcmd` must run on the same machine under an effective user/group matching the JVM process. In containers, PIDs may differ from host-visible PIDs; `jcmd -l` will not necessarily list processes inside separate containers. When needed, inspect PIDs in the target process namespace.

Never run commands against an unverified PID. When multiple instances share the same main class, specify the exact PID rather than the class name so diagnostic commands are not broadcast to multiple processes.

### 4.2. Checking Already-Running Recordings

~~~bash
jcmd <pid> JFR.check
~~~

If other recordings exist, inspect their names, IDs, durations, and settings before starting a new one. Do not stop recordings owned by monitoring systems or other teams.

To view detailed event settings:

~~~bash
jcmd <pid> JFR.check verbose=true
~~~

This command shows which events are already enabled and detects active recordings targeting the same goal.

### 4.3. Preparing the Evidence Directory

Example on Windows:

~~~powershell
New-Item -ItemType Directory -Force -Path D:\jfr-evidence\INC-2026-042
~~~

Example on Linux:

~~~bash
mkdir -p /var/tmp/jfr-evidence/INC-2026-042
~~~

The directory should have restricted permissions. JFR files can contain class names, method names, stack traces, thread names, I/O addresses, and custom event payloads. Treat files as internal diagnostic data, never assuming they are public-safe.

## 5. Starting a Recording on a Running JVM with jcmd

This approach fits services already in production that cannot be restarted.

Example starting a profile recording capped at 5 minutes with age and size limits:

~~~bash
jcmd <pid> JFR.start name=incident-INC-2026-042 settings=profile duration=5m maxage=10m maxsize=256M filename=/var/tmp/jfr-evidence/INC-2026-042/incident.jfr
~~~

In PowerShell:

~~~powershell
jcmd <pid> JFR.start name=incident-INC-2026-042 settings=profile duration=5m maxage=10m maxsize=256M filename=D:\jfr-evidence\INC-2026-042\incident.jfr
~~~

`duration=5m` acts as a safety cap so the recording stops automatically if the operator forgets to stop it. `maxage` and `maxsize` cap disk data retained when `disk=true` (the default). `maxsize` must be compatible with JFR chunk limits; if the JVM sets a non-default `maxchunksize`, verify this constraint before running.

`filename` specifies the output file when the recording stops. When stopping manually, pass `filename` explicitly again to `JFR.stop` to avoid ambiguity or lost data.

### 5.1. Checking the Recording After Launch

~~~bash
jcmd <pid> JFR.check name=incident-INC-2026-042 verbose=true
~~~

Verify:

1. Correct recording name.
2. Running state.
3. Requested `profile` template or settings.
4. Correct duration and size limits.
5. Any specially enabled events actually appear in settings.

If `JFR.start` returns an error, read the cause and check active recordings before retrying. Never launch duplicate recordings just because the first command returned an unclear message.

### 5.2. Enabling Additional Targeted Events

Example enabling a lock event with a 10 ms threshold in a short recording:

~~~bash
jcmd <pid> JFR.start name=lock-investigation settings=profile duration=3m filename=/var/tmp/jfr-evidence/lock-investigation.jfr jdk.JavaMonitorEnter#threshold=10ms
~~~

If the event is absent from the template, add the setting using `+`:

~~~bash
jcmd <pid> JFR.start name=order-operation settings=profile duration=3m filename=/var/tmp/jfr-evidence/order-operation.jfr +com.example.OrderOperation#enabled=true
~~~

For custom events, the event class must already be loaded by the application and its event name must match the setting. Verify via `JFR.check verbose=true` or inspect metadata after dumping.

Do not reuse one boilerplate command for every incident type. Choose events and thresholds based on your hypothesis, not merely because the command runs.

## 6. Starting a Recording at JVM Launch

If an issue occurs during startup, warmup, or a fixed interval after launch, configure the recording at startup.

~~~bash
java -XX:StartFlightRecording:name=startup-investigation,settings=profile,delay=10s,duration=180s,filename=/var/tmp/startup-investigation.jfr -jar app.jar
~~~

In PowerShell:

~~~powershell
java '-XX:StartFlightRecording:name=startup-investigation,settings=profile,delay=10s,duration=180s,filename=D:\jfr-evidence\startup-investigation.jfr' -jar app.jar
~~~

Parameters:

- `name`: recording name.
- `settings`: template or JFC file.
- `delay`: wait before starting.
- `duration`: recording length.
- `filename`: file written when the recording ends.

Set a finite `duration`. Avoid configuring indefinite recordings with `duration=0s` for short investigations. If continuous recording is needed, establish clear `maxage`, `maxsize`, storage location, and dump mechanisms.

### 6.1. Use default or profile at Launch?

- `default`: fits keeping background telemetry with low overhead.
- `profile`: fits short investigative windows gathering extra method and runtime detail.
- Custom JFC: use only when specific events/thresholds are needed that standard templates do not cover.

Do not leave `profile` enabled indefinitely “just in case an error happens”. If continuous retention is needed, consider a bounded `default` recording and spin up a short `profile` recording only during investigations.

## 7. Snapshotting a Recording Without Stopping It

Sometimes you need evidence at a point in time while keeping the recording running to observe subsequent behavior. Use `JFR.dump`:

~~~bash
jcmd <pid> JFR.dump name=incident-INC-2026-042 filename=/var/tmp/jfr-evidence/INC-2026-042/snapshot-01.jfr
~~~

`JFR.dump` writes current data to a file while **the recording keeps running**. You can dump multiple snapshots to separate filenames to compare intervals.

You can bound the dumped timespan using `begin` and `end`:

~~~bash
jcmd <pid> JFR.dump name=incident-INC-2026-042 begin=-5m filename=/var/tmp/jfr-evidence/INC-2026-042/last-five-minutes.jfr
~~~

`begin` and `end` accept timestamps parsed by `java.time` or supported relative-time syntax. Check `jcmd <pid> help JFR.dump` on your exact JDK before using special time values. A safe, common example is `begin=-5m` with a dedicated `filename`.

Never overwrite earlier snapshots. Name each file with a timestamp or sequence number so prior evidence is preserved.

## 8. Stopping a Recording and Saving the File Properly

Once sufficient data has been collected, stop the exact recording:

~~~bash
jcmd <pid> JFR.stop name=incident-INC-2026-042 filename=/var/tmp/jfr-evidence/INC-2026-042/incident-final.jfr
~~~

In PowerShell:

~~~powershell
jcmd <pid> JFR.stop name=incident-INC-2026-042 filename=D:\jfr-evidence\INC-2026-042\incident-final.jfr
~~~

**Key Point:** `JFR.stop` terminates the recording. If no file path is provided per stop syntax, recorded data may be discarded. Always specify the exact recording name and explicit destination `filename` when preserving evidence.

Even if `filename` was configured at recording start, explicitly specifying the destination path on the stop command makes runbooks easier to review and avoids relying on assumptions about earlier settings.

### 8.1. Confirming the Recording Has Stopped

~~~bash
jcmd <pid> JFR.check
~~~

Verify the target recording is no longer in the RUNNING state. If other recordings remain, verify their owners and purpose; never stop all recordings indiscriminately with a blanket command.

### 8.2. When a Recording Expires by Duration

When a recording finishes via `duration`, verify the output file was created and has size greater than zero. If the file is missing, check `filename`, recording status, JVM logs, and earlier `JFR.check` output. Never assume a recording was saved merely because its duration elapsed.

### 8.3. Distinguishing dump and stop

| Command | Result | Recording After Command |
| --- | --- | --- |
| `JFR.check` | Inspect recordings and settings | Unchanged |
| `JFR.dump` | Export snapshot to file | Still running |
| `JFR.stop` | Stop recording; save file if filename provided | Stopped |
| `JFR.configure` | Modify JVM-level JFR parameters | Not a recording stop command |

A frequent operational mistake is calling `JFR.dump` and assuming the recording stopped, or calling `JFR.stop` without a filename. Runbooks must state the exact command for every step.

## 9. Gathering Verifiable Evidence

A `.jfr` file is the primary artifact, yet interpreting it properly requires accompanying metadata:

| Metadata | Example |
| --- | --- |
| Incident ID | `INC-2026-042` |
| Service / instance | `orders-api / pod-7c9...` |
| PID | PID in process namespace |
| JDK | `25.0.x`, vendor/build |
| App build | Git commit or artifact version |
| Recording name | `incident-INC-2026-042` |
| Settings | `profile` + event overrides |
| Start/end time | ISO-8601 with timezone |
| Workload | request count, operation type, estimated load |
| File | path, size, checksum if required by process |
| Collector | owner or responsible team |
| Limitations | short recording, missing events, unrepresentative workload |

You can verify the file using PowerShell:

~~~powershell
Get-Item D:\jfr-evidence\INC-2026-042\incident-final.jfr |
    Select-Object FullName, Length, LastWriteTime
Get-FileHash D:\jfr-evidence\INC-2026-042\incident-final.jfr -Algorithm SHA256
~~~

On Linux:

~~~bash
ls -lh /var/tmp/jfr-evidence/INC-2026-042/incident-final.jfr
sha256sum /var/tmp/jfr-evidence/INC-2026-042/incident-final.jfr
~~~

Checksums detect file modification during transit; they do not secure the file or conceal sensitive data.

### 9.1. Inspecting Files with the JFR CLI

~~~bash
jfr summary incident-final.jfr
jfr metadata incident-final.jfr
~~~

`jfr summary` reports duration and event counts. `jfr metadata` prints the metadata/event schema inside the recording. If the file cannot be read or lacks expected events, verify the recording before drawing conclusions.

Print selected needed events:

~~~bash
jfr print --events jdk.ExecutionSample,jdk.JavaMonitorEnter,jdk.ThreadPark incident-final.jfr
~~~

For custom events:

~~~bash
jfr print --events com.example.OrderOperation incident-final.jfr
~~~

You can export JSON when an analysis pipeline needs machine-readable output:

~~~bash
jfr print --json --events jdk.ExecutionSample incident-final.jfr
~~~

Do not dump an entire large recording to the terminal. Filter by event or time range, or use JMC to browse via tables and call trees.

## 10. Reading Evidence by Hypothesis

After validating the file, analyze according to the initial question. Do not start by reading every event sequentially.

### 10.1. High CPU

- Open Method Profiling or hot methods in JMC.
- Inspect `jdk.ExecutionSample` and call trees.
- Locate methods appearing frequently on stacks.
- Correlate with concurrent throughput, request rate, and CPU metrics.
- Check inlined frames, thread states, and workload.
- Do not treat sample counts as absolute invocation counts or absolute method times.

### 10.2. Lock Contention

- Inspect `jdk.JavaMonitorEnter`.
- Check duration, monitor class, and stack trace.
- Identify lock-holding and lock-waiting threads where event data shows them.
- Check whether thresholds excluded short waits.
- Do not lower thresholds too far when only looking for long contention.

### 10.3. Slow I/O

- Inspect `jdk.SocketRead`, `jdk.SocketWrite`, `jdk.FileRead`, or `jdk.FileWrite` if enabled.
- Correlate duration with endpoint, peer, file, and stack trace.
- Distinguish I/O wait time from post-read processing time.
- Do not log sensitive application payloads just to find a slow socket.

### 10.4. Allocation and GC

- Correlate allocation events with GC events and heap behavior.
- Distinguish allocation samples from exact object counts.
- Inspect GC phases and pause durations.
- If paths to GC roots are needed, weigh the cost before enabling `path-to-gc-roots`; collecting them is expensive and should be used only when suspecting a memory leak.

### 10.5. Business Latency

JFR can record duration events at application boundaries. Correlate those events with framework tracing request/trace IDs and timestamps. JFR does not automatically replace distributed tracing, propagate context over HTTP, or generate spans for every method.

## 11. Method Sampling Is Not Method Timing

A crucial point when gathering evidence:

- `jdk.ExecutionSample` snapshots stacks at discrete points in time.
- Duration events record elapsed time from `begin()` to `end()` or across JFR-supported operations.
- Custom events can measure the duration of a specific business operation.
- Tracing frameworks model parent/child relationships and propagate trace context across service boundaries.

If the question is “which method uses CPU?”, start with method sampling. If the question is “how long did this invoice-generation operation take?”, use a duration event at the proper boundary. Do not crank up sampling rates expecting it to turn into exact duration measurement.

## 12. Creating Custom JFR Duration Events for Key Operations

You can define custom events to record durations of business operations, such as order processing or report generation. Instrument **meaningful boundaries** rather than wrapping every small method; overly dense events increase overhead and size.

Event example:

~~~java
import jdk.jfr.Category;
import jdk.jfr.Description;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.StackTrace;
import jdk.jfr.Threshold;

@Name("com.example.OrderOperation")
@Label("Order operation")
@Category({"Application", "Orders"})
@Description("Duration of a selected order operation")
@Threshold("20 ms")
@StackTrace(false)
public final class OrderOperationEvent extends Event {

    @Label("Operation")
    public String operation;

    @Label("Outcome")
    public String outcome;
}
~~~

Usage:

~~~java
static void recordOrderOperation(String operation, Runnable action) {
    OrderOperationEvent event = new OrderOperationEvent();

    if (!event.isEnabled()) {
        action.run();
        return;
    }

    event.operation = operation;
    event.begin();

    String outcome = "failed";

    try {
        action.run();
        outcome = "success";
    } finally {
        event.end();
        event.outcome = outcome;

        if (event.shouldCommit()) {
            event.commit();
        }
    }
}
~~~

Explanation:

1. `isEnabled()` checks whether any recording has enabled this event.
2. If disabled, the operation runs normally with no event created.
3. `begin()` starts duration measurement.
4. `finally` always calls `end()`, even if the action throws an exception.
5. `outcome` is recorded as `failed` if the action exits abnormally.
6. `shouldCommit()` verifies the event is enabled and exceeds the threshold.
7. `commit()` writes the event into the recording.

`@Threshold("20 ms")` retains only operations exceeding the event's default threshold unless recording settings override it. `@StackTrace(false)` avoids capturing stacks when unnecessary; if call sites are needed, stack traces can be enabled in templates/settings after assessing overhead.

### 12.1. Enabling Custom Events in a Recording

Once the custom event class is loaded, enable it via setting:

~~~bash
jcmd <pid> JFR.start name=order-operation settings=profile duration=3m filename=/var/tmp/order-operation.jfr +com.example.OrderOperation#enabled=true
~~~

Read the file:

~~~bash
jfr print --events com.example.OrderOperation /var/tmp/order-operation.jfr
~~~

If the event does not appear, check that the class was loaded, the event name matches `@Name`, the setting was added, and the recording was active while the operation ran.

### 12.2. Designing Safe Payloads

Include only fields truly needed for analysis:

- Normalized operation names.
- Outcomes such as `success`, `failed`, `timeout`.
- Bounded counts such as item count or batch size.
- Correlation IDs when policy permits and investigation benefits.

Never place passwords, access tokens, session cookies, raw SQL with user data, request bodies, or secrets into events. JFR files must be protected as diagnostic artifacts that can expose internal data.

### 12.3. Do Not Instrument Every Method

Custom duration events fit operations with clear business boundaries. Creating events for every getter/setter or methods invoked millions of times causes overhead and volume to outweigh benefits. Use thresholds, event enablement settings, and short recording windows.

## 13. Automating the Lifecycle with the JFR API

Beyond `jcmd`, an application can control recordings through the `jdk.jfr.Recording` API. This is useful for controlled internal diagnostic workflows, such as enabling a recording only when a specific operational condition is met.

Example:

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.time.Duration;

import jdk.jfr.Configuration;
import jdk.jfr.Recording;
import jdk.jfr.RecordingState;

public final class ShortJfrCapture {

    public static void capture(Path destination, Runnable workload)
            throws IOException {

        Configuration profile = Configuration.getConfiguration("profile");

        try (Recording recording = new Recording(profile)) {
            recording.setName("short-diagnostic-capture");
            recording.setMaxAge(Duration.ofMinutes(5));
            recording.setMaxSize(256L * 1024 * 1024);
            recording.setDumpOnExit(false);
            recording.setDestination(destination);
            recording.setDuration(Duration.ofMinutes(2));

            recording.start();

            try {
                workload.run();
            } finally {
                if (recording.getState() == RecordingState.RUNNING) {
                    recording.stop();
                }
            }
        }
    }
}
~~~

In this example, `setDestination()` specifies the output file when the recording stops; after writing successfully, the recording closes per API contract. `setDuration()` enforces a maximum length. `try-with-resources` ensures `close()` is called on block exit.

This snippet is only an integration skeleton. In production services, never execute long synchronous workloads inside a user request just to capture a recording. Place lifecycle control in a separate operational component with authorization, rate limiting, timeouts, and auditing.

### 13.1. Do Not Accidentally Stop Other Recordings

Each `Recording` object creates its own recording. If an application manages multiple recordings, call `stop()`/`close()` only on the instance owned by that workflow. Never use a global command or admin API to stop recordings owned by other components.

### 13.2. Bounding Retained Data

`setMaxAge()` and `setMaxSize()` cap data kept in a recording's repository. Without bounds, disk-backed recordings can grow unbounded over time. Pick limits fitting the investigation window and environment capacity.

## 14. Disabling Diagnostic Configurations After Collection

This step is frequently forgotten. Completing initial analysis does not mean the recording should keep running.

### 14.1. Stopping the Right Recording

~~~bash
jcmd <pid> JFR.stop name=order-operation filename=/var/tmp/order-operation-final.jfr
jcmd <pid> JFR.check
~~~

Confirm the target recording no longer appears in the active list. If it is still present, check its name and ID; do not stop other recordings.

### 14.2. When Using JFR.start with Duration

The recording stops automatically once duration expires. Nevertheless, always verify the output file and `JFR.check`; never rely solely on a wall clock or assume the command finished cleanly.

### 14.3. When Using JFR Startup Flags

With `-XX:StartFlightRecording`, a finite duration stops the recording automatically. If the flag was added to a launch script, container spec, or manifest for an investigation, remove or revert it in the next deployment if it does not belong in long-term operations configuration.

You do not need to restart the JVM just to “remove” a `jcmd` recording that has already stopped. If you modified a startup option or a JFR parameter read only at initialization, update the startup configuration and roll it out via an appropriate restart/deployment.

### 14.4. Do Not Use JFR.configure as a Temporary Event Toggle

`JFR.configure` modifies certain JVM-wide JFR parameters. Several parameters such as `memorysize`, `stackdepth`, and `maxchunksize` cannot be altered after JFR initialization. For short investigations, prefer per-recording event settings rather than changing global JVM parameters.

If you changed another runtime parameter using diagnostic tooling, record its initial value and restore it after the investigation where the option allows. Some JVM options apply only at startup and require a deploy/restart to revert.

### 14.5. Checking All Remaining Active Recordings

~~~bash
jcmd <pid> JFR.check verbose=true
~~~

Compare against the list of recordings present before you started:

- Your investigative recording has stopped.
- Any required continuous system recording remains active.
- No unintended `profile` recordings remain.
- No duplicate recordings remain from repeated command attempts.

The JFR runtime remains ready for future investigations; stopping a recording does not mean disabling the JVM's entire JFR subsystem.

## 15. Managing Evidence Files and Access Permissions

A JFR file can contain far more detail than a typical log message: class/method names, stack traces, thread names, socket/file metadata, custom event fields, and other runtime state. Apply evidence-management rules:

1. Store in directories with restricted ACLs/permissions.
2. Never write files into a public web root or an uncontrolled shared temp directory.
3. Never attach `.jfr` files to public tickets or send them through unapproved chat channels.
4. Share only with personnel who need to perform analysis.
5. Record retention deadlines and delete files once the incident closes per policy.
6. When external sharing is necessary, follow organization-approved review/redaction procedures.
7. Never write secrets or personal data into custom JFR events.
8. Never assume a file is safe merely because it has a `.jfr` extension.

### 15.1. Do Not Confuse Checksums with Security

A SHA-256 checksum verifies file integrity during copying, but does not encrypt contents. When storing or transferring files across security boundaries, enforce storage encryption and access controls per policy.

### 15.2. Do Not Keep Unneeded Snapshots

Every `JFR.dump` can produce another file. Name files clearly, keep meaningful snapshots, and delete redundant test captures after confirming the final file holds sufficient evidence.

## 16. Overhead and Limits During Short-Term Activation

Even a short recording can impact a workload. Key factors:

- `profile.jfc` collects more events than `default.jfc`.
- Longer stack traces raise CPU cost and recording size.
- Overly low thresholds emit many duration events.
- Overly frequent custom events generate high data volume.
- `path-to-gc-roots` can be expensive and induce brief pauses; enable only when suspecting memory leaks.
- Unbounded long recordings can consume excessive disk space.
- Short or unrepresentative workloads can skew the profile.

### 16.1. Ways to Minimize Overhead

- Pick a 1–5 minute window if the hypothesis can be verified within that span.
- Use `profile` when detail is required, `default` for background recordings.
- Enable targeted events with suitable thresholds.
- Bound `maxage` and `maxsize`.
- Do not increase stack depth without reason.
- Do not enable path-to-GC-roots just to “see extra data”.
- Record during representative workload windows.
- Compare metrics before, during, and after recording.

### 16.2. Do Not Treat JFR as Zero-Overhead

JFR is engineered for low overhead and production suitability under proper settings. That does not mean every event setting is free. A dense profiling configuration on latency-sensitive workloads should be tested beforehand and monitored throughout collection.

## 17. Complete Runbook Workflow

A runbook can be standardized into these steps:

~~~mermaid
flowchart TD
    A[Define hypothesis and time window] --> B[Check PID, JDK, and existing recordings]
    B --> C[Select event settings and limits]
    C --> D[JFR.start with unique name]
    D --> E[JFR.check to verify]
    E --> F[Wait for workload to reproduce]
    F --> G[JFR.dump if snapshot needed]
    G --> H[JFR.stop and save final file]
    H --> I[JFR.check to confirm stopped]
    I --> J[jfr summary / metadata / JMC]
    J --> K[Correlate evidence and metrics]
    K --> L[Record metadata, checksum, permissions]
    L --> M[Revert temporary configs and clean up recordings]
~~~

### Pre-Activation Checklist

- [ ] Clear incident or hypothesis documented.
- [ ] Correct PID and process namespace confirmed.
- [ ] Existing active recordings inspected.
- [ ] Template and required events selected.
- [ ] Unique recording name assigned.
- [ ] Duration, maxage, and maxsize configured.
- [ ] Output path confirmed writable with sufficient disk space.
- [ ] Sensitive data risks and access permissions evaluated.

### During-Collection Checklist

- [ ] `JFR.check` confirms the right recording is running.
- [ ] Workload reproduces the symptom.
- [ ] Application metrics recorded over the same timestamps.
- [ ] Snapshots taken with `JFR.dump` if needed.
- [ ] No duplicate recordings created.
- [ ] Overhead and disk usage monitored.

### Post-Collection Checklist

- [ ] `JFR.stop` run with exact recording name and filename.
- [ ] `JFR.check` confirms target recording has stopped.
- [ ] `.jfr` file exists and has reasonable size.
- [ ] `jfr summary` and `jfr metadata` succeed.
- [ ] JDK version, app build, timestamps, settings, and checksum documented.
- [ ] Temporary startup flags or runtime diagnostics reverted.
- [ ] Evidence owner and retention deadline recorded.
- [ ] No unintended `profile` recordings remain active.

## 18. Common Operational Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Starting a recording with no duration | Recording may run far longer than intended | Set a finite duration and assign active monitoring |
| Running `profile` continuously | Higher overhead and disk usage than necessary | Use `default` for background recordings |
| Calling `JFR.stop` without a filename | Recorded data may be lost | Always specify filename when preserving output |
| Calling `JFR.dump` and assuming it stopped | Recording keeps running | Check with `JFR.check`, then run stop |
| Stopping a recording you do not own | Destroys another team's evidence | Target exact name/ID |
| Failing to verify PID/container | Sends command to wrong process or fails to find it | Verify namespace and user |
| Enabling too many events | Huge files and high overhead | Pick events to match hypothesis |
| Enabling `path-to-gc-roots` casually | Slow, can cause brief pauses | Enable only when investigating memory leaks |
| Writing files to broadly shared folders | Exposes stack/payload metadata | Restrict ACLs and retention |
| Omitting app build/JDK version | Hard to correlate or reproduce | Save metadata alongside the recording |
| Deleting file immediately after dump | Loses evidence before analysis | Verify and retain per policy |
| Relying on JFR samples to conclude method duration | Misinterprets data | Use custom duration events or timing instrumentation |

## 19. Practice Exercises

### Exercise A — Short Recording with jcmd

Run a Java application in a test environment. Use `jcmd -l` to find its PID, start a `profile` recording for three minutes, verify with `JFR.check`, then stop with an explicit filename.

**Pass when:** the `.jfr` file is created, `jfr summary` reads it cleanly, and the recording is no longer running.

### Exercise B — Snapshotting and Continuing a Recording

Start a recording named `snapshot-lab`, dump a mid-run snapshot while continuing the workload, then finally stop the recording and save the final file.

**Pass when:** you explain why `JFR.dump` keeps the recording running while `JFR.stop` ends it.

### Exercise C — Method Samples and Duration Events

Enable `jdk.ExecutionSample` to observe the method profile. Then add a custom `OrderOperationEvent` to measure an operation's duration.

**Pass when:** you distinguish sample counts from operation duration and enable the custom event only in the required recording.

### Exercise D — Reverting Configurations

Create a short profile recording alongside another active recording in a test environment. Stop only the recording you created, and confirm the other recording keeps running.

**Pass when:** you do not accidentally stop another component's recording and verify post-investigation state.

### Exercise E — Analyzing Evidence

Use `jfr summary`, `jfr metadata`, `jfr print`, and JMC to locate a hot method or a long lock wait. Document the hypothesis, events, timestamps, and limits of your conclusion.

**Pass when:** you explain data using concrete events without inferring invocation counts from sampling.

### Exercise F — Designing a Runbook

Write a runbook for a service experiencing a sudden latency spike, covering PID discovery, event settings, duration, file limits, storage permissions, stop command, and verification that the recording stopped.

**Pass when:** another engineer can execute the runbook without leaving diagnostic recordings running past the intended window.

### End-of-Lesson Acceptance Checklist

- [ ] Distinguish recordings, events, event settings, and JFC templates.
- [ ] Select `default`/`profile` based on goal and overhead.
- [ ] Start recordings on a running JVM or at launch with finite duration.
- [ ] Check recordings with `JFR.check`.
- [ ] Know that `JFR.dump` writes a snapshot while continuing to run.
- [ ] Know that `JFR.stop` stops the recording and requires a filename to keep data.
- [ ] Inspect files using `jfr summary`, `jfr metadata`, `jfr print`, or JMC.
- [ ] Distinguish method sampling from duration timing.
- [ ] Create custom events only at meaningful boundaries.
- [ ] Stop the target recording and confirm no unintended profile recordings remain.
- [ ] Revert temporary startup/runtime diagnostic settings.
- [ ] Store evidence alongside metadata, checksums, access controls, and retention deadlines.
- [ ] Keep secrets and sensitive payloads out of custom events.

## 20. Official References

1. [Oracle Java SE 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): syntax and options for `JFR.start`, `JFR.check`, `JFR.dump`, `JFR.stop`, and `JFR.configure`.
2. [Oracle Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:StartFlightRecording`, `duration`, `filename`, `settings`, `maxage`, and `maxsize`.
3. [Oracle Java SE 25 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): JFR, JMC, time-fixed recordings, continuous recordings, and collection workflows.
4. [Java SE 25 API — jdk.jfr.Recording](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html): configuration, start, stop, dump, max age, max size, and close.
5. [Java SE 25 API — jdk.jfr.Event](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Event.html): custom events, begin/end/commit, `isEnabled()`, and `shouldCommit()`.
6. [Java SE 25 API — jdk.jfr.Threshold](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Threshold.html): thresholds for duration events.
7. [Oracle JDK Mission Control](https://www.oracle.com/java/technologies/jdk-mission-control.html): recording analysis, method profiling, event timelines, and call trees.
8. [JDK Flight Recorder Event Reference for JDK 25](https://sap.github.io/jfrevents/25.html): JFR event names, fields, and settings on JDK 25.

**Expected Outcome:** learners can execute a bounded, verifiable JFR investigation: identify the right process, choose events aligned with a hypothesis, enable a short recording, save and validate the file, analyze evidence, then stop the target recording and revert temporary diagnostic settings. Crucially, once collection finishes, no unintended profile recordings remain on the JVM and evidence files are governed under system policy.
