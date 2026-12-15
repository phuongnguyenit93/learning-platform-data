# jcmd, JFR, and Analyzing CPU, Allocation, I/O, and Locks

*Status verified against Oracle JDK 26 as of November 27, 2026.*

When a Java application is slow, spikes in CPU, responds erratically, or consumes increasing amounts of memory, you need evidence at the right layer before changing JVM flags or rewriting code. The JDK's built-in diagnostic toolkit includes:

- **jcmd**: sends diagnostic commands to a running JVM to inspect flags, heap, threads, class loading, and control recordings.
- **Java Flight Recorder (JFR)**: collects timestamped runtime events, stack traces, and durations with low overhead.
- **jfr**: reads, filters, summarizes, and inspects `.jfr` recording files from the command line.
- **JDK Mission Control (JMC)**: GUI for analyzing recordings across CPU, memory, threads, locks, I/O, and GC.

This lesson focuses on the practical workflow for identifying CPU, allocation, I/O, and lock contention bottlenecks using tools supported in JDK 26. jcmd, JFR, and jfr are standard JDK tools; JFR is not preview or incubator. JMC is a separate tool that must be installed independently and is not included in a standard JDK installation.

## 1. Choose the Right Tool for Each Question

| Question to Answer | Tool to Start With | Evidence to Look For |
|---|---|---|
| Which JDK version and flags is the JVM running with? | jcmd VM.version, VM.command_line, VM.flags | JDK build, heap size, GC, and runtime configuration |
| Are threads running or blocked? | jcmd Thread.print -l, JFR | Stack traces, monitor owner, park/sleep, and wait duration |
| Which code is consuming CPU? | JFR profile, JMC | Execution samples, hot methods, call tree |
| Which thread/class is allocating many objects? | JFR allocation events, JMC | Allocation rate, class, thread, and allocation stack |
| Where is the application waiting on files or network? | JFR I/O events | File/socket, bytes, and wait duration |
| Is there lock contention? | JFR monitor/park events, thread dump | Contended lock, waiting threads, and lock-holding thread |
| Is the heap growing or showing signs of a leak? | JFR, GC.class_histogram, heap dump | Classes occupying heap, live objects, and reference chains |
| Is memory outside the Java heap growing? | Native Memory Tracking (NMT), OS tools | JVM native allocations and process memory regions |

No single tool answers everything. jcmd provides a point-in-time snapshot; JFR provides event history over a period; JMC helps connect events to stack traces and execution flows.

## 2. Find the Right JVM and Check Initial State with jcmd

jcmd sends diagnostic commands to a running JVM. The tool must run on the same machine as the target JVM and usually requires the same effective user/group that started the JVM. Available commands depend on the JVM; always query the target process instead of assuming all JDK releases share identical commands.

List visible JVMs:

```bash
jcmd -l
```

This command lists the PID and main class of JVMs the tool can detect. In containers, `jcmd -l` does not necessarily list a JVM running in a separate Docker process; in that case, obtain the PID from the container namespace or container management tool.

Check commands available on the process:

```bash
jcmd <pid> help
jcmd <pid> help JFR.start
jcmd <pid> help Thread.print
```

Collect runtime information before profiling:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.uptime
jcmd <pid> GC.heap_info
```

This information helps confirm:

- The actual JDK build the application is running on.
- Relevant JVM arguments and system properties.
- Current heap, heap limits, and GC configuration.
- How long the JVM has been running.
- Whether measurement runs are comparing the same configuration.

Do not change heap size, GC, or JIT flags before saving the initial state. If multiple parameters are changed at once, it becomes difficult to determine which change produced the result.

## 3. Thread Dumps with Thread.print

When an application has hanging requests, rising latency, or a thread pool making no progress, capture a thread dump:

```bash
jcmd <pid> Thread.print
```

To also print `java.util.concurrent` lock information:

```bash
jcmd <pid> Thread.print -l
```

You can take several thread dumps a short interval apart, such as 5–10 seconds, and compare stack traces. A single dump is only an instantaneous snapshot; multiple similar dumps help identify threads stuck for a long time on the same call path.

When reading a thread dump, distinguish common thread states:

- **RUNNABLE**: the thread is running or ready to run in the JVM; it does not necessarily mean continuous CPU usage.
- **BLOCKED**: the thread is waiting to acquire an intrinsic monitor (`synchronized`).
- **WAITING**: the thread is waiting on another condition, typically without a timeout.
- **TIMED_WAITING**: the thread is waiting with a timeout, such as `sleep()` or timed wait.

States alone do not reveal the root cause. Read the stack trace, awaited monitor, lock owner, and states of related threads.

Patterns to look for:

| Symptom | Possibility to Investigate |
|---|---|
| Multiple threads BLOCKED on the same monitor | Contended critical section or lock |
| Multiple threads WAITING at Future.get() or queue take | Waiting for work, results, or data |
| Multiple threads TIMED_WAITING at Thread.sleep() | Intentional delay, retry/backoff, or polling |
| Multiple threads at LockSupport.park() | Lock, synchronizer, executor, queue, or virtual-thread scheduler |
| One thread holds a lock while its stack calls I/O | I/O inside a critical section may be keeping other threads waiting |

JDK 26 `Thread.print` prints platform threads and mounted virtual threads; `Thread.dump_to_file` can be used to save dumps in text or JSON format. For applications using virtual threads, `Thread.vthread_scheduler` and `Thread.vthread_pollers` provide additional information about schedulers and I/O pollers. Do not assume every virtual thread appears like an independent platform thread at all times.

## 4. Capturing JFR Recordings from a Running Process

JFR is an event-collection framework built into the JDK. Each event has a timestamp; duration events have a start time and duration, instant events record instantaneous occurrences, and sample events sample periodically.

JFR has two common configurations:

| Template | Goal | Usage |
|---|---|---|
| default.jfc | Continuous recording with very low overhead | Long-term monitoring and keeping recent history |
| profile.jfc | Collects more detail for performance analysis | Short recordings when investigating specific causes |

Oracle notes that default profiling recordings typically have under 2% overhead for most applications; continuous recordings with default settings usually have no measurable performance impact. These are reference figures, not guarantees for every workload or event configuration.

Coverage note: continuous recordings using `default.jfc` do not collect heap statistics or allocation profiling. If you need to locate allocation sites, run a short profile recording using `profile.jfc` or explicitly enable appropriate allocation events. Heap Statistics is disabled by default because it can trigger an old GC at the start and end of the recording, altering pauses and latency measurements.

### Short Time-Bounded Recording

Example recording 3 minutes using the profile template:

```bash
jcmd <pid> JFR.start name=incident settings=profile duration=3m filename=incident.jfr
```

When the duration expires, the recording stops and writes to `filename`. You can set `delay=20s` to skip a warm-up period or wait until an incident is reproduced:

```bash
jcmd <pid> JFR.start name=incident settings=profile delay=20s duration=3m filename=incident.jfr
```

### Manual Recording

If you need to decide manually when to stop:

```bash
jcmd <pid> JFR.start name=incident settings=profile
jcmd <pid> JFR.check
jcmd <pid> JFR.stop name=incident filename=incident.jfr
```

`JFR.check` reports currently running recordings. `JFR.stop` stops the recording and writes data to a file if `filename` is provided; if no file is specified, that recording's data is discarded.

### Dumping Data While the Recording Continues

With a continuous or ongoing recording, you can save a current snapshot without stopping it:

```bash
jcmd <pid> JFR.start name=continuous settings=default disk=true maxage=6h maxsize=512m
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=continuous filename=incident-snapshot.jfr
```

`JFR.dump` writes collected data to a file while the recording continues. `maxage` and `maxsize` cap data retained on disk when `disk=true`; choose limits according to disk capacity and required history duration.

Do not keep the `profile` template enabled for long periods without reason. Start with a `default` continuous recording; when an incident occurs, dump data or take a short `profile` recording.

## 5. Reading Recording Files with the jfr Tool

Once you have a `.jfr` file, use the `jfr` command in the `bin` directory of the same JDK to inspect data.

Recording overview:

```bash
jfr summary incident.jfr
```

View metadata and actual events present in the file:

```bash
jfr metadata incident.jfr
jfr view all-views incident.jfr
jfr view all-events incident.jfr
```

Print events by type:

```bash
jfr print --events jdk.ExecutionSample incident.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait incident.jfr
jfr print --events jdk.SocketRead,jdk.SocketWrite,jdk.FileRead,jdk.FileWrite incident.jfr
```

Filter deeper stack traces than default:

```bash
jfr print --events jdk.ExecutionSample --stack-depth 20 incident.jfr
```

Export structured data for further processing:

```bash
jfr print --json --events jdk.SocketRead,jdk.SocketWrite incident.jfr
```

`jfr summary` shows event counts and sizes by group. `jfr metadata` shows event names, categories, and field layouts. `jfr print` prints events matching filters; `jfr view` aggregates data using built-in JDK views. View names can change across JDK versions, so use `jfr view all-views` to see the actual list rather than memorizing view names from an older version.

JFR recordings can be opened in JDK Mission Control to view Code, Memory, Threads, Locks, I/O, and Automated Analysis pages. JMC is not part of a standard JDK installation; use a JMC version compatible with the recording/JDK under analysis.

## 6. CPU Analysis: Which Threads Are Executing Code?

A CPU bottleneck occurs when threads spend most of their time executing code rather than waiting on I/O, locks, or the scheduler. Use a JFR profile to collect method samples and inspect:

- `jdk.CPULoad`: JVM and machine-wide CPU usage over time.
- `jdk.ThreadCPULoad`: threads with high CPU activity.
- `jdk.ExecutionSample`: stack traces sampled while threads are executing.
- `jdk.NativeMethodSample`: samples when threads run native methods, if the event is enabled.

JFR samples threads actively running code. Threads waiting on I/O, sleeping, or waiting on locks do not generate method samples during those waits. Therefore, many samples in a method typically indicate that method or its callees consume CPU; few samples do not prove a thread is not causing latency.

Analysis workflow:

1. Open the recording in JMC and view CPU Load over time.
2. Compare JVM CPU against total machine CPU. If JVM CPU is low while machine CPU is high, inspect other processes using OS tools.
3. Check Hot Methods to find methods with many execution samples.
4. Open the Call Tree and trace upward from leaf methods to callers to understand call paths.
5. Distinguish application code from frameworks, serializers, logging, regex, crypto, or library code.
6. Correlate with throughput and latency over the same period.

Example retrieving execution samples:

```bash
jfr print --events jdk.ExecutionSample --stack-depth 30 incident.jfr
```

Do not treat sample counts as exact method invocation counts. This is sampled data; reliability depends on recording duration, sampling frequency, and workload. If samples are too sparse, extend recording duration or run a shorter profile during peak load.

### High CPU with No Apparent Hot Method

This can happen when:

- CPU is consumed by native code or libraries outside the JVM.
- Threads are preempted or the container is CPU-throttled.
- The recording lacks sufficient samples or did not capture relevant events.
- High CPU comes from another process on the machine.
- The workload is constrained by GC, safepoints, or system activity.

Combine JFR with OS metrics such as process CPU, per-thread CPU, container throttling, and system load. Do not increase worker counts or thread pools before knowing where CPU is being spent.

## 7. Allocation Analysis: Where and by Whom Are Objects Created?

A high allocation rate can trigger frequent GCs, increase CPU, and cause latency fluctuations. Separate three questions:

1. How much memory is allocated per second?
2. Which class or thread creates the most objects?
3. Are those objects long-lived (growing the live set) or merely temporary allocations?

Useful events:

| JFR Event | Data Provided | How to Use |
|---|---|---|
| `jdk.ObjectAllocationInNewTLAB` | Allocation triggering a new TLAB | Find stacks creating objects on the TLAB allocation path |
| `jdk.ObjectAllocationOutsideTLAB` | Allocations outside TLAB | Find large objects or non-TLAB allocations |
| `jdk.ObjectAllocationSample` | Allocation samples with stack traces | Identify high-pressure allocation sites |
| `jdk.ThreadAllocationStatistics` | Allocation statistics per thread | Compare threads creating many objects |

A TLAB (Thread Local Allocation Buffer) is a small per-thread region used for fast object allocation. When a TLAB fills up, the thread acquires a new buffer. TLAB events reflect allocation activity at buffer boundaries, not an exhaustive log of every small object created. Allocation samples are also sampled data; do not treat event counts as exact object counts.

In JMC, view TLAB Allocations by class and thread. Find allocation sites with large total bytes, then inspect stack traces to see where objects are created. Common examples:

- Creating many temporary strings during log concatenation or formatting.
- Repeatedly deserializing objects per request.
- Creating collections or wrappers inside hot loops.
- Copying buffers or allocating byte arrays for I/O.
- Unnecessarily converting data across multiple DTO layers.

If the allocation rate is high while the live set is stable, the issue may be temporary allocations rather than a memory leak. If the live set grows after each GC cycle, investigate where object references are retained.

### Comparing Allocations with Heap Histograms

Capture a histogram:

```bash
jcmd <pid> GC.class_histogram
```

A histogram shows instance counts and sizes by class at the moment of capture. It is a snapshot and does not tell you which method created the class or at what rate. Comparing histograms at multiple timestamps can suggest continuously growing classes, though JFR or a heap dump is needed to find the root cause.

`GC.class_histogram` has high impact depending on heap size and contents. Running it in production requires weighing timing and latency impact. Heap dumps have even higher impact and can require a full GC; capture one only when object graph analysis is genuinely needed.

## 8. I/O Analysis: Are Threads Waiting on Files or Network?

JFR provides duration events for files and sockets:

- `jdk.FileRead`
- `jdk.FileWrite`
- `jdk.SocketRead`
- `jdk.SocketWrite`

These events report duration, byte counts, and file paths or socket addresses depending on the event. Use them to find threads frequently waiting on reads/writes or operations with abnormal durations.

```bash
jfr print --events jdk.FileRead,jdk.FileWrite incident.jfr
jfr print --events jdk.SocketRead,jdk.SocketWrite incident.jfr
```

When analyzing:

1. Check total wait time and event counts for each I/O type.
2. Identify the thread performing I/O and its calling stack trace.
3. For sockets, check remote address/port and bytes transferred.
4. For files, check file path, size, and read/write frequency.
5. Correlate slow I/O timestamps with request latency and dependent service logs.

If a thread spends substantial time in `SocketRead`, the root cause may lie in a remote service, network, connection pool, or protocol rather than JVM CPU. If `FileWrite` is prolonged, check the filesystem, storage latency, flush/fsync, and data volume written.

JFR records duration events exceeding a configured threshold. By default, most Java Application events record only waits longer than 20 ms. A workload with many fast I/O calls below the threshold may produce no corresponding events. Do not conclude “there is no slow I/O” just because a recording contains no events; check thresholds and enable finer collection when needed.

## 9. Analyzing Lock Contention and Thread Parking

Lock contention occurs when multiple threads need the same synchronized resource and must wait on one another. Useful events:

| Event | Meaning | Signs to Inspect |
|---|---|---|
| `jdk.JavaMonitorEnter` | Thread waiting to enter an intrinsic monitor | Monitor class, duration, previous owner, stack trace |
| `jdk.JavaMonitorWait` | Thread calling `Object.wait()` and waiting to be notified | Wait time, monitor, and stack trace |
| `jdk.ThreadPark` | Thread parked by a synchronizer or similar mechanism | Stack trace, park duration, and involved thread |
| `jdk.ThreadSleep` | Thread sleeping | Sleep duration and calling code |

For `synchronized`, check the monitor class and lock-holding thread. For `ReentrantLock`, semaphores, executors, or queues, threads typically park via `LockSupport`; inspect `jdk.ThreadPark` and stack traces to identify the synchronizer. `wait()` and lock acquisition are not the same behavior: `JavaMonitorWait` reflects waiting on a condition via `Object.wait()`, whereas `JavaMonitorEnter` reflects contention entering a monitor.

Example printing events:

```bash
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark incident.jfr
```

How to find the root cause:

1. Sort events by duration and look for recurring locks or stack traces.
2. Check waiting threads and the monitor owner thread if available.
3. Inspect the work performed inside the critical section.
4. Look for I/O, logging, serialization, or external service calls while holding the lock.
5. Compare a recording during normal operation against one during elevated latency.

For instance, a synchronous logger or cache with a single shared lock can force many requests to queue behind one another. Optimization does not necessarily mean changing lock types; you can shrink the critical section, move I/O out of the lock, partition data, or adjust the update model.

### Lowering Thresholds to Catch Short Locks

If you suspect many brief contentions under 20 ms, lower thresholds in a short recording:

```bash
jcmd <pid> JFR.start name=locks settings=profile duration=30s jdk.JavaMonitorEnter#threshold=5ms jdk.JavaMonitorWait#threshold=5ms jdk.ThreadPark#threshold=5ms
```

Lower thresholds produce more events, potentially increasing overhead and recording size. Start with a short duration, monitor application impact, and then decide whether to extend.

## 10. Distinguishing CPU, I/O, Locks, and GC When Latency Rises

A slow request can stem from multiple causes. Use event durations and stack traces to differentiate:

| Observation in Recording | Hypothesis to Verify | Next Step |
|---|---|---|
| Many `jdk.ExecutionSample` in the same method | Code is consuming CPU | Hot Methods, Call Tree, benchmark method |
| Many prolonged `jdk.SocketRead` | Slow remote service or network | Check endpoint, connection pool, upstream server |
| Many prolonged `jdk.FileRead`/`jdk.FileWrite` | Storage or file operations are the bottleneck | Check filesystem, file path, flush, and storage latency |
| Many `jdk.JavaMonitorEnter` on same monitor | Intrinsic lock contention | Check owner, stack trace, and critical section |
| Many `jdk.ThreadPark` | Synchronizer, executor, or queue waiting | Check stack trace and wake-up signal |
| High allocation rate, frequent GCs | Creating many temporary objects | Locate allocation sites and reduce object churn |
| Live set grows across GCs | Possible object retention/leak | Compare heap histograms, heap dump, and GC roots |
| GC pauses account for most latency | GC is affecting requests | Check GC pauses, heap pressure, and allocation rate |
| Low JVM CPU, high host CPU | Other processes or OS is busy | Use OS/container metrics |

Do not sum all event durations directly to deduce request latency: events can occur concurrently across multiple threads. To understand a specific request, correlate events by thread, timestamp, trace/request ID (if the app emits custom JFR events or correlation data), and that request's interval.

## 11. Reading GC and Allocations Together

A large heap does not automatically mean a memory leak. Distinguish:

- **High allocation rate**: the application creates many objects per unit time.
- **High live set**: many objects remain referenced after GC.
- **Memory leak/retention**: objects no longer needed are still kept alive by a reference chain.
- **Growing native memory**: memory outside the Java heap, such as thread stacks, direct buffers, metaspace, or native libraries.

JFR can display allocations, GC pauses, and live set. When investigating object retention, you can capture a heap dump:

```bash
jcmd <pid> GC.heap_dump heap.hprof
```

Heap dumps contain sensitive data and have high operational impact. If you only need to find classes occupying the heap, start with `GC.class_histogram`. Enable `path-to-gc-roots` in a JFR dump only when genuinely suspecting a memory leak, as collecting paths to GC roots can cause pauses.

Do not enable Heap Statistics in a routine latency profile unless necessary. Oracle notes this feature can trigger an old GC at the start and end of the recording, altering the pause measurements themselves.

## 12. Tracking Native Memory with Native Memory Tracking

JFR allocations focus on Java objects. If process RSS grows without a corresponding Java heap increase, inspect native memory.

NMT must be enabled at JVM startup:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

After the application warms up, create a baseline:

```bash
jcmd <pid> VM.native_memory baseline
```

After some time, take the diff:

```bash
jcmd <pid> VM.native_memory summary.diff
```

You can use `detail` instead of `summary` if more detailed stack traces are needed, while evaluating overhead and data size. NMT tracks HotSpot's internal allocation regions; it does not track every allocation made by native libraries outside the JVM. If NMT does not explain RSS growth, continue with OS tools to inspect native allocators, memory maps, direct buffers, or JNI libraries.

## 13. JFR and jcmd in Production Environments

A production workflow should prioritize minimally invasive collection and escalate detail based on hypotheses:

1. Maintain a continuous recording with `default.jfc` if operational policy permits.
2. When an incident occurs, record timestamp, PID, JDK version, JVM flags, and load conditions.
3. Use `jcmd` to gather `VM.version`, `VM.command_line`, `VM.flags`, `GC.heap_info`, and a thread dump if needed.
4. Dump JFR covering the problematic interval.
5. If more data is needed, run a short profile recording with `profile.jfc`.
6. Lower thresholds or enable heavy events only once a specific hypothesis exists.
7. Monitor overhead, file size, and latency impact.
8. Archive recordings alongside metadata about release, configuration, workload, and incident timing.

JFR has low overhead, not zero overhead. The `profile` template enables more events than `default`; lowering thresholds increases event volume; heap statistics and path-to-GC-roots can induce pauses. Measure impact again whenever increasing detail.

`GC.class_histogram` and `GC.heap_dump` are high-impact commands. Do not run them repeatedly on latency-sensitive systems without assessing impact. `GC.run` merely invokes `System.gc()` and is not a bottleneck fix; forcing GC can alter the exact phenomenon being measured.

## 14. Protecting Recordings and Diagnostic Data

JFR can contain stack traces, class/method names, file paths, socket addresses, thread names, and custom event fields written by the application. This data can expose system structure or operational details.

When sharing recordings:

- Store files in locations with restricted access permissions.
- Do not send recordings containing sensitive data over public channels.
- Inspect events and custom payloads before sharing.
- Use `jfr scrub` to filter events, threads, or categories when reducing sensitive data.
- Keep originals in a secure zone if needed for internal investigation.
- Set retention limits and delete temporary files after processing.

Example removing unnecessary events before handing a recording to another team:

```bash
jfr scrub --exclude-events jdk.SocketRead,jdk.SocketWrite incident.jfr incident-scrubbed.jfr
```

Scrubbing reduces data, but does not replace a security review. Inspect output files before sending.

## 15. End-to-End Diagnostic Workflow

Suppose p99 latency increases after a release:

**Step 1 – Record Symptoms**

Save p50/p95/p99, throughput, error rate, CPU, heap, GC, and the onset time of degradation. Compare against the same workload on the previous release.

**Step 2 – Inspect the JVM**

```bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
```

**Step 3 – Capture a Short JFR Profile**

```bash
jcmd <pid> JFR.start name=latency-incident settings=profile duration=3m filename=latency-incident.jfr
```

**Step 4 – Summarize and Open the Recording**

```bash
jfr summary latency-incident.jfr
jfr view all-views latency-incident.jfr
```

Open the file in JMC to inspect Code, Memory, Threads, Locks, and I/O.

**Step 5 – Categorize the Bottleneck**

- CPU: hot methods and execution samples.
- Allocation/GC: TLAB allocations, allocation sites, GC pauses.
- I/O: file/socket events and wait durations.
- Locks: monitor enter/wait, thread park, and lock owner.
- Native memory: NMT and OS metrics if RSS increases without matching Java heap growth.

**Step 6 – Formulate a Specific Hypothesis**

For example: a serializer method allocates excessive byte arrays; or a cache lock blocks request threads; or a downstream endpoint responds slowly.

**Step 7 – Test a Controlled Change**

Change only one primary factor while keeping workload, data, and environment unchanged. Capture the same type of recording to compare.

**Step 8 – Verify with Business Metrics**

Fewer samples in a hot method do not by themselves prove the system improved. Confirm p99, throughput, error rate, CPU, and memory improved without causing regressions on other paths.

## 16. Recommended Diagnostic Tools in the Current JDK

Oracle JDK 26 documentation recommends using `jcmd` instead of legacy diagnostic utilities like `jstack`, `jinfo`, and `jmap`; some of those older utilities are marked experimental. In the modern workflow, use:

| Purpose | Recommended Tool |
|---|---|
| Thread dump | jcmd <pid> Thread.print |
| Heap histogram | jcmd <pid> GC.class_histogram |
| Heap dump | jcmd <pid> GC.heap_dump |
| JVM flags and command line | jcmd <pid> VM.flags, VM.command_line |
| JFR control | jcmd <pid> JFR.start/check/dump/stop |
| Reading recordings | jfr summary, jfr view, jfr print |

No `--enable-preview`, `--add-modules`, or library dependencies are needed to use these tools. They ship with the JDK; JMC is a separate application for visual analysis.

## 17. Diagnostic Checklist

- [ ] Confirmed target JVM PID and JDK build.
- [ ] Checked JVM arguments, heap, and GC configuration.
- [ ] Saved thread dumps if signs of blocking or deadlock appeared.
- [ ] Selected `default.jfc` or `profile.jfc` based on duration and needed detail.
- [ ] Recorded timestamp, load, release, and symptoms for the recording.
- [ ] Checked CPU via `jdk.CPULoad`, `jdk.ThreadCPULoad`, and execution samples.
- [ ] Checked allocations by class/thread and correlated with GC.
- [ ] Checked `jdk.FileRead`, `jdk.FileWrite`, `jdk.SocketRead`, `jdk.SocketWrite`.
- [ ] Checked monitor contention and `ThreadPark`.
- [ ] Checked thresholds before concluding an event does not occur.
- [ ] Weighed overhead of profile, heap statistics, heap dump, and GC roots.
- [ ] Checked NMT if RSS rose without corresponding Java heap growth.
- [ ] Scrubbed and protected recordings before sharing.
- [ ] Confirmed improvements with latency, throughput, and resources on the same workload.

## References

1. [Oracle Java SE 26 – Diagnostic Tools](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html)
2. [Oracle Java SE 26 – Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
3. [Oracle Java SE 26 – jcmd Command Reference](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
4. [Oracle Java SE 26 – jfr Command Reference](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jfr.html)
5. [Oracle Java SE 26 – jdk.jfr Package API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/jdk/jfr/package-summary.html)
6. [Oracle Java SE 26 – Native Memory Tracking](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html)
7. [Oracle – JDK Mission Control](https://www.oracle.com/java/technologies/jdk-mission-control.html)
