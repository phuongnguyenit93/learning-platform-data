# Correlating CPU Data with Execution Samples, Throughput, and OS Metrics

## 1. Why is a single CPU number insufficient for drawing conclusions?

When a Java service slows down, a dashboard might show process CPU at 90%, JFR might show a group of methods appearing frequently in stack samples, and throughput might drop 30%. These three signals are related, yet they do not measure the same quantity. If read as equivalent numbers, a team can easily optimize the wrong method, add threads when CPU is already saturated, or conclude the JVM uses little CPU while another process on the host is monopolizing resources.

**CPU-time profiling** helps identify the CPU actually consumed while the program runs. In Java 25, **JEP 509 — JFR CPU-Time Profiling (Experimental)** adds the `jdk.CPUTimeSample` event to JDK Flight Recorder (JFR). This event samples on CPU-time intervals on Linux, so the profile reflects CPU consumption better than elapsed-time sampling. It can also attribute CPU consumed in native code back to the Java method calling into native code.

However, JEP 509 remains **experimental and Linux-only** in Java 25. It does not replace JFR events used on other platforms. A thorough investigation combines:

- **CPU-time samples:** which methods and call paths consume CPU.
- **Execution samples:** which Java code threads were executing at wall-clock sampling ticks.
- **JFR CPU-load events:** how the JVM and the whole machine are using CPU.
- **Throughput/latency:** amount of work completed and how long users wait.
- **OS/process metrics:** CPU time, per-core usage, contention, and machine/container CPU limits.

The lesson **Correlating CPU data with execution samples, throughput, and OS metrics** belongs to the **CPU-time profiling** chapter of the **JAVA_VERSION_JAVA25** course. The course explores Java 25 capabilities also applicable in modern development such as compact source files, module imports, flexible constructor bodies, `ScopedValue`, KDF API, AOT cache, JFR, and JDK upgrade evaluation. This lesson focuses on combining measurements to pinpoint the true bottleneck and verify gains after optimization.

### After this lesson, you will be able to

1. Distinguish CPU time, wall-clock time, CPU utilization, throughput, and latency.
2. Explain the differences between `jdk.ExecutionSample` and `jdk.CPUTimeSample`.
3. Enable JEP 509 CPU-time profiling on Linux with JDK 25.
4. Use `jdk.CPULoad`, `jdk.ThreadCPULoad`, and `jdk.CPUTimeSamplesLost` for their intended purposes.
5. Read process/machine metrics from the operating system and correlate them with JFR.
6. Normalize CPU time per completed request to compare builds.
7. Distinguish CPU-bound, I/O-bound, lock contention, and host/container contention.
8. Design pre/post-optimization measurements with identical workloads and run conditions.

> **Java 25 scope:** JEP 509 is included in JDK 25 but remains experimental and works only on Linux. Neither `--enable-preview` nor `-XX:+UnlockExperimentalVMOptions` is required to enable the event. On Windows/macOS, use standard JFR events alongside OS metrics; do not assume `jdk.CPUTimeSample` is present.

## 2. Distinguishing quantities before reading charts

### 2.1. CPU time and wall-clock time

**Wall-clock time** is the real time elapsed between two points. **CPU time** is the total time CPUs actually execute threads of the process or thread being measured.

For example, a request taking 500 ms:

- The thread spends 20 ms running Java code.
- The thread waits 350 ms on the database.
- The thread waits 100 ms on network/connection pool.
- Other activities take 30 ms.

Wall-clock latency is still 500 ms, yet processing CPU time is only around 50 ms across the measured threads. Optimizing a loop to shave 10 ms of CPU may not speed up the request appreciably if most of the 500 ms is spent waiting on I/O.

Conversely, a data-processing task might take 500 ms wall-clock and nearly 500 ms CPU time on one core. In that case, optimizing algorithms or reducing allocations can directly impact latency and processing capacity.

### 2.2. CPU time can exceed elapsed time

CPU time accumulates across multiple threads. If four threads run concurrently for one second, the process can consume roughly four CPU-seconds within one wall-clock second.

Basic formulas:

```text
Process CPU seconds = sum of CPU time across threads in the measurement interval

CPU cores consumed = Process CPU seconds / Wall-clock seconds

CPU utilization normalized (%)
  = Process CPU seconds
    / (Wall-clock seconds × available CPU cores) × 100
```

Some OS tools display `%CPU` relative to a single core, so a multi-threaded process can exceed 100%. Other tools normalize by total cores and display 0–100%. Always verify how a tool defines percentage before comparing across dashboards.

In containers, "available CPU cores" must consider container CPU quota/cpuset, not necessarily the host's physical cores. A process can be throttled even when the overall host still has idle CPU.

### 2.3. Throughput and latency

- **Throughput:** number of requests/jobs completed per unit of time, e.g., requests/second.
- **Latency:** time required for a request to complete; examine p50, p95, and p99, not just the mean.
- **CPU per request:** CPU time consumed to complete one request, computed over the same measurement window.

```text
CPU seconds per completed request
  = delta process CPU seconds / completed requests

Throughput
  = completed requests / wall-clock seconds
```

CPU per request is often more informative than CPU utilization alone when comparing two versions. If one version uses less CPU per request yet serves twice as many requests, total CPU utilization can still rise. That may be an efficiency gain rather than a regression.

### 2.4. Illustrative example of how to read metrics

Suppose two versions run the same workload for 60 seconds:

| Metric | Version A | Version B |
|---|---:|---:|
| Completed requests | 6,000 | 8,400 |
| Throughput | 100 req/s | 140 req/s |
| Process CPU time | 30 CPU-s | 36 CPU-s |
| CPU time/request | 5 ms | 4.29 ms |
| p95 latency | 180 ms | 145 ms |

Version B uses more total CPU in the window because it serves more requests, yet CPU per request is lower and throughput is higher. Looking solely at total CPU time could lead to a wrong assessment.

**Rule:** read CPU alongside completed work and latency over the exact same measurement window.

## 3. JFR CPU-time profiling in Java 25

### 3.1. What does JEP 509 add?

Before JEP 509, JFR primarily used the execution sampler to capture thread stack traces on elapsed-time intervals. While useful across multiple OSes, this approach has limitations:

- Samples only threads running Java code; native code called from Java is not fully reflected.
- Each tick samples only a subset of threads.
- Stack capture can fail without standard profiles fully reporting how many samples were lost.
- For short or bursty workloads, profiles can be unrepresentative.

JEP 509 adds a **CPU-time sampler** using Linux CPU timers. Instead of sampling after a fixed wall-clock interval, the sampler triggers based on CPU time consumed by the thread. The new event is `jdk.CPUTimeSample`.

A key difference is that profiles can better reflect code genuinely burning CPU, even when call paths pass through native code. This is particularly helpful for compression, encryption, parsing, native libraries, or FFM.

### 3.2. Platform limitations and experimental status

| Property | `jdk.CPUTimeSample` |
|---|---|
| Included in | JDK 25 |
| Status | Experimental |
| Platform | Linux |
| Default | Disabled |
| Mechanism | CPU-time sampling based on Linux timers |
| Native code | Can capture CPU consumed in native paths and attribute to the Java caller |
| Configuration | Event settings `enabled` and `throttle` |
| Preview flag | Does not require `--enable-preview` |
| `UnlockExperimentalVMOptions` | Not required for this event |

This is an available and useful JDK 25 feature on Linux, but its contract remains experimental. Check the JDK vendor/build and event metadata of the actual runtime before embedding it into long-term profiling pipelines. Do not assume JDK builds for Windows or macOS include this event.

### 3.3. Two sampler events do not measure the same time axis

`jdk.ExecutionSample` samples by wall-clock elapsed time. `jdk.CPUTimeSample` samples by consumed CPU time. Both can be enabled in the same recording for cross-checking:

- Execution samples show Java stacks frequently present while threads are running.
- CPU-time samples emphasize stacks consuming CPU, including CPU time in native paths.
- Differences between the two profiles can point to methods with large wall-clock spans yet small actual CPU shares.

Do not interpret sample counts from the two events as sharing the same time unit. They have different triggers and statistical meanings.

### 3.4. Related CPU events

| Event | Data | Usage |
|---|---|---|
| `jdk.CPUTimeSample` | Stack sample by CPU time | Find CPU-consuming methods/call paths on Linux |
| `jdk.CPUTimeSamplesLost` | Number of lost CPU-time samples | Evaluate recording quality |
| `jdk.ExecutionSample` | Stack sample of threads running Java code | Standard cross-platform profiling |
| `jdk.CPULoad` | JVM user/system CPU and total machine CPU | Compare JVM against host |
| `jdk.ThreadCPULoad` | Per-thread user/system CPU load | Find threads with high CPU load; metric is method-sampling based |

`jdk.ThreadCPULoad` is not an exact measurement of CPU nanoseconds consumed by each thread. Oracle notes this metric is based on method sampling and can be inaccurate when sample counts are low. Use it to spot trends, then verify with OS counters or `ThreadMXBean` when appropriate.

## 4. Enabling JFR CPU-time profiling on Linux

### 4.1. Enabling at application launch

Example recording a 60-second CPU-time profile:

```bash
java \
  -XX:StartFlightRecording=jdk.CPUTimeSample#enabled=true,jdk.CPUTimeSample#throttle=10ms,filename=cpu-time.jfr,duration=60s \
  -jar app.jar
```

Where:

- `jdk.CPUTimeSample#enabled=true` enables the CPU-time event.
- `jdk.CPUTimeSample#throttle=10ms` instructs the sampler to emit samples per configured CPU-time interval on platform threads.
- `filename=cpu-time.jfr` sets the recording file.
- `duration=60s` caps recording duration.

You can set a global frequency cap like `500/s` instead of an interval like `10ms`. Higher frequencies generally produce more detailed profiles while increasing event volume and overhead. Start with a moderate setting, then adjust based on profile quality and measurement cost.

### 4.2. Understanding `throttle`

`throttle` can be expressed in two ways:

| Setting | Meaning |
|---|---|
| `10ms` | Each platform thread is sampled after every 10 ms of CPU time consumed |
| `500/s` | Limits total rate to about 500 samples per second, distributed across platform threads |

The event's default is an overall per-second rate limit; the `profile.jfc` configuration shipped with the JDK uses a dedicated CPU-time interval. Inspect the active configuration rather than assuming a profile template always enables the CPU-time event.

Increasing frequency is not always better. For applications with many threads and short runs, overly high frequencies can emit excessive events, inflate file size, and increase processing cost. Check `jdk.CPUTimeSamplesLost` and overhead during trial runs.

### 4.3. Starting a recording on a running JVM with `jcmd`

If you cannot modify the application's command line, generate a JFR configuration file:

In the example, `profile.jfc` is the configuration file bundled in the JDK's `JAVA_HOME/lib/jfr` directory. Use the exact path to that file or to a copy of the profile configuration in your workspace.

```bash
jfr configure \
  --input profile.jfc \
  --output cpu-profile.jfc \
  jdk.CPUTimeSample#enabled=true \
  jdk.CPUTimeSample#throttle=10ms
```

Then start the recording on the running JVM:

```bash
jcmd <pid> JFR.start name=cpu-profile settings=cpu-profile.jfc duration=4m filename=cpu-time.jfr
jcmd <pid> JFR.check name=cpu-profile verbose=true
```

Replace `<pid>` with the target JVM's process ID. `jcmd` must run on the same machine and under the same effective user as the JVM. Check the target JVM's help if commands or options vary by vendor/build.

### 4.4. Stopping and reading the recording

If the recording has a duration, the JVM stops it automatically when the configured time elapses. To stop manually:

```bash
jcmd <pid> JFR.stop name=cpu-profile filename=cpu-time.jfr
```

Summarize the recording and inspect the hot-methods profile:

```bash
jfr summary cpu-time.jfr
jfr view cpu-time-hot-methods cpu-time.jfr
jfr print --events jdk.CPUTimeSample,jdk.CPUTimeSamplesLost cpu-time.jfr
```

`jfr view cpu-time-hot-methods` aggregates hot methods from CPU-time samples. You can open the `.jfr` file in JDK Mission Control (JMC) to view flame graphs and call trees. Flame graphs are often more useful than a flat method list because they reveal which call paths consume CPU.

### 4.5. Checking CPU-time sample quality

In `jdk.CPUTimeSample`, inspect:

- `stackTrace`: the sample's stack trace; may be absent if the sampler could not capture it.
- `eventThread`: the sampled thread.
- `samplingPeriod`: CPU-time period at the time of the sample.
- `biased`: indicates the sample may be affected by safepoint bias.
- `failed`: indicates stack capture failed in the corresponding event metadata.

`jdk.CPUTimeSamplesLost` records the number of samples dropped in a sampling round. If lost samples are substantial, the profile may not fully reflect CPU activity. Check this event before drawing conclusions about method shares.

### 4.6. No `jdk.CPUTimeSample` on Windows/macOS

On platforms without JEP 509 support, you can still use JFR:

```bash
java \
  -XX:StartFlightRecording=filename=execution.jfr,settings=profile,duration=60s \
  -jar app.jar
```

Analyze `jdk.ExecutionSample`, `jdk.CPULoad`, and `jdk.ThreadCPULoad` together with OS process metrics. That is the standard profiling approach on those platforms; do not search for a JVM flag to force-enable the Linux CPU-time sampler.

## 5. Reading CPU load and execution samples in JFR

### 5.1. `jdk.CPULoad`: JVM vs. whole machine

`jdk.CPULoad` provides three key fields: `jvmUser` (JVM user-mode CPU), `jvmSystem` (JVM system/kernel-mode CPU), and `machineTotal` (total machine CPU load).

Plot these three series on the same timeline. If `jvmUser` is low while `machineTotal` is high, another process or workload on the host may be consuming CPU. If both JVM and machine are low while latency is high, investigate I/O, dependencies, locks, queues, or other resource limits.


### 5.2. `jdk.ThreadCPULoad`: finding high-CPU threads

`jdk.ThreadCPULoad` provides per-thread `user` and `system` fields. This signal identifies thread groups heavily using CPU, such as worker pools, request threads, GC, or compiler threads.

Understand this event's limitation: the data relies on method sampling. When sample counts are low, per-thread percentages can be inaccurate. Threads waiting on I/O, sleeping, parked, or blocked on locks are not sampled by the method sampler like running threads. Therefore:

- Use `jdk.ThreadCPULoad` to spot hot-thread trends.
- Use a CPU-time profile on Linux to inspect CPU-consuming call paths.
- Use OS process counters to verify total CPU time.
- Do not sum thread percentages across snapshots as if they were exact CPU seconds.

### 5.3. `jdk.ExecutionSample`: profiling Java code over wall-clock time

`jdk.ExecutionSample` samples stacks of threads executing Java code. It is useful on Windows, macOS, and Linux, though not equivalent to CPU-time profiling:

- Samples are emitted on wall-clock intervals rather than consumed CPU-time intervals.
- Threads running native code or waiting do not appear in this event.
- Method sample counts are statistical estimates of how often stacks were observed, not exact nanosecond measurements per method.

A method with many execution samples warrants inspection, but verify whether it truly burns CPU or merely sits on a call path with long wait durations. Use `jdk.SocketRead`, `jdk.SocketWrite`, `jdk.FileRead`, `jdk.FileWrite`, `jdk.JavaMonitorWait`, `jdk.ThreadPark`, and `jdk.ThreadSleep` to investigate time when threads are not running code.

### 5.4. Combining CPU-time samples and execution samples

On Linux, enable both events to compare the CPU-time profile with the elapsed-time profile:

```bash
java \
  -XX:StartFlightRecording=jdk.CPUTimeSample#enabled=true,jdk.CPUTimeSample#throttle=10ms,filename=combined.jfr,duration=90s \
  -jar app.jar
```

After the recording completes, run:

```bash
jfr view cpu-time-hot-methods combined.jfr
jfr print --events jdk.ExecutionSample,jdk.CPUTimeSample,jdk.CPUTimeSamplesLost combined.jfr
```

Example interpretations:

- Method prominent in both profiles: likely both frequently executed and significantly CPU-consuming.
- Method prominent in execution profile but sparse in CPU-time profile: may have a large wall-clock span with small actual CPU cost.
- Method prominent in CPU-time profile but unremarkable in execution profile: check native paths, sampling mechanics, recording interval, and workload differences.
- Neither profile shows hot methods yet throughput drops: check locks, I/O, GC, scheduler, container throttling, and dependencies.

This reads trends rather than converting two sample types into a single unit. Always retain recordings and workload metadata for cross-checking.

### 5.5. JFR does not automatically provide business throughput

JFR can record JVM events and application-emitted custom events, while HTTP/message/job throughput typically comes from application metrics or load generators. Record concurrently:

- Completed requests.
- Error and timeout counts.
- p50/p95/p99 latency.
- In-flight requests and queue depth.
- CPU time/process utilization.
- GC pause ratios, allocations, and lock waits.

If possible, include request counts and latency histograms from Micrometer/Prometheus or load testing tools. When comparing, ensure metric labels, time windows, and timezones align with JFR.

## 6. Correlating with operating system metrics

### 6.1. Linux: process and per-thread

Use `pidstat` to monitor process CPU per interval:

```bash
pidstat -u -p <PID> 1
```

You can use `top` to observe overall process and threads:

```bash
top -H -p <PID>
```

`pidstat`/`top` report how much CPU the process uses over time. This is process-level aggregate data and does not identify which Java methods consume CPU. JFR complements it with call stacks and per-method CPU distribution.

When running in a container, inspect cgroup CPU quota and throttling too. Under cgroup v2, `cpu.stat` provides `usage_usec`, `nr_throttled`, and `throttled_usec`. If `nr_throttled`/`throttled_usec` grows while throughput stalls, the container may be hitting quota even when the host has spare CPU.

### 6.2. Windows: process CPU time and Performance Monitor

On Windows, JEP 509 CPU-time events are unavailable. You can retrieve total process CPU time via PowerShell:

```powershell
$javaPid = 12345
$before = Get-Process -Id $javaPid

Start-Sleep -Seconds 60

$after = Get-Process -Id $javaPid
$cpuSeconds = $after.CPU - $before.CPU

"CPU seconds in interval: $cpuSeconds"
```

The `CPU` property is the cumulative total processor time of the process in seconds. Subtract two readings to obtain CPU seconds over the measurement interval. If the process restarts mid-measurement, start a new window with the new PID.

Performance Monitor can track counters such as `Process(*)\% Processor Time` and `Processor(_Total)\% Processor Time`. Select the exact process instance when multiple Java processes run. Task Manager works for quick checks; Performance Monitor is better suited for recording time-series data.

### 6.3. Do not confuse JVM CPU with host CPU

Consider an 8-core machine:

- The JVM consumes an average of 2 cores.
- A backup process consumes 5 cores.
- Other processes consume the remainder.

JFR may show `jvmUser` is not particularly high while `machineTotal` nears 100%. Looking solely at host-wide CPU could mislead the team into thinking the Java app is CPU-bound. OS process metrics identify which process consumes CPU; JFR identifies which call paths inside the JVM consume CPU.

Conversely, a Java process might show 700% CPU on an 8-core machine, corresponding to roughly 7 active cores. Check how each tool defines `%CPU` before comparing against `jvmUser` or container dashboards.

### 6.4. Process CPU time vs. method CPU-time samples

These two measurements answer different questions:

| Source | Question answered |
|---|---|
| OS process CPU time | How much total CPU time did the JVM consume? |
| JFR `jdk.CPULoad` | How did JVM user/system CPU and machine CPU change? |
| JFR `jdk.CPUTimeSample` | Which Java call paths were sampled according to CPU time? |
| JFR `jdk.ExecutionSample` | Which Java stacks appeared while threads were executing? |
| Application metrics | How many requests/jobs completed and what was the latency? |

Do not sum sample counts into process CPU seconds. Use OS counters for total CPU time, and JFR to analyze how that CPU time is distributed across code.

## 7. Measuring thread-level CPU time with `ThreadMXBean`

### 7.1. When should it be used?

`java.lang.management.ThreadMXBean` can measure cumulative CPU time of **platform threads**. This is helpful when measuring a controlled section of code, such as an internal benchmark or a specific worker thread.

Returned CPU time uses nanosecond units, though actual nanosecond-level accuracy is not guaranteed. Enabling CPU-time measurement may also incur overhead depending on the JVM.

### 7.2. Measuring CPU time of the current thread

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

public final class ThreadCpuMeasurement {

    public static void main(String[] args) {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        if (!bean.isCurrentThreadCpuTimeSupported()) {
            throw new UnsupportedOperationException(
                "JVM does not support current-thread CPU time measurement");
        }

        if (!bean.isThreadCpuTimeEnabled()) {
            bean.setThreadCpuTimeEnabled(true);
        }

        long cpuBefore = bean.getCurrentThreadCpuTime();
        long wallBefore = System.nanoTime();

        performWork();

        long wallNanos = System.nanoTime() - wallBefore;
        long cpuNanos = bean.getCurrentThreadCpuTime() - cpuBefore;

        System.out.printf("Wall time: %.3f ms%n", wallNanos / 1_000_000.0);
        System.out.printf("CPU time:  %.3f ms%n", cpuNanos / 1_000_000.0);
    }

    private static void performWork() {
        long value = 0;
        for (int i = 0; i < 20_000_000; i++) {
            value += (i * 31L) % 97;
        }
        if (value == Long.MIN_VALUE) {
            System.out.println(value);
        }
    }
}
```

In this example, wall time is elapsed time; CPU time counts only CPU consumed by the current thread. If the thread is preempted or waits, wall time continues advancing while CPU time does not advance correspondingly.

Enable thread CPU-time measurement once at startup or in benchmark environments. Do not toggle it around individual requests in production because toggling measurement can itself add overhead and distort measurements.

### 7.3. Limitations with worker pools and virtual threads

`getCurrentThreadCpuTime()` measures only the current thread. If the method spawns or delegates to worker threads, their CPU time is not automatically included in that reading. To measure total CPU for a multi-threaded task, collect OS process CPU time or measure the relevant platform threads over the same window.

In Java 25, `ThreadMXBean` manages platform threads and **does not support measuring virtual threads**. Do not use this API to determine CPU time per virtual thread. For applications using virtual threads, combine JFR/OS process metrics with throughput/latency measurements; inspect how the runtime attaches stacks and carrier threads in recordings.

### 7.4. Why `ThreadMXBean` does not replace JFR

| `ThreadMXBean` | JFR |
|---|---|
| Measures cumulative CPU time of platform threads | Records time-series events, stacks, and JVM state |
| Does not automatically provide a method call tree | Provides execution/CPU-time samples and stack traces |
| Useful for a controlled code block or specific thread | Useful for running applications and complex workloads |
| Does not track virtual threads in JDK 25 | Produces recordings analyzable alongside other JVM events |

Use `ThreadMXBean` for small-scope CPU-time measurements when needed. Use JFR to determine call paths, threads, and the broader context of real workloads.


## 8. Combining CPU with throughput and latency

### 8.1. Aligning the measurement window

To compute CPU time per request, collect two quantities over the exact same interval:

1. Delta in process CPU time between the start and end of the window.
2. Number of requests completed in that exact window.

```text
CPU seconds/request
  = (process CPU time at end - process CPU time at start)
    / completed requests in the interval
```

If the process restarts between readings, split into two windows. Do not use received requests instead of completed requests; queued or timed-out requests do not represent completed work.

Example:

| Metrics over 60 seconds | A | B |
|---|---:|---:|
| Process CPU time delta | 24 CPU-s | 30 CPU-s |
| Completed requests | 4,000 | 6,000 |
| CPU time/request | 6 ms | 5 ms |
| Throughput | 66.7 req/s | 100 req/s |
| p95 latency | 240 ms | 170 ms |

B consumes more total CPU time because it serves more requests, yet its CPU efficiency per request is better and latency drops as well. This is why CPU must be normalized by completed work.

### 8.2. Collecting a complete set of metrics

A minimal tracking table should cover:

| Group | Metrics | Source |
|---|---|---|
| Volume | Requests completed, jobs completed, errors | Application metrics / load generator |
| Latency | p50, p95, p99 | Application or load-test histograms |
| JVM CPU | `jvmUser`, `jvmSystem` | JFR `jdk.CPULoad` |
| Host CPU | Machine CPU, per-core CPU | JFR and OS |
| Process CPU | CPU time delta, CPU utilization | OS process counters |
| Method CPU | Hot methods, call tree, CPU-time samples | JFR/JMC |
| Thread | Thread CPU load, state, blocking | JFR |
| Container | CPU quota, throttled time | cgroup/container metrics |
| GC | GC pauses, allocation rate | JFR |

Not every system needs every metric on an always-on dashboard. During a benchmark or performance investigation, however, gather enough data so you never guess from a single CPU chart.

### 8.3. Identical load, identical conditions

Comparing two builds requires holding constant:

- Same JDK vendor/build, JVM flags, heap, GC, and container limits.
- Same machine or instance type, CPU quota, and allocated core count.
- Same dataset, payload, cache hit rate, and dependency state.
- Same concurrency, request mix, and warm-up duration.
- Same definitions of readiness, completed request, and latency.

If build B runs at twice the concurrency of build A, you cannot attribute the entire CPU difference to code changes. Save the load-test configuration and JVM command line alongside the recording.

### 8.4. Look beyond averages

A change might lower average CPU/request while increasing p99 latency because a subset of requests encounters locks or queueing. Conversely, higher throughput might raise CPU utilization while lowering p95.

Compare:

- Median and p95/p99 latency.
- Steady-state throughput.
- CPU seconds/request.
- Process CPU utilization and machine CPU.
- Queue depth, error rate, and throttling.

When running multiple trials, report the median across runs and the spread. A single run is easily skewed by JIT warmup, GC, background processes, or filesystem caches.

## 9. Identifying bottlenecks from combined signals

### 9.1. CPU-bound

Common symptoms:

- Process CPU time grows rapidly; JVM user CPU is high.
- Throughput fails to scale proportionally when adding concurrency.
- The CPU-time profile shows a few methods/call paths dominating samples.
- CPU seconds/request is high.
- The host or container is near its allocated CPU limit.

Investigation steps:

1. Open CPU-time hot methods/flame graph on Linux.
2. Find methods with high self CPU and the call paths leading to them.
3. Identify algorithms, loops, allocations, or native calls consuming CPU.
4. Optimize one high-share point.
5. Rerun the identical workload and compare CPU/request, throughput, and latency.

### 9.2. I/O-bound or waiting on dependencies

Symptoms:

- High wall-clock latency yet low CPU time/request.
- JFR `jdk.CPULoad` for the JVM is not high.
- JFR shows `jdk.SocketRead`, `jdk.SocketWrite`, `jdk.FileRead`, `jdk.FileWrite`, or thread parks/waits.
- Throughput is bounded by database, remote service, connection pool, or filesystem.

In this scenario, the CPU-time profile may show no clear hot methods. That does not mean there is no bottleneck; most time is spent waiting. Inspect I/O event durations, connection pools, queues, and dependency traces.

### 9.3. Lock contention or thread coordination

Symptoms:

- CPU is not necessarily high, yet throughput drops as concurrency rises.
- Multiple threads wait on the same monitor or synchronizer.
- JFR records `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`, `jdk.ThreadPark`.
- A shared critical section or lock prevents multiple workers from making progress.

Inspect stack traces of waiting threads and the lock-holding thread. If high CPU accompanies lock contention, spin loops or retries may also be occurring; separate CPU execution from lock waiting.

### 9.4. Host contention or CPU throttling

Symptoms:

- High `machineTotal` while JVM/process CPU is low.
- Other processes on the host occupy CPU.
- Container CPU throttled time increases.
- Container CPU utilization hits quota while the host still has idle cores.
- Latency rises even though the JVM CPU-time profile reveals no new hot method.

Check OS process lists, cgroup counters, CPU quotas, and noisy neighbors. Optimizing Java methods will not resolve a container hitting CPU limits or a host running competing workloads.

### 9.5. Allocation and garbage collection

CPU can be consumed by high allocation rates, GC, or JVM background work. Combine:

- CPU-time samples of application threads and JVM threads.
- `jdk.GarbageCollection`, `jdk.GCPhasePause`.
- `jdk.ObjectAllocationSample` or relevant allocation events.
- GC pause times, allocation rate, heap occupancy, and throughput.

If the CPU-time profile shows GC threads using substantial CPU, inspect allocation pressure and object structure before simply expanding the heap. Enlarging the heap can reduce GC frequency in some cases, yet it can also lengthen collections or mask a memory leak.

### 9.6. Native code and FFM

For applications calling native libraries, `jdk.ExecutionSample` may underrepresent CPU consumed inside native code. JEP 509 is designed so CPU-time profiles on Linux include CPU time in native paths and attribute it to the appropriate Java caller.

If a CPU-time profile flags a Java wrapper as hot, check whether that wrapper invokes a native library. On platforms without JEP 509, correlate process CPU with profilers/diagnostics suited to the native component.

## 10. Reading flame graphs and call trees properly

### 10.1. Width represents sample share

In a flame graph, a frame's width represents the share of samples attributed to that frame in the recording. In a CPU-time profile, width highlights call paths consuming more CPU time. It is not the method's wall-clock duration and not inherently exact nanoseconds.

A wide frame can represent:

- A method performing heavy computation itself.
- A method calling a very CPU-expensive child function.
- A Java wrapper calling into native code.
- Code appearing across many hot execution paths.

### 10.2. Self time and inclusive time

Distinguish:

- **Self time:** CPU attributed to the body of that method, excluding child methods.
- **Inclusive time:** CPU attributed to the method plus the entire call tree beneath it.

If a controller method has large inclusive time yet small self time, optimizing the controller may achieve little. Walk down the call tree to locate the child method actually consuming CPU.

### 10.3. Do not optimize a method just because its name is prominent

A method near the top of stacks may simply call into CPU-heavy code rather than doing the heavy work itself. Read the call tree from wide frames downward, check self time, and inspect source code.

Prioritize methods that:

- Account for a large share of CPU.
- Sit on critical request/job paths.
- Can be optimized without altering semantics.
- Reproduce across multiple recordings.

Avoid optimizing a method taking a tiny share before addressing larger bottlenecks. Speeding up a small fraction of total CPU yields only a small overall improvement.

### 10.4. Checking lost samples and bias

Before concluding from a CPU-time flame graph:

- Check `jdk.CPUTimeSamplesLost`.
- Check events with null stack traces or `failed`.
- Check the percentage of samples with `biased=true`.
- Use recordings long enough to obtain representative samples.
- Compare across multiple runs or load intervals.

If sample loss is high or recordings are too short, lower the throttle rate, extend recording duration, or drop unnecessary events. Every sampling adjustment must balance overhead and data quality.


## 11. Designing pre- and post-optimization measurements

### 11.1. Establishing a repeatable baseline

Before editing code, establish a baseline:

- Record commit/build ID and JDK vendor/build.
- Record JVM flags, heap, GC, and container CPU/memory limits.
- Save workload, dataset, concurrency, and request mix.
- Record throughput, p50/p95/p99, CPU seconds/request, and OS process CPU.
- Capture JFR recordings during the exact load window.

If the application autoscales, measure a fixed single instance first to isolate scaling effects. Only afterward verify in a multi-instance environment.

### 11.2. Choosing recording duration and sampling rate

Too short a recording may not capture enough samples for a representative profile. Choose a capture window long enough to traverse critical paths and multiple request/GC cycles. For CPU-time profiling, tune `throttle` to the required detail:

| Goal | Choice |
|---|---|
| Short, controlled investigation | Start with a 10–20 ms CPU-time interval |
| High-detail profile needed | Increase frequency gradually while watching overhead |
| Periodic monitoring | Choose a lower sample rate cap with a moderately long recording |
| Recording shows sample loss | Check `jdk.CPUTimeSamplesLost`, reduce sampler load, or adjust throttle |

Do not pick the highest frequency right away. More samples inflate file size, raise CPU overhead, and can trigger sample loss when the sampler falls behind.

### 11.3. Measuring JFR overhead

Oracle describes recordings using default `profile` settings as having under 2% overhead for most applications, though that is not a guarantee for every workload. CPU-time sampling, event settings, and frequencies alter cost.

Run measurements with and without recordings under identical conditions:

1. Run baseline workload with no JFR recording.
2. Rerun workload with default recording.
3. Rerun on Linux with the CPU-time event enabled.
4. Compare throughput, latency, and process CPU time.

If the recording significantly alters results, disable unnecessary events or reduce the throttle rate before using those numbers for optimization decisions.

### 11.4. Verifying improvement after changes

After optimizing:

- Use the exact same workload and host conditions.
- Capture recordings with the exact same configuration.
- Compare hot methods and call trees.
- Compare CPU seconds/request.
- Compare throughput and p95/p99.
- Check whether GC, locks, I/O, or throttling have become a new bottleneck.

A good change typically reduces CPU/request or improves throughput/latency within the same resource budget. If CPU time drops while latency rises, look for secondary effects such as queueing, locks, I/O, or concurrency changes.

## 12. Practical scenario: same wall-clock, different CPU time

Suppose two HTTP-processing workers:

- Worker A calls 10 endpoints, each taking roughly 10 ms.
- Worker B calls 1 endpoint, taking roughly 100 ms.

Both methods have wall-clock durations near 100 ms. Yet Worker A builds more requests, parses more responses, and runs more processing loops. Worker A's CPU time can be substantially higher than Worker B's, which spends most of its time waiting on the network.

This is the kind of case where a CPU-time profile prevents wrong conclusions:

| Observation | Worker A | Worker B |
|---|---|---|
| Wall-clock duration | ~100 ms | ~100 ms |
| Endpoint calls | 10 | 1 |
| Network wait | Many short waits | One long wait |
| CPU time | Likely higher | Likely lower |
| Optimization question | Reduce loop, serialize/parse, request-creation cost | Reduce dependency latency or optimize async flow |

In a JFR execution profile, both may show similar wall-clock spans. On Linux, `jdk.CPUTimeSample` helps the profile highlight the worker consuming more CPU. The CPU-time hot-methods view or flame graph can clarify which methods genuinely burn CPU, even when part of the work runs through native code.

The takeaway is **latency is not CPU time**. A method with a large duration is not necessarily where the most CPU is consumed.

## 13. Diagnosing mismatched metrics

| Symptom | Possible cause | How to check |
|---|---|---|
| Low JFR CPU yet high OS process CPU | Event disabled, recording lacks samples, native paths, or mismatched time windows | Inspect event settings, JFR metadata, OS counters, and timestamps |
| High `machineTotal` yet low JVM CPU | Another process or host contention | Inspect process list, per-core CPU, and host metrics |
| JFR shows hot method yet low CPU/request | Light workload, short recording, or unrepresentative samples | Extend duration, check throughput, and repeat |
| Throughput drops without CPU rising | I/O, locks, queues, dependencies, or CPU quota | Inspect socket/file events, monitor waits, queues, and cgroup throttling |
| CPU rises without throughput rising | CPU-bound bottleneck, retries, GC, or contention | Inspect CPU-time flame graph, GC events, and lock events |
| Large `jdk.CPUTimeSamplesLost` | Sampler dropped samples | Adjust throttle, duration, or recording load |
| `jdk.CPUTimeSample` missing | Not Linux, event disabled, or unsupported JDK/provider | Check OS, JDK build, and event metadata |
| Thread CPU load mismatches process CPU | `jdk.ThreadCPULoad` is sampling-based and can be imprecise | Cross-check with process counters and CPU-time profile |
| `ThreadMXBean` returns `-1` | CPU-time measurement disabled, thread terminated, or virtual thread | Verify support/enabled status and thread type |
| Process CPU above 100% | Tool counts per single core while process runs on multiple cores | Normalize by allocated cores/quota |
| Low CPU in container yet high latency | Container throttling or host scheduling | Check cgroup `cpu.stat`, quota, and host steal time |
| Flame graph centers on wrapper | CPU is spent in child methods or native paths | Expand call tree; compare CPU-time with execution profile |

### 13.1. Checking recording event metadata

Use `jfr metadata` to verify events are in the file and inspect fields:

```bash
jfr metadata --events jdk.CPUTimeSample,jdk.CPUTimeSamplesLost cpu-time.jfr
```

Use `jfr summary` to check event counts. If the file has no CPU-time events, do not interpret a CPU-time flame graph from that file.

### 13.2. Checking the command line of a running JVM

Run:

```bash
jcmd <pid> VM.command_line
jcmd <pid> JFR.check
jcmd <pid> JFR.check name=cpu-profile verbose=true
```

Verify command line, recording names, and event settings. Do not change JDK, JVM flags, heap, GC, and workload simultaneously while diagnosing a performance discrepancy.

## 14. Comprehensive lab exercise

### 14.1. Goal

Run a workload containing both CPU-bound and I/O-wait behavior, capture a JFR recording, correlate CPU time with throughput and OS metrics, and write an evidence-based conclusion.

### 14.2. Preparing two types of work

Create two execution paths:

- `cpu`: performs a computation loop whose result is used so the compiler cannot eliminate it.
- `wait`: waits for an interval simulating an I/O dependency.

Simple example:

```java
public final class CpuVsWait {

    static long cpuWork(int rounds) {
        long result = 1;
        for (int i = 1; i <= rounds; i++) {
            result = result * 31 + (i % 97);
        }
        return result;
    }

    static void waitWork(long millis) throws InterruptedException {
        Thread.sleep(millis);
    }

    public static void main(String[] args) throws Exception {
        for (int i = 0; i < 100; i++) {
            long cpuResult = cpuWork(2_000_000);
            if (cpuResult == Long.MIN_VALUE) {
                System.out.println(cpuResult);
            }
            waitWork(10);
        }
    }
}
```

`Thread.sleep` only simulates wait time and does not substitute for real network/database measurements. When applying to a service, use a load generator against real endpoints and record request completions.

### 14.3. Capturing the recording on Linux

```bash
java \
  -XX:StartFlightRecording:jdk.CPUTimeSample#enabled=true,jdk.CPUTimeSample#throttle=10ms,filename=cpu-vs-wait.jfr,duration=90s \
  CpuVsWait
```

Then:

```bash
jfr summary cpu-vs-wait.jfr
jfr view cpu-time-hot-methods cpu-vs-wait.jfr
jfr print --events jdk.CPUTimeSample,jdk.CPUTimeSamplesLost,jdk.ExecutionSample cpu-vs-wait.jfr
```

Simultaneously use `pidstat` or OS process counters to capture CPU utilization/CPU time over the same window.

### 14.4. Capturing the recording on Windows/macOS

Use standard JFR profiling:

```bash
java \
  -XX:StartFlightRecording=filename=execution-vs-wait.jfr,settings=profile,duration=90s \
  CpuVsWait
```

Analyze `jdk.ExecutionSample`, `jdk.CPULoad`, `jdk.ThreadCPULoad`, I/O, and thread-stalling events. Correlate with OS process CPU time.

### 14.5. Reporting results

Record:

| Metric | Measured value |
|---|---|
| JDK vendor/build and OS | Record actual |
| CPU cores/quota | Record actual |
| Recording duration | Record actual |
| Completed operations | Record actual |
| Throughput | Record actual |
| p50/p95/p99 latency | Record actual |
| Process CPU seconds | Record actual |
| CPU seconds/operation | Record actual |
| JFR hot methods | Record method/call path |
| Samples lost | Record from `jdk.CPUTimeSamplesLost` |
| Host CPU / throttling | Record from OS/container |

Do not put assumed numbers in the report. Distinguish direct OS measurements, JFR metrics, and calculated values. Explicitly note which recording used the Linux CPU-time sampler and which used execution sampling only.

### 14.6. Acceptance criteria

- Baseline and recordings are saved.
- Clearly states whether the CPU-time sampler was available on the OS used.
- Does not confuse wall-clock time with CPU time.
- Includes throughput and latency over the same interval.
- Includes OS process/host metrics.
- Identifies at least one hot call path or explains why no hot method appeared.
- Verifies sample loss and event settings.
- Conclusion states evidence, limitations, and next verification steps.

## 15. Official documentation and version scope

- [JEP 509 — JFR CPU-Time Profiling (Experimental)](https://openjdk.org/jeps/509): CPU-time sampling on Linux, `jdk.CPUTimeSample` event, `throttle`, sample loss, and experimental status.
- [JEP 518 — JFR Cooperative Sampling](https://openjdk.org/jeps/518): cooperative stack sampling mechanism used by JEP 509.
- [Oracle Java 25 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html): how to use `jdk.CPULoad`, `jdk.ThreadCPULoad`, execution sampling, I/O, and monitor events.
- [Oracle Java 25 — The `jcmd` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `JFR.start`, `JFR.check`, `JFR.dump`, `JFR.stop`.
- [Oracle Java 25 — The `jfr` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `jfr summary`, `jfr print`, `jfr view`, `jfr metadata`, and `jfr configure`.
- [Java SE 25 — `jdk.jfr` package](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html): event setting configuration and JFR API.
- [Java SE 25 — `ThreadMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html): CPU time of platform threads and virtual thread limitations.
- [Oracle JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html): confirms JFR CPU-Time Profiling is an experimental feature of JDK 25.

*Verification scope: 2026-11-27.* JEP 509 is included in Java 25, yet remains experimental and Linux-only. On other platforms, use execution sampling, JFR CPU-load events, OS process metrics, and throughput/latency. Do not use sample counts as exact CPU nanoseconds; correlate profiles with process CPU time and completed work.
