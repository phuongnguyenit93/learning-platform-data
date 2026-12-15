# Runbook for Collecting Thread Dumps, JFR, and GC Logs During Incidents

## 1. Purpose and Scope

When a Java 21 application slows down, hangs, spikes in CPU, experiences high latency, or shows signs of memory pressure, capture runtime evidence before restarting or changing configuration. Three data sources typically complement one another:

- **Thread dump** shows which stack traces platform threads and/or virtual threads are running, waiting, or blocked at.
- **Java Flight Recorder (JFR)** records runtime events over time, such as CPU samples, thread parking, monitor contention, allocations, and GC.
- **GC logs** reveal collection cycles, pauses, heap occupancy, and garbage collector behavior.

This runbook covers collection on HotSpot/OpenJDK Java 21 using `jcmd`, `jfr`, and Unified Logging. Verify the correct PID, access permissions, and filesystem of the target JVM. Inside containers, commands and paths must execute within the right PID namespace and filesystem namespace.

The goal is to gather sufficient evidence for analysis—not to run every diagnostic command on every incident. Choose artifacts based on symptoms and keep recording durations and snapshot counts bounded.

## 2. Principles Before Collecting

1. Record the incident start time in UTC and the operational timezone.
2. Identify the service, host/container, pod, PID, image digest, JDK vendor/build, and application version.
3. If the process is still alive, prioritize collecting thread dumps/JFR before restarting; restarting discards in-memory state and evidence.
4. Use the same effective user that launched the JVM when attaching with `jcmd`.
5. Choose a writable output directory with enough free disk space; in containers, check the filesystem inside the container.
6. Never collect in an infinite loop or run multiple heavy recordings simultaneously on an overloaded process.
7. Record every command, timestamp, result, and collection error so others can reproduce the steps.
8. Protect artifacts: thread dumps, JFR files, and command lines can expose internal class names, endpoints, usernames, SQL, or sensitive data.

If OOM is imminent or the platform is about to kill the process, prioritize capturing the highest-value data quickly. Never let diagnostic collection delay service recovery.

## 3. Identifying the JVM and Verifying Attach Permissions

List JVMs visible to `jcmd`:

```bash
jcmd -l
```

Once the PID is identified, inspect the runtime:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
```

These commands confirm the JVM version and startup settings. `VM.command_line` may contain secrets if the application passes credentials via arguments; review and redact sensitive details before storing or sharing.

Check which diagnostic commands the target JVM supports:

```bash
jcmd <pid> help
jcmd <pid> help Thread.print
jcmd <pid> help Thread.dump_to_file
jcmd <pid> help JFR.start
```

If attach fails, verify:

- `jcmd` is running on the same host or inside the right container/PID namespace.
- The user/group has permission to attach to the process.
- The PID has not changed due to a process restart.
- The target JVM is a runtime compatible with the diagnostic tool being used.
- The container has enough disk space and write permission to the output directory.

In Kubernetes or Docker, the PID seen from the host may differ from the PID inside the container. When unsure, run `jcmd -l` inside the container or use container management tools to resolve the PID within the JVM's namespace.

## 4. Creating Directories and Naming Artifacts

Create a dedicated directory per incident with a timestamp and service name. Example on Linux:

```bash
INCIDENT_DIR=/var/tmp/java-incident-20261116T143000Z
mkdir -p "$INCIDENT_DIR"
```

Choose a filesystem with adequate capacity. Dumps from applications with tens of thousands of virtual threads or long JFR recordings can produce large files. Avoid writing to a small ephemeral container filesystem if the data must survive pod replacement.

Name files to reflect data type, PID, and timestamp:

```text
thread-platform-<pid>-<timestamp>.txt
thread-virtual-<pid>-<timestamp>.txt
thread-virtual-<pid>-<timestamp>.json
incident-<pid>-<timestamp>.jfr
gc.log
metadata.txt
```

Record UTC timestamps for every collection. Keep host/container clocks synchronized with logging/tracing systems so events can be correlated.

## 5. Collecting Thread Dumps for Platform Threads

`Thread.print` writes a traditional thread dump to `jcmd` output. Pass `-l` to request additional details about `java.util.concurrent` locks supported by the command:

```bash
jcmd <pid> Thread.print -l > "$INCIDENT_DIR/thread-platform-<pid>-1.txt"
```

This dump helps inspect:

- Thread states such as `RUNNABLE`, `BLOCKED`, `WAITING`, and `TIMED_WAITING`.
- Stack traces of platform threads.
- Monitors and synchronizers involved in lock waiting/holding within the scope reported by the command.
- Thread groups waiting together on databases, HTTP clients, executors, queues, or application code.

A thread in `WAITING` does not automatically indicate a deadlock. Examine stack traces, lock ownership, awaited resources, and whether other threads are making progress.

### 5.1. Capturing multiple snapshots

A single dump is just a point-in-time snapshot. When investigating stuck threads, capture around three snapshots spaced 10–15 seconds apart, depending on load and urgency:

```bash
jcmd <pid> Thread.print -l > "$INCIDENT_DIR/thread-platform-1.txt"
sleep 10
jcmd <pid> Thread.print -l > "$INCIDENT_DIR/thread-platform-2.txt"
sleep 10
jcmd <pid> Thread.print -l > "$INCIDENT_DIR/thread-platform-3.txt"
```

Compare stack traces and states of the same thread across files. If a thread stays stuck on the exact same call, check the dependency that call is waiting on. If the thread progresses through stack frames, it may simply be slow processing rather than hung.

Do not capture dozens of consecutive dumps on an overloaded process. Large dumps increase I/O and storage consumption; take only enough snapshots to see trends.

## 6. Collecting Dumps Including Virtual Threads in Java 21

In Java 21, use `Thread.dump_to_file` to generate a dump listing both platform threads and virtual threads. The command supports `text` and `json` formats.

Text format dump:

```bash
jcmd <pid> Thread.dump_to_file -format=text "$INCIDENT_DIR/thread-virtual-<pid>.txt"
```

JSON format dump for automated analysis:

```bash
jcmd <pid> Thread.dump_to_file -format=json "$INCIDENT_DIR/thread-virtual-<pid>.json"
```

Pick `text` when reading stack traces directly; pick `json` when using a parser to filter or group large numbers of threads. There is no need to generate both formats unless both analysis paths are needed.

### 6.1. Limitations of `Thread.dump_to_file`

This dump helps observe large numbers of virtual threads, but does not contain every detail of a traditional thread dump. On Java 21, do not expect it to include object addresses, lock/monitor ownership, JNI statistics, or heap statistics.

If you need to investigate monitor deadlocks, supplement with `Thread.print -l` for platform threads and appropriate tools such as `ThreadMXBean` or JFR. `Thread.dump_to_file` also does not replace heap dumps, GC logs, or JFR.

Virtual-thread dumps can grow very large. If the application creates tens or hundreds of thousands of virtual threads, check disk space first and protect the file as sensitive production data.

## 7. Checking Active JFR Recordings Before Starting a New One

First, list existing recordings:

```bash
jcmd <pid> JFR.check
```

If the application or platform already runs a continuous recording, dump the existing recording rather than starting a duplicate one:

```bash
jcmd <pid> JFR.dump name=<recording-name> filename="$INCIDENT_DIR/existing-recording.jfr"
```

Replace `<recording-name>` with the name shown by `JFR.check`. Do not stop a recording managed by another component without the owner's agreement; doing so could disrupt continuous service monitoring.

JFR is a runtime event recorder. It helps correlate CPU, thread scheduling, lock contention, allocations, and GC over the same time window. Exact contents depend on recording settings and enabled events.

## 8. Starting a Time-Bounded JFR Recording

If no suitable recording exists, start one with an explicit duration. Example using the `profile` configuration for five minutes:

```bash
jcmd <pid> JFR.start name=incident settings=profile duration=5m filename="$INCIDENT_DIR/incident-<pid>.jfr"
```

`profile` captures more events than `default`, making it suitable for short investigations with slightly higher overhead. Pick a duration long enough to capture the symptom and avoid unbounded recordings in production.

Check recording status:

```bash
jcmd <pid> JFR.check
```

If you need manual control over when it ends, start a recording without `duration`, then dump and stop only the recording you created:

```bash
jcmd <pid> JFR.start name=incident settings=profile
jcmd <pid> JFR.dump name=incident filename="$INCIDENT_DIR/incident.jfr"
jcmd <pid> JFR.stop name=incident
```

Stop only recordings created and owned by the runbook/operator. If data must be saved before stopping, always dump first. When a recording has both `duration` and `filename`, the JVM stops the recording automatically and writes the file once the timer expires.

### 8.1. Collecting JFR from startup

If you always want a brief recording right after service startup, configure the startup option:

```bash
java -XX:StartFlightRecording=name=startup,settings=profile,duration=5m,filename=/var/log/app/startup.jfr -jar application.jar
```

This is a JVM startup flag. For unexpected incidents occurring hours or days later, maintain a continuous JFR recording process or start an on-demand recording with `jcmd` when an incident is detected.

## 9. Analyzing JFR Files

Once you have the recording file, use JDK 21's `jfr` tool:

```bash
jfr summary "$INCIDENT_DIR/incident-<pid>.jfr"
```

`summary` reports recording duration, event counts, and event categories present in the file. Next, print events relevant to the incident:

```bash
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary,jdk.CPULoad,jdk.ThreadPark,jdk.JavaMonitorEnter,jdk.VirtualThreadPinned "$INCIDENT_DIR/incident-<pid>.jfr"
```

Useful events include:

- `jdk.GarbageCollection`, `jdk.GCHeapSummary`: GC activity and heap status.
- `jdk.CPULoad`, `jdk.ExecutionSample`: CPU load and execution samples if enabled in the recording.
- `jdk.ThreadPark`, `jdk.JavaMonitorEnter`: thread parking and monitor waits.
- `jdk.VirtualThreadPinned`: virtual threads pinned to carrier threads on Java 21.

An event appears only if recording settings and the runtime captured it. Never conclude an event did not occur just because the file lacks it; check recording configuration and collection timing.

You can open JFR files in JDK Mission Control (JMC) to inspect timelines, method profiles, allocations, lock contention, and GC. Keep JMC/`jfr` tool versions compatible with the recording file and never modify original files during analysis.

## 10. Collecting GC Logs in Production

### 10.1. If GC logging is already enabled

Collect the current log file and rotated files. Do not grab only the latest file, because the cycle triggering the incident may sit in an older rotated file.

Check:

- Log start/end timestamps and any gaps between files.
- Whether the JVM is actively writing to the current file.
- Whether rotation overwrote older files before the incident was noticed.
- Whether logs cover the exact window of latency spikes, OOMs, or restarts.

Avoid running `cat` on huge files in a terminal or sending raw logs to unapproved locations. Back up original files, then use search/filter tools by timestamp or GC event.

### 10.2. Configuring Unified Logging for the next startup

On Java 21, use Unified Logging (`-Xlog`) to record GC and safepoint events:

```bash
java \
  -Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar application.jar
```

In this example:

- `gc*` logs GC and its sub-tags.
- `safepoint` logs safepoint events.
- `time,uptime,level,tags` adds timestamps, uptime, log level, and tags.
- `filecount=5,filesize=20M` bounds rotation by file count and per-file size.

Adjust path, file count, and size to match retention, disk space, and the service's logging policy. Ensure the JVM user has write permissions to the log directory.

Do not use legacy GC logging flags like `-XX:+PrintGCDetails` or `-XX:+PrintGCDateStamps` in new configurations; Java 21 uses Unified Logging with `-Xlog`.

### 10.3. If GC logging was not enabled when the incident occurred

GC history prior to enabling logging cannot be recovered. Document the missing time window clearly in the incident report. Collect JFR from the current moment onward if appropriate, and add `-Xlog` to startup settings for the next controlled restart.

HotSpot provides the `VM.log` diagnostic command to manage Unified Logging at runtime. Before changing logging in production, inspect `jcmd <pid> help VM.log`, verify selectors/outputs for JDK 21, and evaluate disk/retention impact. Never alter existing log settings blindly or overwrite outputs already in use by the logging pipeline.

## 11. Collecting Accompanying Metadata and Runtime Metrics

Thread dumps, JFR, and GC logs are useful only with proper context. Also record:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.uptime
jcmd <pid> GC.heap_info
```

Note that `VM.command_line` can contain sensitive information. Avoid dumping all system properties by default since they may hold credentials, tokens, internal endpoints, or secret configs.

Also gather from your monitoring system:

- CPU usage and CPU throttling.
- Process RSS, container memory, and memory limits.
- Heap usage, allocation rate, GC pauses, and GC CPU.
- Platform thread count and active virtual threads/tasks if instrumented.
- Executor queues, semaphore waits, task rejections, and timeouts.
- Database/HTTP connection pool active, idle, pending, and acquisition latency.
- Request throughput, p50/p95/p99, error rate, and retry rate.
- Pod restarts, `OOMKilled`, node pressure, and deployment events.

Never draw conclusions from a single metric in isolation. For instance, low CPU paired with growing queues may point to I/O or lock waits; high CPU with `ExecutionSample`s concentrated in one method may indicate a computational bottleneck.

## 12. Collection Sequence by Incident Type

| Symptom | Priority artifacts to collect | What to look for |
|---|---|---|
| Hung requests or latency spikes | 2–3 `Thread.print -l`, virtual-thread dump, short JFR | Threads waiting on locks, pools, sockets, queues, or identical stacks |
| Sustained high CPU | JFR `profile`, thread dumps | Concentrated execution samples, hot loops, retries, or contention |
| GC pauses / heap pressure | GC logs, JFR GC events, `GC.heap_info` | GC frequency, pauses, live set, allocations, and heap headroom |
| Suspected deadlock | Multiple `Thread.print -l` snapshots, JFR monitor events | Lock cycles and owners; cross-check `ThreadMXBean` if needed |
| Many virtual threads waiting/pinned | `Thread.dump_to_file`, JFR `jdk.VirtualThreadPinned`, thread/queue metrics | Shared wait points, pinning, and downstream saturation |
| Process nearing OOM/restart | Quick thread dump, brief JFR if feasible, GC logs, container metrics | Pre-kill state without delaying recovery |

Some incidents have multiple simultaneous causes. For example, request latency spikes can stem from GC pressure combined with database pool exhaustion. Correlate timestamps across JFR, GC logs, thread dumps, and distributed traces.

## 13. Correlating Data by Time

For accurate analysis:

1. Record the UTC timestamp when starting every collection command.
2. Preserve original timestamps and timezones of application logs, load balancers, databases, and tracing backends.
3. Align wall-clock timestamps with JVM uptime in logs and recordings.
4. Record start/end times of JFR recordings and thread dumps.
5. Note deployments, autoscaling, restarts, config changes, and traffic peaks in the same window.

GC logs can contain both wall-clock timestamps and uptime; JFR records its own timeline. If node clocks drift or logs use different timezones, document the offset before comparing.

## 14. Packaging and Securing Evidence

An incident bundle should have a clear layout:

```text
incident-20261116T143000Z/
  metadata.txt
  thread-platform-1.txt
  thread-platform-2.txt
  thread-platform-3.txt
  thread-virtual.json
  incident.jfr
  gc.log
  gc.log.1
  metrics-snapshot.txt
  commands.txt
```

Not every incident requires every file. Include only artifacts that were actually collected.

Before sharing:

- Review command lines, thread names, URLs, SQL, file paths, and tenant/usernames.
- Store artifacts in a location with restricted access.
- Record checksums if integrity verification is needed during handoff.
- Never overwrite original files; create separate redacted copies for sharing.
- Apply retention and secure deletion per organizational policy.

Thread dumps and JFR files can disclose internal architecture and sensitive operational data even without explicit passwords. Treat them as production diagnostic data.

## 15. Common Errors When Running the Runbook

| Issue | Possible cause | Resolution |
|---|---|---|
| `jcmd -l` does not list the process | Different user, namespace, or non-attachable JVM | Run on the exact host/container and user |
| `AttachNotSupportedException` or permission denied | Missing attach permissions, wrong PID, or restricted environment | Verify PID, user/group, and runtime |
| Cannot create dump/JFR | Unwritable path or full disk | Choose a valid directory inside the target JVM's filesystem |
| Thread dump misses virtual threads | Using `Thread.print` expecting it to list all virtual threads | Use `Thread.dump_to_file` on Java 21 |
| Missing lock owners in virtual-thread dump | That dump omits lock details found in traditional dumps | Supplement with `Thread.print -l`, JFR, or `ThreadMXBean` |
| JFR file lacks expected events | Recording settings disabled the event or wrong capture window | Check settings, `jfr summary`, and recording duration |
| JFR recording already exists | Service or another operator manages a recording | Use `JFR.check` and dump the appropriate recording; do not stop others' recordings |
| No GC logs prior to the incident | GC logging was not enabled or files rotated away | Document missing data; configure `-Xlog` for future runs |
| Rapid disk growth | Large dumps, long JFRs, or unrotated GC logs | Bound duration, file rotation, and retention |
| Artifacts contain sensitive data | Thread names, command lines, or URLs hold internal details | Restrict read permissions and redact before sharing |

## 16. Runbook Checklist

### Before running commands

- [ ] Identified exact service, host/container, PID, and JDK 21 build.
- [ ] Recorded UTC timestamp and incident ID.
- [ ] Verified attach permissions and writable output directory.
- [ ] Checked filesystem free space and sensitive-data scope.
- [ ] Checked existing JFR recordings before creating a new one.

### Collection

- [ ] Captured 2–3 `Thread.print -l` snapshots if comparing platform threads.
- [ ] Captured `Thread.dump_to_file -format=text` or `-format=json` if the app uses virtual threads.
- [ ] Started or dumped a time-bounded JFR recording and noted its name.
- [ ] Collected current and rotated GC logs.
- [ ] Recorded JVM metadata, heap info, and app/container metrics.
- [ ] Logged commands and timestamps for every artifact.

### After collection

- [ ] Verified files exist, have reasonable sizes, and are readable.
- [ ] Stopped only JFR recordings created and owned by the incident operator.
- [ ] Left recordings/GC logging managed by other systems untouched.
- [ ] Secured artifacts, redacted where needed, and stored per retention policy.
- [ ] Correlated thread dumps, JFR, GC logs, app logs, and metrics by timestamp.
- [ ] Documented missing data boundaries and next investigation steps.

## 17. Official References

- [Java SE 21 `jcmd` documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): diagnostic commands, thread dumps, JFR, and `VM.log`.
- [Java SE 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html): `Thread.dump_to_file`, text/JSON formats, and virtual-thread dump limitations.
- [Java SE 21 — JFR Configuration](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-configurations.html): recording settings and JFR configuration.
- [Java SE 21 — JFR Runtime Guide](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-runtime-guide.html): starting, checking, dumping, and stopping recordings.
- [Java SE 21 — Unified Logging](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): `-Xlog` syntax, outputs, decorators, and file rotation.
- [Java SE 21 Troubleshooting Guide](https://docs.oracle.com/en/java/javase/21/troubleshoot/): JVM and application troubleshooting procedures.

A production runbook should collect thread dumps, JFR, and GC logs tailored to the observed symptoms, complete with timestamps and metadata for correlation. On Java 21, use `Thread.print -l` for platform-thread/lock details, `Thread.dump_to_file` to observe virtual threads as well, time-bounded JFR recordings for runtime timelines, and Unified Logging `-Xlog` for GC visibility. Check existing recordings, bound overhead and disk usage, secure artifacts, and clearly document any unrecoverable gaps if logging was not enabled prior to the incident.
