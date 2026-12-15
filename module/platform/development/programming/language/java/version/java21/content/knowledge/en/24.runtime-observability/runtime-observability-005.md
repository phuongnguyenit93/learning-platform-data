# Distinguishing Virtual Thread Counts from Platform Thread Counts in Metrics

## Objectives

Starting in Java 21, applications can create very large numbers of virtual threads to handle blocking I/O tasks. When observing runtime behavior, the virtual thread count can be far higher than the platform thread count. These two numbers describe different entities and resources, so platform thread metrics cannot be used to deduce the number of active virtual threads.

The Java Management API `ThreadMXBean` provides figures for **platform threads**. Virtual threads must be observed through other means, such as instrumenting application-owned tasks, Java Flight Recorder (JFR), and thread dumps that support virtual threads. This lesson explains the scope of each data source, how to create meaningful metrics, and how to avoid misinterpreting numbers in production.

## 1. Platform threads and virtual threads are two different layers

A platform thread is a thread mapped directly by the JVM to an operating system thread. A virtual thread is a thread managed by the JVM and scheduled to run on a platform thread, often called a *carrier thread*.

When a virtual thread performs a supported blocking operation, the JVM can temporarily unmount the virtual thread from its carrier. The carrier thread can then run another virtual thread. When the wait operation completes, the virtual thread is scheduled to resume execution.

Therefore, at a given point in time:

- An application can have tens of thousands of virtual threads alive or waiting on I/O.
- Only a smaller number of platform threads/carrier threads are used to execute them.
- Many virtual threads can take turns using the same carrier thread.
- The platform thread count does not tell how many virtual threads are waiting, running, or completed.

For example, a service with 12,000 virtual threads processing requests does not mean the JVM had to create 12,000 OS threads. Conversely, seeing 80 platform threads does not mean the application only has 80 concurrent tasks.

When reading metrics, also distinguish three states:

- **Live virtual thread:** has been started and has not terminated; includes threads waiting on I/O or synchronization.
- **Mounted virtual thread:** currently running on a carrier platform thread.
- **Unmounted virtual thread:** still alive but temporarily not occupying a carrier, such as while waiting on a supported blocking operation.

Thus, the live virtual thread count is not the number of threads using CPU. The mounted virtual thread count at a single point in time is also not the total number of live virtual threads.

## 2. `ThreadMXBean` measures platform threads

`java.lang.management.ThreadMXBean` is the standard metric source for threads in the JVM. This bean's thread-counting methods measure **platform threads** and do not count virtual threads as individual threads.

Commonly used metrics:

| Method | Meaning |
|---|---|
| `getThreadCount()` | Number of live platform threads |
| `getPeakThreadCount()` | Peak number of live platform threads since JVM startup or the last peak reset |
| `getTotalStartedThreadCount()` | Total number of platform threads created and started since JVM startup |
| `getDaemonThreadCount()` | Number of live daemon platform threads |

You can read these figures using `ManagementFactory`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

class PlatformThreadMetrics {
    public static void main(String[] args) {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        System.out.println("Live platform threads: " + bean.getThreadCount());
        System.out.println("Peak platform threads: " + bean.getPeakThreadCount());
        System.out.println("Total started platform threads: "
                + bean.getTotalStartedThreadCount());
        System.out.println("Live daemon platform threads: "
                + bean.getDaemonThreadCount());
    }
}
```

The values above are useful for monitoring worker pools, carriers, and JVM system threads. However, `getThreadCount()` is not the number of live virtual threads, and `getTotalStartedThreadCount()` is not the total number of virtual threads created.

## 3. Carrier threads are also platform threads

Virtual threads run on carrier platform threads. Because carriers are platform threads, they fall within `ThreadMXBean`'s platform thread count while alive. However, `ThreadMXBean` does not provide a separate counter indicating how many of the total platform threads are carriers of the virtual-thread scheduler.

The JVM's total platform thread count may also include:

- Platform threads created directly by the application.
- Worker threads of executors using platform threads.
- Carrier threads of the virtual-thread scheduler.
- Threads serving GC, the JIT compiler, service tasks, and other internal JVM activities.

Therefore, do not take `getThreadCount()` as the carrier thread count. If you need to understand the scheduler, combine scheduler configuration, thread dumps, JFR, and corresponding runtime data.

Two system properties commonly associated with the virtual-thread scheduler are:

| Property | Meaning |
|---|---|
| `jdk.virtualThreadScheduler.parallelism` | Target parallelism level of the scheduler, i.e., the number of carrier threads maintained to execute virtual threads |
| `jdk.virtualThreadScheduler.maxPoolSize` | Upper limit on the number of platform threads the scheduler can use |

These properties tune the scheduler; they do not set a limit on total virtual threads or the number of tasks the application is allowed to submit. Do not deduce the number of live virtual threads from the `parallelism` value.

## 4. Do not use platform-thread counting APIs to count virtual threads

Several familiar thread APIs are scoped to platform threads. When reading metrics or writing observability tooling, understand the exact scope of each API:

| API | Observation scope in Java 21 |
|---|---|
| `ThreadMXBean.getThreadCount()` | Live platform threads |
| `ThreadMXBean.getPeakThreadCount()` | Peak platform threads |
| `ThreadMXBean.getTotalStartedThreadCount()` | Total started platform threads |
| `Thread.getAllStackTraces()` | Stack traces of live platform threads; not a list of all virtual threads |
| `Thread.activeCount()` | Threads in the current thread group and subgroups; not a JVM-wide virtual thread counter |
| `Thread.currentThread().isVirtual()` | Checks whether the current thread is a virtual thread |

The following example only checks the kind of thread running the code:

```java
class CurrentThreadKind {
    static void report() {
        Thread current = Thread.currentThread();
        System.out.println("Name: " + current.getName());
        System.out.println("Virtual: " + current.isVirtual());
    }
}
```

`isVirtual()` is useful when logging or instrumenting a specific task. It does not provide a global count. Do not call `Thread.getAllStackTraces()` or iterate over thread groups and treat the result as total virtual threads.

## 5. Platform thread metrics from JMX and metrics libraries

Monitoring systems typically obtain thread metrics from `ThreadMXBean` via JMX or libraries such as Micrometer. Metrics with names like `jvm.threads.live`, `jvm.threads.peak`, or `jvm.threads.started.total` generally reflect platform thread figures if their source is `ThreadMXBean`.

Do not rely solely on metric names. Check the exporter's documentation or implementation to determine:

- Whether the metric comes from `ThreadMXBean` or is instrumented from application tasks.
- Whether the value is a gauge (current count), counter (cumulative total), or peak.
- Whether virtual threads are included.
- Whether daemon threads and JVM internal threads are included.
- At what interval the metric is scraped and whether short-term fluctuations might be missed.

In dashboards, specify the scope clearly, such as `platform_threads_live` instead of an ambiguous name like `threads`. If the metrics framework only exports platform thread metrics, do not relabel them as `virtual_threads` in dashboard configuration.

## 6. Instrumenting task counts running on virtual threads at the application layer

Java 21 does not provide an equivalent to `ThreadMXBean` for obtaining a JVM-wide gauge of live virtual threads directly. For workloads created by the application using an executor, you can instrument the task lifecycle to measure executing tasks.

Example using `LongAdder` and `AtomicLong`:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;

class VirtualTaskMetrics {
    private static final LongAdder started = new LongAdder();
    private static final LongAdder completed = new LongAdder();
    private static final LongAdder failed = new LongAdder();
    private static final AtomicLong active = new AtomicLong();
    private static final AtomicLong peakActive = new AtomicLong();

    static <T> Callable<T> instrument(Callable<T> task) {
        return () -> {
            started.increment();
            long current = active.incrementAndGet();
            peakActive.accumulateAndGet(current, Math::max);

            try {
                return task.call();
            } catch (Exception | Error e) {
                failed.increment();
                throw e;
            } finally {
                active.decrementAndGet();
                completed.increment();
            }
        };
    }

    static long startedTotal() {
        return started.sum();
    }

    static long completedTotal() {
        return completed.sum();
    }

    static long failedTotal() {
        return failed.sum();
    }

    static long activeTasks() {
        return active.get();
    }

    static long peakActiveTasks() {
        return peakActive.get();
    }
}
```

The wrapper above measures tasks that have started executing via `instrument()`, not every virtual thread in the JVM. If the application has multiple sources creating virtual threads, instrument at the corresponding boundaries or use JFR for broader observation.

`active` is a gauge of tasks currently inside the callable body. `started`, `completed`, and `failed` are cumulative counters. `peakActive` holds the highest concurrency since application startup. In this example, `failed` counts exceptions escaping the callable; a task marked cancelled before starting will not run the wrapper and will not increment `started` or `completed`.

If you need to distinguish cancellation, timeout, and business errors, instrument those states at the `Future` or request management layer. Do not deduce the number of tasks that have actually stopped solely from `Future.cancel(true)` returning true; a task may not have responded to interruption yet.

## 7. Combining instrumentation with a virtual-thread-per-task executor

An executor that creates a virtual thread per task can wrap work before submission:

```java
import java.util.concurrent.Executors;

class InstrumentedVirtualExecutor {
    public static void main(String[] args) {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < 100; i++) {
                int taskId = i;
                executor.submit(VirtualTaskMetrics.instrument(() -> {
                    process(taskId);
                    return null;
                }));
            }
        }

        System.out.println("Started: " + VirtualTaskMetrics.startedTotal());
        System.out.println("Completed: " + VirtualTaskMetrics.completedTotal());
        System.out.println("Failed: " + VirtualTaskMetrics.failedTotal());
        System.out.println("Peak active: " + VirtualTaskMetrics.peakActiveTasks());
    }

    private static void process(int taskId) throws InterruptedException {
        Thread.sleep(50);
    }
}
```

This example illustrates metrics for tasks owned by this executor. `activeTasks()` can be exported periodically as a gauge while load is running; after the executor closes and all tasks finish, the value normally returns to 0.

Note that closing the executor in try-with-resources waits for tasks to complete. If you want a dashboard to observe values while running, export metrics via the application's metrics registry or endpoint instead of only printing numbers after the executor closes.

## 8. Limitations of application-level task metrics

Application-instrumented metrics have clear meaning, but are not identical to total JVM-wide virtual threads:

- Only counts tasks wrapped by instrumentation.
- Does not automatically count virtual threads created by frameworks, libraries, or other components.
- Tasks submitted but not yet started require a separate metric if you want to measure queued work.
- Tasks cancelled before the wrapper runs will not appear in `started`/`completed`.
- Tasks that received cancellation but ignore interrupts may still remain active.
- One virtual thread may execute multiple code segments within the same task; active task count is not the number of threads currently mounted on carriers.

Therefore, name metrics according to what they actually measure, such as `application_virtual_tasks_active`, rather than claiming it is the JVM-wide `jvm_virtual_threads_live`.

## 9. Using JFR to observe virtual thread lifecycles

Java Flight Recorder has events for observing virtual threads, including:

| JFR event | Meaning |
|---|---|
| `jdk.VirtualThreadStart` | Virtual thread starts |
| `jdk.VirtualThreadEnd` | Virtual thread ends |
| `jdk.VirtualThreadPinned` | Virtual thread is pinned to a carrier for a period of time |
| `jdk.VirtualThreadSubmitFailed` | Scheduler could not submit the virtual thread for execution |

Start/end events are useful for analyzing the number of threads created and terminated within a recording. Pinned events help investigate cases where a virtual thread could not yield its carrier normally. Submit failed events signal the need to investigate the scheduler or resource pressure.

These events can be enabled via the JFR API:

```java
import java.nio.file.Path;
import java.time.Duration;
import jdk.jfr.Recording;

class VirtualThreadRecording {
    public static void main(String[] args) throws Exception {
        try (Recording recording = new Recording()) {
            recording.enable("jdk.VirtualThreadStart");
            recording.enable("jdk.VirtualThreadEnd");
            recording.enable("jdk.VirtualThreadPinned")
                    .withThreshold(Duration.ofMillis(20));
            recording.enable("jdk.VirtualThreadSubmitFailed");

            recording.start();
            runWorkload();
            recording.stop();
            recording.dump(Path.of("virtual-threads.jfr"));
        }
    }

    private static void runWorkload() throws InterruptedException {
        try (var executor = java.util.concurrent.Executors
                .newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < 100; i++) {
                executor.submit(() -> {
                    Thread.sleep(100);
                    return null;
                });
            }
        }
    }
}
```

Start/end events enable lifecycle analysis during the recording window. However, the difference between start and end counts in an arbitrary recording does not automatically equal the number of live virtual threads at the end time: threads may have been created before the recording started or finish after the recording stopped.

To compute live counts from events, you need an observation window with a valid baseline or full lifecycle tracking from startup. For continuous dashboards, application-level gauges are generally more suitable for application-managed tasks; JFR is better suited for detailed investigation and runtime behavior correlation.

## 10. Inspecting thread dumps with virtual threads

Traditional thread dumps and thread-counting APIs do not always show virtual threads. On JDK 21, use the `jcmd` `Thread.dump_to_file` command to generate a thread dump with virtual thread support:

```bash
jcmd <pid> Thread.dump_to_file -format=json virtual-threads.json
```

Replace `<pid>` with the process ID of the JVM to inspect. The JSON format is useful when analysis via tools or scripts is needed. A thread dump is a diagnostic snapshot, not a continuous metric; taking dumps too frequently or taking very large dumps also incurs I/O and processing costs.

During an investigation, combine thread dumps with JFR and application metrics to answer:

- How many virtual threads are waiting or executing at the snapshot time?
- Are they waiting on I/O, a monitor, a semaphore, or a dependency?
- Are carrier/platform threads busy, pinned, or unable to schedule?
- Does the active task count match the number of requests being processed?

Do not use a single thread dump to conclude long-term trends. Capture snapshots during normal load and when latency increases to compare.

## 11. Observing pinning and scheduler pressure on Java 21

On Java 21, a virtual thread can be pinned to its carrier in certain situations, such as blocking while holding a `synchronized` monitor or executing certain native/foreign calls. When pinned, the virtual thread cannot yield its carrier as in normal blocking I/O.

The JFR event `jdk.VirtualThreadPinned` helps locate pinning intervals long enough to meet the configured threshold. During investigation, inspect the stack trace and call path to identify the code causing pinning; then evaluate whether the `synchronized` region can be narrowed, blocking while holding the monitor can be avoided, or the native call pattern can be changed.

Note the version-specific detail: JDK 24 changed monitor behavior so that virtual threads are no longer pinned solely by blocking inside `synchronized` as in Java 21. Because this lesson targets the Java 21 runtime, preserve this distinction when reading data; do not apply Java 21 pinning conclusions to all newer JDKs. Native/foreign code and other pinning causes still need to be evaluated for the exact version.

Do not conclude the scheduler lacks carriers simply because the virtual thread count is large. Inspect pinning events, submit failures, CPU saturation, blocking call paths, and actual wait times. A high live virtual thread count can be a normal state for an I/O-bound application.

## 12. Designing dashboards with clearly scoped metrics

A useful dashboard should separate platform thread metrics from task/virtual thread metrics. For example:

| Suggested metric | Type | Source | Interpretation |
|---|---|---|---|
| `jvm_platform_threads_live` | Gauge | `ThreadMXBean.getThreadCount()` | Live platform threads |
| `jvm_platform_threads_peak` | Gauge | `ThreadMXBean.getPeakThreadCount()` | Peak platform threads |
| `jvm_platform_threads_started_total` | Counter | `ThreadMXBean.getTotalStartedThreadCount()` | Total started platform threads |
| `app_virtual_tasks_active` | Gauge | Application instrumentation | Tasks started and not yet finished within the instrumented scope |
| `app_virtual_tasks_started_total` | Counter | Application instrumentation | Instrumented tasks started |
| `app_virtual_tasks_completed_total` | Counter | Application instrumentation | Instrumented tasks exited wrapper |
| `app_virtual_tasks_failed_total` | Counter | Application instrumentation | Tasks ended with an exception inside wrapper |
| `jfr_virtual_thread_pinned_events` | Counter/analysis | JFR | Number of pinning events recorded in the observation window |

The metric names in the table are suggested names, not mandatory JDK names. When integrating with Micrometer, OpenTelemetry, or another monitoring system, preserve metadata describing the scope and data source.

Do not attach thread ID, thread name, request ID, or user ID as metric labels. High-cardinality labels can cause the metrics system to consume excessive memory and become hard to query. Use traces/logs to investigate individual requests; use aggregated metrics to observe trends.

## 13. Reading common metric combinations

| Observation | Possible interpretation | What to check further |
|---|---|---|
| Active virtual tasks increase, platform threads stay nearly steady | Many tasks waiting on I/O or multiplexed onto carriers | Dependency latency, waiting task count, heap, and timeouts |
| Platform threads increase sharply, virtual tasks do not increase correspondingly | May be creating many platform threads, separate executors, or system threads growing | Thread dump, thread factory, and pool configuration |
| Active virtual tasks high, throughput does not increase | Dependency saturated, admission too wide, or tasks waiting long | Semaphore/connection pool waits, queue time, request p99 |
| Platform threads near scheduler parallelism, pinning events increase | Carriers may be held by pinning code | JFR stack traces, synchronized/native call paths on Java 21 |
| Started increases rapidly, completed increases slowly | Tasks are accumulating, blocked, or processing slowly | Active gauge, task duration, timeouts, and cancellation |
| JFR start/end high, application gauge low | There may be virtual threads created by frameworks/libraries outside the instrumented region | JFR stack traces and instrumentation boundaries |

These combinations are investigation signals, not automatic conclusions. Correlate them at the same timestamps with latency, throughput, CPU, heap, and dependency metrics.

## 14. Production metrics checklist

1. Do current thread metrics clearly state platform threads vs. virtual threads?
2. Are `ThreadMXBean` metrics named and described accurately as platform threads?
3. Are carrier platform threads distinguished from total JVM platform threads?
4. Do virtual task metrics clearly define the scope of instrumented tasks?
5. Are submitted, started, active, completed, failed, and cancellation requests separated when business needs require?
6. Does JFR enable the right virtual-thread events to observe?
7. Are thread dumps generated using a virtual-thread-aware tool when snapshots are needed?
8. Is pinning interpreted according to the exact JDK version running?
9. Does the dashboard avoid high-cardinality labels such as thread ID and request ID?
10. Are thread metrics correlated with CPU, latency, throughput, and dependency saturation?

## Conclusion

`ThreadMXBean` in Java 21 measures platform threads, including carrier threads while they are alive, but does not count virtual threads as independent threads. Platform thread count therefore cannot represent the number of virtual threads or concurrent tasks. Use application instrumentation to measure tasks managed by the application, JFR to observe virtual thread lifecycles and pinning, and `jcmd Thread.dump_to_file -format=json` to take snapshots during investigations. Always name metrics according to their true scope, distinguish scheduler carriers from total platform threads, and interpret pinning according to the actual JDK version.
