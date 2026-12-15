# Detecting Long-Held Monitor Regions or I/O Inside Monitors

A `synchronized` region can become a bottleneck when a thread holds a monitor for a long time, forcing other threads to wait to enter the same critical section. A more notable situation is when code performs potentially blocking operations such as HTTP calls, database queries, file reads, or waiting on external services while still holding the monitor.

To find the exact cause, you need to distinguish three time intervals: the time a thread waits to acquire the monitor, the time a thread actually holds the monitor, and the time a thread is blocked on I/O. JDK Flight Recorder (JFR), JDK Mission Control (JMC), thread dumps, and application-level measurements can be combined to identify the problematic code region.

## 1. Recognizing Symptoms of Long-Held Monitors

Common symptoms:

- Request latency increases even though CPU is underutilized.
- Multiple threads are in the `BLOCKED` state, waiting on the same monitor.
- Certain monitor classes appear frequently in lock contention reports.
- A group of threads waits for a long time at the same line of code or method.
- While one thread performs I/O, multiple other threads cannot update or read state protected by the same monitor.
- With virtual threads on JDK 21–23, blocking inside `synchronized` can also hold carrier platform threads due to pinning.

Example:

```java
class ProfileService {
    private final Object lock = new Object();
    private Profile cached;

    Profile load(String userId) throws Exception {
        synchronized (lock) {
            if (cached == null) {
                // Calling an external service while holding the monitor.
                cached = fetchFromRemoteService(userId);
            }
            return cached;
        }
    }

    private Profile fetchFromRemoteService(String userId) throws Exception {
        // Represents an HTTP or database call that may wait for a long time.
        return remoteClient.fetch(userId);
    }
}
```

If `fetchFromRemoteService` takes 800 ms, every thread needing the `lock` monitor must wait during that interval. The problem is not only that the first request is slow; other requests are also queued even though they might only need to read cached data.

Seeing many `BLOCKED` threads does not automatically mean there is I/O inside `synchronized`. The thread holding the monitor might be running computations, handling logging, or waiting on another lock. You need to inspect stack traces and actual durations to determine the cause.

## 2. Distinguishing Types of Monitor-Related Waits

Monitor states and events do not have the same meaning:

| State/Event | Meaning | What to Check |
|---|---|---|
| Thread state `BLOCKED` | Thread is waiting to enter or re-enter a monitor | The thread owning the monitor and the waiting location |
| JFR `jdk.JavaMonitorEnter` | Records the time a thread was blocked trying to enter a monitor held by another thread | Waiting thread's stack trace, monitor class, and `previousOwner` |
| JFR `jdk.JavaMonitorWait` | Records a thread calling `Object.wait()` and sitting in the monitor's wait set | Wait condition, notifier, timeout, and notify logic |
| JFR `jdk.SocketRead` / `jdk.SocketWrite` | Time waiting on socket read/write | Network, remote service, and call stack |
| JFR `jdk.FileRead` / `jdk.FileWrite` | Time reading/writing files | File system, storage, and call stack |
| JFR `jdk.VirtualThreadPinned` | Virtual thread was pinned to its carrier longer than the recording threshold | Stack trace and pinning cause on the corresponding runtime |

`JavaMonitorEnter` is a key event for analyzing contention: it measures how long a thread waits to acquire a monitor, not directly how long a thread owns the monitor. The event includes a `previousOwner` field to identify the thread that held the monitor previously. The accompanying stack trace primarily shows where the thread is waiting.

`JavaMonitorWait` relates to `Object.wait()`. When calling `wait()`, the thread places itself into the wait set and releases that object's monitor; it must reacquire the monitor before continuing after being woken up. This is condition-based waiting, which differs from a thread being blocked trying to enter a `synchronized` block.

Properly distinguishing wait types prevents misreading a thread waiting on `notify` as a thread blocked by an owner holding a monitor too long.

## 3. Using JFR to Record Lock Contention

JFR can record how long a thread is blocked, stack traces, monitor types, and the previous owning thread. This is a practical way to detect monitor contention in a running application.

You can start a short recording using `jcmd`:

```bash
jcmd <pid> JFR.start name=MonitorIO settings=profile duration=2m filename=monitor-io.jfr
```

Where:

- `<pid>` is the process ID of the JVM to observe.
- `settings=profile` collects more data than the default configuration, suitable for a short diagnostic run.
- `duration=2m` limits the recording duration to two minutes.
- `filename` is the output recording file written upon completion.

Once the recording completes, you can inspect the relevant events:

```bash
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.SocketRead,jdk.SocketWrite,jdk.FileRead,jdk.FileWrite,jdk.VirtualThreadPinned --stack-depth 64 monitor-io.jfr
```

You can view a recording summary before inspecting details:

```bash
jfr summary monitor-io.jfr
```

If you need to observe lock contention shorter than the default threshold, you can lower the threshold for a short recording:

```bash
jcmd <pid> JFR.start name=ShortLockCheck settings=profile duration=30s filename=short-lock-check.jfr jdk.JavaMonitorEnter#threshold=5ms jdk.JavaMonitorWait#threshold=5ms
```

Common JFR configurations typically omit events shorter than a certain threshold (often 20 ms in the default configuration for relevant application events). Lowering the threshold reveals shorter waits but generates more data and can increase overhead. Start with a short recording, monitor the impact, and only lower the threshold if current data is insufficient to locate the issue.

## 4. Analyzing JavaMonitorEnter and Identifying the Lock-Holding Thread

A `jdk.JavaMonitorEnter` event typically provides key fields:

- `duration`: how long the thread waited to acquire the monitor.
- `monitorClass`: class of the object used as the monitor.
- `previousOwner`: thread that owned the monitor before the waiting thread acquired the lock.
- `eventThread`: thread waiting for the monitor.
- `stackTrace`: code location where the thread attempted to enter the monitor.
- `address`: monitor identifier within the recording scope, useful for correlating events.

When analyzing, group events by `monitorClass`, total wait time, wait count, and maximum duration. A monitor with many short events can be noteworthy if total wait time is high; a very long single event should also be checked even if occurrences are rare.

Example event illustration:

```text
jdk.JavaMonitorEnter {
  duration = 240 ms
  monitorClass = com.example.ProfileService
  previousOwner = "request-17"
  eventThread = "request-42"
  stackTrace = [
    com.example.ProfileService.load(String) line: 18
    com.example.ProfileController.getProfile(String) line: 31
  ]
}
```

In this example, `request-42` waited 240 ms to enter the `ProfileService` monitor; thread `request-17` was the previous owner. The event's stack trace shows where the thread waited for the lock, not which exact line of code the owner was executing during the entire 240 ms interval.

To find the owner:

1. Get the thread name or ID from `previousOwner`.
2. Check other events at the same timestamp to see if the owner was performing socket/file I/O, sleeping, or executing a blocking operation.
3. Compare with thread dumps or execution samples around that timestamp.
4. Open Lock Instances in JMC to see which monitors have many waiting threads and related stack traces.
5. Cross-reference the stack traces with the actual `synchronized` code to identify which section holds the monitor.

Do not infer lock hold duration by taking the duration of a single `JavaMonitorEnter` event. That duration is the waiting thread's wait time, not the time the owner held the monitor. Multiple threads can wait on the same owner, and the cumulative wait time can exceed the actual duration the monitor was held.

## 5. Using JDK Mission Control to View Lock Instances

JMC provides an interface for analyzing JFR recordings. When opening a recording file:

1. Select Automated Analysis Results to inspect prominent performance indicators.
2. Open the Lock Instances section to inspect contended monitors.
3. Sort by total blocked time or blocked count.
4. Select a lock to inspect waiting thread stack traces and owner information when provided by events.
5. Check whether stack traces cluster around a specific method, logger, cache, or shared object.

For example, if a `Logger` monitor appears with a high blocked count, multiple threads may be contending during logging. If the monitor belongs to a service or cache, check whether the code calls network, database, or file I/O while holding the monitor.

Lock Instances shows where threads wait for a monitor. It is a starting point to locate the owner and critical section; do not conclude which method holds the lock for a long time based solely on the monitor's class.

## 6. Detecting I/O While Holding a Monitor

One detection method is correlating monitor events with I/O events by thread and time:

- `jdk.SocketRead` and `jdk.SocketWrite` indicate socket read/write duration.
- `jdk.FileRead` and `jdk.FileWrite` indicate file read/write duration.
- `jdk.JavaMonitorEnter` indicates which thread is waiting on a monitor and its previous owner.
- `jdk.VirtualThreadPinned` helps identify some cases where a virtual thread is pinned while blocking.

Inspection workflow:

1. Find `JavaMonitorEnter` events with large durations.
2. Note `previousOwner`, monitor class, and event timestamp.
3. Find I/O events on the same owner thread with overlapping timestamps.
4. Inspect the stack trace of the I/O event to determine the call stack.
5. Open the owner's code to confirm whether the I/O call is inside the `synchronized` region holding that monitor.

For example, if the owner is executing `ProfileService.load()` and at the same time has a `SocketRead` event in `HttpClient.send()`, that is a sign to check whether the HTTP call lies inside a `synchronized` block.

JFR records I/O events supported by runtime or library instrumentation. Not every type of I/O, native call, or driver appears under the same event. Not seeing `SocketRead` or `FileRead` does not prove the code performs no I/O; inspect stack traces, libraries, drivers, and appropriate observability tools.

### 6.1. Example of Code to Check

```java
class SettingsService {
    private final Object lock = new Object();
    private Settings current;

    Settings getSettings() throws Exception {
        synchronized (lock) {
            if (current == null) {
                current = loadFromRemote();
            }
            return current;
        }
    }

    private Settings loadFromRemote() throws Exception {
        return httpClient.fetchSettings();
    }
}
```

If `loadFromRemote()` waits on the network, the monitor remains held for the entire wait. JFR may show other threads blocked trying to enter the monitor, while simultaneously recording socket events on the owner. Combining both sources of information confirms I/O is part of the critical section.

A typically better design is to snapshot or check state inside the monitor, perform I/O outside, and reacquire the lock to update:

```java
Settings getSettings() throws Exception {
    synchronized (lock) {
        if (current != null) {
            return current;
        }
    }

    Settings loaded = loadFromRemote();

    synchronized (lock) {
        if (current == null) {
            current = loaded;
        }
        return current;
    }
}
```

This example avoids holding the monitor while waiting on the network. If multiple threads load data concurrently while the cache is empty, multiple concurrent requests may occur; if business requirements demand only a single load, add separate coordination such as a shared `Future` or a loading state. Do not expand a `synchronized` region to cover I/O solely to avoid duplicate requests without evaluating the impact on other threads.

## 7. Thread Dumps to Inspect State at a Point in Time

Thread dumps help inspect stack traces and thread states at the time of sampling. You can use:

```bash
jcmd <pid> Thread.print -l
```

The `-l` option includes information about ownable synchronizers in `java.util.concurrent`. Traditional thread dumps also show monitor states and where threads are waiting.

For applications using virtual threads on Java 21, you can generate a dump that includes virtual threads:

```bash
jcmd <pid> Thread.dump_to_file -format=text threads.txt
```

Or in JSON format for analysis by other tools:

```bash
jcmd <pid> Thread.dump_to_file -format=json threads.json
```

In JDK 21, `Thread.dump_to_file` includes virtual threads but does not provide full object monitor/lock details like traditional HotSpot thread dumps. Therefore, use it to inspect virtual thread stacks and states; use JFR and appropriate lock information to analyze contention.

A thread dump is a snapshot at a single moment. Seeing one thread inside a `synchronized` method is not enough to conclude that the method holds the monitor for a long time. You can take multiple dumps spaced closely apart and compare states and stack traces; JFR is better suited to quantify duration and frequency over an observation window.

## 8. Measuring Monitor Hold Duration Directly When Needed

The JFR `JavaMonitorEnter` event measures time spent waiting to acquire a monitor, not directly how long a piece of code holds the monitor. If you need to measure a critical section owned by the application accurately, you can create a custom JFR event or add controlled instrumentation.

Custom event example:

```java
import jdk.jfr.Category;
import jdk.jfr.Event;
import jdk.jfr.Label;
import jdk.jfr.Name;
import jdk.jfr.StackTrace;

@Name("com.example.CriticalSection")
@Label("Critical Section Duration")
@Category({"Application", "Synchronization"})
@StackTrace(false)
class CriticalSectionEvent extends Event {
    @Label("Section")
    String section;
}
```

Use the event inside the `synchronized` region to measure execution time while the monitor is held:

```java
void reserve(int quantity) {
    synchronized (lock) {
        CriticalSectionEvent event = new CriticalSectionEvent();
        event.section = "inventory.reserve";
        boolean recording = event.isEnabled();

        if (recording) {
            event.begin();
        }

        try {
            if (quantity <= 0 || available < quantity) {
                return;
            }
            available -= quantity;
        } finally {
            if (recording) {
                event.end();
                if (event.shouldCommit()) {
                    event.commit();
                }
            }
        }
    }
}
```

This event measures the instrumented body after acquiring the monitor and ends before exiting the `synchronized` region. It helps distinguish lock hold time from lock wait time. Set a threshold for the custom event in JFR so only regions exceeding the monitored threshold are saved.

Instrumentation has overhead and can slightly alter execution timing. Add it only to suspected regions or enable it during diagnostic phases; avoid creating events for every very short operation if that data is unnecessary.

## 9. Notes When Using Virtual Threads

If the application runs Java 21–23, a virtual thread can be pinned to its carrier platform thread when performing a blocking operation inside a `synchronized` method/block. The JFR `jdk.VirtualThreadPinned` event is used to identify pins exceeding the recording threshold; the default configuration typically uses a 20 ms threshold.

However, monitor hold duration must be distinguished from pinning:

- Monitor contention occurs when another thread must wait to acquire the same monitor.
- Pinning occurs when a virtual thread cannot yield its carrier during a blocking situation.
- A short `synchronized` region that only updates in-memory data is not automatically an issue.
- A `synchronized` region with prolonged I/O can cause contention; on JDK 21–23 it can also cause pinning.

Starting in JDK 24, JEP 491 allows virtual threads to yield their carrier when blocking inside a `synchronized` method/block, so monitor-related pinning has been addressed. Pinning can still occur in other situations, such as native methods or foreign functions. Therefore, when diagnosing an application running on a newer JDK, do not treat every pinning event as proof that `synchronized` caused it.

Source code compiled for Java 21 can run on a newer runtime. Pinning behavior depends on the actual JDK runtime; check `java --version` of the environment experiencing the issue before applying conclusions.

## 10. Practical Diagnostic Workflow

You can follow this sequence:

1. **Confirm symptoms:** record timestamps of latency spikes, throughput drops, or queued requests.
2. **Record JFR:** run a short recording with the `profile` configuration while the issue is occurring.
3. **Locate contention:** inspect `JavaMonitorEnter`, duration, monitor class, stack trace, and `previousOwner`.
4. **Locate I/O:** correlate socket/file events on the owner thread within the same time window.
5. **Inspect stacks:** use JMC Lock Instances and thread dumps to identify code holding or waiting on monitors.
6. **Measure critical sections:** if the duration the owner holds the lock is not yet determined, instrument a custom JFR event around the exact suspected region.
7. **Fix the root cause:** separate I/O from the monitor when invariants allow, reduce lock hold time, or change the coordination structure.
8. **Record JFR again:** compare before and after recordings under the same workload to verify contention, I/O wait, and latency have decreased.

Do not draw conclusions from a single event or a single thread dump. Look for recurring patterns over a period of realistic load, then correlate timestamps, owner threads, monitors, and stack traces.

## 11. Common Diagnostic Mistakes

| Misconception | Why It Is Inaccurate | Correct Approach |
|---|---|---|
| `JavaMonitorEnter` duration is lock hold time | It is the time a thread waited to enter the monitor | Use `previousOwner` to find the owner; instrument the critical section if direct hold time is needed |
| `JavaMonitorWait` covers all waits to enter `synchronized` | This event relates to `Object.wait()` | Use `JavaMonitorEnter` to analyze contention when entering a monitor |
| No I/O events means no I/O | Events have thresholds and specific instrumentation scope | Check thresholds, stack traces, native code, and drivers |
| One thread dump proves a monitor is held long | A dump is only a snapshot at one point in time | Compare multiple dumps or use JFR to measure duration |
| A `BLOCKED` thread is always the root cause | That is the waiting thread; the cause may lie in the owner | Find `previousOwner` and analyze the owner's stack |
| Every `synchronized` must be replaced with `ReentrantLock` | Short critical sections still fit monitors; newer runtimes addressed monitor-related pinning | Measure and only modify regions causing contention or needing special synchronization requirements |
| Lower JFR threshold is always better | Capturing more events enlarges recordings and increases overhead | Start with default settings; only lower thresholds in short diagnostic runs |

## 12. Principles for Applying to Java 21

When investigating long-held monitor regions or I/O inside them, combine JFR, JMC, and thread dumps rather than relying on a single indicator. `JavaMonitorEnter` points to where threads wait and the previous owner; socket/file events show what the thread was doing during the relevant interval; custom JFR events can directly measure hold duration for application-controlled critical sections.

If the runtime is JDK 21–23, pay extra attention to `jdk.VirtualThreadPinned` when the application uses virtual threads. If the runtime is JDK 24 or later, monitor-related pinning has been addressed by JEP 491, but lock contention and long monitor hold durations can still reduce throughput.

The goal of diagnosis is to pinpoint the exact critical section causing waits, determine what work it performs while holding the monitor, and make minimal changes to preserve invariants and reduce wait times for other threads.

## References

- [Oracle Java SE 21 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/21/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [Oracle Java SE 21 — The jcmd Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)
- [Oracle Java SE 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Oracle Java SE 21 API — Thread.State](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.State.html)
- [Oracle Java SE 21 API — jdk.jfr](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/package-summary.html)
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
