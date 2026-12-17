# Starting, Dumping, and Stopping Recordings with Supported Tools

Java Flight Recorder (JFR) is an event recording system for the JVM and applications over time. A recording can contain events covering garbage collection, allocation, CPU sampling, threads, lock contention, class loading, I/O, and many other runtime activities. JFR is useful when investigating the cause of latency spikes, high CPU, allocation churn, GC pressure, or blocked threads that standard logs do not capture in sufficient detail.

To collect data, operators typically use `jcmd` to send diagnostic commands to a running JVM. The core operations are starting a recording, checking status, dumping a recording to a file, and stopping the recording. The available command set and syntax depend on the JDK/vendor and the target process; therefore, always discover help directly on the target JVM before execution. Never assume a command or option present on a development machine exists in production.

This lesson walks through the recording lifecycle from start to saving the file and stopping, choosing settings, capturing a snapshot while a recording continues, managing duration and size, verifying files, and avoiding risks around overhead, disk usage, and sensitive data.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what types of events a JFR recording captures and what questions it answers.
2. Identify the right JVM process and confirm supported JFR commands.
3. Look up the syntax for `JFR.start`, `JFR.check`, `JFR.dump`, and `JFR.stop`.
4. Choose appropriate settings such as `default`, `profile`, or a custom JFC configuration file.
5. Start a recording with an explicit duration and output path.
6. Check active recordings and identify the target recording by name or ID.
7. Dump a snapshot to capture data up to the current moment without necessarily stopping the recording.
8. Stop a recording and save the final output file.
9. Manage continuous recordings, size limits, retention, and disk repositories.
10. Verify recording files and inspect summaries/events using JFR tools.
11. Troubleshoot command, attach, output path, and recording lifecycle errors.
12. Collect JFR data in a controlled manner in production environments.

## 1. What Is a JFR Recording?

### 1.1. Events Recorded Over Time

JFR captures events emitted by the JVM, runtime libraries, or the application. Each event can include a timestamp, duration, thread, stack trace, and event-specific data fields.

Commonly useful event groups:

| Group | Example Data | Questions Answered |
|---|---|---|
| Garbage collection | GC cycles, pauses, phases | Does GC coincide with latency spikes? |
| Allocation | Object allocations, allocation samples | Which classes/methods allocate the most objects? |
| CPU | Execution samples, CPU load | Which threads or code paths consume CPU? |
| Thread | Thread start/end, park, sleep | Are threads running, waiting, or blocked? |
| Lock | Monitor contention, thread parks | Is a lock causing long wait times? |
| Class loading | Class load/unload | Are class loaders or class counts growing abnormally? |
| I/O | File/socket I/O events depending on config | Are slow I/O operations coinciding with the incident? |
| Safepoint | Safepoint events depending on JDK | Does the pause come from the VM operation or time to reach a safepoint? |

The exact event list depends on the JDK, settings, and event configuration. Not every recording contains all groups listed above.

### 1.2. A Recording Covers a Time Interval

A recording has a start time, a collection window, and an end time. A JFR file typically stores binary data that can be analyzed with Java Mission Control (JMC) or the `jfr` tool included in the JDK.

A recording is neither a thread dump nor a heap dump:

- A thread dump is a snapshot of thread states at a single point in time.
- A heap dump captures the heap object graph at a single point in time.
- JFR is a timeline of events over a period of time.

These data types complement one another. For example, JFR points out rising allocation during an incident window; a heap dump afterward helps identify which objects are being retained.

### 1.3. Low Overhead, Not Zero Overhead

JFR is designed to record with overhead suitable for runtime observation, but the cost depends on:

- Settings and enabled events.
- Event frequency.
- Stack trace depth and sampling.
- Recording duration.
- Thread count and load level.
- Whether the recording is stored in memory or on disk.
- Event types and JDK build.

A detailed recording configuration can increase CPU, memory, disk I/O, and file size. Choose the level of detail based on the diagnostic question.

### 1.4. JFR and Control Tools

In a typical workflow:

- `jcmd` sends commands to the target JVM to start, check, dump, or stop a recording.
- `jfr` reads, summarizes, and prints data from a recording file.
- JMC provides a UI for analyzing timelines, events, threads, and specialized views.

Tools must be compatible with the file/JDK and environment. This lesson focuses on controlling recordings using commands that the target JVM actually supports.

## 2. Discovering JFR Commands on the Target JVM

### 2.1. Identifying the Right Process

List visible JVM processes:

~~~bash
jcmd -l
~~~

Confirm the PID against the service, user, command line, and environment/container. A host PID may differ from a PID inside a container namespace.

If multiple JDKs are present, check the path of the `jcmd` binary being invoked and the JDK of the target JVM. Tools do not strictly have to come from the exact same installation directory for every command to work, but using a compatible toolchain minimizes version discrepancies.

### 2.2. Querying the Target's Command Set

Run general help:

~~~bash
jcmd <pid> help
~~~

Verify whether the JVM advertises the `JFR.*` command group. Then look up each command you intend to use:

~~~bash
jcmd <pid> help JFR.start
jcmd <pid> help JFR.check
jcmd <pid> help JFR.dump
jcmd <pid> help JFR.stop
~~~

Do not run a command solely because it appears in an old runbook. If a command is absent from the target's list, verify the JDK/vendor/version and choose another supported diagnostic method.

### 2.3. Why Can the Command Set Differ?

JFR availability and command syntax depend on:

- JDK major version and update/build.
- JDK vendor/distribution.
- JVM implementation.
- Platform and architecture.
- Packaged runtime features.
- Attach permissions and security configuration.
- Recording state or JVM prerequisites.

One JVM may support JFR while lacking the exact same options as another JVM. The target process's help output is the authoritative source of syntax at execution time.

### 2.4. Reading Help Before Recording

For each command, check:

- Option names and meanings.
- Default values.
- Required options.
- Recording name or ID.
- How `filename` is specified.
- Units for `duration`/`maxage`/`maxsize`.
- Behavior when a recording already exists.
- Impact and prerequisites.

If help is unclear, check the documentation for the exact JDK/vendor or test in staging first. Do not guess options by copying syntax from another version.

## 3. Choosing Settings Before Starting

### 3.1. Settings Determine What Events Are Recorded

A JFR recording uses an event configuration, often called recording settings or a JFC configuration. Settings control event enablement, thresholds, periods, stack traces, and detail level.

A lightweight configuration suits general observation; a more detailed configuration helps uncover root causes at the expense of higher overhead and more generated data.

### 3.2. `default` and `profile`

Some JDKs ship built-in configurations named `default` and `profile`:

- `default` is typically designed for general observation with lower overhead.
- `profile` typically enables additional events or higher detail useful for profiling.

Template names, contents, and distribution depend on the JDK. Check the runtime's documentation and command help. Do not treat these two names as a guarantee that every build shares the exact same event set.

### 3.3. When to Use `default`

Consider `default` when:

- Long-term background observation is needed.
- You want baseline GC, thread, and runtime data.
- The incident is not yet clearly reproduced.
- Production has strict overhead limits.
- A continuous recording with bounded retention is needed.

This is usually a sensible starting choice, though you must confirm that required events are enabled in that specific template.

### 3.4. When to Use `profile`

Consider `profile` when:

- Investigating within a short window.
- Additional allocation/CPU/lock detail is needed.
- Representative load is present and recording time is bounded.
- CPU, memory, and disk impact have been evaluated.

Do not run a profile recording indefinitely without evaluating overhead and data size.

### 3.5. Using a Custom JFC File

A `.jfc` file lets you tailor events and thresholds to a specific question. For example, you can enable a disabled event, adjust a threshold, or toggle stack traces for events under analysis.

Create/configure JFC files using JDK-supported tools and workflows. Test configurations before deploying to production. Do not edit shared system template files directly without version control and rollback.

### 3.6. Mapping Settings to Questions

| Question | Event Groups to Consider |
|---|---|
| Are GC pauses causing latency spikes? | Garbage collection, safepoints, thread scheduling |
| Where is the allocation rate increasing? | Allocation events/samples, execution samples |
| Which code is causing high CPU? | CPU/execution sampling, thread states |
| Which lock are threads waiting on? | Java monitor/lock contention, thread parks |
| Is class loading increasing? | Class loading/unloading, class loader activity |
| Is I/O slow? | File/socket I/O events if supported by runtime/settings |

Do not enable every event just because it is available. Selecting events around a hypothesis makes recordings much easier to analyze.

## 4. Starting a Bounded-Duration Recording

### 4.1. Common Syntax

On HotSpot JDKs supporting these commands, a common invocation is:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=2m filename=/var/tmp/incident.jfr
~~~

Common option meanings:

- `name=incident`: assigns a recording name for checking/dumping/stopping.
- `settings=profile`: selects recording settings.
- `duration=2m`: limits recording duration.
- `filename=/var/tmp/incident.jfr`: specifies the output file upon completion according to command semantics.

This is an example of common syntax, not a guarantee across all JDKs. Before running, use `jcmd <pid> help JFR.start` to confirm supported options, time units, and filename handling on the target.

### 4.2. Naming Recordings Clearly

A recording name should indicate its purpose or incident, for example:

- `startup-check`.
- `cpu-investigation`.
- `gc-latency-2026-12-05`.
- `checkout-p99`.

Avoid generic names like `test` when multiple recordings may run concurrently. Clear names help identify recordings in `JFR.check`, `JFR.dump`, and `JFR.stop`.

Do not include sensitive user information or credentials in recording names.

### 4.3. Choosing Duration Intentionally

Short recordings suit incidents with a known timestamp. Longer recordings suit observing workload cycles, but require disk, retention, and overhead limits.

The duration should be long enough to cover:

- Warm-up, if measuring startup/performance.
- One or more relevant GC cycles.
- The periods before, during, and after the incident.
- A representative workload cycle.

Do not set arbitrarily long durations. When continuous capture is needed, use an appropriate retention policy instead of producing unbounded files.

### 4.4. Choosing an Output Path

Use an absolute path with write permissions, sufficient free space, and authorization to store diagnostic data. For example:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=2m filename=/var/tmp/incident.jfr
~~~

On Windows, you can use a simple path:

~~~powershell
jcmd 24680 JFR.start name=incident settings=profile duration=2m filename=C:\temp\incident.jfr
~~~

If a path contains spaces or special characters, quoting and option parsing depend on the shell and command parser. Check help and test in an equivalent environment; avoid complex paths during an incident when unnecessary.

### 4.5. Confirming the Recording Started

After the command returns success, check status:

~~~bash
jcmd <pid> JFR.check
~~~

If supported, output lists the recording name/ID, state, duration, and destination details. Verify the exact recording name you created.

A successful start command does not mean the output file is already complete; the file may only be fully written upon dump/stop or when the duration expires, depending on how the runtime handles it.

## 5. Checking Active Recordings

### 5.1. `JFR.check`

`JFR.check` inspects current recordings. Basic common syntax:

~~~bash
jcmd <pid> JFR.check
~~~

Some runtimes support extra options such as verbose; only use them if confirmed by the target's help.

Verify:

- Does the recording appear?
- Is the name/ID correct?
- Is the recording running or stopped?
- Is remaining duration or disk/setting information shown?
- Are multiple recordings running simultaneously?

### 5.2. Why Check?

A recording may fail to start due to:

- Unsupported command.
- Invalid option.
- Attach failure.
- Insufficient permissions.
- Recording name conflict or invalid state.
- Inability to create the output file.
- Unavailable JFR runtime/configuration.

Checking state immediately after starting catches errors early rather than waiting for an incident to pass unrecorded.

### 5.3. Tracking Multiple Recordings

A JVM may have multiple recordings for different purposes depending on runtime capabilities. Distinguish them by name or ID.

Before dumping or stopping, verify the exact target recording. Accidentally stopping a background recording can lose data needed by another workflow.

### 5.4. Recording the Start Timestamp

Record the start command timestamp and timezone. JFR events carry their own timestamps; external timestamps help correlate with application logs, alerts, deployments, and the incident timeline.

## 6. Dumping a Snapshot While the Recording Keeps Running

### 6.1. Dump vs. Stop

Some JDKs support `JFR.dump` to write current recording data to a file without stopping the recording. This captures a point-in-time snapshot while the recording continues collecting.

Common syntax:

~~~bash
jcmd <pid> JFR.dump name=incident filename=/var/tmp/incident-snapshot.jfr
~~~

Confirm options with:

~~~bash
jcmd <pid> help JFR.dump
~~~

### 6.2. When to Dump a Snapshot

Use a snapshot when:

- An incident is ongoing and existing data must be preserved.
- You want a recording before changing configuration or restarting.
- You need to inspect data up to now while continuing to monitor.
- You want a checkpoint to compare against a later snapshot.

A snapshot does not necessarily end the recording. Confirm status with `JFR.check` after dumping.

### 6.3. Separate Filenames for Each Snapshot

Use filenames with a timestamp or sequence number to avoid overwriting:

~~~bash
jcmd <pid> JFR.dump name=incident filename=/var/tmp/incident-20261205T101500.jfr
~~~

The path and timestamp above are examples only. Do not reuse the same filename across multiple snapshots without understanding the command's and filesystem's overwrite behavior.

### 6.4. A Snapshot Is Not the Final Complete Recording

A dump at time T only contains data recorded up to that snapshot according to runtime semantics. The recording can continue and capture additional events after T.

When stopping the recording, save the final file under a distinct name or according to a defined policy. Do not confuse an interim snapshot with the complete recording.

## 7. Stopping a Recording and Saving the Final File

### 7.1. `JFR.stop`

Once enough data has been collected, stop the recording using the command supported by the target:

~~~bash
jcmd <pid> help JFR.stop
jcmd <pid> JFR.stop name=incident filename=/var/tmp/incident-final.jfr
~~~

Option syntax and whether `filename` is required depend on the runtime. Read help before running.

### 7.2. Why Stop?

Stopping a recording:

- Ends event collection.
- Finalizes the output file per runtime semantics.
- Frees recording resources.
- Prevents unnecessary data growth.
- Bounds the analysis window.

If a recording was configured to stop automatically after a duration, it may already have completed before you call `JFR.stop`. Check status before stopping to avoid acting on a recording that no longer exists.

### 7.3. Confirming the Recording Stopped

After stopping:

~~~bash
jcmd <pid> JFR.check
~~~

Confirm the recording is no longer running or has disappeared from the list according to how the runtime reports it. If the command reports the recording was not found, check whether it auto-stopped on duration expiry or was already stopped earlier.

### 7.4. If a Recording Auto-Completes on Duration

When `duration` expires, the runtime can automatically stop the recording and save the file according to options supplied at start. Exact behavior depends on the JDK/command options.

Verify:

- Is the recording still running?
- Does the output file exist?
- Is the file size reasonable?
- Can the file be read with `jfr summary`?

Do not assume elapsed duration guarantees the file was saved successfully.

### 7.5. Keeping a Recording Running

If you want to keep collecting after taking a snapshot, do not call stop. Use dump according to help, verify state, and schedule a separate stop time.

## 8. Continuous Recordings and Size Management

### 8.1. Continuous Recordings

Some workflows use long-running recordings to catch hard-to-reproduce events. You can configure disk-backed recordings and retention limits using options supported by the target.

Common option pattern:

~~~bash
jcmd <pid> JFR.start name=continuous settings=default disk=true maxage=30m maxsize=256m
~~~

This is an example for certain HotSpot JDKs; verify `disk`, `maxage`, and `maxsize` in help. Do not assume identical defaults or units across builds.

### 8.2. `maxage` and `maxsize`

When supported by the runtime:

- `maxage` limits the age of retained recording data.
- `maxsize` limits the recording size on disk.

These limits prevent continuous recordings from growing without bound. As retention rotates, older data may be evicted to make room for newer data.

Choose limits large enough to cover the pre-incident window needed for investigation while staying within your disk budget.

### 8.3. Dumping When an Incident Is Detected

With a continuous recording, recent data stays in a repository/ring buffer and can be dumped when an alert fires. This preserves the window prior to operator response.

Verify how the runtime manages its disk repository, dump files, and retention. Some setups create files differently from the final output file; read help and test in staging.

### 8.4. Disk Budget

Estimate space based on:

- Settings.
- Event rate.
- Thread count.
- Stack traces.
- Duration/retention.
- Number of concurrent recordings.
- Separately saved snapshots/dumps.
- Incident frequency.

Do not pick `maxsize` as an arbitrary number. Monitor free disk space and alert when recordings approach limits.

### 8.5. Avoiding Overly Frequent Repeated Dumps

Each dump can produce a large file and generate I/O. During an incident, define snapshot frequency and dump only with a clear reason. For time-series captures, use filenames with sequence numbers or timestamps and enforce retention limits.

## 9. Verifying and Reading Recording Files

### 9.1. Checking the File on the Filesystem

After dumping or stopping, verify:

- The file exists at the exact path.
- File size is greater than zero.
- Timestamps match the incident window.
- The user/process has write permissions.
- The file has been flushed/closed per command results.

Do not rely solely on a success message; verify the actual file.

### 9.2. `jfr summary`

Use a compatible `jfr` tool to view the summary:

~~~bash
jfr summary /var/tmp/incident-final.jfr
~~~

Summary typically displays recording duration, event counts, and event types present in the file. This is a quick check that the file is readable and contains expected data.

### 9.3. Printing Specific Events

You can filter events:

~~~bash
jfr print --events jdk.GarbageCollection /var/tmp/incident-final.jfr
~~~

Event names and options depend on the JDK/file. If an event does not appear, it may not have been enabled in settings, may not have occurred during the recording, or its event name may differ in that runtime.

### 9.4. Java Mission Control

JMC can open JFR files to analyze:

- Timeline.
- GC pauses and heap.
- Allocations.
- CPU samples.
- Threads/locks.
- I/O and runtime events.

Choose views according to your question. Do not look only at overview dashboards while ignoring event details, timestamps, and stack traces.

### 9.5. Checking Data Before Concluding

A valid recording file does not mean it contains sufficient events to answer every question. Verify:

- Does the time span cover the incident?
- Were the necessary events enabled?
- Are stack traces present?
- Were there sampling gaps, or did the recording stop early?
- Were settings detailed enough while staying within the overhead budget?

If events are missing, adjust settings and capture a new targeted recording.

## 10. Complete Workflows with `jcmd`

### 10.1. Short Incident-Scoped Recording

Illustrative workflow:

~~~bash
# 1. Identify the JVM
jcmd -l

# 2. Discover commands
jcmd <pid> help

# 3. Read command-specific help
jcmd <pid> help JFR.start
jcmd <pid> help JFR.check
jcmd <pid> help JFR.stop

# 4. Start recording using target-supported syntax
jcmd <pid> JFR.start name=incident settings=profile duration=2m filename=/var/tmp/incident.jfr

# 5. Check status
jcmd <pid> JFR.check

# 6. To finalize early, stop per target help
jcmd <pid> JFR.stop name=incident filename=/var/tmp/incident-final.jfr

# 7. Check status and file
jcmd <pid> JFR.check
jfr summary /var/tmp/incident-final.jfr
~~~

The commands/options above represent common patterns. If the recording auto-completes at duration expiry, the stop step may no longer be needed; verify state and output file before proceeding.

### 10.2. Continuous Recording with Snapshots

Another workflow:

~~~bash
# Start continuous recording if the target supports these options
jcmd <pid> JFR.start name=continuous settings=default disk=true maxage=30m maxsize=256m

# Check recording
jcmd <pid> JFR.check

# When an alert fires, dump a snapshot and keep recording
jcmd <pid> JFR.dump name=continuous filename=/var/tmp/incident-snapshot.jfr

# Verify the recording is still active
jcmd <pid> JFR.check

# When investigation finishes, stop and save the final file
jcmd <pid> JFR.stop name=continuous filename=/var/tmp/continuous-final.jfr
~~~

This is a lifecycle pattern for learning, not a script to run blindly. Confirm commands and options on the target JVM, and manage snapshot/final files to avoid overwrites.

### 10.3. Running in Windows PowerShell

Example with paths containing no spaces:

~~~powershell
jcmd 24680 JFR.start name=incident settings=profile duration=2m filename=C:\temp\incident.jfr
jcmd 24680 JFR.check
jcmd 24680 JFR.stop name=incident filename=C:\temp\incident-final.jfr
jfr summary C:\temp\incident-final.jfr
~~~

If a path contains spaces, quote according to the shell syntax and the tool's option parser. Prefer creating an output directory with a simple name, clear write permissions, and no unauthorized sensitive data.

## 11. Deciding When to Start, Dump, or Stop

| Need | Action | Recording Continues? |
|---|---|---|
| Begin collection | `JFR.start` | Starts |
| Check status | `JFR.check` | Unchanged |
| Capture current snapshot | `JFR.dump` | Usually continues |
| End and save final copy | `JFR.stop` | Stops |
| Configured duration expires | Runtime auto-ends per configuration | No, if auto-stop succeeds |

Exact behavior must be confirmed with the target JVM's help. In particular, `filename` and auto-dump behavior can differ across JDKs.

### 11.1. Choose Dump to Preserve Data Immediately

If an incident is active and you need to preserve current data, dump a snapshot first. This can preserve evidence before a restart or configuration change.

### 11.2. Choose Stop Once Enough Data Is Collected

Once the investigation window has been covered, stop the recording to finalize data and free recording resources.

### 11.3. Do Not Stop Someone Else's Recording

If the JVM has multiple recordings, confirm owner and purpose before stopping. Do not stop a background observability or other workflow's recording simply because its name is unfamiliar.

## 12. Common Errors and Troubleshooting

### 12.1. Unknown Diagnostic Command

Possible causes:

- Target JDK does not support the JFR command.
- Different vendor/build.
- Wrong PID.
- Misspelled command name.
- Incompatible tool and target runtime.

Resolution: rerun `jcmd <pid> help` on the correct process, verify version/vendor, and use supported diagnostic tools/recording paths.

### 12.2. Attach Failed

Check:

- Does the user running the tool have attach permission?
- Is the PID in the current namespace?
- Did the JVM disable dynamic attach?
- Is the process still alive and responsive?
- Does the JDK/platform support the attach mechanism?

If attach is disabled by policy, use JFR startup options or preconfigured telemetry. Do not attempt to bypass protective mechanisms.

### 12.3. `JFR.start` Reports a Settings Error

Check whether the settings name is supported by the runtime, whether the JFC file exists and is readable, and whether option syntax is correct. Consult `help JFR.start` and verify templates by JDK/vendor.

### 12.4. Recording Does Not Appear in `JFR.check`

Start may have failed, duration may have expired, the recording may already be stopped, the target PID may be wrong, or the name/ID may be incorrect. Read the start output, recheck the command set, and verify process state.

### 12.5. Output File Not Found

Check:

- Was `filename` specified properly in start/dump/stop?
- Is the path absolute and valid?
- Does the user have write permission?
- Does the filesystem have enough free space?
- Has the recording finished dumping?
- Did the command return an error writing the file?

If the command supports a separate dump, you can capture a snapshot to a verified path, though avoid repeated dumps if disk space is already low.

### 12.6. File Exists but Cannot Be Read

Possible causes include an incomplete write, truncation, a non-JFR file, I/O errors, or an incompatible analysis tool. Check command exit status, file size, and run `jfr summary` from an appropriate JDK.

### 12.7. Recording Is Too Large

Reduce duration, choose lighter settings, reduce event/stack detail, or set `maxage`/`maxsize` if supported by the target. Check concurrent recordings and uncleaned old snapshots.

### 12.8. Recording Has High Overhead

Compare settings, event rate, and CPU before and after enabling the recording. Disable unnecessary events, shorten duration, or use `default` settings. Do not disable JFR altogether before preserving needed recordings.

### 12.9. `JFR.stop` Reports Recording Not Found

The recording may have auto-completed when its duration expired or already been stopped. Run `JFR.check` and verify the output file before treating this as data loss.

## 13. Security and Recording Operations

### 13.1. JFR Can Contain Sensitive Data

Depending on events and stack traces, a recording may contain:

- Internal class/package and method names.
- Thread names and runtime metadata.
- URLs, file paths, or connection details.
- SQL or event payloads depending on instrumentation.
- Application-defined event payloads.
- Stack traces revealing system structure.

Never assume a JFR file is safe to share publicly. Apply appropriate access permissions, encryption at rest, retention, and data transfer procedures.

### 13.2. Output Limits and Retention

Before starting, determine:

- Directory for storing recordings.
- Available free space.
- Quotas or file size limits.
- Access permissions.
- Retention period.
- Deletion or archiving method.
- Who is authorized to open the file.

A large recording can fill a filesystem, impacting logs, databases, or the running process itself.

### 13.3. Avoid Running Multiple Concurrent Profile Recordings

Multiple recordings can increase event processing, CPU, disk, and memory usage. Run `JFR.check` before starting. If a suitable recording already exists, consider dumping a snapshot rather than starting a duplicate profile recording.

### 13.4. Separating Investigation Data from Operational Data

Name files clearly, documenting timestamps, service instance, and purpose. Do not store recordings in temporary directories that may be auto-purged before analysis. Do not leave recordings running indefinitely after an incident ends.

### 13.5. Evaluating Impact by Environment

Settings suitable for staging may produce much higher event volume in production due to concurrency or traffic. Test settings on representative load with bounded duration/retention.

## 14. Runbook and Recording Metadata Template

### 14.1. Start-Dump-Stop Runbook

Operational sequence:

1. Identify the exact process/PID.
2. Record JDK vendor/version and timestamp.
3. Run `jcmd <pid> help`.
4. Consult individual `help` for start/check/dump/stop.
5. Choose settings and duration for the goal.
6. Verify disk space, output path, permissions, and privacy.
7. Start recording.
8. Check status and name/ID.
9. Dump a snapshot if interim data must be preserved.
10. Stop recording once enough data is collected.
11. Check status after stop.
12. Verify the file via the filesystem and `jfr summary`.
13. Record the command, exit status, and file location.
14. Protect the recording per policy and begin analysis.

### 14.2. Recording Metadata Template

| Field | Value to Record |
|---|---|
| Service/instance | Service and instance under investigation |
| PID/namespace | PID in the execution environment |
| JDK | Vendor, version, build |
| Recording name/id | Name or ID from JFR |
| Settings | `default`/`profile`/JFC and version |
| Start time | Timestamp, timezone |
| Duration | Planned/actual duration |
| Dump time | Interim snapshots |
| Stop time | Completion time |
| Output | File path and size |
| Command | Executed command |
| Help verified | Time syntax was verified |
| Impact | Observed CPU/disk/pause impact |
| Purpose | Diagnostic question |
| Retention | Retention/deletion policy |

### 14.3. Collection Completion Criteria

Recording collection is considered complete when:

- The exact JVM process has been confirmed.
- Commands and options were confirmed via the target's help.
- Recording start was verified.
- The time span covers the incident.
- Snapshot/final files were saved as needed.
- The recording stopped or auto-completed as configured.
- The file exists and is readable by appropriate tools.
- Output is stored securely with metadata.

## 15. Pre- and Post-Recording Checklists

### Before Starting

- [ ] Target PID/service instance confirmed.
- [ ] JDK vendor/version checked.
- [ ] `JFR.start` appears in target help.
- [ ] `help JFR.start` read and options understood.
- [ ] Settings match the diagnostic question.
- [ ] Duration/retention is bounded.
- [ ] Sufficient free disk space verified.
- [ ] Write permissions on output path verified.
- [ ] Privacy and access control reviewed.
- [ ] Active recordings checked to avoid duplicates.

### During Recording

- [ ] `JFR.check` confirms the recording with the right name/ID.
- [ ] CPU, disk, and memory impact monitored.
- [ ] Incident timestamps recorded.
- [ ] Snapshots dumped as needed using distinct filenames.
- [ ] Other workflows' recordings left untouched.

### Upon Completion

- [ ] `help JFR.stop` read.
- [ ] Correct recording stopped or auto-completion confirmed.
- [ ] `JFR.check` confirms state after stop.
- [ ] Output file exists with reasonable size.
- [ ] `jfr summary` reads the file successfully.
- [ ] Metadata, timestamps, and commands saved.
- [ ] File protected per retention/privacy policy.

## 16. Mistakes to Avoid

1. **Assuming JFR is a heap dump.** JFR is a time-series event recording; a heap dump is an object graph snapshot.
2. **Assuming JFR has zero overhead.** Overhead depends on settings, event rate, stack traces, and workload.
3. **Assuming every JDK supports identical JFR commands.** Commands/options depend on JDK, vendor, build, and platform.
4. **Assuming `jcmd -h` lists every JFR command of the target.** You must query `jcmd <pid> help`.
5. **Assuming a documented command is guaranteed to exist on the process.** Confirm via the target JVM's help.
6. **Assuming a successful `JFR.start` means the file is complete.** The recording may still be running; dump/stop or wait for duration per config.
7. **Assuming `JFR.dump` always stops the recording.** Dump typically takes a snapshot while the recording continues; confirm with `JFR.check`.
8. **Assuming `JFR.stop` and `JFR.dump` are identical.** One ends the recording; the other typically saves a snapshot while continuing.
9. **Assuming elapsed duration guarantees the file exists.** Check state and verify the output file.
10. **Assuming `default`/`profile` have identical contents across all JDKs.** Templates and event settings depend on the runtime.
11. **Assuming `profile` is always safe to run long term.** Event detail can increase overhead and file size.
12. **Assuming recordings do not need size limits.** Disk repositories and output files can grow significantly.
13. **Assuming `JFR.check` replaces file verification.** Recording state and file validity are two separate checks.
14. **Assuming `JFR summary` proves all needed events were captured.** Check event sets and time spans.
15. **Assuming stopping a recording stops other recordings.** Target only the confirmed name/ID.
16. **Assuming an attach failure is always a JFR bug.** It may be due to permissions, PID namespace, or disabled attach.
17. **Assuming JFR files contain no sensitive data.** Stacks/event payloads can expose internal information.
18. **Assuming you can write to any directory.** Write permissions, disk headroom, and retention policies are required.
19. **Assuming an interim snapshot is the final recording.** Additional data can be captured after the snapshot.
20. **Assuming you must enable all events for good diagnostics.** Settings should serve a specific question and fit the overhead budget.

## Conclusion

The JFR lifecycle typically comprises four operations: start to begin collection, check to confirm the recording, dump to capture a snapshot, and stop to finalize/save the final copy. On supported runtimes, `jcmd` is the standard tool for driving these operations; `jfr` and JMC are used to inspect, read, and analyze files.

Always confirm the exact PID, explore `jcmd <pid> help`, and read individual help for each JFR command before running it. Choose settings based on your question and overhead budget, bound duration/retention, verify disk/output paths, and validate files via the filesystem and `jfr summary`. When an interim snapshot is needed during an incident, dump to a distinct filename and verify the recording keeps running.

A JFR recording is valuable when its time span, event set, and metadata are sufficient to answer operational questions. Record the JDK, commands, settings, timestamps, and outputs; protect files per data policies; and correlate events with GC logs, application latency, CPU, and thread metrics before drawing conclusions.