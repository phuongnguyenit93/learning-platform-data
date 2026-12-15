# Virtual Thread Start, End, Pinned, and Submit Failed Events

Java 21 adds JDK Flight Recorder (JFR) events specifically for virtual threads. The four events to know are `jdk.VirtualThreadStart`, `jdk.VirtualThreadEnd`, `jdk.VirtualThreadPinned`, and `jdk.VirtualThreadSubmitFailed`. They help observe virtual thread lifecycles, detect cases where a virtual thread is held on a carrier while blocking, and identify scheduler failures when starting or resuming a virtual thread.

These events have different default enabled/disabled states. Specifically, `VirtualThreadStart` and `VirtualThreadEnd` are disabled by default, whereas `VirtualThreadPinned` and `VirtualThreadSubmitFailed` are enabled in the default JFR configuration of JDK 21. Therefore, not seeing start/end events in a recording does not mean the application did not create or terminate virtual threads.

## 1. The four JFR events for virtual threads

| Event | When is it recorded? | Default in JDK 21 JFR configuration | Observation purpose |
|---|---|---|---|
| `jdk.VirtualThreadStart` | A virtual thread starts executing a task | Disabled | Track the count and creation rate of virtual threads |
| `jdk.VirtualThreadEnd` | A virtual thread finishes executing | Disabled | Track lifecycle, termination timing, and churn |
| `jdk.VirtualThreadPinned` | A virtual thread is pinned while blocking and the carrier is not released for longer than the threshold | Enabled, 20 ms threshold | Find pinning points that may affect throughput |
| `jdk.VirtualThreadSubmitFailed` | The scheduler cannot submit a continuation to start or unpark a virtual thread | Enabled | Investigate resource errors or failures when the scheduler schedules a virtual thread |

The states above are the settings of the default JFR configuration shipped with JDK 21. A custom `.jfc` file, the `profile` configuration, startup flags, or the JFR API can change them. When analyzing, always check the recording configuration rather than inferring solely from event names.

## 2. VirtualThreadStart and VirtualThreadEnd

These two events mark when a virtual thread actually starts and finishes executing. They are not merely `Thread` object creation events:

- `jdk.VirtualThreadStart` is recorded when the virtual thread begins running its task.
- `jdk.VirtualThreadEnd` is recorded when task execution ends, including when the task ends abnormally.

You can use this event pair to analyze:

- The virtual thread creation rate over time.
- The number of virtual threads started and ended within a measurement window.
- Spikes in short-lived tasks.
- Task lifecycles and churn under high system load.

For example, a service that receives requests and creates a virtual thread per request may show a sharp rise in `VirtualThreadStart` during a traffic burst. If `VirtualThreadEnd` does not increase correspondingly in the same window, check for long-running tasks, tasks waiting on I/O, or tasks that have not completed. However, merely comparing the two counts in a single recording is not enough to conclude a thread leak: the recording may have started while some threads were already running and stopped before they finished.

### Why are start/end disabled by default?

Applications using virtual threads can create tens of thousands or millions of threads during operation. Recording an event for every start and end can generate a massive amount of JFR data. Therefore, the default configuration disables these two events to reduce event volume in continuous recordings.

When lifecycle analysis is needed, enable them for a targeted time window. If you only need to diagnose pinning or scheduler failures, you can rely on the two events enabled by default without collecting all start/end events.

## 3. VirtualThreadPinned

`jdk.VirtualThreadPinned` indicates that a virtual thread was pinned to its carrier while blocking and the carrier was not returned to the scheduler for longer than the threshold. In the default JDK 21 configuration, the threshold is 20 ms.

On JDK 21, situations that can cause pinning include:

- A virtual thread performing a blocking operation while inside a `synchronized` block or method.
- A virtual thread executing a native method or foreign function.

The event usually provides a stack trace to identify the blocking location. The stack trace helps trace from an I/O operation or native call back to the application code to investigate.

Observation scope has limitations: in JDK 21, the event is emitted when a virtual thread attempts to park but cannot unmount and must park the carrier. A native/foreign call can hold the carrier while blocking directly inside native code without passing through the JVM park point; the absence of `VirtualThreadPinned` should not be taken as proof that no native/foreign pinning occurred. For native calls, combine stack traces, thread dumps, and execution duration metrics.

For example, if a virtual thread performs I/O while still holding a monitor:

```java
final class ReportService {
    private final Object lock = new Object();

    void refresh() throws IOException {
        synchronized (lock) {
            // On JDK 21, blocking here can pin the virtual thread.
            callRemoteService();
        }
    }

    private void callRemoteService() throws IOException {
        // Performs I/O that may wait for a long time.
    }
}
```

If the event appears frequently with a stack trace pointing to `callRemoteService`, consider shortening the synchronized region or moving the blocking operation outside the monitor when business invariants allow.

### Meaning of the 20 ms threshold

The threshold is the minimum duration for JFR to record the event, not a maximum duration limit that a virtual thread is allowed to be pinned. With the default 20 ms threshold:

- Pinning shorter than the threshold usually does not appear in the recording.
- Pinning lasting beyond the threshold can generate an event.
- Lowering the threshold can capture more events, but increases data volume and recording overhead.
- Having no events does not prove the application has no pinning.

You can set a different threshold in a recording for investigation:

```bash
jfr configure --input default.jfc --output vt-debug.jfc \
  jdk.VirtualThreadPinned#enabled=true \
  jdk.VirtualThreadPinned#threshold=5ms \
  jdk.VirtualThreadPinned#stackTrace=true
```

A lower threshold is useful when looking for shorter pinning occurrences, but should be used in a controlled measurement window with before/after overhead comparison.

### Note on differences between JDK 21 and newer JDKs

The event's meaning remains detecting a pinned virtual thread, though monitor-related causes change by runtime:

| Runtime | Blocking inside `synchronized` | Notable remaining pinning causes |
|---|---|---|
| JDK 21–23 | Can cause pinning | `synchronized`, native methods, and foreign functions |
| JDK 24 and later | JEP 491 eliminates pinning solely from holding a monitor | Native methods and foreign functions can still pin |

Therefore, when reading `VirtualThreadPinned`, you must know the exact JDK version that produced the recording. On JDK 21, the stack trace may lead to a synchronized region; on JDK 24 and later, do not assume `synchronized` is the cause of monitor-related pinning.

## 4. VirtualThreadSubmitFailed

`jdk.VirtualThreadSubmitFailed` is recorded when the runtime cannot submit continuation work for a virtual thread to the scheduler, such as when starting or unparking a virtual thread fails. Oracle documentation describes this as usually indicating a resource issue.

Parking a virtual thread allows it to yield its carrier while waiting; when the wait condition is satisfied, the runtime needs to unpark and schedule the virtual thread to continue. If the scheduler cannot accept the continuation, starting or resuming execution may fail and this event is recorded.

This event is not synonymous with every case where `ExecutorService.submit()` is rejected. For example, a `ThreadPoolExecutor` may throw `RejectedExecutionException` according to the application's rejection policy when its queue is full; that does not automatically mean JFR will emit `jdk.VirtualThreadSubmitFailed`. This event reflects a continuation submission failure at the runtime scheduler layer.

When the event appears, check:

- The exception message recorded with the event, if any.
- The timestamp and frequency of occurrence; an isolated failure differs from continuous repeated failures.
- Heap/native memory pressure, process resource limits, and scheduler state.
- Spikes in virtual thread count or thread creation/unpark workload.
- Application logs at the same timestamp to correlate the event with the corresponding request or workload.

Do not automatically increase the number of carriers or create more threads just because you see the event. First identify the underlying resource cause, as increasing concurrency can worsen an overload condition.

## 5. Enabling start/end with jfr configure

The standard way to enable `VirtualThreadStart` and `VirtualThreadEnd` is to create a custom `.jfc` configuration based on `default.jfc`. Do not modify the default configuration files inside the JDK.

```bash
jfr configure --input default.jfc --output virtual-threads.jfc \
  jdk.VirtualThreadStart#enabled=true \
  jdk.VirtualThreadEnd#enabled=true
```

This command creates `virtual-threads.jfc`, enabling the two start/end events and keeping the remaining settings from `default.jfc`. In the default JDK 21 configuration, `VirtualThreadPinned` and `VirtualThreadSubmitFailed` are already enabled; you can specify them explicitly if you want the recording to be self-documenting and consistent with the chosen configuration:

```bash
jfr configure --input default.jfc --output virtual-threads.jfc \
  jdk.VirtualThreadStart#enabled=true \
  jdk.VirtualThreadEnd#enabled=true \
  jdk.VirtualThreadPinned#enabled=true \
  jdk.VirtualThreadPinned#threshold=20ms \
  jdk.VirtualThreadSubmitFailed#enabled=true
```

Launch the application with that configuration:

```bash
java -XX:StartFlightRecording:filename=virtual-threads.jfr,dumponexit=true,settings=virtual-threads.jfc \
     -jar application.jar
```

If the application is already running, you can start a recording using `jcmd`:

```bash
jcmd <pid> JFR.start name=virtual-threads settings=virtual-threads.jfc filename=virtual-threads.jfr
```

After collecting sufficient data, stop the recording:

```bash
jcmd <pid> JFR.stop name=virtual-threads
```

`<pid>` is the process ID of the JVM to observe. Use `jcmd` from a matching JDK and ensure you have permission to attach to that process.

## 6. Collecting and reading the events

After the recording completes, use `jfr summary` to view an overview:

```bash
jfr summary virtual-threads.jfr
```

Filter the four virtual thread events:

```bash
jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed \
  virtual-threads.jfr
```

You can write the output to a file for searching and comparison:

```bash
jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed \
  virtual-threads.jfr > virtual-thread-problems.txt
```

To inspect metadata and fields provided by the JDK that created the recording:

```bash
jfr metadata --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed \
  virtual-threads.jfr
```

The `jfr print` command only prints events that were actually recorded in the file. It does not enable an event that was disabled in the recording. If start/end have no data, check the `.jfc` used when starting the recording.

### Reading data by goal

| Goal | Events to inspect | Questions to answer |
|---|---|---|
| Measure virtual thread creation and completion rate | Start + End | Are there thread creation bursts? Do tasks end correspondingly? |
| Find blocking operations holding a carrier | Pinned | Does the stack trace point to synchronized, native, or foreign function? |
| Investigate scheduler inability to schedule continuation | SubmitFailed | When did the event happen, what is the exception message, which resource is exhausted? |
| Before/after optimization comparison | All four, with the same workload and configuration | Do event frequency, duration, and latency change? |

## 7. Recording with the JFR API in Java

If you need to enable events from code instead of a `.jfc` file, you can use the `Recording` API. The following example creates a recording based on the `default` configuration, enables start/end, and preserves stack traces for pinned/submit failed:

```java
import java.nio.file.Path;
import java.time.Duration;
import jdk.jfr.Configuration;
import jdk.jfr.Recording;

public class VirtualThreadRecording {
    public static void main(String[] args) throws Exception {
        Configuration config = Configuration.getConfiguration("default");

        try (Recording recording = new Recording(config)) {
            recording.enable("jdk.VirtualThreadStart");
            recording.enable("jdk.VirtualThreadEnd");
            recording.enable("jdk.VirtualThreadPinned")
                    .withThreshold(Duration.ofMillis(20))
                    .withStackTrace();
            recording.enable("jdk.VirtualThreadSubmitFailed")
                    .withStackTrace();

            recording.setToDisk(true);
            recording.start();

            runApplicationWorkload();

            recording.stop();
            recording.dump(Path.of("virtual-threads.jfr"));
        }
    }

    private static void runApplicationWorkload() {
        // Run the workload to observe.
    }
}
```

This code requires the `jdk.jfr` module to be present in the runtime image. In production applications, it is usually better to manage recordings externally via `jcmd`, JDK Mission Control, or platform operational tooling so the recording lifecycle is not coupled to a single business request.

## 8. Combining with thread dumps and application metrics

JFR provides an event history over a recording window. A thread dump is a point-in-time snapshot of thread states. The two data types complement each other:

- Use JFR to see which events occurred, how long they took, and related stack traces.
- Use thread dumps to see which virtual threads exist and what state they are in at capture time.
- Use application metrics to correlate events with in-flight request counts, queue depth, latency, timeouts, and dependency load.

On JDK 21, you can generate thread dumps containing virtual threads with:

```bash
jcmd <pid> Thread.dump_to_file -format=text threads.txt
jcmd <pid> Thread.dump_to_file -format=json threads.json
```

Do not use Start/End event counts as an absolute active virtual thread metric if the recording does not cover the entire lifecycle. To measure requests currently being processed, use admission/in-flight metrics at the application layer. JFR explains runtime behavior; business metrics explain the load the application is serving.

## 9. Common misinterpretations

| Misconception | Correct understanding |
|---|---|
| Not seeing `VirtualThreadStart` means there are no virtual threads | This event is disabled by default; it must be enabled in the recording |
| Not seeing `VirtualThreadEnd` means threads are leaking | The event may be disabled or the recording may not cover the termination time |
| No `VirtualThreadPinned` means no pinning | The event has a threshold; pinning shorter than the threshold may not be recorded |
| Every `RejectedExecutionException` produces `VirtualThreadSubmitFailed` | The event reflects continuation submit/unpark errors in the runtime scheduler, not every application executor rejection |
| A pinned event always proves synchronized is the cause | Check runtime version and stack trace; native/foreign functions can also pin |
| You can subtract End from Start to get exact running thread count | Only valid if the recording covers the full lifecycle with no missing events; use application metrics for active requests |
| Enabling all events and stack traces in production is always free | Start/end can produce huge event volumes; consider collection duration, storage, and overhead |

## 10. Virtual thread observability checklist

- [ ] Confirm the JDK version running the application.
- [ ] Check the `.jfc` configuration and the enabled state of each event.
- [ ] Enable `VirtualThreadStart`/`VirtualThreadEnd` only when lifecycle analysis is needed.
- [ ] Understand that `VirtualThreadPinned` has a default 20 ms threshold in JDK 21 configurations.
- [ ] Use the pinned event's stack trace to locate the blocking site.
- [ ] Distinguish scheduler `VirtualThreadSubmitFailed` errors from application executor rejections.
- [ ] Use `jfr summary`, `jfr print`, and `jfr metadata` to inspect the recording.
- [ ] Combine JFR with thread dumps and in-flight/queue/latency metrics.
- [ ] Do not infer that the absence of events means the absence of issues.
- [ ] Limit duration and storage when enabling start/end on systems creating many virtual threads.
- [ ] When running JDK 24+, interpret pinned events according to JEP 491 changes; monitor pinning has been eliminated.

## References

- [Virtual Threads — Java SE 21 Guide](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html): the four JFR events, default states, pinning threshold, and how to print events.
- [Flight Recorder Configurations — Java SE 21](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-configurations.html): `default.jfc`, `profile.jfc`, recording configurations, and creating custom configurations.
- [The `jfr` Command — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html): `jfr configure`, `jfr summary`, `jfr print`, and `jfr metadata`.
- [RecordingStream — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html): configuring and consuming events using the JFR API.
- [JDK 21 VirtualThread implementation](https://github.com/openjdk/jdk21/blob/master/src/java.base/share/classes/java/lang/VirtualThread.java): where the runtime emits start/end and submit-failed events.
- [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): changes from JDK 24 affecting interpretation of monitor-related pinning.
