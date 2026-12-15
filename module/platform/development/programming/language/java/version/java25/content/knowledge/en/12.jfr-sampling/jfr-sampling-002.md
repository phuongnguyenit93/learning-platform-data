# Creating, Stopping, and Collecting Recordings Using JVM Options or JDK Diagnostic Tools

> **Chapter:** JFR Sampling
>
> **Scope:** Java 25 / JDK 25. This hands-on lesson guides you through creating recordings at startup, attaching to a running JVM with `jcmd`, dumping or stopping recordings, collecting `.jfr` files, and inspecting data with JDK tools. It prioritizes current commands, bounded configurations, and JFR enhancements included in Java 25.

## 1. What Is JFR Used For?

**Java Flight Recorder (JFR)** is an event and diagnostic data recording system built into the JVM. A recording can capture timestamps, threads, stack traces, and events related to:

- CPU and method execution samples.
- Garbage collection, allocation, and heap usage.
- Thread scheduling, monitor contention, parking, and sleeping.
- File I/O, socket I/O, and other JVM events.
- Application-defined events via the `jdk.jfr` API.

JFR is suited for recording data while an application runs and analyzing it after an incident. Instead of having to predict the exact moment an issue occurs in order to open a profiler, a service can maintain a continuous recording with a low-overhead configuration and then dump the window surrounding an alert.

### Learning Outcomes

You will be able to:

1. Start a recording with `-XX:StartFlightRecording`.
2. Start, check, dump, and stop a recording on a running JVM using `jcmd`.
3. Choose `default.jfc` or `profile.jfc` according to your goal.
4. Bound retained data using `maxage` and `maxsize`.
5. Inspect files using `jfr summary`, `jfr view`, `jfr print`, and JDK Mission Control.
6. Protect recordings and collect sufficient data without creating unbounded files.

## 2. Choosing the Right Recording Configuration

JDK 25 ships two built-in configurations in `JAVA_HOME/lib/jfr`:

| Configuration | Goal | Usage |
| --- | --- | --- |
| `default.jfc` | Continuous collection with low data volume and overhead | Use as the baseline for long-term or always-on production recordings. |
| `profile.jfc` | Collects more events to find detailed bottlenecks | Use over short windows when deep analysis is needed. |

`default.jfc` is the right choice for continuous recordings. `profile.jfc` records more data and can affect performance, so enable it only for the duration needed during an investigation. Actual overhead depends on workload, event settings, event rates, and hardware; measure on a representative environment.

Do not start with a configuration that enables every event. An overly verbose recording can create large files, increase write overhead, and make it harder to find relevant information. If default events are insufficient, create a separate `.jfc` file from a built-in configuration and adjust only the events needed for analysis; do not modify the JDK's `default.jfc` or `profile.jfc`.

## 3. Identifying the JVM and Collection Permissions

`jcmd` resides in the JDK's `bin` directory. To list JVMs visible on the same machine:

~~~bash
jcmd -l
~~~

Example output:

~~~text
4812 com.example.orders.OrderApplication
9270 org.apache.catalina.startup.Bootstrap
~~~

In the following examples, `4812` is an illustrative PID. Replace it with the actual PID of the process you are investigating.

### Attach Prerequisites

- Run `jcmd` on the same machine as the target JVM.
- Typically you must use the same effective user/group that started the JVM.
- In containers, PID namespaces can differ from the host; `jcmd -l` will not necessarily list JVMs running in separate Docker processes. Run the tool inside the target container or in the appropriate PID namespace.
- Use `jcmd <pid> help` to verify the diagnostic commands supported by the target JVM.

~~~bash
jcmd 4812 help
jcmd 4812 help JFR.start
jcmd 4812 help JFR.dump
~~~

Do not grant attach permissions or read access to recording files to unauthorized users. JFR can contain class/method names, stack traces, file paths, request details, or data written by the application into custom events.

## 4. Method 1 — Creating a Recording at JVM Startup

If you can configure the application launch command, use `-XX:StartFlightRecording`. This is useful when you want to capture data from the first seconds of execution or record continuously before an incident occurs.

### 4.1. Fixed-Duration Recording

~~~bash
java -XX:StartFlightRecording:name=checkout-profile,settings=profile,duration=90s,filename=checkout-profile.jfr,dumponexit=true -jar checkout-service.jar
~~~

Illustrative parameters:

| Parameter | Meaning |
| --- | --- |
| `name` | Recording name for identification. |
| `settings=profile` | Uses the profiling configuration that captures richer data. |
| `duration=90s` | Stops automatically after 90 seconds. Supports `s`, `m`, `h`, or `d`. |
| `filename` | Path to the `.jfr` file when the recording is written. |
| `dumponexit=true` | Writes an active recording when the JVM shuts down. |

When the recording reaches its duration, JFR finalizes the file as configured. `dumponexit=true` is an added safeguard in case the JVM shuts down before the duration expires; do not rely on it as a substitute for controlled dump/stop procedures.

### 4.2. Starting with a Low-Overhead Configuration

~~~bash
java -XX:StartFlightRecording:name=checkout-continuous,settings=default,disk=true,maxage=6h,maxsize=1g -jar checkout-service.jar
~~~

This recording runs continuously and bounds disk data to a maximum age of 6 hours or a maximum size of 1 GB. When you need to extract data, use `jcmd JFR.dump` as shown in Section 6. Choose `maxage`/`maxsize` values based on event generation rate, disk capacity, and the investigation window you need to retain.

### 4.3. Viewing JVM Option Help

~~~bash
java -XX:StartFlightRecording:help
~~~

The argument to `-XX:StartFlightRecording` is a comma-separated list of `key=value` pairs. If your shell or JVM invocation requires it, wrap the entire argument in double quotes:

~~~bash
java "-XX:StartFlightRecording:name=checkout-profile,settings=profile,duration=90s,filename=checkout-profile.jfr" -jar checkout-service.jar
~~~

## 5. Method 2 — Starting a Recording on a Running JVM

You do not need to restart an application just to begin recording. Use `JFR.start`:

~~~bash
jcmd 4812 JFR.start name=incident-profile settings=profile duration=2m filename=incident-profile.jfr
~~~

The JVM starts recording `incident-profile` with `profile.jfc`, records for up to 2 minutes, and saves to the specified file when the recording finishes.

To start a recording with an unbounded duration, omit `duration`; you must explicitly dump or stop it later:

~~~bash
jcmd 4812 JFR.start name=incident-window settings=profile disk=true
~~~

JFR returns recording details, including the assigned name or ID. Keep that name to use with `JFR.check`, `JFR.dump`, and `JFR.stop`.

### Checking Running Recordings

~~~bash
jcmd 4812 JFR.check
jcmd 4812 JFR.check name=incident-window verbose=true
~~~

`JFR.check` reports which recordings are active; `verbose=true` also displays event settings. If you do not remember the recording name, run the command without `name`.

## 6. Dumping Data Without Stopping the Recording

This is the most useful operation during production investigations. `JFR.dump` writes currently retained data to a file while **the recording keeps running**:

~~~bash
jcmd 4812 JFR.dump name=incident-window filename=incident-snapshot.jfr
~~~

You can dump a specific time range instead of all retained data:

~~~bash
jcmd 4812 JFR.dump name=incident-window begin=-15m filename=incident-last-15m.jfr
~~~

`begin=-15m` requests data starting 15 minutes before the dump time. JDK 25 supports `begin`/`end` using absolute timestamps or relative offsets (such as `-15m`, `-30s`). If you need exact time bounds, verify the timestamp format in the `jcmd` documentation for your specific JDK.

After dumping, verify the recording is still active:

~~~bash
jcmd 4812 JFR.check name=incident-window
~~~

If you need to keep collecting after taking a snapshot, do not use `JFR.stop` at this step. Multiple dumps can produce multiple files; include the PID, timestamp, or incident ID in filenames to avoid overwriting files and to aid correlation.

## 7. Stopping a Recording and Preserving the File

`JFR.stop` terminates a recording. If you want to keep the data, **you must specify `filename`**:

~~~bash
jcmd 4812 JFR.stop name=incident-window filename=incident-final.jfr
~~~

If `filename` is omitted, the recording's data is discarded instead of being saved to a file. Therefore, verify the target path and available disk space before stopping.

Verify again:

~~~bash
jcmd 4812 JFR.check
~~~

Once stopped, `incident-window` no longer appears in the active list.

### Distinguishing the Three Lifecycle Commands

| Command | Effect | Recording After Command |
| --- | --- | --- |
| `JFR.start` | Creates and starts a recording | Running |
| `JFR.dump` | Writes a snapshot to a file | **Still running** |
| `JFR.stop` | Ends the recording; optionally writes a file via `filename` | Stopped |

Do not confuse `JFR.dump` with `JFR.stop`: if the goal is to capture a snapshot and keep observing, use `dump`; if the goal is to end the collection session, use `stop filename=...`.

## 8. Maintaining a Bounded Continuous Recording

For long-running services, a recording using `default.jfc` with age/size limits can keep recent data available for post-incident investigation.

~~~bash
jcmd 4812 JFR.start name=always-on settings=default disk=true maxage=6h maxsize=1g
~~~

When an alert fires:

~~~bash
jcmd 4812 JFR.dump name=always-on filename=orders-before-incident.jfr
~~~

After finishing the investigation or when freeing the recording:

~~~bash
jcmd 4812 JFR.stop name=always-on filename=orders-recording-final.jfr
~~~

`maxage` and `maxsize` bound retained data for a disk-backed recording. When a limit is reached, older data is evicted to keep the most recent window; this is not a size limit on exported dump files. Exported dump files are separate artifacts and require their own retention policy.

### Choosing a Retention Window

| Need | Initial Configuration to Try |
| --- | --- |
| Production service needing recent history | `settings=default,maxage=6h,maxsize=1g` |
| A short profiling session | `settings=profile,duration=1m` to `5m` |
| Suspected memory leak investigation | Appropriate profile recording, then consider `path-to-gc-roots=true` on a deliberate dump |

These are starting points, not universal quotas. Adjust using actual disk consumption measurements; if the event rate is high, 1 GB may retain only a short time span.

## 9. Analyzing Files with JDK Tools

`.jfr` files use a binary format. The JDK includes the `jfr` command in `JAVA_HOME/bin`.

### 9.1. High-Level Inspection

~~~bash
jfr summary incident-snapshot.jfr
~~~

`jfr summary` reports general metadata, time span, and event counts. This step confirms the file contains data, identifies which events consume the most space, and helps decide what to filter next.

### 9.2. Viewing Aggregated Data Groups

~~~bash
jfr view all-views incident-snapshot.jfr
jfr view all-events incident-snapshot.jfr
~~~

You can display a specific view if you know its name:

~~~bash
jfr view <view-name> incident-snapshot.jfr
~~~

Available views depend on the JDK version and recording contents. Use `jfr help view` or `jfr view all-views` to see available views, then replace `<view-name>` with a listed view name; do not assume every JDK build shares the exact same list.

### 9.3. Printing Events Under Investigation

~~~bash
jfr print --events jdk.ExecutionSample incident-snapshot.jfr
jfr print --events jdk.GarbageCollection incident-snapshot.jfr
jfr print --categories GC incident-snapshot.jfr
~~~

You can limit stack depth or emit machine-readable output:

~~~bash
jfr print --stack-depth 20 --events jdk.ExecutionSample incident-snapshot.jfr
jfr print --json --events jdk.GarbageCollection incident-snapshot.jfr
~~~

`jfr metadata incident-snapshot.jfr` lists event types and field schemas present in the recording. This lets you verify whether an event was recorded before writing filters or analysis pipelines.

### 9.4. Filtering Data Before Sharing

Recordings may contain sensitive information. `jfr scrub` creates a filtered copy by event, category, or thread:

~~~bash
jfr scrub --exclude-events jdk.SocketRead,jdk.SocketWrite incident-snapshot.jfr incident-scrubbed.jfr
~~~

This example is illustrative; choose filters based on the actual data you need to protect. After scrubbing, inspect the output file with `jfr summary` and `jfr print` to confirm the remaining content still supports the investigation. Do not treat scrub as an automatic guarantee that all secrets are removed; verify custom events and application-written fields.

## 10. Analyzing with JDK Mission Control

**JDK Mission Control (JMC)** provides a GUI to inspect recordings as tables, charts, call trees, and event groups. JMC is not bundled in the standard JDK installation; install it separately if a visual analyzer is needed.

Basic workflow:

1. Open the `.jfr` file in JMC.
2. Check the time span, event count, and JVM details.
3. Inspect CPU usage, Hot Methods, Threads, Lock Instances, and Garbage Collections.
4. Select the time window containing a latency spike or incident.
5. Drill down from overview events to stack traces and relevant methods.
6. Correlate findings with application metrics, logs, and incident timestamps.

A recording full of events does not automatically reveal the root cause. Ask specific questions:

- High CPU: which threads have many execution samples and which methods appear frequently on the stack?
- Increased latency: are threads running code, waiting on monitors, parked, sleeping, or waiting on I/O?
- GC pauses: what are the GC type, duration, allocation pressure, and how does heap occupancy change?
- Lock contention: which thread holds the lock and which threads are waiting?
- Increased allocation: which classes are allocated most often and which stack traces lead to those allocations?

## 11. New JFR Features in Java 25

JDK 25 introduces three noteworthy changes when reading recordings:

| JEP | Status in JDK 25 | Significance |
| --- | --- | --- |
| **518 — JFR Cooperative Sampling** | JDK 25 feature | Improves stack sampling stability by coordinating stack walking at safepoints and reducing safepoint bias. |
| **520 — JFR Method Timing & Tracing** | JDK 25 feature | Adds method call timing and tracing via bytecode instrumentation. |
| **509 — JFR CPU-Time Profiling** | **Experimental** in JDK 25 | Collects more accurate CPU-time samples on Linux; do not treat as a stable production baseline. |

### Sampling vs. Method Timing/Tracing

- **Sampling** captures stack snapshots at instants in time. It is suited for finding where a program spends time without recording every individual method call.
- **Method timing/tracing** uses instrumentation to record call details and durations for selected methods. It produces finer-grained data but must be narrowly filtered to control overhead and recording size.

JEP 518 improves the underlying sampling mechanism. JEP 520 expands method measurement/tracing capabilities; JDK 25 includes `jdk.MethodTiming` and `jdk.MethodTrace`. When using these events, configure a custom JFC with specific method/package filters and verify with `jfr metadata`. Do not enable tracing across all application methods in long-running production recordings.

JEP 509 remains marked experimental in Java 25 and targets Linux only. This hands-on guide does not use it as a default configuration; if a research environment tests it, keep it separate from production baselines and verify support on the exact JDK build.

## 12. Creating Custom JFC Files When Defaults Are Insufficient

When you need to enable extra events or change thresholds/periods, create a new configuration from `default.jfc` or `profile.jfc` using `jfr configure`:

~~~bash
jfr configure --input profile.jfc --output checkout-profile.jfc
~~~

Then adjust event settings for your goal, such as enabling a duration event or configuring a filter for method tracing. The general syntax for an event setting is:

~~~text
<event-name>#<setting-name>=<value>
~~~

Common settings include:

| Setting | Meaning |
| --- | --- |
| `enabled` | Whether the event is recorded. |
| `threshold` | Records only events whose duration reaches the threshold. |
| `period` | Interval for periodic events. |
| `stackTrace` | Whether to capture a stack trace for the event. |
| `filter` | Selects classes/methods for events supporting filters, including `jdk.MethodTiming` and `jdk.MethodTrace`. |

Verify exact syntax and available settings on your target JDK with:

~~~bash
jfr help configure
jfr metadata
~~~

Once the JFC file is created, pass it at launch or attach time:

~~~bash
jcmd 4812 JFR.start name=checkout-methods settings=checkout-profile.jfc duration=60s filename=checkout-methods.jfr
~~~

Specify the full path if the JFC file is not in the JDK's default directory. Do not edit built-in configurations; keep custom JFC files alongside source/configuration in your team's repository so results are reproducible.

## 13. Notes for Memory Leak Recordings

If a memory leak is suspected, the recording must begin **before** the process runs out of memory or restarts. You can dump data including paths to GC roots:

~~~bash
jcmd 4812 JFR.dump name=always-on filename=memory-investigation.jfr path-to-gc-roots=true
~~~

Collecting paths to GC roots can take time and pause the application briefly. Enable it only when actively investigating a suspected memory leak, not as a default for continuous recordings.

Recordings can reveal allocation stacks and object-retention clues; they do not replace a heap dump in every case. When you need the exact object reference graph keeping objects alive, also consider taking a heap dump and analyzing it with appropriate tools while accounting for pause and disk impact.

## 14. Access Permissions, Storage Size, and Sensitive Data

A JFR file can expose:

- Internal package, class, and method names, as well as stack traces.
- Thread names, file paths, hostnames, or endpoints.
- Exception messages, custom event fields, or business metadata.
- Request details if written into events by the application.

Therefore:

- Store files in a directory with restricted access permissions.
- Define retention for exported dump files; recording `maxage`/`maxsize` limits do not automatically manage separately saved dump files.
- Never upload production recording files to public locations or unrestricted tickets.
- Use `jfr scrub` or an approved filtering process before sharing.
- Do not enable events or custom fields containing passwords, tokens, secrets, or sensitive payloads.
- Delete files once the investigation concludes according to your organization's retention policy.

## 15. Common Issues

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `jcmd -l` does not list the JVM | JVM is in another container namespace or user lacks visibility | Run `jcmd` in the matching container/namespace and as the matching user. |
| Attach reports permission/access denied | Different effective user/group or attach mechanism restricted | Use the account running the JVM and check runtime/container policy. |
| `JFR.start` cannot find settings | Invalid JFC name or file outside JDK directory | Use `default`/`profile` or provide the full path to the `.jfc` file. |
| `.jfr` file missing after `JFR.start` | Recording is still running, not yet dumped/stopped, or filename omitted | Use `JFR.check`, then `JFR.dump` or `JFR.stop filename=...`. |
| Data lost after `JFR.stop` | Stopped without specifying `filename` | Stop only after specifying the destination file path. |
| Recording gone after dump? | `JFR.stop` may have been called instead of `JFR.dump` | Check command history and state with `JFR.check`; `JFR.dump` keeps the recording active. |
| Recording too large | `profile` used too long, too many events enabled, or unbounded retention | Use `default` for continuous; set `maxage`/`maxsize`; enable detailed events briefly. |
| Expected event missing | Event not enabled or threshold/period unsuitable | Check `jfr metadata`, JFC, and event settings. |
| Recording contains sensitive info | Custom event or event with sensitive fields | Restrict events, scrub before sharing, and lock down file permissions. |
| CPU analysis shows no hot methods | Recording too short, non-representative workload, or low sample count | Record while real workload runs; use a controlled short profile and compare runs. |

## 16. Practical Exercises

### Exercise A — Startup Recording

Launch a test application with `-XX:StartFlightRecording` using `settings=profile`, `duration=60s`, and a specific filename.

**Pass criteria:** the `.jfr` file is created, `jfr summary` reads it, and the recording covers the expected duration.

### Exercise B — Attach to a Running JVM

Start the application first, locate its PID with `jcmd -l`, then:

1. `JFR.start` named `manual-profile`.
2. `JFR.check` to confirm it is running.
3. `JFR.dump` to create a snapshot.
4. `JFR.check` to confirm the recording is still active.
5. `JFR.stop` with `filename` to finish and save the file.

**Pass criteria:** both snapshot and final files exist, and the recording stops after step 5.

### Exercise C — Bounded Continuous Recording

Start a `default` recording with `maxage` and `maxsize`. Dump data after generating workload, confirm the recording keeps running, and verify the dump file is analyzable.

**Pass criteria:** explain how repository retention differs from dump file retention.

### Exercise D — Find a Bottleneck

Use `jfr view` or JDK Mission Control to identify a symptom: CPU samples concentrated in a method, lock waits, socket read/write, or GC pauses.

**Pass criteria:** cite supporting events/stack traces, the time window, and limitations of the conclusion.

### Exercise E — Share a Recording Safely

Create a filtered recording using `jfr scrub`, then re-verify it with `jfr summary` and `jfr print`.

**Pass criteria:** retain only events needed by the recipient and ensure no sensitive fields in custom events are exposed.

## 17. Operational Checklist

- [ ] Identify the exact PID, JDK, and user of the target JVM to attach.
- [ ] Choose `default` for continuous recording or `profile` for short profiling sessions.
- [ ] Give recordings meaningful names and record PID/timestamp/incident ID.
- [ ] Bound continuous recordings with `maxage` and/or `maxsize`.
- [ ] Distinguish `JFR.dump` (keeps running) from `JFR.stop` (terminates).
- [ ] When stopping, always specify `filename` if data must be preserved.
- [ ] Inspect files with `jfr summary` before deep analysis.
- [ ] Use `jfr metadata` to confirm events are present; filter with `jfr print` or `jfr view`.
- [ ] Enable `profile`, method tracing, or path-to-GC-roots only with targeted scope.
- [ ] Do not use experimental JEP 509 as a production baseline in Java 25.
- [ ] Restrict read permissions on JFR files, scrub before sharing, and apply retention to dumps.
- [ ] Document JDK vendor/version, JFC settings, collection commands, and workload timing to reproduce results.

## 18. Official References

1. [Oracle Java 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:StartFlightRecording`, `settings`, `duration`, `filename`, `maxage`, `maxsize`, `dumponexit`.
2. [Oracle Java 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `JFR.start`, `JFR.check`, `JFR.dump`, `JFR.stop`, and options.
3. [Oracle Java 25 — The jfr Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `summary`, `view`, `print`, `metadata`, `scrub`, `assemble`, `disassemble`.
4. [Oracle Java 25 — Flight Recorder Configurations](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-configurations.html): `default.jfc`, `profile.jfc`, and event configuration.
5. [Oracle Java 25 — Configure Events and Flight Recorder](https://docs.oracle.com/en/java/javase/25/jfapi/configuration.html): event settings, threshold, period, stack trace, and filter.
6. [Oracle Java 25 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): creating recordings, JDK Mission Control, and diagnostic workflows.
7. [JEP 518 — JFR Cooperative Sampling](https://openjdk.org/jeps/518): changes to stack sampling in JDK 25.
8. [JEP 520 — JFR Method Timing & Tracing](https://openjdk.org/jeps/520): method timing and tracing via bytecode instrumentation.
9. [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): status of JEP 518, JEP 520, and experimental JEP 509.

**Key takeaway:** The JFR workflow has three distinct operations: **start to begin**, **dump to capture data while continuing to record**, and **stop to end the recording**. Use `default` for bounded continuous history, `profile` for short investigations, and verify files with `jfr summary` before analyzing or sharing. JFR is only effective when recordings are captured at the right time, with the right events, bounded in size, and protected as sensitive operational data.
