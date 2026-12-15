# Limitations of ThreadMXBean When Observing Virtual Threads

In Java 21, `ThreadMXBean` in `java.lang.management` only provides monitoring and management capabilities for **platform threads**. Virtual threads are not counted in the bean's thread metrics and do not appear in results retrieved via this API.

This is very important when an application adopts a thread-per-task model. A service can create tens of thousands of virtual threads while `ThreadMXBean.getThreadCount()` still only reflects the number of live platform threads, such as carrier threads and other platform threads. You cannot use this metric to deduce the number of active requests or virtual threads.

## 1. What can ThreadMXBean observe?

`ManagementFactory.getThreadMXBean()` returns the bean that manages JVM thread information. In Java 21, the bean's operations apply only to platform threads.

| API | Information | Limitation with virtual threads |
|---|---|---|
| `getThreadCount()` | Number of live platform threads | Not the combined sum of platform threads and virtual threads |
| `getPeakThreadCount()` | Peak number of live platform threads since JVM startup or last reset | Does not reflect peak virtual threads |
| `getTotalStartedThreadCount()` | Total number of platform threads started | Cannot be used to count created virtual threads |
| `getAllThreadIds()` | IDs of observable platform threads | Does not return a list of virtual thread IDs |
| `getThreadInfo(...)` | Stack, state, and lock info of platform threads | Cannot retrieve ThreadInfo for virtual threads |
| `getThreadCpuTime(...)`, `getThreadUserTime(...)` | CPU time of platform threads if supported by the JVM | Does not provide CPU time per virtual thread |
| `findDeadlockedThreads()` | Detects deadlocks within the platform threads managed by the bean | Not a full deadlock detector for virtual threads |

Therefore, a dashboard displaying only `ThreadCount` from `ThreadMXBean` may show a nearly flat thread count even as the application's virtual thread count grows sharply.

## 2. Example reading ThreadMXBean figures

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public class PlatformThreadMetrics {
    public static void main(String[] args) {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        System.out.println("Live platform threads: "
                + bean.getThreadCount());
        System.out.println("Peak platform threads: "
                + bean.getPeakThreadCount());
        System.out.println("Started platform threads: "
                + bean.getTotalStartedThreadCount());

        long[] ids = bean.getAllThreadIds();
        ThreadInfo[] infos = bean.getThreadInfo(ids, 32);

        for (ThreadInfo info : infos) {
            if (info != null) {
                System.out.println(info.getThreadName()
                        + " / " + info.getThreadState());
            }
        }
    }
}
```

The printed values are platform thread data. Do not interpret `getThreadCount()` as the number of concurrent application tasks when tasks are run on virtual threads.

## 3. Why doesn't ThreadMXBean manage virtual threads?

Virtual threads are designed to be created in very large numbers, typically one virtual thread per task. They are scheduled by the JVM onto a smaller set of platform threads called carrier threads. A virtual thread can unmount when waiting on I/O and later remount onto a different carrier.

ThreadMXBean is built around traditional thread management operations such as enumerating threads, retrieving CPU time, reading lock state, and checking for deadlocks. Extending all of these operations to huge numbers of virtual threads would incur collection and storage costs incompatible with the lightweight thread model.

JEP 444 specifies this limitation: ThreadMXBean only supports platform threads. This is an intentional design limitation, not an application configuration error or an unenabled bean.

## 4. Other thread enumeration APIs are not substitutes either

Do not replace `ThreadMXBean` with `Thread.getAllStackTraces()` to find all virtual threads. In Java 21, this API also returns stack traces only for live platform threads.

```java
import java.util.Map;

Map<Thread, StackTraceElement[]> traces = Thread.getAllStackTraces();
System.out.println("Threads in snapshot: " + traces.size());
```

The snapshot above is not a complete list of running virtual threads. Similarly, tools based on thread groups or traditional thread dumps should not be assumed to enumerate all virtual threads.

There is no public Java 21 API equivalent to `ThreadMXBean.getAllThreadIds()` to obtain a global list of all virtual threads. Choose observability tools designed for virtual threads instead of trying to build a global list inside the application.

## 5. Using Java Flight Recorder to observe virtual thread lifecycles

Java Flight Recorder (JFR) in Java 21 includes events for virtual threads:

- `jdk.VirtualThreadStart`: records when a virtual thread starts.
- `jdk.VirtualThreadEnd`: records when a virtual thread ends.
- `jdk.VirtualThreadPinned`: records cases where a virtual thread is pinned to a carrier meeting the event configuration criteria.
- `jdk.VirtualThreadSubmitFailed`: records cases where the scheduler could not submit a virtual thread for execution.

These events help observe lifecycle and execution issues that ThreadMXBean does not provide. Enabling start/end events can generate large data volumes in applications creating many virtual threads; enable them only for an appropriate duration and level of detail.

Launch the application with JFR recording:

```bash
java -XX:StartFlightRecording=filename=virtual-threads.jfr,settings=profile,dumponexit=true -jar app.jar
```

View recording summary and virtual thread events:

```bash
jfr summary virtual-threads.jfr
jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed virtual-threads.jfr
```

When deep analysis is needed, inspect the event configuration in the recording and enable required events before reproducing the issue. Do not assume all events are enabled in every JFR configuration.

## 6. Using jcmd to generate thread dumps with virtual threads

JDK 21 adds a JSON format for thread dumps to support large numbers of virtual threads. You can use `jcmd` from the matching JDK to write a dump from a running process:

```bash
jcmd <pid> Thread.dump_to_file -format=json virtual-threads.json
```

The JSON format is designed to represent thread dumps containing many virtual threads. It is more suitable than traditional thread dumps when inspecting an application using virtual thread-per-task.

A thread dump is a point-in-time snapshot. It is useful for viewing thread stacks and states during an investigation, but does not replace time-series metrics or JFR recordings. When virtual thread counts are very large, dump files can be large and must be protected because stack traces may contain sensitive data.

Do not conclude that because a thread does not appear in a traditional dump, that thread certainly does not exist. Choose a dump format suited to the runtime and JDK version.

## 7. Observing pinning and carriers through JFR

ThreadMXBean does not tell which virtual threads are pinned or for how long. With Java 21, the JFR event `jdk.VirtualThreadPinned` is the appropriate tool to find stack traces related to pinning.

```bash
jfr print --events jdk.VirtualThreadPinned virtual-threads.jfr
```

Correlate the event with the stack trace to identify `synchronized` blocks, native methods, or foreign calls that may be holding the carrier during blocking. Read results according to the exact runtime version: Java 21 monitor pinning behavior changed in JDK 24 via JEP 491.

Do not use `ThreadMXBean.getThreadCount()` to estimate the number of pinned carriers. The bean does not provide virtual thread pinning state; use JFR and measure throughput/latency over the same time range.

## 8. Measuring active tasks at the application layer

When you need to know how many requests or tasks are being processed, measure at business boundaries. For example, using `LongAdder` to count running tasks:

```java
import java.util.concurrent.atomic.LongAdder;

final class TaskMetrics {
    private final LongAdder inFlight = new LongAdder();

    void run(Runnable task) {
        inFlight.increment();
        try {
            task.run();
        } finally {
            inFlight.decrement();
        }
    }

    long inFlightCount() {
        return inFlight.sum();
    }
}
```

You can place counters around each request, job, or task submitted to a virtual-thread executor. In real systems, add counters for total requests, errors, timeouts, cancellations, and histograms for latency.

Measuring at the application layer reflects what the system actually cares about: requests in progress, tasks waiting on a dependent service, requests throttled by a semaphore, and completion time. These are indicators that thread counts cannot accurately represent.

## 9. Avoiding excessively high-cardinality metrics

Do not create a separate time series for each virtual thread ID or thread name if the application can create hundreds of thousands or millions of threads. That causes the metrics system to consume excessive memory and increases storage and query costs.

Instead, attach metrics to work categories or endpoints:

- In-flight requests by route or job type.
- Total successful/failed requests.
- p50, p95, p99 latency.
- Timeout, retry, and cancellation counts.
- Tasks waiting on semaphores, connection pools, or external services.
- Virtual-thread pinned events observed via JFR.

You can record structured thread names to assist logs and thread dumps, but do not use unbounded thread names or thread IDs as metric labels.

## 10. Monitoring platform threads remains useful

The limitation with virtual threads does not make ThreadMXBean useless. It remains helpful for observing JVM platform threads, including carrier threads and other background threads:

- Monitor live and peak platform thread counts.
- Inspect stack traces of blocked or long-running platform threads.
- Observe platform thread CPU time if supported by the JVM.
- Check lock contention and deadlocks within the platform thread scope managed by the bean.
- Combine with GC, memory, CPU, and JFR to find JVM-level bottlenecks.

Simply document the scope of each indicator clearly. For example, a steady platform thread count does not prove the application does not have tens of thousands of virtual threads waiting on I/O.

## 11. Tool selection table by question

| Question to answer | Appropriate tool | Limitation to remember |
|---|---|---|
| How many platform threads are live? | `ThreadMXBean.getThreadCount()` | Does not include virtual threads |
| Which platform thread stack is blocked? | `ThreadMXBean.getThreadInfo()` | Does not retrieve virtual thread stacks |
| What is the CPU time of platform threads? | `getThreadCpuTime()` / `getThreadUserTime()` | No per-virtual-thread CPU time |
| When did virtual threads start/end? | JFR `jdk.VirtualThreadStart` / `jdk.VirtualThreadEnd` | Requires event configuration and data volume control |
| Are virtual threads being pinned? | JFR `jdk.VirtualThreadPinned` | Interpret by JDK version and event threshold/configuration |
| Stacks of many virtual threads at one moment? | `jcmd Thread.dump_to_file -format=json` | Snapshot can be very large; protect the dump file |
| How many requests are being processed? | Application-layer metrics | Must instrument by task/request |
| Latency and errors per work type? | Application metrics, tracing, and logs | Avoid unbounded cardinality |

## 12. Observability workflow for Java 21 virtual-thread applications

1. Use ThreadMXBean to track platform threads, CPU time, and lock states within its supported scope.
2. Add metrics at the request/task layer to count in-flight work, latency, errors, timeouts, and cancellations.
3. Enable JFR recording when investigating virtual thread lifecycles, pinning, or scheduler submission failures.
4. Use `jcmd Thread.dump_to_file -format=json` when a thread dump snapshot containing virtual threads is needed.
5. Correlate JFR, dumps, application metrics, CPU, heap, and GC logs over the same time range.
6. When running on a JDK other than Java 21, check runtime documentation because some behaviors and diagnostic tools may differ.

Do not use a single thread count metric to evaluate the scalability of a virtual-thread application. Combine runtime figures with business metrics to pinpoint exactly where tasks are waiting.

## 13. Compiling and running with Java 21

`ThreadMXBean`, JFR, `jcmd`, and Virtual Threads can all be used in Java 21 without enabling Preview features.

```bash
javac --release 21 -d out src/PlatformThreadMetrics.java
java -cp out PlatformThreadMetrics

# For a running application process:
jcmd <pid> Thread.dump_to_file -format=json virtual-threads.json
```

Ensure you use the `jcmd` tool from a JDK compatible with the target process and have appropriate attach permissions. `--release 21` only controls the target compiler/API; it does not determine which JDK runs the application.

## 14. References

- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
- [Java SE 21 API — ThreadMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Java SE 21 API — ManagementFactory](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ManagementFactory.html)
- [Java SE 21 — jcmd Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)
- [Java SE 21 — Java Flight Recorder Event Reference](https://docs.oracle.com/en/java/javase/21/docs/specs/jfr/jfr-event-reference.html)
