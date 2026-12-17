# Collecting CPU Samples with JFR and Appropriate Profiler Tools

## Objectives

When an application slows down, CPU spikes, or certain requests experience unusual latency, you need to identify the threads and code paths consuming processing time. Looking solely at aggregate CPU shows only that a process or container is busy; it does not reveal which methods, workloads, or causes generate the load. CPU profiling collects stack trace samples while the program runs, highlighting the call paths consuming the most CPU time.

Java Flight Recorder (JFR) is the JVM's built-in event recorder, capable of capturing execution samples, CPU load metrics, thread activity, and other runtime events. When additional perspectives are needed, you can use async-profiler, Java Mission Control, VisualVM, or OS-level tools. Each tool offers a different visibility scope and overhead profile.

After this lesson, learners will be able to:

- Distinguish CPU sampling from wall-clock sampling and thread dumps.
- Start, inspect, dump, and analyze a JFR recording.
- Read execution samples, stack traces, and flame graphs to find hot paths.
- Choose the right profiler when inspecting Java code, native code, allocations, or lock contention.
- Correlate profiler findings with CPU metrics, thread states, and JVM/container CPU limits.
- Collect reliable profiling data while controlling overhead and protecting operational data.

## 1. What Does CPU Sampling Tell You?

A CPU profiler samples the stack traces of threads over an interval. Each sample represents the call path executing at the moment the sample was taken. When a method appears across many samples, it likely accounts for a substantial share of CPU time for the recorded workload.

For example, over 30 seconds a profiler collects many samples with the stack:

~~~text
RequestHandler.handle
  OrderService.calculate
    PricingEngine.reprice
      BigDecimal.multiply
~~~

If this stack accounts for a large proportion of CPU samples, price calculation may be a hot path. That alone does not prove BigDecimal.multiply is the sole culprit; examine callers, input data, invocation counts, and other stacks as well.

### CPU Time vs. Wall-Clock Time

Distinguish these two concepts:

- **CPU time** is the time a thread actually executes on a CPU.
- **Wall-clock time** is elapsed real time from start to finish, including time spent waiting on I/O, locks, the scheduler, or other resources.

CPU sampling focuses on actively running code. Wall-clock sampling can capture thread stacks during wait periods as well, depending on the profiler and sampling mode. Thus:

| Observation | Possible interpretation |
| --- | --- |
| High CPU, CPU samples concentrated in specific methods | Computational work is consuming CPU |
| High wall time, low CPU, many threads waiting on sockets | Likely bottlenecked by I/O or downstream dependencies |
| High wall time, low CPU, many threads waiting on monitors/locks | Possible lock contention |
| High CPU across many threads in the same method | Either parallel compute load or a shared hotspot |
| Low process CPU yet slow requests | Inspect queues, concurrency limits, network, locks, and downstream dependencies |

A thread in the RUNNABLE state is not necessarily executing on a CPU continuously. Correlate thread states with CPU samples.

### Sampling Is a Statistical Estimate

Profilers do not measure every machine instruction or every method call precisely. They sample periodically or according to tool-specific triggers. Results represent estimated time proportions, not exact per-invocation counts.

Key limitations to remember:

- A very brief method may rarely appear in samples even if invoked many times.
- A short routine running continuously can dominate samples.
- Too short a workload or too few samples causes percentages to fluctuate wildly.
- JIT inlining can make stack traces differ from the original source call hierarchy.
- Native, framework, and library code may require appropriate symbols for readable stacks.
- A single capture does not represent all payload sizes, traffic levels, or system states.

Capture over a window with a representative workload, repeat measurements when necessary, and cross-check consistency against aggregate metrics.

## 2. JFR and CPU Events

JFR is an event recording engine integrated into modern JDK distributions. It captures runtime telemetry with generally low overhead when properly configured. JFR can record events over a fixed window or run continuously in a size-bounded ring buffer.

Useful events for CPU diagnosis include:

| Event | Information |
| --- | --- |
| jdk.ExecutionSample | Stack samples of executing Java threads |
| jdk.CPULoad | JVM process and machine CPU load at recording timestamps |
| jdk.ThreadCPULoad | Per-thread CPU metrics, if provided by the JDK/configuration |
| jdk.NativeMethodSample | Execution samples inside native methods, when supported and enabled |
| jdk.JavaMonitorEnter | Time spent waiting to enter a contended monitor |
| jdk.ThreadPark | Thread park events, often tied to synchronization waits or scheduling |

Event names and granularity vary by JDK version and recording configuration. Check the actual event list inside a recording rather than assuming all events are enabled.

jdk.ExecutionSample is central for finding hot methods. jdk.CPULoad places those samples in the context of process and host load. Monitor and park events assist in investigating waits and contention; they do not replace a CPU profile.

## 3. Starting a Recording with jcmd

First identify the target JVM PID. On a host with a compatible JDK and process access permissions:

~~~bash
jcmd -l
~~~

This lists JVMs visible to the tool. If the application runs inside a container, execute from an environment able to attach to that JVM—typically inside the same container or namespace under an appropriate user.

### Recording CPU Over a Fixed Duration

Example starting a 60-second recording using the profile configuration:

~~~bash
jcmd <pid> JFR.start name=CpuCapture settings=profile duration=60s filename=cpu-capture.jfr
~~~

Replace <pid> with the actual PID. Choose a writable destination directory with adequate disk space. On Windows, specify an absolute path appropriate for the machine, such as C:\temp\cpu-capture.jfr; avoid paths containing spaces unless properly quoted for jcmd syntax.

The profile configuration enables more detail than the default configuration, making it suited for short profiling sessions. It can incur slightly higher overhead and produce larger files. Avoid leaving verbose settings enabled long-term without evaluating impact.

Check recording status:

~~~bash
jcmd <pid> JFR.check
~~~

To stop early and dump the recording to disk:

~~~bash
jcmd <pid> JFR.dump name=CpuCapture filename=cpu-capture.jfr
jcmd <pid> JFR.stop name=CpuCapture
~~~

If duration and filename were specified at start, the recording stops automatically when time expires and writes the file. An extra dump is unnecessary unless you want the data before the duration ends.

### Continuous Size-Bounded Recording

For hard-to-reproduce issues, run a disk-backed recording bounded by age and size, then dump when the incident occurs:

~~~bash
jcmd <pid> JFR.start name=ContinuousCpu settings=profile disk=true maxage=10m maxsize=250m
~~~

When you need to save captured data:

~~~bash
jcmd <pid> JFR.dump name=ContinuousCpu filename=cpu-window.jfr
~~~

After completing the investigation:

~~~bash
jcmd <pid> JFR.stop name=ContinuousCpu
~~~

The maxage and maxsize values above are illustrative examples. Choose limits matching traffic volume, available disk space, and retention policies. Continuous recordings must be managed as operational telemetry so files do not grow unbounded.

### If Attach Fails

Common causes include:

- The PID does not belong to a JVM visible to the tool.
- The jcmd binary is incompatible or from a mismatched JDK.
- The current user lacks permission to attach to the target process.
- The JVM runs in a different container or namespace.
- The attach mechanism is disabled or restricted by the environment.

Do not arbitrarily alter process permissions or security settings on shared systems. Verify deployment layout, run the tool inside the appropriate container, or configure recordings at JVM startup if runtime attach is disallowed.

## 4. Opening and Reading JFR Recordings

### Java Mission Control

Java Mission Control (JMC) is a graphical tool for inspecting .jfr files. When analyzing, start from the overview and drill down into stacks:

1. Open the recording and inspect start time, duration, JDK version, and environment details.
2. Check JVM process and machine CPU load.
3. Open Method Profiling or the execution samples view to locate frequent stacks.
4. Filter by thread, package, or time window as needed.
5. Correlate with thread activity, monitor enters, thread parks, and allocations.
6. Select a hot stack and trace callers back to the originating endpoint or task.

Tab names and layouts vary across JMC releases. If expected events are missing from a recording, check the event configuration and JDK version that produced the file.

### The jfr Command-Line Tool

The JDK includes the jfr CLI to summarize and print events:

~~~bash
jfr summary cpu-capture.jfr
~~~

This displays the recording timespan, version, and per-event counts. Inspect execution samples and CPU load specifically:

~~~bash
jfr print --events jdk.ExecutionSample,jdk.CPULoad cpu-capture.jfr
~~~

To inspect a single event type:

~~~bash
jfr print --events jdk.ExecutionSample cpu-capture.jfr
~~~

Output can be voluminous. Restrict the time range or filter results with an analysis tool rather than trying to read an entire recording in a terminal.

The jfr CLI options differ across JDK releases. If an option is unsupported, consult jfr help on the exact JDK being used.

## 5. Reading Execution Samples and Flame Graphs

Execution samples are usually aggregated by stack trace. A stack appearing frequently indicates many samples were collected while threads were on that call path.

### Self Time vs. Total Time

- **Self time** is the share of samples attributed directly to the method under examination.
- **Total time** or **inclusive time** includes samples inside child methods called underneath it.

A parent method with high total time may merely be invoking an expensive child method. Compare self time and total time to determine whether cost lies in the method itself or in downstream calls.

Example:

~~~text
OrderController.handle          total 72%
  OrderService.calculate        total 68%
    PricingEngine.reprice       self 55%
    TaxService.calculate        self 8%
~~~

In this hypothetical example, PricingEngine.reprice is the prime candidate for review because of its large self time. Optimizing the controller without addressing that calculation will likely yield little CPU reduction.

### Reading Flame Graphs

Flame graphs visualize aggregated stack traces as stacked rectangles:

- The horizontal axis represents sample proportion or aggregated weight; wider blocks account for more samples.
- The vertical axis represents stack depth; upper frames are called by lower frames in standard flame graph layouts.
- Horizontally aligned blocks reflect stack relationships; horizontal position is not a timeline.
- Colors typically help visually distinguish frames and aid readability; they do not inherently signify CPU intensity unless explicitly defined by the tool.

When inspecting a flame graph:

1. Look for wide blocks near upper leaf levels to identify methods with substantial self samples.
2. Follow parent frames downward to understand which request or task invokes them.
3. Inspect multiple wide branches rather than fixating solely on the single widest block.
4. Correlate against payload sizes, thread names, and time windows.
5. After making changes, re-capture under an equivalent workload to confirm improvement.

A CPU flame graph does not directly identify the slowest request unless the recording correlates stacks with request context. Pair it with distributed traces or per-endpoint metrics to link hot paths to business behavior.

## 6. Using async-profiler for Additional Perspectives

async-profiler is a sampling profiler capable of observing Java stacks and, on supported environments, native stacks. It is useful for generating CPU, wall-clock, allocation, or lock-contention flame graphs.

Example using the asprof CLI:

~~~bash
asprof -e cpu -d 30 -f cpu-flamegraph.html <pid>
~~~

This samples CPU for 30 seconds and writes an HTML flame graph. Older releases use profiler.sh instead of asprof; syntax and flags vary by installed version.

Commonly used events:

| Event | Purpose |
| --- | --- |
| cpu | Locate code paths consuming CPU |
| wall | Find where threads spend wall-clock time, including waiting |
| alloc | Identify where objects or memory are allocated |
| lock | Locate points experiencing lock contention |

Not all events or modes behave identically across operating systems and versions. Check asprof --help and the documentation for your installed release.

### When to Use cpu, wall, alloc, or lock

- Use **cpu** when the process is busy and you need to locate CPU-consuming code paths.
- Use **wall** when requests are slow yet CPU is low, or when I/O/lock waiting is suspected.
- Use **alloc** when allocation rates are high, GC runs frequently, or heap grows rapidly.
- Use **lock** when signs point to threads contending over monitors or locks.

A wide block in a wall profile on a waiting method does not mean that method burns CPU—it indicates elapsed time along that call path. Always verify the profile type before drawing conclusions.

async-profiler may require OS capabilities or access to perf events to unwind native stacks. Inside containers, permissions and kernel settings can restrict profilers. Grant only necessary capabilities through standard operational procedures; never grant broad privileges on shared hosts merely to collect extra samples.

## 7. OS and JVM Tools

JFR and Java profilers reveal JVM-level stacks. OS tools identify which processes and threads consume CPU and whether kernel work, native code, or quotas are involved.

### Linux

Check per-thread CPU usage:

~~~bash
top -H -p <pid>
~~~

Or use pidstat if installed:

~~~bash
pidstat -t -p <pid> 1
~~~

To sample using Linux perf:

~~~bash
perf record -F 99 -g -p <pid> -- sleep 30
perf report
~~~

The 99 Hz frequency is an example; choose a rate balancing overhead and environmental permissions. perf may require access to performance counters, kernel symbols, and debug symbols. Without symbols, native stacks may display raw addresses or unknown frames.

### Windows and macOS

On Windows, Task Manager and Resource Monitor help identify high-CPU processes; Windows Performance Recorder/Analyzer provides deeper OS-level analysis. For Java stacks, JFR/JMC or JVM-compatible profilers are usually more informative than process CPU views alone.

On macOS, Activity Monitor helps identify CPU-consuming processes; OS sampling/profiling tools can add native visibility. Verify tool capabilities and permissions prior to capturing.

### Thread Dumps Are Not CPU Profiles

Capture a thread dump from the JVM with:

~~~bash
jcmd <pid> Thread.print
~~~

A thread dump is a point-in-time snapshot of thread states. It helps detect deadlocks, BLOCKED threads, or prolonged waits, but a single dump cannot measure per-method CPU percentages. Multiple spaced dumps can show state progression, yet CPU sampling remains better suited for locating hot methods.

If you need to map Linux threads to Java threads, use the native thread ID reported in thread dumps when provided by the JDK. Convert accurately between decimal OS TIDs and hexadecimal nid values; never guess from thread names alone.

## 8. Separating CPU Hotspots from Contention

High CPU and contention are distinct problems, even though they can occur simultaneously.

**CPU hotspots** typically concentrate many CPU samples in one or a few executing methods—for instance, parsing huge payloads, high compression levels, tight compute loops, or repeated data conversions.

**Contention** occurs when multiple threads require the same synchronization resource or wait on each other. A thread waiting on a monitor normally uses negligible CPU while blocked; another thread may hold the lock and burn CPU or wait on another resource.

| Symptom | Investigation direction |
| --- | --- |
| High CPU, execution samples clustered in one method | Inspect algorithm, input data, call count, and method allocations |
| Many BLOCKED threads on the same monitor | Locate lock owner, critical section, and degree of sharing |
| Many WAITING/TIMED_WAITING or parked threads | Inspect queues, executors, semaphores, I/O, and wake-up signals |
| High wall profile yet low CPU profile | Inspect network, database, lock, or scheduler wait time |
| Both high CPU and monitor contention present | Check whether lock holders perform long computations inside critical sections |

JFR can capture jdk.JavaMonitorEnter, jdk.ThreadPark, and thread-related events. Some events have recording thresholds or specific enablement criteria; absence of events does not prove contention is absent.

When lock contention is suspected:

1. Identify which threads wait and which thread holds the lock.
2. Measure wait durations and wait counts.
3. Inspect work executed inside the critical section.
4. Determine whether the lock scope can be shortened or shared state reduced.
5. Re-capture after changes to verify both CPU and wall-clock latency.

Never "optimize" by removing synchronization if doing so breaks data correctness. Modify locking strategies only after understanding the invariants being protected.

## 9. Checking Container CPU Quota and Throttling

A process may demand more CPU than its allocated quota. When a container is throttled, threads can have runnable work ready while cgroups restrict their CPU time. A CPU profile only shows what actually executed; it does not directly display all time lost to throttling.

With cgroup v2, inspect limits and CPU statistics from:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

cpu.max reports quota and period; cpu.stat holds counters such as usage time, period count, and throttled count/time. File locations may vary if the process runs in a nested cgroup or if the runtime mounts cgroups differently.

With cgroup v1, common files include cpu.cfs_quota_us, cpu.cfs_period_us, and cpu.stat. You can also use docker stats or container platform metrics to observe CPU usage and throttling.

In Kubernetes, correlate:

- Container CPU requests and CPU limits.
- CPU usage over time.
- Throttled periods/time metrics if exposed by monitoring.
- Replica count, load levels, and scaling events.
- Node CPU to detect host-level contention.

If JFR shows concentrated CPU samples in specific methods and the container is frequently throttled, the application likely has both a hot path and insufficient CPU quota. If process CPU is low yet p99 is high, check queues, downstreams, and locks before raising CPU limits.

## 10. Workflow for Capturing and Analyzing a CPU Profile Session

A repeatable process makes runs comparable:

1. **Identify the symptom:** high process CPU, rising p95/p99, falling throughput, or long thread waits.
2. **Choose the timing:** capture while the symptom is actively occurring under a steady enough workload.
3. **Record the baseline:** JDK, application version, CPU quota, memory limit, load, concurrency, and payload size.
4. **Start the recording:** run a JFR profile for an appropriate short duration or launch a targeted profiler.
5. **Collect concurrent metrics:** process/container CPU, throughput, latency, GC, thread counts, and throttling.
6. **Analyze hot stacks:** find heavily sampled methods, separate self from inclusive time, and identify callers.
7. **Test hypotheses:** cross-check the CPU profile against wall, lock, allocation, or OS profiles.
8. **Make targeted changes:** address one evidence-backed cause rather than changing multiple factors at once.
9. **Re-measure:** test with an equivalent workload and environment, comparing throughput, p95/p99, and CPU/request.

Do not capture a recording immediately after application startup and treat it as a production steady-state profile. Warm-up, JIT compilation, class loading, and cache initialization can make samples diverge sharply from steady state. If startup itself is under investigation, explicitly label the effort as startup profiling.

## 11. Reducing Overhead and Protecting Profile Data

Profilers perform extra work. Overhead depends on enabled events, sampling rate, thread count, stack depth, output format, and environment. To minimize impact:

- Start with short recordings and moderate configurations such as JFR profile.
- Enable fine-grained events only to answer a specific diagnostic question.
- Avoid running multiple high-frequency sampling profilers simultaneously.
- Monitor CPU, latency, and GC before, during, and after capture.
- Use size- and age-bounded continuous recordings.
- Repeat captures if results look anomalous or sample counts are too low.

JFR files and flame graphs can include class names, method names, file paths, exception details, strings, or environment metadata depending on enabled events. Always:

- Store files in locations with restricted access controls.
- Share only with personnel involved in the investigation.
- Follow operational data retention and deletion policies.
- Review contents before attaching to tickets or sending externally.
- Avoid enabling events likely to record sensitive data unless strictly needed for diagnosis.

Never upload production recordings to external analysis services unless permitted by your organization's data policies.

## 12. Example Result Interpretation

Suppose a service shows container CPU near its limit, rising p99 latency, and flat throughput despite increasing request volume. A 60-second JFR capture shows:

- Many execution samples clustered in parsing and validation methods.
- One regex validation branch accounts for most self samples.
- Process CPU load is elevated during the same window.
- Allocations rise due to intermediate objects created by the parser.
- No prominent evidence of monitor contention appears in the recording.

A sound hypothesis is that parsing/validation burns heavy CPU and drives high allocation. The next step is testing the regex against representative payloads, evaluating pattern complexity, and eliminating unnecessary conversion passes if warranted. After changes, re-measure CPU/request, allocation bytes/op, and p95/p99 under the same workload.

In another scenario, process CPU is low yet p99 is high. The CPU profile shows no standout hot methods, whereas a wall profile reveals many threads waiting on a connection pool. Here, adding CPU or optimizing parsers misses the real cause; inspect pool capacity, connection hold times, queries, and timeouts instead.

These examples illustrate that profiling is only one part of diagnosis. Conclusions must rest on multiple signals collected over the same time window and workload.

## 13. Pre- and Post-Capture Checklist

- [ ] Verified exact PID and target JVM environment.
- [ ] Recorded JDK version, application version, and CPU/container limits.
- [ ] Selected CPU, wall, allocation, or lock profile matching the symptom.
- [ ] Bounded recording duration and storage size.
- [ ] Collected concurrent CPU, throughput, latency, and GC metrics.
- [ ] Confirmed execution samples and required events exist in the file.
- [ ] Distinguished self time from inclusive time.
- [ ] Checked thread states, lock waits, and CPU throttling where relevant.
- [ ] Monitored profiler overhead during capture.
- [ ] Stored and shared profile artifacts per data governance policies.
- [ ] Re-measured under an equivalent workload after making changes.

JFR provides a solid starting point for JVM-level evidence; async-profiler and OS tools add visibility into wall time, allocations, locks, native execution, and CPU scheduling. Combining these data sources isolates true hot paths or wait bottlenecks, enabling evidence-driven resolution of CPU saturation and contention.
