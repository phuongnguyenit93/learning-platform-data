# Adjusting Sampling Period, Recording Duration, and Observability Overhead

## Lesson Objectives

**Java Flight Recorder (JFR)** is an event and diagnostic data recording system built into the HotSpot JVM. JFR can collect thread stack samples, garbage collection, allocations, lock contention, file/socket I/O, and application-defined events. To use JFR effectively in real environments, you need to control three distinct sets of parameters:

- **Sampling period:** how frequently a periodic event type is emitted or sampled.
- **Recording duration:** how long a recording runs before stopping automatically.
- **Observability overhead:** CPU, memory, I/O, and storage volume generated during collection.

The lesson **Adjusting Sampling Period, Recording Duration, and Observability Overhead** belongs to the **JFR Sampling** chapter of the **JAVA_VERSION_JAVA25** module. It uses current JFR APIs and tools in Java 25, focusing on verifiable configurations and safe operations.

After this lesson, you will be able to:

1. Distinguish sampling period, threshold, throttle, and recording duration.
2. Select `default.jfc`, `profile.jfc`, or a custom JFC according to the observation goal.
3. Adjust the period of `jdk.ExecutionSample` and periodic events without mistaking it for a strict real-time schedule.
4. Start, check, dump, and stop recordings via JVM flags or `jcmd`.
5. Bound recording duration and size using `duration`, `maxage`, and `maxsize`.
6. Measure overhead with a baseline benchmark, change one setting group at a time, and detect missing data caused by overly sparse settings.
7. Distinguish standard JFR sampling from experimental JFR CPU-time profiling on Linux in Java 25.

> **Version note:** JFR is built into modern HotSpot JDKs. Java 25 includes JEP 518 (JFR Cooperative Sampling), JEP 520 (JFR Method Timing & Tracing), and JEP 509 (JFR CPU-Time Profiling, experimental). Main examples use stable JFR configurations; CPU-time profiling is explicitly marked experimental and Linux-only. Do not use deprecated options or internal third-party profiler configurations in place of official JFR APIs.

## 1. Three Configuration Axes to Separate

A common misconception is treating "20 ms sampling" as meaning the recording only runs for 20 ms. In practice, these are independent settings:

| Axis | Question | Configuration Example | Primary Impact |
|---|---|---|---|
| Sampling period | At what interval is each periodic event type emitted/sampled? | `jdk.ExecutionSample#period=20ms` | Granularity and sample count |
| Recording duration | How long does the recording run? | `duration=2m` | Observed time window |
| Retention | How long or how much disk data is kept? | `maxage=1h,maxsize=512M` | Storage size and retained history |

For instance, a recording can run for **10 minutes**, sample execution every **20 ms**, and retain at most **1 hour** or **512 MB** of data on disk. These parameters do not substitute for one another.

~~~mermaid
flowchart TD
    A["Select event configuration"] --> B["Sampling period / threshold / throttle"]
    B --> C["Start recording"]
    C --> D["Collect events during duration"]
    D --> E["Retain data per maxage / maxsize"]
    E --> F["Dump .jfr file"]
    F --> G["Analyze with jfr / JDK Mission Control"]
~~~

JFR records events based on timestamps and enabled settings. Sampling period does not guarantee a sample every exact N milliseconds regardless of scheduler, CPU load, or thread state. Treat it as a **target event rate**, not a real-time deadline clock.

## 2. Choosing the Right JFR Configuration

The JDK ships two built-in configurations in `$JAVA_HOME/lib/jfr` (on Windows typically `%JAVA_HOME%\\lib\\jfr`):

| Configuration | Purpose | Usage |
|---|---|---|
| `default.jfc` | Continuous recording with essential events and low overhead | Production continuous recording |
| `profile.jfc` | Collects richer information for deep investigation | Short, targeted recordings |
| Custom `.jfc` | Tunes events, period, threshold, throttle per diagnostic question | Staging or controlled production |

`default.jfc` is the right starting point for long-term recordings. `profile.jfc` collects more data and can increase overhead, so use it over short windows when deep analysis is required.

**Do not edit `default.jfc` or `profile.jfc` shipped with the JDK directly.** Create a new configuration from the original file for easy review, version control, and cross-run comparison.

Example starting a short profiling recording:

~~~bash
java -XX:StartFlightRecording:filename=profile.jfr,settings=profile,duration=2m -jar app.jar
~~~

Example continuous recording with the default configuration:

~~~bash
java -XX:StartFlightRecording:filename=continuous.jfr,settings=default,dumponexit=true -jar app.jar
~~~

The second recording has no `duration`, so it continues until the JVM stops or the recording is stopped via diagnostic tools. For continuous recordings in production, bound retention with `maxage` and `maxsize` when writing to disk to prevent unbounded growth.

## 3. Understanding Sampling Period Properly

A **periodic event** is emitted at a recurring interval. The `period` setting applies only to events that support this mechanism. Examples in Java 25:

- `jdk.ExecutionSample`: samples stacks of threads executing Java code.
- `jdk.CPULoad`: periodically records CPU load metrics.
- `jdk.JavaThreadStatistics`: periodically records thread statistics.

Other events are not periodic sampling events; setting `period` on them does not replace `threshold` or `throttle`.

### 3.1. Short Periods vs. Long Periods

Suppose the same workload runs for 60 seconds:

| Period | Theoretical Sample Count If Emitted Exactly on Cadence | Characteristics |
|---|---:|---|
| 5 ms | 12,000 | Higher detail; event count and cost may increase |
| 10 ms | 6,000 | High sample density |
| 20 ms | 3,000 | Common balance for starting experiments |
| 50 ms | 1,200 | Less data; may miss brief hotspots |
| 100 ms | 600 | Suitable for coarse trends, poorly suited for brief hotspots |

These numbers are **mathematical estimates** from duration divided by period, not a guarantee JFR will record that exact count. Sampling is influenced by thread scheduling, stack capture feasibility, and sampler implementation.

Practical rules:

- Shorten the period when higher resolution is needed and the cost is verified acceptable.
- Lengthen the period when only coarse trends are needed or recordings must run long.
- Do not shrink the period to tiny values just to "get more data"; larger sample counts do not automatically make conclusions more accurate.
- Always correlate findings with CPU, throughput, latency, and background application load.

### 3.2. Sampling Is Not Real-Time Measurement of Individual Methods

`jdk.ExecutionSample` captures stacks of threads executing Java code at sampling instants. Threads waiting on I/O, waiting on locks, or executing native code may not be reflected as corresponding Java execution samples.

If a method appears in 40% of samples, you can interpret that the method/stack accounts for a significant share of observed samples. You must not interpret that **exactly 40% of wall-clock time for every request** was spent in that method.

To measure the duration of a specific operation, use appropriate duration events, custom JFR events with `begin()/end()`, tracing, or timer metrics. Sampling locates hot regions; it does not replace business latency measurement.

## 4. Adjusting Event Periods via the JVM Command Line

JDK 25 allows overriding event settings directly on `-XX:StartFlightRecording`. General syntax:

~~~text
-XX:StartFlightRecording:<parameter>=<value>,<event-name>#<setting>=<value>
~~~

Example sampling execution every 20 ms for 2 minutes:

~~~bash
java \
  -XX:StartFlightRecording:filename=execution-20ms.jfr,settings=profile,duration=2m,jdk.ExecutionSample#period=20ms \
  -jar app.jar
~~~

To test a sparser period:

~~~bash
java \
  -XX:StartFlightRecording:filename=execution-50ms.jfr,settings=profile,duration=2m,jdk.ExecutionSample#period=50ms \
  -jar app.jar
~~~

Both runs must use the same JDK, artifact, heap options, and workload. Vary only the period to compare sample counts, file sizes, and overhead.

### 4.1. Setting a Period on Another Periodic Event

For example, recording CPU load every second:

~~~bash
java \
  -XX:StartFlightRecording:filename=cpu-load.jfr,settings=default,duration=5m,jdk.CPULoad#period=1s \
  -jar app.jar
~~~

Event names and settings must exist in the target JDK. Use `jfr metadata` or inspect that JDK's JFC files before adding new events.

### 4.2. Creating a Custom JFC Using `jfr configure`

A review-friendly approach is creating a dedicated settings file:

~~~bash
jfr configure \
  --input "$JAVA_HOME/lib/jfr/profile.jfc" \
  --output profile-execution-20ms.jfc \
  jdk.ExecutionSample#period=20ms
~~~

On PowerShell, use the corresponding path:

~~~powershell
jfr configure --input "$env:JAVA_HOME\lib\jfr\profile.jfc" --output profile-execution-20ms.jfc jdk.ExecutionSample#period=20ms
~~~

Run a recording with the new file:

~~~bash
java \
  -XX:StartFlightRecording:filename=profile-custom.jfr,settings=profile-execution-20ms.jfc,duration=2m \
  -jar app.jar
~~~

`jfr configure` accepts multiple event settings; command-line values can override settings inside the JFC. Keep custom files in source control so operations teams can review and reproduce results.

## 5. Distinguishing period, threshold, throttle, and stackTrace

Four settings commonly control data volume but have distinct meanings:

| Setting | Meaning | Applies To | Example |
|---|---|---|---|
| `period` | Interval between periodic event emissions | Periodic events | `jdk.ExecutionSample#period=20ms` |
| `threshold` | Records duration events only if duration meets threshold | Duration events | `jdk.SocketRead#threshold=10ms` |
| `throttle` | Caps maximum events emitted per unit of time | High-volume events | `jdk.FileWrite#throttle=100/s` |
| `stackTrace` | Enables/disables stack traces for an event | Events supporting stack traces | `jdk.FileWrite#stackTrace=false` |

### 5.1. Threshold Is Not a Sampling Period

Example:

~~~bash
java -XX:StartFlightRecording:filename=io.jfr,settings=default,jdk.SocketRead#threshold=10ms -jar app.jar
~~~

This configuration records socket reads whose duration meets or exceeds the threshold per the event's semantics. It does not sample every 10 ms.

### 5.2. Throttle Is Not a Period

Example:

~~~bash
java -XX:StartFlightRecording:filename=io.jfr,settings=default,jdk.FileWrite#throttle=100/s -jar app.jar
~~~

`100/s` is a maximum event rate limit, not a request to emit an event every 10 ms. If the workload performs only a few file writes, JFR does not fabricate extra events to reach 100 events/sec.

### 5.3. Stack Traces Increase Cost and Size

Stack traces are invaluable for identifying call paths, but make events larger and costlier to capture. For events where tracing callers is unnecessary, stack traces can be disabled via the setting:

~~~bash
java -XX:StartFlightRecording:filename=light.jfr,settings=default,jdk.FileWrite#stackTrace=false -jar app.jar
~~~

Do not disable stack traces on all events merely to shrink files. Decide which events require stack traces to answer your diagnostic question, then re-measure overhead.

## 6. Adjusting Recording Duration

Recording duration is controlled with `duration`. Example:

~~~bash
java -XX:StartFlightRecording:filename=checkout.jfr,settings=profile,duration=90s -jar app.jar
~~~

Common units:

- `30s`: 30 seconds.
- `5m`: 5 minutes.
- `1h`: 1 hour.
- `0`: unlimited duration.

A recording with a finite duration stops automatically when time expires and writes the file as configured. `dumponexit=true` is useful when you want an active recording dumped on JVM shutdown; for recordings with explicit duration and filename, still inspect the output file once complete.

### 6.1. Starting a Recording on a Running Application with jcmd

No application restart is needed for a short recording. Use `jcmd`:

~~~bash
jcmd -l
jcmd 12345 JFR.start name=CheckoutProfile settings=profile duration=2m filename=/tmp/checkout-profile.jfr
~~~

Replace `12345` with the real PID. `jcmd` must run on the same host as the JVM and under the same effective user/group that launched the process. For containerized processes, execute `jcmd` in the matching PID namespace/container or use a platform-supported diagnostic mechanism.

Check recordings:

~~~bash
jcmd 12345 JFR.check verbose=true
~~~

If you need to stop early:

~~~bash
jcmd 12345 JFR.stop name=CheckoutProfile filename=/tmp/checkout-profile.jfr
~~~

If you only want to dump current data while keeping the recording running:

~~~bash
jcmd 12345 JFR.dump name=CheckoutProfile filename=/tmp/checkout-snapshot.jfr
~~~

`JFR.dump` does not stop the recording; data continues being collected after the dump.

### 6.2. Choosing Duration by Question

| Goal | Suggested Recording Window | Why |
|---|---|---|
| Inspect a single request or reproducible action | 30–120 seconds | Sufficient to wrap a controlled workload |
| Short profiling in staging | 2–5 minutes | Captures enough request cycles and GC activity |
| Investigating infrequent spikes | Continuous recording with bounded retention | Preserves data leading up to the incident |
| Tracking JVM trends | Continuous recording with `default.jfc` | Collects essential metrics with low overhead |
| Detailed method profiling | Short duration with `profile.jfc` | Collects richer events and stacks |

These are starting windows, not rigid rules. If an issue occurs every 15 minutes, a 30-second recording may miss it. If traffic follows hourly cycles, record one or more full cycles for comparison.

## 7. Continuous Recordings with maxage and maxsize

A continuous recording is valuable when you do not know when an issue will happen. JFR can retain a rolling window of recent data and dump on demand.

~~~bash
jcmd 12345 JFR.start \
  name=Continuous \
  settings=default \
  maxage=6h \
  maxsize=1G
~~~

Here:

- `settings=default`: configuration suited for continuous recording.
- `maxage=6h`: retains disk data for at most 6 hours.
- `maxsize=1G`: limits disk data to at most 1 GB.
- No `duration` specified: the recording runs until stopped or JVM termination.

When an incident occurs, dump the last 15 minutes:

~~~bash
jcmd 12345 JFR.dump \
  name=Continuous \
  begin=-15m \
  filename=/var/log/java/incident-last-15m.jfr
~~~

The recording keeps running after the dump. When the continuous recording is no longer needed:

~~~bash
jcmd 12345 JFR.stop name=Continuous
~~~

### 7.1. Why Set Both maxage and maxsize?

- `maxage` bounds history length.
- `maxsize` bounds disk footprint.
- Whichever limit is reached first causes JFR to discard older data to make room for new data.
- Without proper bounds, disk usage can grow over time.

Do not guess retention values blindly. Measure the application's file generation rate under representative load, estimate expected disk use, and leave safe headroom for logs, heap dumps, and temp files.

### 7.2. Distinguishing Disk Recordings from JVM Buffers

JFR uses internal buffers to capture events. For disk recordings, data is flushed to a repository/file in chunks. Continuous recordings retain the newest data and evict older data according to retention limits.

Do not increase buffer sizes or stack depth just trying to "never drop events" before identifying the cause. First check:
- Which event produces high data volume.
- Whether stack traces are genuinely needed.
- Whether period/threshold/throttle are appropriate.
- Disk throughput and repository capacity.
- Whether the recording is hitting maxage/maxsize limits.

## 8. Measuring and Controlling Observability Overhead

JFR is designed for low-overhead production diagnostics, yet **no single overhead figure holds for every application**. Cost depends on event types, frequency, stack traces, thread count, event rates, and storage.

Primary sources of overhead:

| Source | Impact | Control |
|---|---|---|
| Overly small sampling period | Increases sample count and stack-walking work | Raise period to reduce cost |
| Many enabled events | Increases event generation and data volume | Enable only events relevant to the question |
| Stack traces | Costly to collect and increases event size | Disable on events not needing stacks |
| Overly low threshold | Captures many brief duration events | Set threshold to match the issue being detected |
| High or disabled throttle | Events can emit very densely | Apply an appropriate rate limit |
| Long recording duration | Increases stored data volume | Limit duration/maxage/maxsize |
| Profile template | Richer data, potentially higher overhead | Use for short windows |
| Path to GC roots | Can cause pauses during collection | Enable only when investigating memory leaks |

### 8.1. Default vs. Profile Overhead Differences

Oracle recommends `default.jfc` for continuous recordings, offering a low-impact event set suitable for long-term monitoring. `profile.jfc` collects more data and may impose higher overhead; use it briefly during investigations.

Do not extrapolate a developer-laptop benchmark to claim JFR always costs under a fixed percentage. Measure in a production-like environment with identical workload, JDK, CPU, heap, and storage.

### 8.2. Overhead Measurement Procedure

Perform three runs:

1. **Baseline:** run the application without extra recording or with existing baseline monitoring.
2. **Low-overhead:** enable JFR with `default.jfc`.
3. **Focused profile:** enable `profile.jfc` or a custom JFC with required events for a short window.

Record:

| Metric | Baseline | Default | Focused Profile |
|---|---:|---:|---:|
| Startup time | Measure | Measure | Measure |
| CPU utilization | Measure | Measure | Measure |
| Request throughput | Measure | Measure | Measure |
| p50/p95/p99 latency | Measure | Measure | Measure |
| File size / minute | — | Measure | Measure |
| GC pauses / allocation rate | Measure | Measure | Measure |

Compute percentage change:

\[
\text{Overhead}_{CPU} =
\frac{CPU_{\text{recording}} - CPU_{\text{baseline}}}
     {CPU_{\text{baseline}}} \times 100\%
\]

Also compare latency, throughput, and file sizes over the same workload window. If baseline is near zero, percentages can mislead; report absolute values as well.

**Do not change multiple settings in a single experiment.** Changing period, stackTrace, threshold, and duration simultaneously makes it hard to tell which factor altered overhead.

## 9. Java 25: Notable JFR Enhancements

Java 25 includes three JFR improvements worth recognizing:

| JEP | Feature | Operational Significance |
|---|---|---|
| **JEP 518** | JFR Cooperative Sampling | Improves stability of asynchronous JFR stack sampling; reduces safepoint bias by walking stacks at safepoints |
| **JEP 520** | JFR Method Timing & Tracing | Adds method timing/tracing via bytecode instrumentation; use selectively as it can increase data and cost |
| **JEP 509** | JFR CPU-Time Profiling (**Experimental**) | Adds more accurate CPU-time sampling on Linux; not a default cross-platform event |

### 9.1. JFR Cooperative Sampling — JEP 518

JEP 518 improves the stability of asynchronous stack sampling. JFR walks stacks at safepoints while reducing safepoint bias, preventing samples from skewing solely toward places where threads frequently hit safepoints.

For operators, this yields more reliable sampling results when analyzing hotspots. Still, samples remain samples; do not treat them as exact timing of every method.

### 9.2. CPU-Time Profiling — JEP 509

`jdk.ExecutionSample` reflects threads running Java code at sampling instants. It does not directly measure actual CPU time in native code or all waiting states.

JEP 509 introduces `jdk.CPUTimeSample` for CPU-time profiling on Linux. This feature is marked **experimental** in Java 25 and should not be treated as a mandatory baseline across all operating systems or JDK vendors.

It can be tested on compatible Linux environments:

~~~bash
java \
  -XX:StartFlightRecording:filename=cpu-time.jfr,settings=profile,duration=60s,jdk.CPUTimeSample#enabled=true \
  -jar app.jar
~~~

Before using it, verify event availability in your exact JDK build:

~~~bash
jfr metadata
~~~

If the event is unsupported or absent on your platform, do not assume JFR is broken. Use `jdk.ExecutionSample` and platform-appropriate CPU/thread events.

### 9.3. Method Timing & Tracing — JEP 520

JEP 520 adds method timing and tracing via bytecode instrumentation. This is a different collection approach from stack sampling.

Do not instrument thousands of methods in production without measuring overhead and disk volume first. Select specific methods or packages under investigation, bound recording duration, and compare against a baseline. When the goal is finding CPU hotspots, sampling is usually a less intrusive first step; when exact per-method durations are needed, consider selective timing events.

## 10. Example Adjusting Recordings via the JFR API

Beyond the command line and `jcmd`, Java 25 can create recordings via `jdk.jfr.Recording`. Example:

~~~java
import java.nio.file.Path;
import java.time.Duration;
import jdk.jfr.Recording;

public final class RecordingPeriodExample {

    public static void main(String[] args) throws Exception {
        Path output = Path.of("checkout.jfr");

        try (Recording recording = new Recording()) {
            recording.setName("CheckoutFocused");
            recording.setToDisk(true);
            recording.setMaxAge(Duration.ofMinutes(10));
            recording.setMaxSize(128L * 1024 * 1024);

            recording.enable("jdk.ExecutionSample")
                    .withPeriod(Duration.ofMillis(20));

            recording.enable("jdk.CPULoad")
                    .withPeriod(Duration.ofSeconds(1));

            recording.start();

            runRepresentativeWorkload();

            recording.stop();
            recording.dump(output);
        }
    }

    private static void runRepresentativeWorkload() {
        // Run the workload to observe in a test application.
    }
}
~~~

This example creates a recording with two periodic events and bounds data stored on disk. In real applications, the workload must run between `start()` and `stop()`; do not run an empty method and claim performance was measured.

Settings are configured via `Recording.enable(...)` and `EventSettings.withPeriod(...)`. This API fits scenarios where the application or test harness controls recordings itself. For production operations, `jcmd` is usually more convenient because no recording management logic is needed in business code.

## 11. Analyzing Recording Files

Once you have a `.jfr` file, use JDK tools for an overview:

~~~bash
jfr summary checkout.jfr
~~~

Inspect execution sample events:

~~~bash
jfr print --events jdk.ExecutionSample checkout.jfr
~~~

Inspect specific events:

~~~bash
jfr print --events jdk.CPULoad,jdk.GarbageCollection checkout.jfr
~~~

List available views:

~~~bash
jfr --help view
jfr view all-views checkout.jfr
jfr view all-events checkout.jfr
~~~

After checking the list, choose a view supported by the current JDK via `jfr view <view-name> checkout.jfr`; event names can also act as view names. Available views and displayed data depend on the JDK version and recording contents. You can also open `.jfr` files in **JDK Mission Control (JMC)** to analyze stacks, method profiling, GC, locks, I/O, and timelines. JMC is a separate tool and not necessarily installed with the JDK.

### 11.1. Verifying Active Settings

Do not rely solely on the command you typed. Inspect active recording settings:

~~~bash
jcmd 12345 JFR.check verbose=true
~~~

Verbose output shows active event settings. Verify:
- Is the event enabled?
- Is the period set to the expected value?
- Are threshold/throttle filtering out events?
- Is the recording still running or stopped?
- Are remaining duration and output file correct?

When using a JFC file, archive the configuration alongside the recording so others can reproduce results. If settings were overridden on the command line, include the full command in your report.

## 12. Choosing Configurations by Scenario

| Scenario | Starting Configuration | Goal |
|---|---|---|
| Continuous production JVM monitoring | `default.jfc`, bounded maxage/maxsize | Retain recent incident data with low overhead |
| CPU hotspot in a short workload | `profile.jfc`, controlled ExecutionSample period, finite duration | Find hot stacks/methods |
| CPU load trend | `jdk.CPULoad#period=1s` | Observe CPU fluctuations |
| Slow socket/file I/O | Corresponding events with threshold/throttle | Identify I/O operations exceeding thresholds |
| Suspected memory leak | Selective profile; enable path-to-gc-roots only when needed | Identify retained objects and GC roots |
| CPU time in native code on Linux | Experiment with JEP 509 if supported by JDK | More accurate CPU-time analysis |
| Timing a specific method | Selective JEP 520 instrumentation | Measure method duration with narrow scope |

Do not use the exact same profile for every situation. Start from the diagnostic question, pick events that answer it, and capture additional data only if initial results are inconclusive.

## 13. Common Issues and Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| JFR file too large | Profile has many events, long duration, or overly short period | Shorten duration, lengthen period, bound maxsize/maxage |
| No ExecutionSample visible | Event disabled or workload runs little Java code | Check event settings and drive an appropriate workload |
| Native CPU hotspots missing | ExecutionSample reflects Java execution only | Consider experimental JEP 509 on Linux or native tools |
| Recording does not stop | Duration = 0 or continuous recording | Use a finite duration or JFR.stop |
| File not created | Invalid filename path or write permissions | Verify directory, user, and JFR.stop filename |
| Dump does not end recording | JFR.dump only writes a snapshot | Use JFR.stop if stopping is intended |
| Recording loses older data | maxage/maxsize limit reached | Raise retention cautiously or dump more frequently |
| Overhead spikes sharply | Too many events/stack traces or extended profile | Switch to default, trim events, lengthen period, set threshold/throttle |
| Short events missing | Threshold set too high | Lower threshold or remove threshold if needed |
| Too many I/O events | Low threshold and high/disabled throttle | Set threshold/throttle suited to the question |
| JMC cannot read JFR file | JMC too old or recording uses newer event metadata | Upgrade JMC to match JDK/recording version |
| Unstable sample results | Varying workload, short duration, or CPU throttling | Repeat identical workload, record longer, monitor environment |

### 13.1. Do Not Enable path-to-gc-roots by Default

`path-to-gc-roots=true` can help when investigating suspected memory leaks, but collecting paths to GC roots is expensive and can pause the application briefly.

Enable it only for a targeted question about retained objects. Never enable it on routine continuous recordings.

### 13.2. Large Stack Depths Are Not Free

JFR has a default stack depth limit. Increasing it can degrade performance. If stacks are truncated, first verify whether the needed call chain is already captured; change stack depth only with evidence and after measuring its impact.

## 14. Overhead Verification Procedure

A reproducible test must hold constant:

- JDK vendor and version.
- Application artifact and dependencies.
- Heap/GC/JVM options.
- CPU count, memory limit, and container quotas.
- Dataset, request rate, and warm-up time.
- Recording duration and workload.

Steps:

1. Run a baseline without extra profiling.
2. Run the same workload with `default.jfc`.
3. Re-run with `profile.jfc`.
4. Change `jdk.ExecutionSample` period from 20 ms to 50 ms (or vice versa).
5. Compare CPU, latency, throughput, file size, and sample count.
6. Repeat multiple times; report median and variance.
7. Choose the configuration that answers the diagnostic question at acceptable cost.

**Do not conclude overhead from a single run.** If environmental variance exceeds JFR's impact, stabilize the environment before selecting production settings.

## 15. Acceptance Testing Matrix

| ID | Action | Expected Result |
|---|---|---|
| J1 | Start recording with `settings=default` | Recording starts with a low-overhead event set |
| J2 | Start recording with `settings=profile` and finite duration | Recording stops automatically after configured duration |
| J3 | Set `jdk.ExecutionSample#period=20ms` | Event settings reflect configured period |
| J4 | Change period to 50 ms on same workload | Sample count and file size shift consistently |
| J5 | Set threshold on SocketRead | Events shorter than threshold are omitted per setting |
| J6 | Set throttle on FileWrite | Event emission rate is capped |
| J7 | Disable stack trace on a selected event | Event no longer includes stack traces per setting |
| J8 | Run `JFR.check verbose=true` | Verifies active recording and settings |
| J9 | Run `JFR.dump` during continuous recording | Snapshot file created; recording continues |
| J10 | Run `JFR.stop` | Recording stops and writes file if filename specified |
| J11 | Set `maxage` and `maxsize` | Old data is evicted per retention limits |
| J12 | Compare default with profile | Quantifies difference in event volume and overhead |
| J13 | Test JEP 509 on supported Linux JDK | Inspects experimental CPU-time events if available |
| J14 | Open file in JMC or run `jfr view` | Analyzes stacks, events, and timeline |
| J15 | Repeat benchmarks multiple times | Produces reliable metrics to pick configuration |

## 16. Comprehensive Exercise

You operate a Java service experiencing unstable CPU spikes during peak hours. Application logs show slow requests, yet it is unclear whether the cause lies in Java code, GC, or I/O.

Steps:

1. Enable a continuous recording with `default.jfc`, `maxage=4h`, `maxsize=512M`.
2. When a CPU alert triggers, dump the last 15 minutes.
3. Analyze CPU load, execution samples, GC pauses, thread states, and I/O events.
4. Capture a short recording using `profile.jfc` in staging with a reproducible workload.
5. Test periods of 20 ms and 50 ms; compare sample count, file size, and CPU overhead.
6. Enable additional events only once you have a hypothesis, such as slow socket reads or elevated allocation.
7. If native CPU time on Linux is suspected, evaluate experimental JEP 509 in a test environment.
8. Write a report stating your final configuration choice, rationale, data limitations, and rollback instructions.

**Acceptance deliverables:** custom JFC file, start/dump/stop commands, a sanitized recording if sensitive data was present, benchmark comparison table, and an incident JFR collection runbook.

## 17. Operational Checklist

- Choose `default.jfc` for continuous recordings and `profile.jfc` for short profiling.
- Adjust `period` only on events supporting periodic settings.
- Use `threshold` for duration events and `throttle` to cap event rates.
- Set a finite `duration` for investigative recordings.
- Bound long-running recordings with `maxage`/`maxsize`.
- Record the JDK, JVM flags, JFC file, and workload.
- Use `JFR.check verbose=true` to verify effective settings.
- Distinguish `JFR.dump` (snapshot) from `JFR.stop` (terminates recording).
- Measure overhead against a baseline with a reproducible workload.
- Do not assume experimental CPU-time profiling is available on all OSes.
- Protect JFR files: recordings can contain class/method names, paths, system info, and application data.
- Delete or archive recordings per organizational retention policy.

## Official References

- [Oracle Java SE 25 — Configure Events and Flight Recorder](https://docs.oracle.com/en/java/javase/25/jfapi/configuration.html): event settings, period, threshold, stack trace, and JFR configuration.
- [Oracle Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:StartFlightRecording`, duration, settings, maxage, and maxsize.
- [Oracle Java SE 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `JFR.start`, `JFR.check`, `JFR.dump`, `JFR.stop`.
- [Java SE 25 API — jdk.jfr](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html): event settings and formats for `period`, `threshold`, `throttle`.
- [Java SE 25 API — Recording](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html): configuring and managing recording lifecycle via the Java API.
- [Java SE 25 API — EventSettings](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/EventSettings.html): `withPeriod`, `withThreshold`, `withStackTrace`.
- [Oracle Java SE 25 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): continuous recordings, profiling, and JDK Mission Control.
- [JEP 518 — JFR Cooperative Sampling](https://openjdk.org/jeps/518): improving asynchronous stack sampling stability in Java 25.
- [JEP 509 — JFR CPU-Time Profiling (Experimental)](https://openjdk.org/jeps/509): experimental CPU-time sampling on Linux.
- [JEP 520 — JFR Method Timing & Tracing](https://openjdk.org/jeps/520): method timing and tracing via bytecode instrumentation.
- [Oracle JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html): overview of JFR enhancements in Java 25.
