# Selecting Settings, Thresholds, Duration, and Size Limits

Java Flight Recorder (JFR) collects JVM and application events to analyze CPU, allocation, garbage collection, thread contention, and I/O. A useful recording needs a clear scope: which events to record, at what level of detail, how long to retain data, and how much memory or disk space it may use at most.

Settings that are too light can miss the root cause of an incident. Settings that are too detailed, enable stack traces for too many events, or retain recordings too long can create overhead and fill storage. Good configuration starts from the question to be answered, then selects events, thresholds, sampling periods, duration, and retention accordingly.

This lesson belongs to the **JFR and Execution Profiling** chapter of the RUNTIME_JVM_RUNTIME module. The content focuses on selecting settings, event thresholds, duration, disk/memory modes, size limits, and safe recording operation workflows.

## 1. What Does a JFR Recording Contain?

JFR collects events emitted by the JVM or the application. An event can contain a timestamp, duration, thread, class/method, stack trace, and properties such as allocation size, GC type, or I/O details.

| Concept | Role |
|---|---|
| Event | A recorded runtime or application occurrence. |
| Event setting | Specifies whether an event is enabled, its threshold, sampling period, or stack trace. |
| Recording | An event collection session governed by settings and storage policies. |

Events are structured with metadata, unlike plain text log lines. Common groups include CPU sampling, allocation, GC, heap summary, thread park, monitor contention, file/socket I/O, class loading, compilation, and custom application events.

Event names, fields, and settings depend on the JDK. The absence of an event in a recording does not prove that activity did not happen: the event may have been disabled, filtered by a threshold, or unsupported by the runtime.

When saving a recording for investigation, record the JDK vendor/version, settings or JFC file, timestamp, workload, and enabled events alongside it.

## 2. Choosing Built-In Configurations: `default` and `profile`

### 2.1 Default Settings

`default` or `default.jfc` targets background observation with lower overhead, making it suitable for continuous recordings or keeping rolling history in production. It typically selects general diagnostic events such as CPU, GC, threads, and I/O. `default` does not mean zero resource cost or that it answers every question; verify actual events on the running JDK.

### 2.2 Profile Settings

`profile` or `profile.jfc` typically enables more events and detail for deep investigation such as allocation, lock contention, I/O, or stack traces. Use `profile` when you have a hypothesis, need to pinpoint call sites, or are analyzing a short window during a load test or incident. `profile` typically generates more data and can raise overhead; it should not be left running indefinitely on every instance by default.

| Criterion | Default | Profile |
|---|---|---|
| Goal | Background observation | Detailed investigation |
| Events | Selective | Higher detail |
| Size | Typically lower | Can be higher |
| Overhead | Typically low | Depends on workload/settings |
| Duration | Long-term/rolling | Short, targeted windows |

No single profile is optimal for every JDK. Inspect the JFC shipped with the runtime and test on representative load.

## 3. Selecting Events by Question

Before enabling events, define the question:

- High CPU: which threads are running most and which stacks appear frequently?
- Increasing allocation: which classes or call paths are creating objects?
- Long GC pauses: which GC phases consume time?
- Increasing latency: are threads waiting on monitors, parked, or waiting on socket/file I/O?
- Dropping throughput: is there contention or slow downstream calls?

Select the minimal set of events capable of answering the question. Enabling all events enlarges the recording without automatically improving conclusions.

| Mechanism | Meaning |
|---|---|
| Sampling period | How often a sample is taken. |
| Duration threshold | Record an event only if it lasts at least this long. |
| Enabled | Whether to capture the event. |
| Stack trace | Whether to record the call stack at the event. |

Execution sampling estimates the stacks threads are running. Sampling does not trace every instruction and is not an exact per-method CPU time measurement. A period that is too long can miss short activities; a period that is too short creates many samples and increases cost.

Allocation events help locate object creation sources, but some events use sampling/weights. Do not treat sample counts as total bytes allocated without understanding semantics; cross-check with GC logs, heap occupancy, and allocation rates.

Monitor/park events help identify contention. File/socket events help identify slow I/O. For duration events, thresholds must be lower than the latency region you want to detect; many small waits can still accumulate into a bottleneck.

## 4. Threshold, Period, and Stack Trace

Thresholds typically apply to duration events: an event is recorded only when its duration meets the threshold per event semantics. Example JFC settings:

~~~text
jdk.SocketRead#threshold=20ms
jdk.SocketWrite#threshold=20ms
jdk.JavaMonitorEnter#threshold=10ms
~~~

These are examples for events that support thresholds on the corresponding JDK. Not every event has a duration or supports this setting. A 20 ms threshold does not mean the JVM takes one sample every 20 ms.

Period controls sampling for events supporting a period, for example:

~~~text
jdk.ExecutionSample#period=10ms
~~~

A smaller period generally produces more samples. When comparing two recordings, record the period because resolution differs.

Stack traces help locate call sites:

~~~text
jdk.SocketRead#stackTrace=true
jdk.JavaMonitorEnter#stackTrace=true
~~~

Stack traces increase size and collection cost. Enable them only for events where caller attribution is needed. Too high a threshold can drop the signal: thousands of 5 ms reads can sum to major latency even though each event falls below a 20 ms threshold.

## 5. Custom JFC Settings

JFR uses JFC files to describe event settings. JDKs typically ship `default.jfc` and `profile.jfc`. Create separate files such as `slow-io.jfc` or `allocation-investigation.jfc` instead of modifying shared default files.

You can create a new configuration using `jfr configure`:

~~~bash
jfr configure --input profile.jfc --output slow-io.jfc jdk.SocketRead#threshold=20ms jdk.SocketWrite#threshold=20ms jdk.JavaMonitorEnter#threshold=10ms
~~~

Syntax and event settings depend on the JDK. Check:

~~~bash
jfr configure --help
jfr metadata
~~~

Before production use, confirm the events exist in the JDK, check enabled/threshold/period/stackTrace settings, capture a short recording, inspect `jfr summary` and `jfr print`, and measure CPU overhead, file size, and latency.

## 6. Duration and Start Timing

A bounded-duration recording suits a question with a clear window:

~~~bash
java -XX:StartFlightRecording=name=incident,settings=profile,duration=10m,filename=incident.jfr -jar service.jar
~~~

The example uses `profile` for 10 minutes and saves a file. You can add a delay to start after warm-up:

~~~bash
java -XX:StartFlightRecording=name=warm-profile,settings=profile,delay=2m,duration=8m,filename=warm-profile.jfr -jar service.jar
~~~

Check option syntax on the exact JDK using `StartFlightRecording` help or runtime documentation.

`duration` limits how long the recording runs. `maxage` limits the age of data retained in a disk-backed recording with retention. A continuous recording can run for a long time while retaining only a recent window of data; a 10-minute bounded recording can store the entire 10 minutes if space allows.

Extended `profile` recordings can produce large files, increase I/O and overhead, and prolong retention of sensitive data. Long-term background observation should use lightweight settings, bounded retention, and on-demand dumps when conditions warrant investigation.

## 7. Disk Recordings and Memory Recordings

### 7.1 Disk-Backed

A disk recording writes data as chunks into an on-disk repository. It suits long-term recordings, continuous recordings, and rolling history. Adequate space, write permissions, cleanup, and I/O capacity are required; a full filesystem or exhausted disk quota can cause chunk/dump failures.

### 7.2 Memory Recordings

With `disk=false`, the recording is held in JFR memory buffers rather than continuously writing to a disk-backed repository:

~~~bash
jcmd <pid> JFR.start name=short-memory settings=default disk=false
~~~

When saving is needed, use `JFR.dump` to write a snapshot to a file before the buffer is overwritten or the process terminates. Memory recordings are not free; they still consume process memory and are better suited to short windows.

| Need | Choice |
|---|---|
| Multi-hour continuous recording | Disk-backed with retention |
| Short capture during load test | Disk or memory depending on environment |
| Cannot write files continuously | Memory recording with controlled dumps |
| Rolling history before an incident | Disk-backed continuous recording |

## 8. Size Limits and Retention

### 8.1 `maxsize`

`maxsize` limits the amount of data retained in a recording per disk-backed recording semantics on supported JDKs:

~~~bash
jcmd <pid> JFR.start name=continuous settings=default disk=true maxsize=512m
~~~

When a continuous recording exceeds the limit, older data can be discarded to keep the window within configured bounds. This is not a quota for the entire filesystem.

### 8.2 `maxage`

`maxage` limits the age of retained data:

~~~bash
jcmd <pid> JFR.start name=continuous settings=default disk=true maxage=6h
~~~

Data older than the retention window can be discarded. This is useful when you want to retain the most recent few hours of history.

### 8.3 Combining Limits

~~~bash
jcmd <pid> JFR.start name=rolling settings=default disk=true maxage=6h maxsize=1g
~~~

The recording must satisfy both age and size limits. If event volume is high, `maxsize` can make the effective window shorter than `maxage`. Do not treat `maxage=6h` as a guarantee of always retaining six full hours.

### 8.4 Estimating Size

\[
S_{\text{estimated}} \approx R_{\text{recording}} \times T
\]

Where `R_recording` is the measured growth rate and `T` is the retention duration. If a recording grows at 3 MiB/minute on average and needs 2 hours of retention, the data portion is approximately 360 MiB. Add headroom for peak event rates, chunk metadata, dumps, and copies.

Account for the active repository, dump files, copies, other recordings, and logs. If the repository and dumps share a volume, disk usage can spike significantly during dumps/copies.

## 9. Continuous and Bounded Recordings

Bounded recordings have an explicit duration or stop point, making them suitable for reproductions, benchmarks, and profiling a batch:

~~~bash
jcmd <pid> JFR.start name=profile settings=profile duration=5m filename=/var/tmp/profile.jfr
~~~

Continuous recordings run in the background, typically with `default` settings and bounded retention:

~~~bash
jcmd <pid> JFR.start name=baseline settings=default disk=true maxage=4h maxsize=768m
~~~

When an alert detects an anomaly:

~~~bash
jcmd <pid> JFR.dump name=baseline filename=/var/recordings/baseline-incident.jfr
~~~

`JFR.dump` creates a snapshot; the recording can keep running. Verify state using `JFR.check`.

You can combine `dumponexit` with `filename` to save on normal JVM shutdown:

~~~bash
java -XX:StartFlightRecording=name=baseline,settings=default,filename=baseline.jfr,dumponexit=true -jar service.jar
~~~

`dumponexit` does not guarantee saving when a process receives `kill -9`, loses power, or when a container is terminated abruptly bypassing the shutdown path. Critical incidents should be dumped proactively while the process is still running.

## 10. Managing Recordings with `jcmd`

List recordings:

~~~bash
jcmd <pid> JFR.check
~~~

Start a recording:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=10m filename=/var/tmp/incident.jfr maxsize=512m
~~~

Verify syntax for the running JDK:

~~~bash
jcmd <pid> help JFR.start
~~~

Dump a snapshot:

~~~bash
jcmd <pid> JFR.dump name=incident filename=/var/tmp/incident-snapshot.jfr
~~~

Stop a recording:

~~~bash
jcmd <pid> JFR.stop name=incident
~~~

If you need to save a file on stop, pass an appropriate `filename` per the JDK's `JFR.stop` syntax or dump before stopping. After an operation, check the exit code, run `JFR.check`, verify the file exists with size greater than zero, and run `jfr summary`. Do not treat command success as proof that the file contains all needed events.

## 11. Verifying and Analyzing Files

Summary:

~~~bash
jfr summary incident.jfr
~~~

Summary reports metadata, time span, and event counts by type. Use it to confirm the file is readable and event counts look reasonable.

Print specific events:

~~~bash
jfr print --events jdk.ExecutionSample,jdk.GarbageCollection incident.jfr
~~~

Inspect metadata:

~~~bash
jfr metadata
~~~

Java Mission Control (JMC) provides CPU, allocation, GC, thread, lock, and I/O views. Use a version compatible with the JDK/recording; retain the original file for re-analysis.

## 12. Overhead and How to Control It

Overhead depends on the number of events, frequency, sampling period, thresholds, stack traces, payloads, custom events, disk I/O, workload, and JDK implementation. JFR is generally designed for low overhead, though it is not free.

Ways to control overhead:

- Enable only events that serve the question.
- Increase sampling period if too many samples are generated.
- Set thresholds based on the latency to detect.
- Enable stack traces only where call sites are needed.
- Bound duration or retention.
- Use `default` for continuous recordings.
- Use short `profile` recordings for incidents.
- Monitor CPU, latency, disk throughput, and recording size.

Do not disable essential events just to lower overhead. If investigating lock contention while monitor events are disabled or their threshold exceeds actual wait times, the recording cannot rule out lock contention.

## 13. Choosing Settings by Scenario

| Goal | Suggested Settings | Duration/Retention | Notes |
|---|---|---|---|
| Background production observation | `default` | Continuous, `maxage`/`maxsize` | Keep overhead and disk budget low. |
| CPU hotspot | `profile`/custom CPU | 2–10 minutes | Inspect execution samples and stacks. |
| Allocation burst | `profile`/custom allocation | 1–5 minutes around peak | Understand sampling/weights. |
| Lock contention | Monitor/park events | 5–15 minutes | Threshold lower than target latency region. |
| Slow I/O | Socket/File events | 5–15 minutes | Correlate with downstream latency. |
| GC pauses | GC events and heap summary | Cover before/after peak | Combine with GC logs. |
| Unpredictable incidents | `default` rolling recording | Several hours, with retention | Dump when an alert triggers. |
| Startup/class loading | Custom class-loading events | Startup through warm-up | Enable from process launch. |

Durations are starting points only; adjust according to event rate, incident duration, SLA, and storage budget.

## 14. Storage, Containers, and Security

Select a filesystem with adequate space, write permissions, and suitable I/O. In containers, determine whether the recording resides on the writable layer, an ephemeral volume, or a persistent volume. The writable layer can be lost on container restart; for important incidents, move the file to persistent storage after dumping and verifying.

Monitor free bytes, inodes, quotas, and I/O errors. Do not set `maxsize` equal to the entire volume. Leave room for application logs, GC logs, heap/core dumps, temporary files, recording dumps, and copies.

For continuous recordings, beyond `maxage`/`maxsize`, enforce a cleanup policy for old dump files, include timestamp/service/instance in filenames, restrict file permissions, and monitor for forgotten recordings.

JFR can contain class/method names, stack traces, thread names, file paths, socket endpoints, custom event fields, and environment details. Only authorized personnel should read/download recordings; encrypt in transit/at rest if policy requires; enforce retention; and verify custom events do not record tokens, passwords, or private payloads.

## 15. JFR Configuration Workflow

1. **Write the question:** CPU, allocation, GC, locks, I/O, or startup?
2. **Select minimal events:** enable events that can answer the question.
3. **Select settings:** `default` for continuous, `profile`/custom for deep investigation.
4. **Choose sampling period:** based on operation length and required resolution.
5. **Choose threshold:** based on SLA or target latency percentiles.
6. **Choose stack traces:** only where call sites must be identified.
7. **Choose duration:** bounded for reproduction, continuous for rolling history.
8. **Choose disk/memory:** based on retention duration and environment constraints.
9. **Set `maxage`/`maxsize`:** within disk budget and covering the incident window.
10. **Test run:** measure event rate, file growth, CPU overhead, and latency.
11. **Verify:** `jfr summary`, event counts, and timestamps.
12. **Deploy with monitoring:** watch repository, volume, recording state, and cleanup.
13. **Dump when needed:** before data rotates away or the process exits.
14. **Document configuration:** JDK, JFC, flags, duration, retention, and workload.

## 16. Complete Configuration Examples

### 16.1 Background Continuous Recording

~~~bash
java -XX:StartFlightRecording=name=baseline,settings=default,disk=true,maxage=4h,maxsize=768m -jar service.jar
~~~

When an alert fires:

~~~bash
jcmd <pid> JFR.dump name=baseline filename=/var/recordings/baseline-incident.jfr
jfr summary /var/recordings/baseline-incident.jfr
~~~

### 16.2 Short Profile for CPU and Allocation

~~~bash
jcmd <pid> JFR.start name=cpu-allocation settings=profile duration=5m filename=/var/recordings/cpu-allocation.jfr maxsize=512m
~~~

After five minutes, check the recording and file. If stopping early, use `JFR.stop` by recording name and verify the output file.

### 16.3 Custom Thresholds for I/O and Contention

~~~bash
jfr configure --input profile.jfc --output slow-operations.jfc jdk.SocketRead#threshold=20ms jdk.SocketWrite#threshold=20ms jdk.JavaMonitorEnter#threshold=10ms
jcmd <pid> JFR.start name=slow-ops settings=/opt/app/jfr/slow-operations.jfc duration=10m filename=/var/recordings/slow-ops.jfr
~~~

If the event count is zero, check whether the events are enabled, whether the workload produces them, whether the threshold is too high, and whether the JFC file was loaded properly.

## 17. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| JFR always has zero overhead. | Overhead depends on events, period, threshold, stack traces, disk I/O, and workload. |
| `profile` is always better than `default`. | `profile` is more detailed but can be resource-heavy; choose according to the question. |
| `duration` and `maxage` are the same. | `duration` bounds how long a recording runs; `maxage` bounds the age of retained data. |
| Threshold is the sampling interval. | Threshold filters events by duration; period controls sampling. |
| Enabling stack traces for every event is always better. | Stack traces carry a cost; enable selectively. |
| `maxsize` limits the entire filesystem. | It limits recording data; repositories, dumps, and other logs still require space. |
| `maxage=6h` guarantees a full six hours is always retained. | `maxsize`/event volume can shorten the actual window. |
| Memory recordings use no memory. | They use JFR memory buffers and have retention limits. |
| `dumponexit` protects data on sudden process kills. | Abnormal shutdowns may bypass exit-dump mechanisms. |
| An existing JFR file means the recording captured enough events. | Verify summary, event counts, time span, and settings. |
| Not seeing an event means the activity did not happen. | The event may be disabled, threshold-filtered, or unsupported. |
| One JFC works identically across every JDK. | Events and settings depend on the runtime; inspect metadata and test on the exact JDK. |

## 18. Checklist Before Enabling JFR in Production

- Investigated question and required events identified.
- Appropriate `default`/`profile`/custom settings selected.
- Events and settings verified to exist on the production JDK.
- Threshold distinguished from sampling period.
- Stack traces enabled only for events requiring call sites.
- Clear duration or continuous retention chosen.
- `disk=true` or `disk=false` decided based on requirements.
- `maxage`/`maxsize` set within disk budget.
- Space budgeted for repository, dumps, logs, and file copies.
- Write permissions, volume persistence, and disk quotas checked.
- Overhead and file growth measured on a representative workload.
- `JFR.check`/`JFR.dump`/`JFR.stop` commands and owner assigned.
- Recording verified via `jfr summary`/`print`.
- File protected from unauthorized access with a retention policy set.
- Plan in place to dump before process restart or termination.

## 19. Key Takeaways

- A JFR recording is a collection of events gathered according to settings; choose events based on the investigation question.
- `default` suits background observation; `profile`/custom suits deep investigation and requires overhead measurement.
- `enabled` toggles events; `threshold` filters events by duration; `period` controls sampling; `stackTrace` captures call stacks and increases cost.
- Threshold does not replace period. Too high a threshold can drop many small operations that accumulate into significant latency.
- `duration` bounds how long a recording runs; `maxage` and `maxsize` bound retained data in disk-backed recordings per runtime behavior.
- Disk recordings suit long-term rolling history; memory recordings suit short windows but still consume memory and require timely dumps.
- Continuous recordings with `default` settings and bounded retention preserve pre-incident history.
- `jcmd JFR.check/start/dump/stop` manage recordings; `jfr summary/print/metadata` verify and analyze files.
- `maxsize` is not a filesystem quota; account for the repository, dumps, logs, copies, and space for other processes.
- JFR does not guarantee zero overhead; measure CPU, latency, file growth, and event volume before broad rollout.
- `dumponexit` does not protect against all abrupt kills/crashes; important incidents should be dumped proactively.
- Recordings can contain stack traces, endpoints, paths, and custom data; protect them as sensitive diagnostic artifacts.