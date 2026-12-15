# Distinguishing Cumulative CPU, GC Latency, and Wall-Clock Time

When a Java service responds slowly, three numbers are frequently confused: CPU time, GC time, and wall-clock elapsed time. They measure three different dimensions:

- **Cumulative CPU time** measures how much time the CPU actually spent executing threads of a process or a specific thread.
- **GC pause time** measures how long the application was stopped for the garbage collector to perform stop-the-world phases.
- **Wall-clock elapsed time** measures the time elapsed from start to finish of an operation, such as a request.

These three measurements cannot be added together or substituted for one another. A request might take 500 ms of wall clock time, consume only 40 ms of CPU, and experience 20 ms of GC pauses; the remaining time could be spent waiting on network, database, locks, queues, or OS scheduling delays. In a multithreaded JVM, total CPU time can even exceed wall-clock elapsed time because multiple threads run simultaneously across multiple cores.

The APIs and tools in this lesson are stable capabilities available on JDK 26; they are not new preview/incubator APIs exclusive to JDK 26. The goal is to read measurements accurately and choose the right diagnostic tools.

## 1. Three Time Measurements Answer Three Different Questions

| Measurement | Question Answered | Common Units | Includes |
|---|---|---|---|
| Process/thread CPU time | How much execution time did the CPU spend? | ns, ms, CPU-seconds | Time threads actually ran on CPU |
| GC pause time | How long was the application stopped for GC? | ms, percentage of time | GC phases that stop application threads |
| Wall-clock elapsed | How long did the user have to wait? | ms, s | CPU, I/O, locks, queues, scheduler delays, GC pauses, and other waits |

For example, a request takes 400 ms from arrival to response. The thread handling the request consumes 55 ms of CPU. During the same window, the JVM has a GC cycle lasting 900 ms, yet total pauses in that cycle are only 18 ms. These three numbers do not contradict each other:

- The request took 400 ms of elapsed time.
- The request thread only executed on CPU for 55 ms; the rest could be waiting on I/O, locks, or the scheduler.
- GC stopped the application for a total of 18 ms in the relevant measurement window. Most of the 900 ms GC cycle could be concurrent work running while the application continued executing.

```mermaid
flowchart TD
    A["Request starts"] --> B["Wall-clock timer runs"]
    B --> C["Thread runs on CPU"]
    B --> D["Thread waits on I/O, lock, or queue"]
    B --> E["GC pause: application threads stop"]
    C --> F["Request ends"]
    D --> F
    E --> F
    F --> G["Read elapsed time, CPU time, and GC pause separately"]
```

Wall-clock time is time elapsing outside the process. CPU time increases only when a thread actually executes on CPU. A GC pause is the portion of the wall-clock window during which the application is stopped; it is not an equivalent amount of CPU time.

## 2. Cumulative CPU Time of Processes and Threads

CPU time is typically a cumulative counter starting from when the process or thread began being measured. To find CPU consumed in an interval, take the difference between two reads:

\[
\Delta CPU = CPU_{after} - CPU_{before}
\]

For example, a process's CPU time increases from 12.4 seconds to 15.1 seconds over a 2-second wall-clock interval. The process consumed 2.7 CPU-seconds in 2 real seconds. That corresponds to an average of 1.35 cores running continuously over that interval.

With multithreaded processes, total CPU time can grow faster than the wall-clock timer because multiple threads can run in parallel. CPU time is neither request duration nor instantaneous CPU percentage.

### Process CPU Time with OperatingSystemMXBean

The JDK provides the `com.sun.management.OperatingSystemMXBean` extension in the `jdk.management` module. `getProcessCpuTime()` returns the cumulative CPU time of the JVM process in nanoseconds; it returns `-1` if unsupported by the platform. `getProcessCpuLoad()` returns the recent CPU usage of the process in the range 0.0 to 1.0; a negative value means no measurement is available.

Applications using explicit modules must declare `requires jdk.management;` in `module-info.java` to access this extension. This is a JDK-specific management API; if portability across JVM implementations is required, check support at runtime.

```java
import java.lang.management.ManagementFactory;

static void measureProcessCpu(Runnable operation) {
    var os = ManagementFactory.getOperatingSystemMXBean();

    if (!(os instanceof com.sun.management.OperatingSystemMXBean bean)) {
        System.out.println("Process CPU time is not available");
        return;
    }

    long wallStart = System.nanoTime();
    long cpuStart = bean.getProcessCpuTime();

    operation.run();

    long cpuEnd = bean.getProcessCpuTime();
    long wallEnd = System.nanoTime();

    if (cpuStart < 0 || cpuEnd < 0 || wallEnd <= wallStart) {
        System.out.println("CPU measurement is unavailable");
        return;
    }

    long cpuDelta = cpuEnd - cpuStart;
    long wallDelta = wallEnd - wallStart;
    double coresUsed = (double) cpuDelta / wallDelta;
    double normalizedPercent =
            100.0 * coresUsed / os.getAvailableProcessors();

    System.out.printf(
            "elapsed=%.2f ms, process CPU=%.2f ms, cores=%.2f, normalized=%.1f%%%n",
            wallDelta / 1_000_000.0,
            cpuDelta / 1_000_000.0,
            coresUsed,
            normalizedPercent);
}
```

`coresUsed` is the average number of cores the process consumed in the measurement window. `normalizedPercent` normalizes against the processor count visible to the JVM. For instance, 1.5 cores in an environment with 4 processors equals roughly 37.5% of the total CPU capacity visible to the JVM. If you need to compare against a container's CPU quota, also inspect the actual quota of the deployment environment.

`getProcessCpuLoad()` is a recent measurement, not a cumulative counter. The observation window is implementation-defined, and the first call does not have a well-defined reference interval. A single call should not be interpreted as steady CPU load. `getCpuLoad()` describes CPU usage of the entire environment; `getProcessCpuLoad()` describes only the JVM process, including both application threads and internal JVM threads like GC and JIT.

### Thread CPU Time with ThreadMXBean

`java.lang.management.ThreadMXBean` can measure platform thread CPU time. `getCurrentThreadCpuTime()` returns the cumulative CPU time of the current platform thread; `getThreadCpuTime(threadId)` reads another platform thread if supported by the JVM. Values have nanosecond precision in representation but do not guarantee actual nanosecond accuracy.

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

static void measureCurrentPlatformThread(Runnable operation) {
    if (Thread.currentThread().isVirtual()) {
        System.out.println("ThreadMXBean does not measure virtual threads");
        return;
    }

    ThreadMXBean threads = ManagementFactory.getThreadMXBean();

    if (!threads.isCurrentThreadCpuTimeSupported()) {
        System.out.println("Current-thread CPU time is not supported");
        return;
    }

    if (!threads.isThreadCpuTimeEnabled()) {
        threads.setThreadCpuTimeEnabled(true);
    }

    long cpuStart = threads.getCurrentThreadCpuTime();
    long wallStart = System.nanoTime();

    operation.run();

    long wallEnd = System.nanoTime();
    long cpuEnd = threads.getCurrentThreadCpuTime();

    if (cpuStart < 0 || cpuEnd < 0) {
        System.out.println("Thread CPU time is unavailable");
        return;
    }

    System.out.printf(
            "thread elapsed=%.2f ms, thread CPU=%.2f ms%n",
            (wallEnd - wallStart) / 1_000_000.0,
            (cpuEnd - cpuStart) / 1_000_000.0);
}
```

There is an important limitation: `ThreadMXBean` does not measure virtual threads. If a request starts on a virtual thread, parks on I/O, and resumes on a carrier thread, thread CPU measurements from this API do not represent the full request work. For applications using virtual threads or asynchronous processing across multiple threads, measure elapsed time at request boundaries and use JFR to analyze CPU at the JVM level.

Enabling thread CPU-time measurement can incur overhead on some JVMs. Check `isThreadCpuTimeSupported()` and `isThreadCpuTimeEnabled()` before using it; do not enable it and sample densely on every request without measuring overhead first.

## 3. Wall-Clock Elapsed Time and Response Time

Wall-clock elapsed time is the time passing between two milestones of an operation. For an HTTP request, measure from when the server receives the request until the response completes or is sent, per your system's metric definition. For a synchronous code snippet, measure before and after the call.

Use `System.nanoTime()` to measure intervals:

```java
long start = System.nanoTime();
try {
    performOperation();
} finally {
    long elapsedNanos = System.nanoTime() - start;
    System.out.printf("elapsed=%.2f ms%n",
            elapsedNanos / 1_000_000.0);
}
```

`System.nanoTime()` is a high-resolution time source with an arbitrary origin. Its value is meaningful only when taking the difference between two calls in the same JVM. Do not use absolute `nanoTime()` values as timestamps or send them to another machine for comparison.

`System.currentTimeMillis()` and `Instant.now()` are suitable for recording timestamps in logs, audits, or timeline events. They represent points in time according to the system clock; the clock can be adjusted. Therefore, do not subtract `currentTimeMillis()` to measure precise durations or timeouts.

A request can pass through multiple threads, queues, and external service calls. In that case, measuring one thread's CPU time does not represent the entire request. Use distributed tracing or span metrics to measure end-to-end latency and individual wait segments; use CPU time/JFR to find where the process or JVM is consuming resources.

## 4. GC Cycle Duration Differs from GC Pause Time

A garbage collector can perform part of its work while application threads continue running. Therefore, the time from the start of a GC cycle to the end of the cycle does not equal the time the application is stopped.

| GC Measurement | Meaning | Used to Evaluate |
|---|---|---|
| GC cycle duration | Duration of an entire GC cycle, which may include concurrent phases | How long GC is active |
| GC pause duration | Duration of a stop-the-world phase halting application threads | Direct impact on latency |
| Sum of pauses | Total pause time in one GC or one measurement window | Fraction of time the application is stopped |
| Maximum/p99 pause | Largest pause or high percentile of pauses | Latency spike episodes |
| GC CPU consumption | CPU consumed by GC threads | Impact on throughput and CPU contention |

For example, a concurrent GC cycle lasts 2.8 seconds, yet the sum of pause phases is only 65 ms. You must not conclude the application was stopped for 2.8 seconds. If the measurement window is 10 seconds, the GC pause ratio in that window is:

\[
\text{GC pause ratio} =
\frac{65\text{ ms}}{10\,000\text{ ms}}\times100
=0.65\%
\]

However, a single 45 ms pause can still significantly impact a request with a 30 ms latency budget. Thus, inspect total pause, pause distribution, and timing correlation with request latency.

In Java Flight Recorder, the `jdk.GCPhasePause` event records pause phase durations. You can group events by `gcId` to compute total pause per GC, then calculate sum, average, maximum, and percentiles over the observation window. The `jdk.GarbageCollection` event describes a GC event/cycle; do not treat the entire cycle duration as pause duration.

## 5. Reading User, Sys, and Real in GC Logs

GC logs can provide CPU and elapsed time information for each pause. When using `gc+cpu=info`, the log may display:

```text
User=0.19s Sys=0.00s Real=0.01s
```

- `User`: CPU time executing code in user mode.
- `Sys`: CPU time executing code in kernel/OS mode.
- `Real`: real elapsed time of the pause interval.

`User + Sys` can exceed `Real` when GC runs in parallel on multiple cores. For example, 0.19 seconds of CPU time in 0.01 seconds of real time does not mean the pause lasted 190 ms; it can reflect multiple GC workers consuming CPU together over 10 ms.

If `Real` is much larger than `User + Sys`, the JVM may not have been given enough CPU during that interval or the environment experienced a stall. Check CPU contention, container quota, OS load, memory pressure, and I/O instead of just increasing heap or changing collectors.

Current unified logging can be enabled with:

```bash
java \
  -Xlog:gc*,gc+cpu=info,safepoint:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar application.jar
```

Unified Logging allows filtering by tag, log level, output, and rotation. The configuration above writes GC, GC CPU details, and safepoints to rotating files. More detailed log levels can increase I/O volume and log size; pick the level needed for the measurement environment.

## 6. Using JFR to View CPU, GC, and Wait Intervals

Java Flight Recorder (JFR) is an event recording and profiling framework built into HotSpot. Use JFR to correlate CPU load, thread activity, GC pauses, and events causing threads to wait.

Useful events:

| JFR Event | Content |
|---|---|
| `jdk.CPULoad` | CPU load of the JVM process and entire machine over time |
| `jdk.ThreadCPULoad` | CPU/method activity samples per thread |
| `jdk.GarbageCollection` | GC event/cycle information |
| `jdk.GCPhasePause` | GC phases that stop the application |
| `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait` | Monitor waits and synchronization contention |
| `jdk.ThreadPark`, `jdk.ThreadSleep` | Parked or sleeping threads |
| `jdk.SocketRead`, `jdk.SocketWrite` | Socket read/write durations |
| `jdk.FileRead`, `jdk.FileWrite` | File read/write durations |

On a running JVM, you can create a time-bounded recording with `jcmd`:

```bash
jcmd <pid> JFR.start name=performance settings=profile duration=120s filename=performance.jfr
```

After the recording completes, print the events to analyze:

```bash
jfr print --events jdk.CPULoad,jdk.ThreadCPULoad,jdk.GarbageCollection,jdk.GCPhasePause performance.jfr
```

Open `.jfr` files with JDK Mission Control (JMC) to inspect CPU, GC pauses, hot methods, threads, locks, and I/O along a timeline. JMC is distributed separately and is not part of a standard JDK installation; `jcmd`, `jfr`, and the JFR runtime are shipped with the JDK.

`jdk.ThreadCPULoad` is based on method sampling, not an exact CPU time counter for each thread. Threads waiting on I/O, sleeping, or waiting on locks are not sampled the same way as threads executing code. When sample counts are low, conclusions about hot methods or CPU-consuming threads can be unreliable. Use sampling to locate areas to investigate, then confirm with proper measurements and workloads.

Continuous JFR recordings with the `default` template have low overhead and are useful for post-incident investigation. The `profile` template collects more data, fitting time-bounded profiling runs but potentially creating higher overhead. Measure overhead in a production-like environment before long-term use. Do not enable Heap Statistics during routine latency measurements because that option can trigger old GCs at the beginning and end of the recording, altering the very metrics you are observing.

## 7. Reading Metric Patterns to Find Bottlenecks

| Observation | Possible Interpretation | Next Investigation Step |
|---|---|---|
| High wall latency, high process CPU | Possibly CPU-bound or GC/JIT competing for CPU | Inspect `jdk.CPULoad`, `jdk.ThreadCPULoad`, hot methods, and GC CPU |
| High wall latency, low process CPU | Threads may be waiting on I/O, locks, queues, or scheduler | Inspect socket/file events, monitor waits, parks, and trace spans |
| Long GC cycle, low total pause | Collector is doing substantial concurrent work | Inspect allocation rate, GC CPU, and throughput |
| Large GC pause coincides with request p99 spike | GC pause may be the direct cause | Correlate timestamps, `gcId`, `jdk.GCPhasePause`, and request traces |
| Low GC pause, high process CPU | Possible high allocation rate or concurrent GC consuming CPU | Inspect allocation events, GC worker CPU, and hot methods |
| Low process CPU, high machine CPU | Other processes are competing for machine resources | Inspect other processes and container/host resource limits |
| Stable average latency, rising p99 | Some requests hit pauses, lock/I/O waits, or long queues | Analyze histograms, traces, and events in the exact spike window |

Do not conclude GC is the cause merely because a long GC cycle appears near a slow request. Check whether a pause actually overlaps the slow request's window. With a concurrent collector, a cycle can run in the background while the request is slow due to a database or lock.

Similarly, low process CPU does not mean the application is healthy. A thread stuck waiting on a lock can cause request latency to spike while CPU sits nearly idle. Nor does high CPU automatically prove GC caused the slowdown; business logic, serialization, regex, crypto, or JIT may be using the CPU.

## 8. Process for Measuring and Comparing Before/After Optimization

To keep results comparable:

1. Define the exact measurement window, endpoint, workload, request count, and concurrency level.
2. Record wall-clock latency as a histogram: p50, p95, p99, and maximum; do not take only the mean.
3. Read process CPU time at the start and end of the window to compute CPU-seconds and average cores.
4. If thread analysis is needed, check `ThreadMXBean` support; remember this API measures only platform threads.
5. Capture a JFR recording to analyze CPU sampling, GC pauses, locks, parks, and I/O.
6. Capture GC unified logs with rotation to cross-check pauses, safepoints, and `User/Sys/Real`.
7. Align timestamps on the same timeline; attribute causality only with correlation and supporting evidence.
8. Change one factor at a time, re-run the same workload, and compare identical metrics.

When benchmarking, keep the same JDK build, GC, heap, container CPU/memory limits, data, and load. Separate startup/warm-up from steady state if the application has JIT warm-up. Do not compare CPU percentages from two environments with different core counts or quotas without normalizing.

## 9. Common Measurement Mistakes

- Using `System.currentTimeMillis()` to benchmark a short snippet; clock resolution and system clock adjustments can skew elapsed time.
- Reading `getProcessCpuTime()` once and calling it CPU load; it is a cumulative counter requiring the difference between two samples.
- Treating `getProcessCpuLoad()` as the entire machine's CPU load; it measures only the JVM process.
- Summing CPU time across multiple threads and comparing directly to request elapsed time as if they must match; threads can run in parallel and CPU time can exceed elapsed time.
- Using `ThreadMXBean` to determine CPU for virtual threads; this API does not measure virtual threads.
- Treating total GC cycle duration as GC pause; measure pause phases, such as `jdk.GCPhasePause`.
- Looking only at average GC pause; a maximum or p99 pause can cause latency spikes even when total pause is low.
- Enabling JFR Heap Statistics while measuring latency; triggered old GCs can distort results.
- Enabling detailed sampling/GC logs without measuring overhead; instrumentation itself can change CPU and I/O load.
- Concluding requests are slow due to GC just because two charts rise together; correlate timestamps and real pause intervals.

## 10. API and Tool Status on JDK 26

| API/Tool | Scope | Status |
|---|---|---|
| `System.nanoTime()` | Measure elapsed time within the same JVM | Official API |
| `System.currentTimeMillis()` / `Instant` | Timestamps and calendar points in time | Official API |
| `ThreadMXBean` | CPU time and state of platform threads | Official API; does not support virtual threads |
| `com.sun.management.OperatingSystemMXBean` | Process CPU time/load and OS info | Public JDK management extension; check runtime support |
| JFR / `jfr` / `jcmd` | Recording and analyzing runtime events | Official tools included in the JDK |
| JDK Mission Control | Visual recording analysis | Separately distributed tool |
| Unified Logging `-Xlog` | GC, safepoint, and JVM logs | Current HotSpot logging mechanism |

These measurements do not provide hard real-time guarantees. `Wall-clock elapsed` is merely elapsed time observed by the application; a JVM running on a general-purpose OS remains subject to the scheduler, CPU quotas, I/O, and other processes.

## 11. Key Takeaways

- CPU time is the CPU spent; wall-clock is the time the user waits; GC pause is the portion where the application is stopped due to GC.
- Take the difference between two CPU time samples to compute consumption over a window; process CPU time can exceed elapsed time when multiple cores run in parallel.
- Use `System.nanoTime()` for durations and timeouts; use `Instant`/`currentTimeMillis()` for timestamps.
- `ThreadMXBean` measures only platform threads; do not use it to measure CPU of virtual threads or requests spanning multiple threads.
- GC cycle duration can include concurrent work; use `jdk.GCPhasePause` and total pause to assess direct latency impact.
- In GC logs, `User + Sys` can exceed `Real` because GC runs in parallel; `Real` is the elapsed time of the pause interval.
- Use JFR to combine CPU load, thread sampling, GC pauses, locks, and I/O on the same timeline.
- Correlate p95/p99 request latency with pause events and wait events; do not conclude root cause from a single metric.
- The APIs and tools in this lesson are stable capabilities on JDK 26 and do not require preview flags.

## References

- [Java SE 26 API: System.nanoTime()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html#nanoTime())
- [Java SE 26 API: ThreadMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Java SE 26 API: com.sun.management.OperatingSystemMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.management/com/sun/management/OperatingSystemMXBean.html)
- [Java SE 26 Troubleshooting Guide: Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [Java SE 26 Troubleshooting Guide: Diagnostic Tools](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html)
- [Java SE 26 Garbage Collection Tuning Guide: G1 Unusual System or Real-Time Usage](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-garbage-collector-tuning.html)
- [Java SE 26 java command: Unified Logging and GC logging options](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
