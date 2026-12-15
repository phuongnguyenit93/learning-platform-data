# Distinguishing CPU Time, Wall-Clock Time, and Thread Wait States

## 1. Why must we distinguish these three types of time?

An endpoint taking 800 ms to respond does not mean the application used CPU for 800 ms. During that interval, the thread may have run on the CPU for only a small fraction of the time and spent the rest waiting on a database, socket, monitor lock, `park`, or the scheduler. If you look at response time alone, you can easily optimize code that does not actually consume CPU.

In Java 25, **JDK Flight Recorder (JFR)** provides multiple perspectives for investigating this issue. Notably, **JEP 509 — JFR CPU-Time Profiling** adds the `jdk.CPUTimeSample` event to sample stacks by CPU time on Linux. This feature remains marked **experimental** in JDK 25 and the JDK 26 migration documentation; it is not yet a portable mechanism across all operating systems. [JEP 509](https://openjdk.org/jeps/509) · [JDK 25 Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) · [JDK 26 Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/jdk-migration-guide.html)

This lesson belongs to the **CPU-time profiling** chapter of the **JAVA_VERSION_JAVA25** module, under the topic **"Distinguishing CPU time, wall-clock time, and thread wait states"**. The goal is to choose the right tool and event for each question, avoiding treating all elapsed time as CPU time or treating the difference between the two numbers as exact wait time.

### After this lesson, you will be able to

1. Distinguish elapsed/wall-clock time from the CPU time of a thread.
2. Understand that the time a thread is not running on CPU may include waiting for I/O, locks, sleep, park, and waiting to be scheduled onto a CPU.
3. Use `ThreadMXBean` to measure cumulative CPU time of a platform thread when supported by the JVM.
4. Use JFR `jdk.CPUTimeSample` on Linux to locate CPU-consuming methods, including when stacks contain native frames.
5. Use JFR duration events to identify monitor contention, park, sleep, and I/O waits.
6. Read sampling results as statistical estimates rather than interpreting them as exact per-method execution times.
7. Design a profiling workflow that controls overhead and checks for lost samples.

## 2. Three concepts to separate

### 2.1. Real time — elapsed time / wall-clock time

This is the time elapsed between two observation points. For example, if a request starts at 10:00:00.000 and ends at 10:00:00.800, the elapsed time is 800 ms.

This time includes everything that happens during that interval: CPU execution time, I/O wait, lock wait, sleep/park, waiting to be scheduled on a CPU, and JVM/OS-related pauses.

When measuring duration in code, use `System.nanoTime()` because it is a monotonic clock suitable for measuring elapsed intervals. Do not use `System.currentTimeMillis()` to compute durations because the wall clock can be adjusted.

### 2.2. CPU time — time the thread actually runs on the CPU

CPU time is the amount of CPU execution time attributed to a thread. On platforms that distinguish user mode and system mode:

- **User CPU time:** CPU running application code in user mode.
- **System CPU time:** CPU running kernel/system-mode work attributed to the thread.
- **Total thread CPU time:** sum of user and system CPU time.

CPU time does not advance when a thread is sleeping, parked, waiting on a monitor, waiting on a socket, or not scheduled onto a CPU. A thread can take 1 second elapsed while consuming only 15 ms of CPU.

### 2.3. Wait time — waiting / blocked time

This is the portion of elapsed time during which a thread makes no application progress because it is waiting for some condition. Common causes include:

- **Monitor contention:** waiting to acquire an intrinsic lock.
- **Object wait:** calling `Object.wait()` and waiting for notification/timeout.
- **Park:** waiting via `LockSupport.park()` or synchronizers built on park.
- **Sleep:** voluntarily yielding the CPU for a duration.
- **I/O:** waiting to read/write a file or socket.
- **Scheduler delay:** the thread is runnable but has not yet been granted CPU time.

These states are not identical. For example, `Thread.State.RUNNABLE` does not guarantee a thread is running on a CPU at the exact instant of observation; it may be waiting for the scheduler to allocate CPU time or performing a native operation.

### Comparison table

| Quantity | What does it measure? | Includes I/O/lock waits? | Typical tools |
| --- | --- | --- | --- |
| Elapsed/wall time | Time elapsed | Yes | `System.nanoTime()`, request timer |
| Thread CPU time | CPU execution for a thread | No | `ThreadMXBean` |
| CPU-time samples | Stacks sampled by CPU time consumed | Does not sample when thread is not running on CPU | JFR `jdk.CPUTimeSample` |
| Wall-clock execution samples | Thread stacks at wall-clock sampling points | Waiting threads are generally not sampled as running code | JFR `jdk.ExecutionSample` |
| Wait/block duration events | Duration of specific wait operations | Yes, depending on event type | JFR monitor, park, sleep, socket/file events |

**Do not equate elapsed time minus CPU time with exact wait time.** The difference can also include scheduler delay, GC/safepoint pauses, unattributed native work, or states for which the recording did not capture events.

## 3. Relationship between CPU time and elapsed time

For a single platform thread measured over the same interval:

\[
CPU\ share(\%) = \frac{\Delta CPU\ time}{\Delta elapsed\ time} \times 100
\]

For example:

- An operation takes 200 ms elapsed and consumes 180 ms CPU: the thread uses CPU nearly continuously during that interval.
- An operation takes 200 ms elapsed but consumes 20 ms CPU: for most of the time the thread was not running on CPU; investigate wait events, the scheduler, and external components.

For a single thread, this ratio usually falls within 0–100% (measurement error and sampling behavior can affect results). With **multiple threads running in parallel**, total CPU time can exceed elapsed time: two threads each using 100 ms of CPU over a 100 ms elapsed window produce 200 ms of CPU time in total.

### Example: same response time, different CPU consumption

| Request | Elapsed time | Summed CPU time across threads | Interpretation |
| --- | ---: | ---: | --- |
| A | 500 ms | 450 ms | Likely CPU-bound |
| B | 500 ms | 35 ms | Leaning toward I/O/lock/park or scheduler wait |
| C | 500 ms | 700 ms | Multiple threads executing in parallel; total CPU exceeds elapsed |

These numbers are illustrative only. For requests executing asynchronously across multiple executors, clearly identify the relevant set of threads and correlation ID; you cannot inspect only the initial HTTP thread's CPU time and conclude the request's entire CPU cost.

## 4. Choosing the tool for the question

| Question | Start with |
| --- | --- |
| How long did the request/operation take end-to-end? | Metrics/tracing or an elapsed timer |
| How much CPU did a platform thread consume? | `ThreadMXBean` |
| Which methods consume the most CPU on Linux, including native code? | JFR `jdk.CPUTimeSample` (JEP 509, experimental) |
| Which stacks are observed most often when Java code runs across platforms? | JFR `jdk.ExecutionSample` |
| How are the JVM and the whole machine using CPU? | JFR `jdk.CPULoad` |
| How long did threads wait on monitor/park/sleep/socket/file? | Corresponding JFR duration events |
| Does a method have high elapsed duration without using much CPU? | JFR `jdk.MethodTiming` (JEP 520) combined with wait events |

No single metric answers everything. A sound investigation establishes elapsed time first, then examines CPU consumption and wait events to account for the remaining time.

## 5. Measuring cumulative CPU time with ThreadMXBean

`java.lang.management.ThreadMXBean` provides CPU time for **platform threads** if supported by the JVM and OS. You can obtain the bean via `ManagementFactory.getThreadMXBean()`.

### Example measuring CPU time of the current thread

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

public class ThreadCpuMeasurement {

    private static volatile long sink;

    public static void main(String[] args) {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        if (!bean.isCurrentThreadCpuTimeSupported()) {
            System.out.println("Current-thread CPU time is not supported");
            return;
        }

        if (!bean.isThreadCpuTimeEnabled()) {
            bean.setThreadCpuTimeEnabled(true);
        }

        long wallStart = System.nanoTime();
        long cpuStart = bean.getCurrentThreadCpuTime();

        doCpuWork();

        long cpuEnd = bean.getCurrentThreadCpuTime();
        long wallEnd = System.nanoTime();

        if (cpuStart < 0 || cpuEnd < 0) {
            System.out.println("CPU time is unavailable");
            return;
        }

        long wallNanos = wallEnd - wallStart;
        long cpuNanos = cpuEnd - cpuStart;

        double cpuShare = 100.0 * cpuNanos / wallNanos;

        System.out.printf("Elapsed: %.3f ms%n", wallNanos / 1_000_000.0);
        System.out.printf("CPU: %.3f ms%n", cpuNanos / 1_000_000.0);
        System.out.printf("CPU share: %.1f%%%n", cpuShare);
    }

    private static void doCpuWork() {
        long value = 0;
        for (long i = 0; i < 50_000_000L; i++) {
            value += (i * 31) % 97;
        }
        sink = value;
    }
}
~~~

This example uses a CPU-bound loop to demonstrate reading the delta of two counters. Concrete numbers depend on CPU, JVM, JIT warm-up, and machine load; do not treat a single run as a benchmark.

### What must be checked

- `isCurrentThreadCpuTimeSupported()` confirms CPU-time measurement support for the current platform thread.
- `isThreadCpuTimeSupported()` checks CPU-time measurement support for platform threads.
- `isThreadCpuTimeEnabled()` indicates whether measurement is enabled.
- `setThreadCpuTimeEnabled(true)` can enable measurement if the JVM supports it; this may carry overhead depending on the implementation.
- `getCurrentThreadCpuTime()` returns the cumulative CPU time of the current platform thread, in nanoseconds.
- The return value can be `-1` if measurement is unavailable, disabled, or the thread is ineligible.

The API guarantees nanosecond precision in its units, not nanosecond accuracy in reality. Do not interpret this value as an absolute-resolution clock.

### Measuring another thread

You can use `getThreadCpuTime(threadId)` for a live platform thread. Thread IDs can be reused after a thread terminates; only compare measurements within the appropriate thread lifecycle. If the thread has terminated, does not exist, is a virtual thread, or CPU time is disabled, the result may be `-1`.

**Important limitation:** Java 25 `ThreadMXBean` does not support monitoring CPU time for virtual threads. If requests are processed across virtual threads or multiple carriers/executors, use JFR and per-request telemetry to understand overall cost; do not treat the initial HTTP thread's CPU time as the request's total CPU time.

## 6. JFR wall-clock profiling vs. CPU-time profiling

JFR provides several sampling events. Two events are easily confused:

| Event | Sampling method | Strengths | Limitations |
| --- | --- | --- | --- |
| `jdk.ExecutionSample` | Elapsed/wall-clock sampling intervals | Works across multiple platforms; observes running Java stacks | May miss short methods or infrequently sampled threads; focuses on Java execution |
| `jdk.CPUTimeSample` | By CPU time consumed by the thread | Linux-only; samples by CPU time and can capture stacks even when threads run native code | Experimental; must be enabled explicitly; does not measure wait time; still sampling |

JEP 509 JFR CPU-time sampling uses the Linux CPU timer mechanism to sample based on CPU time rather than solely on wall-clock intervals. It can capture stacks when threads execute Java code or native code. This is advantageous when an application spends significant time in native libraries, JNI, or FFM.

**Sampling is still statistical.** A profile shows which methods/call paths receive many CPU samples, not an exact nanosecond counter for each method invocation. Quality depends on recording duration, sampling throttle, stack-walking capability, and lost samples.

## 7. JEP 509 in Java 25: CPU-time profiling on Linux

JEP 509 adds the `jdk.CPUTimeSample` event. In Java 25:

- The feature is **experimental** and applies only on Linux.
- The event is disabled by default; it must be explicitly enabled in the JFR recording.
- You do not need `-XX:+UnlockExperimentalVMOptions` solely to enable this event.
- The `throttle` parameter can be a CPU-time period (e.g., `10ms`) or an event emission rate limit (e.g., `500/s`).
- Events can report failed samples or safepoint bias; sample statistics must be checked.
- The `jdk.CPUTimeSamplesLost` event records the number of lost samples.

The JDK 26 Migration Guide still lists JFR CPU-time profiling as experimental. Therefore, treat it as a diagnostic capability for controlled use on Linux, not a portable API or a finalized Java SE API stability commitment.

### Enabling CPU-time sampling at startup

~~~bash
java -XX:StartFlightRecording:filename=cpu-time.jfr,settings=profile,jdk.CPUTimeSample#enabled=true,jdk.CPUTimeSample#throttle=500/s -jar app.jar
~~~

`500/s` is a sample emission rate limit suitable for starting an experiment; it is not the optimal value for every application. You can set a CPU-time period such as `10ms` if you need per-thread CPU-time configuration:

~~~bash
java -XX:StartFlightRecording:filename=cpu-time.jfr,settings=profile,jdk.CPUTimeSample#enabled=true,jdk.CPUTimeSample#throttle=10ms -jar app.jar
~~~

With many threads or CPU-heavy workloads, high sample rates increase event volume, stack-walking cost, and sample-loss risk. Start at a moderate rate, measure overhead, and increase gradually if the profile lacks detail.

### Viewing hot methods and sample statistics

~~~bash
jfr view cpu-time-hot-methods cpu-time.jfr
jfr view cpu-time-statistics cpu-time.jfr
~~~

You can inspect raw events:

~~~bash
jfr print --events jdk.CPUTimeSample,jdk.CPUTimeSamplesLost cpu-time.jfr
~~~

When analyzing, pay attention to:

- **Successful samples:** number of stacks captured successfully.
- **Failed samples:** samples that failed to obtain a stack trace.
- **Biased samples:** stacks that may reflect a safepoint location rather than the exact timer request point.
- **Lost samples:** samples lost due to queue/buffer limits or write pressure.

If failed, biased, or lost sample rates are high, the profile may not adequately represent the workload. Lower the sampling rate, extend the recording, or investigate system conditions before drawing code-optimization conclusions.

## 8. JVM CPU load vs. machine CPU load

The JFR `jdk.CPULoad` event distinguishes the JVM process's CPU from overall machine CPU usage. The event has key fields:

- `jvmUser`: JVM user-mode CPU.
- `jvmSystem`: JVM system-mode CPU.
- `machineTotal`: overall machine CPU.

Common scenarios:

| JVM CPU | Machine CPU | Investigation direction |
| --- | --- | --- |
| High | High | JVM may be consuming heavy CPU; inspect CPU-time profile |
| Low | High | Another process or workload on the host may be using CPU |
| Low | Low | Bottleneck may lie in I/O, locks, dependencies, or low input load |
| Bursty high | Varies in bursts | Correlate workload, GC, thread activity, and request bursts |

Do not infer CPU-boundedness solely from high machine CPU. Isolate the JVM process from other processes and check container CPU throttling if running in a container.

## 9. JFR duration events for finding wait states

CPU-time samples only appear when a thread consumes CPU. A thread waiting on a database or lock may produce negligible CPU samples even though the request takes a long time.

The following events help identify several causes of waiting:

| Event | What is recorded | Investigation question |
| --- | --- | --- |
| `jdk.JavaMonitorEnter` | Waiting to acquire an intrinsic monitor | Is there lock contention or an overly long critical section? |
| `jdk.JavaMonitorWait` | Waiting from `Object.wait()` | What notification/condition is the thread waiting for? |
| `jdk.ThreadPark` | Thread parked | Is an executor, synchronizer, or semaphore making threads wait? |
| `jdk.ThreadSleep` | Thread sleeping | Is there an unnecessary delay/polling? |
| `jdk.SocketRead` / `jdk.SocketWrite` | Socket operation duration | Is the network or remote service slow? |
| `jdk.FileRead` / `jdk.FileWrite` | File operation duration | Is storage or file access the bottleneck? |

JFR events have thresholds and throttles. If the threshold is too high, short waits may not appear in the recording. If you lower thresholds or disable throttling, event count and overhead can rise sharply. Tune them for a short diagnostic recording rather than leaving every event at high detail continuously.

### Specific note for JDK 25

In JDK 25, the defaults for `jdk.SocketRead`, `jdk.SocketWrite`, `jdk.FileRead`, and `jdk.FileWrite` were adjusted: a 1 ms threshold and a 100 events/second rate limit in the default configuration. Other Java Application duration events typically have higher default thresholds, such as 20 ms. Inspect the `.jfc` file in use and the actual settings rather than assuming all events share the same threshold.
This threshold/rate-limit change is documented in the [Consolidated JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html) (JDK-8351594).

## 10. Distinguishing method elapsed time from method CPU time

JDK 25 also introduces JEP 520 — JFR Method Timing & Tracing, providing `jdk.MethodTiming` and `jdk.MethodTrace` events via bytecode instrumentation.

This is a complementary tool, not a replacement for CPU-time sampling:

- `jdk.MethodTiming` measures **method elapsed time from entry to exit**, including any delays/waits occurring inside the method call.
- `jdk.MethodTrace` records individual invocations and trace details as configured.
- `jdk.CPUTimeSample` samples stacks based on CPU time consumed by the thread.

For example, a method calling a database takes 400 ms elapsed but only 8 ms CPU. `MethodTiming` can show the method took around 400 ms; the CPU-time profile will not attribute all 400 ms to CPU work. Use wait/I/O events to explain the remaining time.

JEP 520 is useful when investigating specific methods, but per-invocation instrumentation can impose substantial overhead if applied too broadly. Start with sampling to find suspicious areas, then enable method timing/tracing only for a small set of methods.

## 11. JFR recording workflow for investigating CPU and waits

You can start a recording at startup:

~~~bash
java -XX:StartFlightRecording:filename=performance.jfr,settings=profile,duration=120s -jar app.jar
~~~

Or attach to a running process:

~~~bash
jcmd <pid> JFR.start name=performance settings=profile duration=120s filename=performance.jfr
~~~

After the recording completes, inspect the summary and relevant events:

~~~bash
jfr summary performance.jfr
jfr print --events jdk.CPULoad,jdk.ExecutionSample,jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark,jdk.ThreadSleep,jdk.SocketRead,jdk.SocketWrite,jdk.FileRead,jdk.FileWrite performance.jfr
~~~

If you are on Linux and need CPU-time sampling, create a recording with `jdk.CPUTimeSample#enabled=true` as shown in section 7. Do not enable every event and an extremely high sampling rate all at once at the start; expand based on the hypothesis being tested.

### Creating a custom configuration for wait events

You can create a JFC file based on an existing profile and adjust thresholds for specific events you want to inspect closely:

~~~bash
jfr configure --input profile.jfc --output wait-investigation.jfc jdk.JavaMonitorEnter#threshold=5ms jdk.JavaMonitorWait#threshold=5ms jdk.ThreadPark#threshold=5ms
~~~

Then:

~~~bash
java -XX:StartFlightRecording:settings=wait-investigation.jfc,filename=wait.jfr,duration=60s -jar app.jar
~~~

Lower thresholds can capture shorter waits but also increase event volume and overhead. Use short recordings with a representative workload and compare against a non-profiling baseline if you need to assess instrumentation impact.

## 12. Interpreting common result patterns

### Case A — CPU-bound

- High elapsed time.
- High CPU time.
- CPU-time samples concentrated in a few methods/call paths.
- Wait events do not account for most of the time.

Action: inspect hot methods, allocations, algorithms, loops, serialization, regex, or native code. Use controlled benchmarks to verify improvement after optimization.

### Case B — I/O-bound

- High elapsed time.
- Low CPU time.
- Significant `SocketRead`/`SocketWrite` or `FileRead`/`FileWrite` durations.
- CPU-time profile does not show many samples in waiting code.

Action: measure dependency latency, connection pools, network, batching, timeouts, retries, and backpressure. Optimizing CPU loops may yield little improvement.

### Case C — Lock contention

- Request elapsed time rises as concurrency increases.
- CPU time on waiting threads does not rise correspondingly.
- Prolonged `JavaMonitorEnter` or `JavaMonitorWait` durations appear.
- Stack traces show multiple threads waiting on the same lock.

Action: shorten critical sections, reduce shared mutable state, avoid holding locks during I/O, and consider alternative synchronization structures.

### Case D — Park or sleep

- Threads show long elapsed time with few CPU samples.
- `ThreadPark` or `ThreadSleep` appears in the recording.

Action: inspect executor queues, semaphores, rate limiters, polling intervals, and wakeup conditions. Parking is not inherently a bug; it can be expected waiting behavior by design.

### Case E — Low JVM CPU, high host CPU

- `jdk.CPULoad` shows low JVM CPU while machine total is high.
- Other processes or containers on the node may be competing for CPU.

Action: inspect OS process lists, cgroup/container throttling, CPU quotas, and co-tenancy levels. Do not optimize Java code before confirming which process consumes the CPU.

## 13. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "A request taking 1 second means it used 1 second of CPU." | Elapsed time can include substantial wait time. |
| "Elapsed minus CPU is I/O time." | The difference also includes scheduler delay, locks, parks, GC/safepoints, and intervals where no events were recorded. |
| "A thread in RUNNABLE state is running on a CPU." | RUNNABLE does not guarantee the scheduler has allocated CPU at the exact observation instant. |
| "A JFR CPU-time profile gives exact per-method times." | It is sampling; statistical results depend on sample count and sample loss. |
| "`jdk.ExecutionSample` and `jdk.CPUTimeSample` are the same." | One samples on wall-clock intervals; the other samples by CPU time on Linux. |
| "CPU-time profiling works on every OS." | JEP 509 in JDK 25 is Linux-only and experimental. |
| "`ThreadMXBean` measures virtual-thread CPU time." | Java 25 `ThreadMXBean` supports platform threads, not virtual threads. |
| "No wait events means no waiting occurred." | Thresholds, throttles, and event types can prevent wait intervals from being recorded. |
| "`MethodTiming` is CPU time." | `MethodTiming` reflects method elapsed duration, including delays/waits. |
| "Increasing the sample rate always makes the profile better." | Higher sample rates increase overhead, event volume, and sample-loss risk. |

## 14. Notes when applications use virtual threads

Java 25 supports virtual threads as part of modern Java, but not every CPU measurement tool maps directly to a virtual thread.

- `ThreadMXBean` does not provide CPU time for virtual threads.
- When a virtual thread parks, it can yield its carrier thread; the carrier's CPU time does not equal the CPU time of one specific request.
- JFR wait events and thread identity help observe park/wait phases, but must be correlated with trace/correlation IDs to follow a request across multiple threads.
- For workloads using many virtual threads, do not sum a carrier's CPU time and attribute it to a specific virtual thread without proper correlation data.
- JEP 509 CPU-time sampling must be evaluated on the exact Linux/JDK build; do not assume all virtual-thread CPU usage is accurately attributed per task/request.

If per-request CPU cost is needed, combine JVM-level CPU profiling with application-level tracing/metrics and proper context propagation. A CPU profile answers "which code is the CPU executing"; a trace answers "which components did a request traverse and how long did each take."

## 15. Overhead, reliability, and data safety

Default JFR profiling recordings usually have low overhead, though actual overhead depends on workload and configuration. CPU-time sampling can generate many events on multi-core machines or high-thread-count applications; method tracing, stack traces, and low thresholds can also raise overhead.

Best practices:

1. Start with short recordings using profile settings.
2. Only enable `jdk.CPUTimeSample` when running on Linux and needing a CPU-time profile.
3. Choose a moderate throttle, then adjust based on profile quality.
4. Monitor event loss, failed/biased samples, and recording file size.
5. Lower wait-event thresholds only when you need to capture short intervals.
6. Do not enable method tracing on hundreds of hot methods without measuring overhead.
7. Do not enable heap statistics when investigating only CPU/waits; it can trigger extra old GCs and skew latency measurements.
8. Protect `.jfr` files because recordings may contain class names, method names, thread names, socket/file paths, system properties, and stack traces.

When sharing recordings, use `jfr scrub` to filter sensitive events/threads as required. Do not assume a JFR file is safe to publish just because it contains no source code.

## 16. Lab exercise: same elapsed time, different CPU time

### Scenario

You have a service with three simulated operations:

- A CPU-bound computation operation.
- A sleep operation using `Thread.sleep`.
- An operation waiting on a monitor while another thread holds the lock.

All three may take a few hundred milliseconds elapsed, yet their CPU times and JFR wait events differ.

### Tasks

1. Create a CPU-bound task with a computation loop and consume the result so the compiler does not eliminate the work.
2. Create a task that sleeps for a fixed duration.
3. Create two platform threads contending on the same monitor; hold the lock in the first thread and let the second wait.
4. Use `ThreadMXBean` to measure the current platform thread's CPU time in a synchronous block of code.
5. Record a JFR profile for 60–120 seconds under a repeating workload.
6. On Linux/JDK 25, enable `jdk.CPUTimeSample` with an initial throttle of `500/s`.
7. Inspect `cpu-time-hot-methods` and match the hot method to the CPU-bound task.
8. Inspect `JavaMonitorEnter`, `ThreadSleep`, and `ThreadPark` to identify wait states.
9. Compare elapsed duration with CPU time; explain why the difference does not automatically equal I/O wait time.
10. Check lost/failed/biased sample events before trusting the profile.

### Self-assessment questions

1. Which CPU modes are included in a platform thread's CPU time?
2. Why can a request take 500 ms elapsed yet use only 20 ms of CPU?
3. Why is `System.nanoTime()` more suitable for measuring duration than `currentTimeMillis()`?
4. What does `ThreadMXBean.getThreadCpuTime` return and when can it return `-1`?
5. Why does `ThreadMXBean` not measure CPU time for virtual threads?
6. How does `jdk.ExecutionSample` differ from `jdk.CPUTimeSample` in sampling mechanism?
7. Which platform is JEP 509 restricted to, and what is its status in JDK 25?
8. What does `throttle=500/s` do?
9. Why must you check `jdk.CPUTimeSamplesLost`?
10. When should you inspect `JavaMonitorEnter` instead of hot methods?
11. Why is `jdk.MethodTiming` not a CPU-time measurement?
12. Why must you not conclude that elapsed minus CPU equals exact I/O wait time?

## 17. Checklist for investigating CPU and wait states

- [ ] Identified whether the metric to explain is elapsed time, CPU time, throughput, or latency.
- [ ] Used a monotonic clock to measure durations.
- [ ] Checked `ThreadMXBean` CPU-time measurement support and enabled status.
- [ ] Identified whether the measured thread is a platform thread or a virtual thread.
- [ ] Captured a JFR recording under a representative workload.
- [ ] Distinguished `ExecutionSample` from `CPUTimeSample`.
- [ ] If using JEP 509, confirmed running on Linux and accepted its experimental status.
- [ ] Selected a throttle and evaluated overhead.
- [ ] Checked sample failures, bias, and lost-sample events.
- [ ] Checked `CPULoad` to distinguish JVM CPU from machine-wide CPU.
- [ ] Inspected monitor, park, sleep, and I/O duration events.
- [ ] Checked the actual thresholds/throttles of the JFR recording.
- [ ] Did not treat elapsed minus CPU as exact wait time.
- [ ] Did not confuse `MethodTiming` wall-clock duration with CPU time.
- [ ] Protected the recording before sharing.

**Completion criteria:** the learner can explain whether a slow request is CPU-bound or wait-bound by correlating elapsed time, CPU time, and JFR wait events. The learner knows how to use JEP 509 within Java 25's Linux/experimental scope, verify sampling quality, and avoid misinterpreting method times or the CPU–wall time difference.

## 18. Official documentation and references

- [JEP 509 — JFR CPU-Time Profiling (Experimental)](https://openjdk.org/jeps/509): CPU-time sampling on Linux, the `jdk.CPUTimeSample` event, and experimental limitations.
- [Oracle JDK 25 — Significant Changes: Monitoring](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): status and scope of JFR CPU-Time Profiling, Cooperative Sampling, and Method Timing & Tracing.
- [Java SE 25 — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html): CPU time for platform threads, support queries, enable/disable, and virtual thread limitations.
- [Oracle JDK 25 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html): CPU load, monitor wait, thread sleep/park, socket, and file I/O events.
- [Java SE 25 — JFR Package](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/package-summary.html): event configuration, threshold, period, throttle, and recording settings.
- [The jfr Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html): `jfr print`, `jfr view`, `jfr configure`, `jfr summary`.
- [JEP 518 — JFR Cooperative Sampling](https://openjdk.org/jeps/518): improving stack sampling stability and reducing safepoint bias.
- [JEP 520 — JFR Method Timing & Tracing](https://openjdk.org/jeps/520): method timing and tracing via bytecode instrumentation, complementary to CPU sampling.
- [Inside Java — What's New for JFR in JDK 25](https://inside.java/2025/06/03/new-jfr-jdk25/): JDK 25 guide on CPU-time sampling, method timing/tracing, and new events.
- [JDK 26 Migration Guide](https://docs.oracle.com/en/java/javase/26/migrate/jdk-migration-guide.pdf): checking the experimental status of CPU-time profiling when upgrading JDKs.

When applying across different vendors or JDK builds, verify event metadata and actual JFR configurations. Java 25 JEP 509 is a Linux-only, experimental tool; wait events and `ThreadMXBean` have their own support scopes. Do not assume every event or CPU measurement exists with identical semantics on every runtime.
