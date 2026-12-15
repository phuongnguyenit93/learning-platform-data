# `jfr view` and Useful Event Summary Tables

Java Flight Recorder (JFR) records JVM and application events in a `.jfr` file. On Java 21, the `jfr view` command can summarize event data into tables directly on the command line. This lets you quickly inspect CPU-intensive methods, object allocation sites, GC pause times, monitor contention, or pinned virtual threads without having to open a graphical analysis tool.

`jfr view` does not replace the raw event data. Each table is an aggregated perspective built from the events present in the recording. If the recording did not enable a required event, the table may lack data or provide insufficient grounds for conclusions. An effective workflow starts with summary, selects views based on a hypothesis, and then verifies detailed events and stack traces using `jfr print` or JDK Mission Control.

## Learning objectives

After this lesson, you will be able to:

- Create and inspect a JFR recording on Java 21.
- Distinguish `jfr summary`, `jfr view`, and `jfr print`.
- List available views and event types in a recording.
- Choose appropriate summary tables to investigate CPU, allocation, GC, threads, locks, and I/O.
- Read metrics expressed as count, sample, duration, and percentage without over-interpreting them.
- Use `--verbose`, `--width`, `--truncate`, and `--cell-height` to understand and format output.
- Verify aggregated results against raw events, stack traces, and load context.

## 1. `jfr view` is available in Java 21

JFR View is a feature of JDK 21. You can use it on recording files via the `jfr` tool, or inspect near-real-time data of a running JVM via `jcmd`.

With a recording file:

```bash
jfr view gc-pauses recording.jfr
```

With a running JVM:

```bash
jcmd <pid> JFR.view gc-pauses
```

Replace `<pid>` with the process ID of the JVM to observe. Appropriate attach permissions are required and the JVM must allow diagnostic tools to connect. For post-incident analysis, `.jfr` files preserve the data for sharing and re-inspection.

`jfr view` presents data aggregated by view. A view can group multiple events into rows by method, class, thread, event type, or time interval. Specific names and columns depend on the view and JDK version.

## 2. Distinguishing summary, view, and print

These three commands are often used in sequence but answer different questions:

| Command | Purpose | When to use |
|---|---|---|
| `jfr summary recording.jfr` | Statistics on the recording, event counts by type, and data size | Check what data the recording contains and which events dominate |
| `jfr view <view> recording.jfr` | Aggregates events into diagnostically meaningful tables | Find notable methods, classes, threads, or event groups |
| `jfr print ... recording.jfr` | Prints individual events with fields and stack traces | Verify a summary row against underlying events |

Example:

```bash
jfr summary recording.jfr
jfr view hot-methods recording.jfr
jfr print --events jdk.ExecutionSample --stack-depth 20 recording.jfr
```

Do not read the entire file with `jfr print` right away if the recording is large. Use `summary` to understand scope, `view` to narrow down the issue, and `print` with filters to inspect details.

### 2.1. Reading `jfr summary`

`jfr summary` typically displays overview information such as recording time span, file size, and an event count table by type. Illustrative example:

| Event type | Count | Meaning when reading summary |
|---|---:|---|
| `jdk.ExecutionSample` | 12.400 | Stack samples of executing threads are present |
| `jdk.ObjectAllocationSample` | 1.850 | Object allocation samples are present |
| `jdk.GCPhasePause` | 24 | GC pause phase data is present |
| `jdk.JavaMonitorEnter` | 310 | Events about waiting to enter an intrinsic monitor are present |

The numbers in the table only illustrate how to read the output, not the results of an actual recording. Count is the number of recorded events, which does not always equal the number of business operations. For example, `ExecutionSample` is sampling; one sample does not equal one method call.

If an event needed for analysis does not appear in summary, check the recording settings and timing before concluding the application does not exhibit that behavior.

## 3. Discovering views and event types

JDK 21 provides many built-in views. The list can be inspected per recording:

```bash
# List usable views
jfr view all-views recording.jfr

# List event types in the recording
jfr view types recording.jfr

# List all recorded events
jfr view all-events recording.jfr
```

Available view names may vary by JDK vendor, version, and event metadata. Some views are only meaningful when the recording contains the corresponding events. If you do not yet know which view fits, use:

```bash
jfr --help view
jfr view all-views recording.jfr
```

`jfr view types` helps check event type names to use as arguments to view or filters in `jfr print`. `jfr view all-events` displays recorded event data; for large recordings, output can be very long.

## 4. Useful views for investigating CPU and hot methods

### 4.1. `hot-methods`

`hot-methods` aggregates methods appearing frequently in execution samples. This is a useful starting point when suspecting CPU is being consumed by certain call paths.

```bash
jfr view hot-methods recording.jfr
```

The table typically shows the method, sample count, and sample percentage. Illustrative example:

| Method | Samples | Percent |
|---|---:|---:|
| `com.example.JsonParser.parse` | 4.200 | 35% |
| `com.example.OrderService.calculate` | 2.160 | 18% |
| `java.util.HashMap.getNode` | 960 | 8% |

The percentage in the table is the share of recorded samples as defined by the view; it should not be mechanically interpreted as absolute machine-wide CPU percentage or exact method execution time. Inspect stack traces, threads, and CPU load over the same interval to determine whether the call path is truly a bottleneck.

If a method appears frequently in `hot-methods`, a next step can be:

```bash
jfr print --events jdk.ExecutionSample --stack-depth 30 recording.jfr
```

Filter further by time or thread using appropriate tools if the recording contains a lot of data. JDK Mission Control can help select time ranges and inspect stacks more visually.

### 4.2. `cpu-load` and `cpu-load-samples`

CPU views help place execution samples into the context of CPU load. `cpu-load` and `cpu-load-samples` can provide visibility into the CPU load captured by the recording.

```bash
jfr view cpu-load recording.jfr
jfr view cpu-load-samples recording.jfr
```

Low CPU load alongside high latency often suggests the application is waiting on I/O, locks, or external resources. High CPU load alongside many execution samples concentrated in a few call paths may suggest a CPU-bound workload. These are only investigation directions; verify with request rates, container throttling, and thread data.

## 5. Useful views for analyzing allocations and objects

### 5.1. `allocation-by-site`

`allocation-by-site` groups allocation samples by origin, typically based on class and stack trace. Use it when suspecting a call path creates too many objects.

```bash
jfr view allocation-by-site recording.jfr
```

Look for sites with high total allocation or high sample share. Then check:

- Is the call site inside a hot loop?
- Does the object actually need to be created on every call?
- Does allocation correspond to request rate or spike abnormally?
- Are the objects short-lived or retained in a cache, queue, or collection?

Allocation views typically rely on sampled events such as `jdk.ObjectAllocationSample`, so they are not an exact count of every object created. Use them to find notable sites; do not treat sample counts as exact total allocations unless the view explicitly documents its estimation method.

### 5.2. `allocation-by-class` and `allocation-by-thread`

These two views change the perspective:

```bash
jfr view allocation-by-class recording.jfr
jfr view allocation-by-thread recording.jfr
```

- `allocation-by-class` helps identify object types allocated heavily in the recorded data.
- `allocation-by-thread` helps find threads or task groups generating heavy allocations.

If a class accounts for a high share, that does not mean the class is a bug. For example, `byte[]`, `char[]`, or buffers may grow with normal request traffic. Compare with throughput, payload size, and object lifetime.

### 5.3. `object-statistics` and memory leak views

```bash
jfr view object-statistics recording.jfr
jfr view memory-leaks-by-class recording.jfr
jfr view memory-leaks-by-site recording.jfr
```

Views related to object statistics or memory leaks can only produce useful results if the recording has sufficient events and appropriate settings. They help find classes or allocation sites with noticeably long-lived objects; they do not by themselves prove a memory leak.

To verify retention, check whether objects remain reachable after GC cycles, what holds references to them, and whether that retention matches business requirements. You may need heap dumps, dominator trees, and paths to GC roots. Collecting GC root path data can increase recording overhead or introduce pauses, so enable it only when there is a memory leak hypothesis to investigate.

## 6. Useful views for analyzing Garbage Collection

### 6.1. `gc-pauses`

`gc-pauses` aggregates GC-related pauses:

```bash
jfr view gc-pauses recording.jfr
```

Inspect timestamps, durations, and pause types/phases according to the columns provided by the view. Use this table to spot unusually long pauses or pauses coinciding with latency spikes.

Do not look only at the longest pause. Analyze distribution and frequency: many repeated short pauses can affect tail latency differently from a single rare long pause.

### 6.2. `gc`, `gc-concurrent-phases`, and `gc-pause-phases`

```bash
jfr view gc recording.jfr
jfr view gc-concurrent-phases recording.jfr
jfr view gc-pause-phases recording.jfr
```

These views add context on GC cycles, concurrent phases, and pause phases. With concurrent collectors like ZGC, concurrent work time can be significant even when pauses are short. Therefore, inspect CPU load, allocation rate, and heap occupancy as well instead of concluding a collector is healthy based solely on pauses.

With Generational ZGC on Java 21, you can correlate JFR data with GC logs to understand young/old collection activity. Views do not necessarily show every promotion or live-set metric needed for the problem; when missing, use GC logs and appropriate heap analysis tools.

### 6.3. `gc-references`

`gc-references` can help inspect data related to reference processing. When investigating the cost of processing soft, weak, phantom references, or reference queues, inspect the corresponding events and understand which reference types the application uses.

Do not infer that all reference processing indicates a leak. Identify the reference type, count, and processing duration, then check the related cache or cleanup logic.

## 7. Useful views for analyzing threads and virtual threads

### 7.1. `thread-count` and `thread-start`

```bash
jfr view thread-count recording.jfr
jfr view thread-start recording.jfr
```

`thread-count` helps track thread counts and peak thread count in the recording. `thread-start` helps inspect thread creation activity. Continuously rising thread counts may be linked to thread leaks, unbounded thread-creating executors, or changing workloads.

For virtual threads, the Java thread count can be very large and does not equate to the OS thread/carrier count. Distinguish platform threads, virtual threads, and carrier threads when interpreting numbers.

### 7.2. `thread-cpu-load` and `thread-allocation`

```bash
jfr view thread-cpu-load recording.jfr
jfr view thread-allocation recording.jfr
```

These views help identify which threads show notable CPU or allocation activity. Cross-check with thread names, executors, and request types to identify load-generating workers.

Thread name is only a diagnostic label. A worker pool can reuse the same thread for many tasks, so request IDs or trace IDs are needed to link thread data to a specific transaction.

### 7.3. `pinned-threads`

For Java 21 applications using virtual threads, the `pinned-threads` view helps investigate occurrences where a virtual thread is pinned to a carrier while blocking:

```bash
jfr view pinned-threads recording.jfr
```

When pinning appears, inspect duration, thread, and stack trace to locate the relevant code region. In Java 21, pinning can occur when a virtual thread blocks inside certain `synchronized` regions or native/foreign calls. Do not rely on pinning as a mechanism to keep a virtual thread on the same carrier; it is not a thread-affinity contract.

If the recording does not contain `jdk.VirtualThreadPinned` events or the event was not enabled/recorded, the view may be empty. Check event types and JFR settings before concluding there is no pinning.

## 8. Useful views for analyzing locks and contention

Views such as `contention-by-class`, `contention-by-site`, `contention-by-thread`, and `contention-by-address` help group monitor contention events:

```bash
jfr view contention-by-class recording.jfr
jfr view contention-by-site recording.jfr
jfr view contention-by-thread recording.jfr
```

When reading the tables, look for classes, call sites, or threads with prominent wait times or contention frequencies. Points to distinguish:

- Many short contentions can cause cumulative overhead.
- A single very long wait can spike the latency of a request.
- Contention on the same lock can serialize many workers.
- Monitor contention does not cover all wait types, such as waiting on connection pools, semaphores, I/O, or native library locks.

If verification is needed, inspect `jdk.JavaMonitorEnter` events and stack traces. Do not replace `synchronized` with another mechanism merely because contention is seen; first identify the invariant being protected and the scope of the critical section.

## 9. Useful views for analyzing exceptions and I/O

### 9.1. Exceptions

```bash
jfr view exception-count recording.jfr
jfr view exception-by-message recording.jfr
jfr view exception-by-site recording.jfr
```

These views help locate exception types, messages, or call sites occurring frequently. Exceptions may be part of normal control flow in some applications, but high counts or repeated stacks may indicate bad input, retry loops, or continuously failing code paths.

Do not merely count exceptions. Check the exception type, origin, per-request rate, and whether exceptions are caught and retried.

### 9.2. File and socket I/O

```bash
jfr view file-reads-by-path recording.jfr
jfr view file-writes-by-path recording.jfr
jfr view socket-reads-by-host recording.jfr
jfr view socket-writes-by-host recording.jfr
```

I/O views help identify file paths or hosts with significant read/write activity. They are useful when an application has high latency yet low CPU, or when a slow external service is suspected.

I/O events may use a threshold to avoid recording too many tiny events. Thus, not seeing a read/write in the table does not prove the operation never happened. Check JFR settings, thresholds, and event types before concluding.

## 10. Environment and JVM configuration views

JFR also provides environment views, useful for explaining why the same application behaves differently across machines or containers:

```bash
jfr view cpu-information recording.jfr
jfr view container-configuration recording.jfr
jfr view container-cpu-usage recording.jfr
jfr view container-cpu-throttling recording.jfr
jfr view container-memory-usage recording.jfr
jfr view jvm-flags recording.jfr
jfr view system-properties recording.jfr
```

This information helps inspect available CPUs, container limits, throttling levels, memory limits, and JVM flags. An application may have low CPU load because it is throttled or waiting on I/O; conversely, CPU throttling can slow down both GC and application threads.

Environment views may contain sensitive information such as environment variables, system properties, file paths, or hostnames. Before sharing recordings or output, inspect and remove confidential data.

## 11. Customizing table display

`jfr view` supports formatting options. Options must precede the view name:

```bash
jfr view --width 140 --cell-height 12 hot-methods recording.jfr
```

Main options:

| Option | Effect |
|---|---|
| `--verbose` | Shows the query underlying the view, useful for understanding events and aggregations |
| `--width <n>` | Sets the table width in characters |
| `--truncate beginning` | Truncates long content at the start of a cell instead of the end |
| `--truncate end` | Truncates long content at the end of a cell; this is the default |
| `--cell-height <n>` | Limits the number of lines displayed in a table cell |

Example viewing the query behind a view:

```bash
jfr view --verbose allocation-by-site recording.jfr
```

`--verbose` is helpful when you need to know which fields a view groups by, how it filters events, or what measurement it aggregates. This is the way to verify table semantics rather than guessing from the view name.

If method names or stack traces are truncated, increase `--width` or choose `--truncate beginning` to preserve the trailing portion of package/method names. Avoid increasing width excessively when terminals or log collectors do not support long lines.

## 12. Combining view with jfr print

After a view highlights a notable group, use `jfr print` to inspect the raw events. For example, if `gc-pauses` shows a long pause:

```bash
jfr print --events jdk.GCPhasePause recording.jfr
```

If `hot-methods` highlights a hot method:

```bash
jfr print --events jdk.ExecutionSample --stack-depth 30 recording.jfr
```

If `pinned-threads` indicates pinned virtual threads:

```bash
jfr print --events jdk.VirtualThreadPinned --stack-depth 30 recording.jfr
```

If `allocation-by-site` indicates an allocation hotspot:

```bash
jfr print --events jdk.ObjectAllocationSample --stack-depth 30 recording.jfr
```

Event names can vary depending on the view and recording metadata. Use `jfr view types recording.jfr` or `jfr metadata --events ... recording.jfr` to verify the actual event names and fields present in the file before filtering.

## 13. Practical workflow from recording to summary tables

### 13.1. Recording a short profile

You can launch the application with a time-bounded recording:

```bash
java \
  -XX:StartFlightRecording=name=diagnostic,settings=profile,duration=3m,filename=diagnostic.jfr \
  -jar application.jar
```

`profile` collects more data than `default` and is generally suitable for short profiling sessions. `default` has lower overhead and is generally suitable for continuous recording. Choose settings according to your goal and measure overhead on realistic workloads.

Or attach to a running JVM:

```bash
jcmd <pid> JFR.start name=diagnostic settings=profile duration=3m filename=diagnostic.jfr
jcmd <pid> JFR.check
```

Once you have the recording:

```bash
jfr summary diagnostic.jfr
jfr view all-views diagnostic.jfr
jfr view hot-methods diagnostic.jfr
jfr view allocation-by-site diagnostic.jfr
jfr view gc-pauses diagnostic.jfr
```

There is no need to run every view for every incident. Select views according to the hypothesis: CPU-bound, allocation churn, GC pauses, contention, I/O, or thread pinning.

### 13.2. Investigating an incident by question

| Symptom | Starting views | Data to cross-check |
|---|---|---|
| High CPU | `hot-methods`, `cpu-load` | Execution samples, CPU/container throttling, request throughput |
| Heap/GC pressure | `allocation-by-site`, `allocation-by-class`, `gc` | Allocation samples, GC logs, heap live set |
| GC pauses affecting latency | `gc-pauses`, `gc-pause-phases` | Pause durations, request latency at same timestamps |
| Pinned virtual threads | `pinned-threads` | `jdk.VirtualThreadPinned`, stack traces, JDK version |
| Lock contention | `contention-by-class`, `contention-by-site` | `jdk.JavaMonitorEnter`, lock owner, and critical sections |
| Many exceptions | `exception-count`, `exception-by-site` | Exception events, messages, retry behavior |
| Slow I/O | `socket-reads-by-host`, `file-reads-by-path` | I/O duration/bytes, network metrics, dependency latency |
| Continuously rising threads | `thread-count`, `thread-start` | Thread lifecycle, executor configuration, thread dumps |

### 13.3. A sample command sequence

```bash
# 1. Check event types and counts
jfr summary diagnostic.jfr

# 2. View the table matching the CPU hypothesis
jfr view hot-methods diagnostic.jfr

# 3. Inspect the view's query and aggregation
jfr view --verbose hot-methods diagnostic.jfr

# 4. Inspect raw events and stack traces
jfr print --events jdk.ExecutionSample --stack-depth 30 diagnostic.jfr
```

Final findings should be correlated with application logs, system metrics, and request traces. JFR shows what happened inside the JVM; it does not by itself explain the full business context or the state of databases, networks, and the operating system.

## 14. Limitations and proper interpretation

- **Recordings only contain enabled events:** views cannot summarize data that was not recorded.
- **Sampling is not an absolute count:** execution samples and allocation samples are sampled data; use them to identify hotspots, not as exact execution/allocation counts by default.
- **Thresholds may omit short events:** very short I/O or contention may not appear depending on settings.
- **Time window matters:** if a recording does not cover the incident timestamp, views cannot explain that incident.
- **One table is not a conclusion:** verify with raw events, stack traces, logs, metrics, and workload context.
- **Overhead depends on settings:** `profile` captures more data than `default`; custom configurations can change cost and recorded events.
- **Sensitive data:** recordings may contain thread names, hosts, paths, system properties, or internal stack traces. Inspect before sharing.
- **JDK/vendor differences:** view lists, fields, and formatting may vary; always inspect `jfr --help view` and `jfr view all-views` on the active runtime.

## 15. Usage principles

- Start with `jfr summary` to know which events are in the recording.
- Use `jfr view` to summarize data according to diagnostic questions.
- Use `jfr view all-views` and `jfr view types` to discover available views/events.
- Choose `hot-methods`, allocation, GC, contention, thread, or I/O views based on symptoms.
- Use `--verbose` to understand the query and fields behind a table.
- Use `jfr print` to verify summary rows against raw events and stack traces.
- Read samples, counts, durations, and percentages according to their exact semantics; do not extrapolate into absolute numbers when a view does not guarantee them.
- Capture recordings at the right time, with the right settings, and long enough to cover the workload under analysis.
- Combine JFR with GC logs, application metrics, tracing, and system data.
- Check for sensitive data before sharing recording files.

`jfr view` turns JFR recordings into readable summary tables directly on the command line. When you use summary to check available data, choose views by hypothesis, and return to raw events for verification, investigating CPU, memory, GC, locks, I/O, and virtual threads becomes faster while maintaining accuracy in interpretation.

## References

- [Java SE 21 — The `jfr` Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html): syntax for `jfr view`, `summary`, `print`, options, and listing views/events.
- [JDK 21 Release Notes — New JFR View Command](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html): confirms JFR View was added in JDK 21 along with built-in views.
- [Inside.java — JFR View Command](https://inside.java/2023/09/26/sip082/): JVM, environment, and application view categories and table formatting examples.
- [Java SE 21 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html): recording JFR, analysis approaches, and using JDK Mission Control.
- [Java SE 21 — The `jcmd` Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): JVM diagnostic commands and JFR recording management.
- [Dev.java — Configuring the JDK Flight Recorder](https://dev.java/learn/jvm/monitoring-troubleshooting/jfr/configure/): `default`/`profile` settings, event settings, and how to configure recordings.
