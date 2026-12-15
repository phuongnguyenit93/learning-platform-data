# Collecting Java Flight Recorder for Java 21 Applications

Java Flight Recorder (JFR) is a runtime event recording mechanism built into the JDK. JFR collects timestamped data about the JVM and the application, such as CPU sampling, garbage collection, memory allocation, threads, locks, and I/O. The data is saved to a `.jfr` file for analysis after an incident occurs or to inspect a specific runtime window.

With Java 21, you can start a recording at JVM startup, instruct a running JVM to record using `jcmd`, or control recordings from Java code via `jdk.jfr.Recording`. The choice depends on the goal: continuous background monitoring, capturing an ongoing incident, or actively recording a specific phase in the application.

## 1. What data does JFR collect?

JFR records events that occur in the JVM and the application. Every event has a timestamp; some events have a duration, a stack trace, or additional descriptive fields.

| Category | Example information | Questions that can be investigated |
|---|---|---|
| CPU and execution | Thread samples, method stack, CPU load | Which thread is consuming CPU? |
| Garbage collection | GC events, pauses, heap summary | Why are there long pauses or frequent GCs? |
| Allocation and objects | Allocation samples, class, stack trace | Which objects are being created frequently? |
| Thread and synchronization | Thread state, monitor enter, park | Where are threads waiting on locks or resources? |
| I/O | File read/write, socket read/write | Does waiting time come from the filesystem or the network? |
| Class loading and compiler | Class load, compilation | What is affecting startup or warm-up? |
| Application events | Custom application-defined events | How long does a specific business step take? |

JFR provides structured diagnostic data and does not replace business logs, metrics, or distributed tracing. For example, CPU samples are point-in-time sampled data, not a complete trace of every instruction executed. If you need to correlate a business operation with runtime events, the application can add custom JFR events or use an appropriate trace/correlation ID.

## 2. Choosing a recording configuration

JDK 21 provides two prebuilt JFC configurations in `<JAVA_HOME>/lib/jfr`:

| Configuration | Purpose | Characteristics |
|---|---|---|
| `default.jfc` or `default` | Continuous monitoring, background operation | Collects a balanced set of events with low overhead |
| `profile.jfc` or `profile` | Targeted investigation over a short period | Collects more data, may have higher performance impact |

`default.jfc` is a suitable starting choice for continuous recording. `profile.jfc` is suitable when more information about CPU, allocation, or locks is needed to isolate a problem. You should not enable `profile` for long periods without monitoring disk usage and workload impact.

Note: continuous recording using `default.jfc` does not collect heap statistics or allocation profiling. If you are investigating heap growth or object allocation sites, you need to choose `profile.jfc` or create a custom configuration enabling the required events, while monitoring overhead and additional storage usage.

A configuration specifies which events are enabled and their corresponding settings, for example:

- `enabled`: whether to record the event.
- `threshold`: only record duration events when the duration exceeds the threshold.
- `period`: interval for sampling or periodic events.
- `stackTrace`: whether to attach a stack trace.

You can create a custom configuration file from a standard configuration using `jfr configure` or JDK Mission Control (JMC). Keep the JDK's built-in configuration files intact and create your own customized copy to make changes easier to control.

For example, creating a custom configuration with a monitor contention recording threshold:

~~~bash
jfr configure --input profile.jfc --output app-profile.jfc jdk.JavaMonitorEnter#threshold=5ms
~~~

Then use the `app-profile.jfc` file as the settings for the recording. The path must point to a configuration file readable by the JVM.

## 3. Starting a recording at application startup

Use `-XX:StartFlightRecording` when you want to collect data from the moment the JVM starts running. This is useful when investigating startup, warm-up, or errors occurring very early.

Example of recording a profile for 5 minutes:

~~~bash
java -XX:StartFlightRecording=name=startup-profile,settings=profile,duration=5m,filename=recordings/startup.jfr -jar app.jar
~~~

Important parameters:

- `name`: recording name to identify it in control commands.
- `settings`: event configuration, for example `default` or `profile`.
- `duration`: recording duration; when the duration expires, the recording stops.
- `filename`: JFR file written when the recording stops.
- `dumponexit`: requests writing the recording to a file when the JVM shuts down.
- `maxage` and `maxsize`: limits the amount of data retained when the recording writes to disk.

If you need to retain background data for the last 6 hours and dump on JVM shutdown:

~~~bash
java -XX:StartFlightRecording=name=continuous,settings=default,disk=true,maxage=6h,maxsize=512m,dumponexit=true,filename=recordings/continuous.jfr -jar app.jar
~~~

`maxage` and `maxsize` help limit the retained data. When the limit is reached, JFR discards older chunks to make room for new data. This is a way to maintain a recent data window instead of letting the file grow indefinitely.

`dumponexit` is useful when the JVM terminates normally. It should not be treated as a guarantee that the final file will always be completely written if the process is forcefully killed, the host loses power, or storage fails.

## 4. Starting a recording on a running JVM with jcmd

When an application is already running, there is no need to restart it just to start JFR. Use `jcmd` included with JDK 21.

First, find the Java process:

~~~bash
jcmd -l
~~~

Then use the application's PID to start a recording:

~~~bash
jcmd <PID> JFR.start name=incident settings=profile
~~~

This example leaves the recording running until explicitly dumped or stopped. If you want it to stop automatically after a period of time and write a file upon completion, you can add `duration=5m filename=/tmp/incident.jfr`.

Check running recordings:

~~~bash
jcmd <PID> JFR.check name=incident verbose=true
~~~

If you want the recording to continue running but need to take an immediate snapshot of recent data, use `JFR.dump`:

~~~bash
jcmd <PID> JFR.dump name=incident filename=/tmp/incident-snapshot.jfr maxage=10m
~~~

`JFR.dump` writes data to a file while the recording keeps running. This is useful when you want to capture data during an ongoing incident and then continue monitoring.

When you want to stop the recording and write the final file:

~~~bash
jcmd <PID> JFR.stop name=incident filename=/tmp/incident-final.jfr
~~~

The `JFR.start`, `JFR.check`, `JFR.dump`, and `JFR.stop` commands have low impact according to the `jcmd` documentation classification. Even so, choose a duration, configuration, and storage location appropriate for the actual load.

`jcmd` must be run on the same machine as the JVM and typically must use the same effective user/group that launched the JVM. For applications in containers, run the tool in the appropriate container/PID namespace and ensure the user has permission to attach to the process.

If you are unsure of the syntax of a command on the running JDK version, ask the JVM itself:

~~~bash
jcmd <PID> help JFR.start
jcmd <PID> help JFR.dump
~~~

## 5. Distinguishing JFR.start, JFR.dump, and JFR.stop

These three commands have different lifecycles:

| Command | Effect | Recording state after command |
|---|---|---|
| `JFR.start` | Starts a new recording | Running |
| `JFR.dump` | Writes existing data to a file | Still running |
| `JFR.stop` | Stops the recording and can write to a file | Stopped |

If `JFR.stop` has no file destination in the command or recording configuration, data may be discarded when the recording closes. Therefore, in investigation procedures, explicitly specify `filename` when you want to save the file.

You can check all active recordings with:

~~~bash
jcmd <PID> JFR.check
~~~

Giving recordings clear names such as `startup`, `incident-2026-11-16`, or `baseline` helps distinguish multiple recordings on the same JVM.

## 6. Continuous recording and the recent data window

Continuous recording usually runs with `default.jfc`, writes data to a disk repository, and limits history by data age or size.

Example of starting an application with a 6-hour data window:

~~~bash
java -XX:StartFlightRecording=name=runtime-history,settings=default,disk=true,maxage=6h,maxsize=512m -jar app.jar
~~~

When a latency spike is detected, dump a window of data near the current time:

~~~bash
jcmd <PID> JFR.dump name=runtime-history filename=/var/log/app/incident.jfr maxage=30m
~~~

Distinguish between:

- The disk repository is the area JFR uses to store chunks while the recording is active.
- The JFR file is the dumped recording saved for archiving or analysis.
- `maxage`/`maxsize` limit the data still retained in the recording; they do not automatically create a permanent archive file for every dump.

If you want to change the repository directory, you can configure `-XX:FlightRecorderOptions` at JVM startup. Choose a filesystem with sufficient capacity and appropriate access permissions; avoid letting the repository fill up the volume containing application data.

## 7. Controlling recordings from Java code

When the application needs to start or stop a recording itself based on a business milestone, you can use the `jdk.jfr` API.

Example of recording a short interval using the `default` configuration:

~~~java
import jdk.jfr.Configuration;
import jdk.jfr.Recording;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

static Path captureRecording() throws IOException {
    Path directory = Path.of("recordings");
    Files.createDirectories(directory);

    Path output = directory.resolve("application.jfr");

    try (Recording recording =
             new Recording(Configuration.getConfiguration("default"))) {

        recording.setName("application-diagnostic");
        recording.setMaxAge(Duration.ofMinutes(30));
        recording.setMaxSize(256L * 1024 * 1024);

        recording.start();

        // Execute or wait for the workload segment to observe.
        runWorkloadToObserve();

        recording.stop();
        recording.dump(output);
    }

    return output;
}
~~~

`Recording` supports configuring, starting, stopping, and dumping data. The example above stops the recording before writing the file. The API also allows dumping while a recording is running; if you want to take a snapshot without stopping the recording, you need to design an appropriate recording lifecycle and limit data size.

Do not let every request create its own recording. Recordings generate additional data and management overhead; they should be controlled by an operational mechanism with restricted access, according to clear time intervals or conditions.

## 8. Analyzing JFR files with JDK tools

JDK 21 includes the `jfr` command-line tool in `<JAVA_HOME>/bin`. Some useful commands:

View overview statistics:

~~~bash
jfr summary incident.jfr
~~~

List available views:

~~~bash
jfr view all-views incident.jfr
~~~

View events by view:

~~~bash
jfr view <view-name> incident.jfr
~~~

Print specific events:

~~~bash
jfr print --events jdk.GarbageCollection,jdk.ExecutionSample incident.jfr
~~~

Print events related to virtual threads:

~~~bash
jfr print --events jdk.VirtualThreadPinned incident.jfr
~~~

Print metadata of events in the recording:

~~~bash
jfr metadata incident.jfr
~~~

`jfr summary` helps check whether the recording contains data, the number of events, and the size of each group. `jfr print` is useful when filtering specific events or exporting JSON/XML for further processing. For large recordings, avoid printing all events to the terminal because the output can be huge; filter by event or category.

## 9. Analyzing with JDK Mission Control

JDK Mission Control (JMC) provides a visual interface for JFR files. JMC is not included in a standard JDK installation; install a compatible version separately for the environment being analyzed.

Basic workflow:

1. Open JMC.
2. Open the JFR recording file.
3. Review Automated Analysis Results for initial suggestions.
4. Select the problematic time range.
5. Inspect the Code, Memory, Garbage Collections, Threads, Locks, and I/O pages.
6. Drill down from overview charts to specific events and stack traces.
7. Correlate event timestamps with application logs, metrics, and traces.

Example navigation guide:

| Symptom | JMC area to inspect |
|---|---|
| CPU increases without throughput increasing | CPU usage, Execution Samples, Code |
| Long GC pauses | Garbage Collections, Heap, Allocation |
| Slow requests and many waiting threads | Threads, Locks, I/O |
| Monitor contention | Locks, Java Monitor Enter |
| Many virtual threads pinned | Virtual thread events, Threads, and stack traces |
| Slow startup | Class Loading, Compilation, Code |

Do not draw conclusions from a single chart alone. For example, low CPU load can accompany high latency if requests are waiting on a database or network. Combine events, stack traces, wait times, and metrics from dependent systems.

## 10. JFR events related to virtual threads in Java 21

JFR provides events to observe the lifecycle and pinning state of virtual threads:

| Event | Meaning | Default |
|---|---|---|
| `jdk.VirtualThreadStart` | Virtual thread starts | Disabled |
| `jdk.VirtualThreadEnd` | Virtual thread ends | Disabled |
| `jdk.VirtualThreadPinned` | Virtual thread is pinned longer than threshold | Enabled, default threshold 20 ms |
| `jdk.VirtualThreadSubmitFailed` | Unable to submit or unpark virtual thread | Enabled |

Example of printing these events if the recording has them enabled:

~~~bash
jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed incident.jfr
~~~

`jdk.VirtualThreadStart` and `jdk.VirtualThreadEnd` are disabled by default because the volume of events can be very large in workloads creating many virtual threads. Enable them only when lifecycle or task count analysis is needed, and monitor recording size.

`jdk.VirtualThreadPinned` is useful when investigating blocking occurring inside `synchronized` blocks or native/foreign calls on Java 21. The event is recorded only when the pin duration exceeds the threshold. Not seeing the event does not mean there is no pinning shorter than the threshold.

## 11. Creating custom configurations and controlling granularity

If the default configuration does not collect the needed events, create a custom JFC. Do not directly modify `default.jfc` or `profile.jfc` in the JDK directory, as JDK updates or environment changes may overwrite your changes.

For example, starting from `profile.jfc` and lowering the monitor contention threshold:

~~~bash
jfr configure --input profile.jfc --output app-profile.jfc jdk.JavaMonitorEnter#threshold=5ms
~~~

Use the new configuration:

~~~bash
jcmd <PID> JFR.start name=lock-investigation settings=/opt/app/jfr/app-profile.jfc duration=3m filename=/var/log/app/locks.jfr
~~~

Event configuration must balance detail and overhead:

- A lower threshold records more duration events.
- Enabling stack traces can make the recording larger and increase collection cost.
- Shorter sampling periods generate more samples.
- Enabling high-frequency events can cause the file to grow rapidly.

A recording is only valuable when you know which configuration produced it. Record the settings name, JDK version, capture timestamp, and running workload along with the incident metadata.

## 12. Overhead, storage, and operational impact

JFR is designed to collect data with low overhead, but no configuration guarantees zero impact on the application under every workload.

Factors that increase overhead:

- Using `profile.jfc` for extended periods.
- Enabling high-frequency events or setting thresholds too low.
- Collecting stack traces for many events.
- Keeping recordings too long or without `maxage`/`maxsize` limits.
- Dumping large recordings to a slow or nearly full filesystem.
- Collecting heavy additional information, such as path to GC roots when investigating memory leaks.

A safe workflow:

1. Start with `default.jfc` for continuous recording.
2. Use `profile.jfc` for short periods to investigate.
3. Set age and size limits on the data.
4. Check the available space of the repository and dump destination.
5. Compare latency/throughput before and during capture.
6. Disable or stop intensive recordings once sufficient data is collected.

The `path-to-gc-root` option can help investigate retained objects, but collecting paths to GC roots can pause the JVM for a period of time. Only enable it when a memory leak is suspected and the impact has been weighed.

## 13. Protecting data in recording files

JFR files may contain sensitive information depending on enabled events and data written by the application into custom events. Examples include thread names, classes/methods, stack traces, hostnames, file paths, environment information, or application-attached event data.

Apply the following principles:

- Store recordings in a directory readable only by authorized operators.
- Use access permissions and storage encryption appropriate for production data.
- Do not send JFR files to public places or attach them to tickets without reviewing the contents.
- Avoid putting tokens, passwords, session IDs, or sensitive payloads into custom events.
- Define a retention period and delete files after the investigation is complete.
- If events need to be filtered before sharing, you can use `jfr scrub`, then inspect the scrubbed file; do not treat scrubbing as a guarantee that all data is anonymized.

JFR is useful for incident investigation, but recording files must be handled as operational artifacts that may contain internal data.

## 14. Incident capture workflow

A short workflow that can be applied when production experiences abnormal CPU, latency, or GC:

1. Record the start and end times of the symptom with a clear timezone.
2. Identify the exact PID and JVM serving the failing requests.
3. Check existing recordings with `JFR.check`.
4. If a continuous recording is already active, dump the data window surrounding the incident timestamp.
5. If no recording exists, start `JFR.start` with `profile` for a short duration if the issue is still recurring.
6. Record the filename, settings, JDK version, replica, and relevant request/correlation IDs.
7. Use `jfr summary` to inspect the file, then open it in JMC or filter with `jfr print`.
8. Correlate findings with metrics, logs, and traces before changing configuration.
9. Stop intensive recordings and store artifacts in a controlled location.

If the incident has already ended and there was no continuous recording, a recording started afterward only reflects the new state. It cannot recover events that occurred before the capture time.

## 15. JFR collection checklist for Java 21

- [ ] Choose `default.jfc` for continuous recording and `profile.jfc` for short-term profiling.
- [ ] Decide whether to start the recording at JVM startup or on a running process.
- [ ] Give the recording a clear name and save the file to a location with sufficient space.
- [ ] Use `maxage`/`maxsize` to limit the history of a continuous recording.
- [ ] Use `jcmd JFR.check` to verify the recording is active.
- [ ] Use `JFR.dump` if you want to take a snapshot while keeping the recording running.
- [ ] Use `JFR.stop` when you want to end the recording and write the final file.
- [ ] Use `jfr summary`, `jfr view`, `jfr print`, or JMC for analysis.
- [ ] Enable detailed events, stack traces, or GC-root paths only when there is a specific investigation goal.
- [ ] Monitor overhead, disk usage, and JFR file access permissions.
- [ ] Correlate results with metrics, logs, and traces from the same time window.
- [ ] Stop intensive recordings and delete artifacts when the retention period expires.

## Official References

- [Java SE 21 Troubleshooting Guide — Flight Recorder](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html)
- [Java SE 21 Tool Specifications — jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)
- [Java SE 21 Tool Specifications — jfr](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html)
- [Java SE 21 Tool Specifications — java / StartFlightRecording](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html)
- [Java SE 21 API — jdk.jfr.Recording](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/Recording.html)
- [Java SE 21 API — jdk.jfr.Configuration](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/Configuration.html)
- [Java SE 21 Flight Recorder API Programmer's Guide — Configurations](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-configurations.html)
- [Oracle Java 21 Core Libraries — Virtual Threads and JFR Events](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
