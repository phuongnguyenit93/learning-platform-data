# Observing Virtual Threads with JFR and Supported Thread Dumps

Virtual threads allow an application to create vast numbers of Java threads without holding a dedicated platform thread for each task during wait times. When a virtual thread executes Java code, it is mounted onto a carrier thread (a platform thread). When encountering a blocking operation where the JVM and library support unmounting, the virtual thread can yield its carrier so the carrier can run another virtual thread. Consequently, an application's virtual thread count can be much larger than its carrier thread count.

This characteristic changes how runtime observability works. Traditional thread dumps focus on platform threads and do not always list all virtual threads completely. JDKs supporting virtual threads provide a JSON thread dump format via `jcmd Thread.dump_to_file`; Java Flight Recorder (JFR) provides events to observe virtual thread lifecycles, pinning, and certain scheduler-related activities. Combine both tools: JFR for timelines and behavior over time, and JSON thread dumps for a point-in-time snapshot of virtual thread stacks.

This lesson explains how to collect and read both data sources, distinguish virtual threads from carrier threads, recognize pinning across JDK versions, and follow an investigation workflow when an application has many virtual threads yet poor throughput or latency.

## 1. Virtual thread execution model

### 1.1 Virtual threads and platform threads

A platform thread is typically bound to an OS thread for most of its lifecycle. A virtual thread is a Java thread scheduled by the JVM onto a set of carrier platform threads. When a virtual thread executes Java code, it runs on a carrier; when it unmounts, the carrier can continue executing another virtual thread.

```mermaid
flowchart TD
    A[Virtual thread task A] --> M[Mount onto carrier]
    B[Virtual thread task B] --> M2[Mount onto carrier]
    M --> C[Carrier platform thread 1]
    M2 --> D[Carrier platform thread 2]
    C --> E{Does task A block with unmount support?}
    E -- Yes --> F[Unmount A, release carrier]
    F --> G[Carrier runs another virtual thread]
    E -- No / pinned --> H[Carrier stays occupied]
```

A virtual thread keeps its own Java identity across mounts and unmounts. The carrier thread can change across resumptions; do not rely on thread affinity or assume a virtual thread always runs on the same platform thread.

### 1.2 Mount and unmount

- **Mount:** the JVM attaches a runnable virtual thread to a carrier thread to execute Java code.
- **Unmount:** the JVM detaches the virtual thread from its carrier when the virtual thread yields execution via a supported mechanism.
- **Carrier thread:** the actual platform thread used by the scheduler to run a virtual thread.
- **Scheduler:** the runtime component that distributes runnable virtual threads onto carrier threads.

Wait operations such as many JDK I/O APIs, `LockSupport.park()`, or `Thread.sleep()` can allow a virtual thread to unmount. Not every blocking call can unmount; native/foreign calls and certain special states can keep a virtual thread attached to its carrier.

### 1.3 Why are dedicated observability tools needed?

A server may have tens of thousands or more virtual threads waiting on I/O, yet only a small group of carrier threads. Looking only at traditional thread dumps or platform thread metrics may show few threads and miss the multitude of waiting virtual threads.

APIs and utilities designed before virtual threads also have limitations:

- Traditional thread dumps are not a complete source for listing every virtual thread.
- `ThreadMXBean` mainly manages and tracks platform threads, not a full inventory of virtual threads.
- `Thread.getAllStackTraces()` does not provide a complete list of virtual threads.
- Carrier thread count does not represent the number of existing virtual thread tasks.

To observe virtual threads, use JFR and the JSON thread dumps supported by an appropriate JDK.

## 2. Java Flight Recorder for virtual threads

### 2.1 What is JFR?

Java Flight Recorder is an event-recording system built into the JVM. JFR stores timestamped events with metadata, such as compilation, GC, thread states, allocations, lock contention, and virtual-thread-related events. Recordings can run for a short window or continuously depending on configuration.

JFR is well-suited for answering time-based questions:

- At what rate does the application start and terminate virtual threads?
- Are any virtual threads pinned when performing blocking operations?
- On which stack trace does pinning occur, and how long does it last?
- Do virtual thread events coincide with latency spikes, CPU rises, or scheduler pressure?
- How do thread conditions change before, during, and after an incident?

JFR does not automatically explain the business cause of each thread. Correlate events, stack traces, thread names, application logs, and workload.

### 2.2 Common virtual-thread events

JDKs supporting virtual threads provide several key events:

| JFR event | High-level meaning | Investigation questions |
|---|---|---|
| `jdk.VirtualThreadStart` | A virtual thread started running. | How many tasks/threads are created? Is creation rate abnormal? |
| `jdk.VirtualThreadEnd` | A virtual thread ended. | Are threads/tasks completing or living too long? |
| `jdk.VirtualThreadPinned` | A virtual thread was pinned for a configured duration. | On which stack, in which operation, and for how long was the thread pinned? |
| `jdk.VirtualThreadSubmitFailed` | Submitting a virtual thread to the scheduler failed. | Is the scheduler/runtime hitting submit errors or shutdown states? |

Events and fields can vary across JDKs. Some newer releases add events for observing mount/unmount or scheduler behavior; only rely on events actually present in the running runtime. `jfr metadata` lists events and schemas in the current recording/JDK.

### 2.3 Start/end events and event volume

Virtual threads are designed for creating many lightweight threads. If an application spawns millions of short tasks, `VirtualThreadStart` and `VirtualThreadEnd` can fire at high frequency. Recording every event with full stack traces can inflate recording size and overhead.

When enabling JFR:

- Pick a recording duration suited to the incident.
- Enable only needed events and stack traces.
- Consider filtering by event threshold when available.
- Avoid leaving detailed recordings running too long when event rates are very high.
- Verify file size and recording impact under a representative workload.

### 2.4 Pinning events and thresholds

`jdk.VirtualThreadPinned` records situations where a virtual thread is pinned while performing a potentially blocking operation. The event is typically threshold-driven; pins shorter than the threshold may not appear. Default thresholds and enabled status depend on the JDK/JFR configuration.

If investigating short pins, you can create a custom JFR configuration enabling the event with a lower threshold, keeping event volume in mind. In JDK Mission Control (JMC), inspect timestamps, durations, and stack traces of recorded events.

Absence of `VirtualThreadPinned` in a recording does not prove the application has no scheduler or blocking issues. The event might be disabled, the threshold too high, the recording window misaligned with the incident, or the root cause unrelated to pinning.

## 3. Recording JFR on a running application

### 3.1 Starting a recording with jcmd

On a JDK supporting JFR, find the application's PID and run:

```bash
jcmd <pid> JFR.start name=virtual-threads settings=profile duration=60s filename=virtual-threads.jfr
```

This command starts a recording named `virtual-threads` using the `profile` configuration, stops automatically after 60 seconds, and writes to `virtual-threads.jfr`. Syntax/settings may vary by JDK; check process help:

```bash
jcmd <pid> help JFR.start
```

If manual recording and stopping after collecting enough data is needed:

```bash
jcmd <pid> JFR.start name=virtual-threads settings=profile filename=virtual-threads.jfr
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=virtual-threads filename=virtual-threads.jfr
jcmd <pid> JFR.stop name=virtual-threads
```

Verify `JFR.dump` and `JFR.stop` syntax for your JDK. Do not combine an automatic `duration` recording with assumptions that it remains active after expiration.

### 3.2 Starting a recording at application startup

You can use a startup option:

```bash
java -XX:StartFlightRecording=name=virtual-threads,settings=profile,filename=virtual-threads.jfr,dumponexit=true -jar app.jar
```

This is useful when observing startup, warmup, or issues occurring right as the application launches. In production, manage recordings per operational policy and disk limits.

### 3.3 Viewing summary and metadata

Once you have the file:

```bash
jfr summary virtual-threads.jfr
jfr metadata virtual-threads.jfr
```

`summary` reports recording duration and event counts. `metadata` shows which events exist and their recorded fields. This step is essential before writing event filters because event lists can differ across JDKs.

### 3.4 Printing virtual-thread events

On runtimes with basic events:

```bash
jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed virtual-threads.jfr
```

Specifying events keeps output concise compared to printing the entire recording. Further filtering can be done in JMC or suitable JFR processing tools. Do not assume every event carries identical fields or stack traces across all configurations.

## 4. Creating a JFR configuration focused on pinning

### 4.1 Why create a custom configuration?

The `profile` configuration is designed to collect broad general performance metrics. For a specific pinning investigation, you may want to ensure `jdk.VirtualThreadPinned` is enabled with an appropriate threshold.

A custom configuration can be derived from an existing one using `jfr configure` (exact syntax depends on JDK):

```bash
jfr configure --input profile.jfc --output virtual-threads.jfc jdk.VirtualThreadPinned#enabled=true jdk.VirtualThreadPinned#threshold=10ms
```

If the JDK rejects an option or event name, check `jfr configure --help` and `jfr metadata` on that runtime. Do not copy a configuration from another JDK without verifying the schema.

### 4.2 Choosing a threshold

Lower thresholds capture shorter pinning events but increase event volume. Higher thresholds retain only long pins, which is helpful when hunting severe pauses/latencies yet may miss frequent short pins.

Choose a threshold based on your question:

- Investigating a single very long pin: use a higher threshold to reduce noise.
- Investigating many short pins causing carrier exhaustion: lower the threshold for a bounded-duration recording.
- Comparing before and after a change: keep thresholds and recording settings identical across runs.

### 4.3 Reading pinning event stack traces

Stack traces usually show where the virtual thread was when pinned. Focus on:

- Native methods or foreign-function calls.
- Blocking call paths inside monitor-holding regions.
- Frameworks or libraries invoking native code underneath.
- Code holding locks while performing I/O or long waits.

The stack trace shows where pinning occurred, yet you must read the call chain to find the root cause. An application method might simply be the caller of a library keeping the virtual thread pinned.

## 5. Pinning and differences across JDK versions

### 5.1 What is pinning?

A virtual thread is **pinned** when it cannot unmount from its carrier during a given execution span. If the virtual thread blocks while pinned, the carrier thread is held as well rather than returning to the scheduler to run another virtual thread.

Prolonged pinning can reduce available carriers, grow runnable queues, and elevate latency. A few short pin events do not necessarily constitute an incident; evaluate duration, frequency, carrier count, and workload.

### 5.2 JDK 21 through JDK 23

In early virtual thread releases (JDK 21–23), a common pinning scenario occurs when a virtual thread blocks while holding an intrinsic monitor, such as inside a `synchronized` method or block. Native methods can also pin virtual threads.

Example:

```java
private final Object lock = new Object();

void callRemoteService() {
    synchronized (lock) {
        // Assume this call blocks for a long time.
        blockingOperation();
    }
}
```

On JDK 21–23, if `blockingOperation()` genuinely blocks while the virtual thread holds the monitor, the virtual thread can be pinned onto its carrier. This is particularly detrimental when critical sections contain network I/O or long waits.

### 5.3 JDK 24 and later and JEP 491

JEP 491, implemented in JDK 24, changes how virtual threads interact with intrinsic monitors: a virtual thread is no longer pinned merely for blocking inside a `synchronized` method or block. This eliminates a common pinning source from JDK 21–23.

Native methods and foreign-function calls can still pin virtual threads because the JVM cannot always detach a virtual thread from its carrier while native code uses that thread's state. Therefore, on JDK 24+, still monitor `jdk.VirtualThreadPinned` and investigate native/foreign calls or special cases.

JDK 24 reducing `synchronized` pinning does not make holding monitors during I/O free. Other threads still cannot acquire that monitor until the critical section ends; application-level lock contention can still happen even though the carrier is released.

### 5.4 Interpreting pinning events by JDK

| Runtime | What to watch for |
|---|---|
| JDK 21–23 | Blocking inside `synchronized` can pin; native methods can also pin. |
| JDK 24+ | JEP 491 eliminates pinning from blocking while holding an intrinsic monitor; native/foreign calls still require attention. |
| Other JDKs or vendor builds | Confirm exact release, backports, and event support of that runtime. |

Do not apply the rule "remove `synchronized` from every blocking path" blindly across all JDKs as an immutable law. Identify the runtime version, measure pinning events, and still keep critical sections short to avoid ordinary contention.

## 6. JSON thread dumps for virtual threads

### 6.1 Why is a supported format needed?

Traditional thread dumps were designed mainly around platform threads. When an application runs thousands or millions of virtual threads, legacy dump formats are not a complete way to inspect all virtual threads.

JDK 21 and later provide `jcmd Thread.dump_to_file` with JSON format for thread observability, including virtual threads. Use JSON when you need a snapshot of virtual threads for tool-assisted processing.

### 6.2 Capturing a JSON thread dump

```bash
jcmd <pid> Thread.dump_to_file -format=json virtual-threads.json
```

Check process help if syntax varies:

```bash
jcmd <pid> help Thread.dump_to_file
```

The command writes a thread dump snapshot to a file. For applications with very large virtual thread counts, files can grow huge and collection can take time; choose timing and storage locations with adequate capacity.

### 6.3 JSON contents

JSON dumps can be parsed by scripts or tools to group threads by state and stack trace. Exact JSON structures/fields depend on the JDK; inspect the output or runtime documentation instead of assuming a fixed schema.

Useful diagnostic fields include:

- Thread name or identifier.
- Whether the thread is virtual or platform per the dump schema.
- Thread state at the snapshot moment.
- Stack trace indicating where the thread is running or waiting.
- Carrier relationships/metadata if provided by the runtime and format.

Do not assume JSON dumps always contain full monitor ownership, locked synchronizer details, or all metadata that `jcmd Thread.print -l` provides for platform threads. The JSON format is built to handle large numbers of virtual threads; its goals and detail level differ from traditional dumps.

### 6.4 JSON dumps are snapshots, not timelines

A thread dump shows the state at roughly the moment it was taken. It does not tell you how long a virtual thread has waited, how many times it mounted/unmounted, or what events happened earlier.

For a timeline, use JFR. To understand exact state at the moment of an incident, use a JSON thread dump. The two sources complement each other.

## 7. Traditional thread dumps and APIs that do not cover virtual threads

### 7.1 `jcmd Thread.print` and `jstack`

Traditional commands remain useful for viewing platform threads, carrier threads, VM threads, monitor contention, and stack traces:

```bash
jcmd <pid> Thread.print -l
```

Or:

```bash
jstack -l <pid>
```

However, do not use them as the sole source to inventory all virtual threads. Traditional dumps do not list virtual threads as completely as supported JSON dumps do.

### 7.2 ThreadMXBean

`ThreadMXBean` remains helpful for tracking platform threads, CPU time, and some monitor/synchronizer data depending on implementation. It is not a full statistical tool for virtual threads. Thus, thread counts from `ThreadMXBean` must not be reported as total Java threads when the application uses virtual threads.

### 7.3 `Thread.getAllStackTraces()`

This API does not provide a complete snapshot of virtual threads. If you need to observe virtual threads, use JSON dumps via `jcmd` or JFR instead of relying on `Thread.getAllStackTraces()`.

### 7.4 Which dump should you use?

| Question | Appropriate tool |
|---|---|
| Which virtual threads are waiting and what are their stacks? | `jcmd Thread.dump_to_file -format=json`. |
| Which carrier/platform threads are running or blocked on monitors? | `jcmd Thread.print -l` or `jstack -l`. |
| When did pinning occur, for what duration, and on which stack? | JFR `jdk.VirtualThreadPinned`. |
| At what frequency are virtual threads starting/ending? | JFR `jdk.VirtualThreadStart` and `jdk.VirtualThreadEnd`. |
| Did the scheduler or runtime suffer submit failures? | JFR `jdk.VirtualThreadSubmitFailed` if supported. |
| Total active business virtual-thread tasks? | Application-managed metrics/counters; do not infer from platform thread counts. |

## 8. Practice: application creating many virtual threads

### 8.1 I/O-bound workload example

The following example creates one virtual thread per task. Tasks wait using `Thread.sleep()` to simulate wait times; real applications might wait on network/database I/O using virtual-thread-supported APIs.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class VirtualThreadWorkload {
    public static void main(String[] args) throws InterruptedException {
        int taskCount = 10_000;

        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < taskCount; i++) {
                int taskId = i;
                executor.submit(() -> {
                    try {
                        Thread.sleep(200);
                        if (taskId % 1_000 == 0) {
                            System.out.println("completed " + taskId);
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                });
            }
        }
    }
}
```

`newVirtualThreadPerTaskExecutor()` creates one virtual thread per submitted task. This example intentionally uses a bounded task count; in production, still limit downstream resources such as connection pools, request rates, and queues. Virtual threads are cheaper than platform threads, yet they do not make databases, remote services, or file descriptors infinite.

### 8.2 Running the application and recording JFR

Compile and run on a virtual-thread-capable JDK, such as JDK 21 or later:

```bash
javac VirtualThreadWorkload.java
java VirtualThreadWorkload
```

To observe a long-running application, run it in one terminal and start a recording from another terminal:

```bash
jcmd <pid> JFR.start name=vt settings=profile duration=60s filename=vt.jfr
```

After recording, inspect summary and events:

```bash
jfr summary vt.jfr
jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned vt.jfr
```

In a workload using only `Thread.sleep()` without holding monitors, do not expect pinning events solely because there are many virtual threads. The goal is confirming starts/ends and observing activity over time.

### 8.3 Capturing a JSON thread dump while the workload runs

While the application has many waiting tasks:

```bash
jcmd <pid> Thread.dump_to_file -format=json vt-threads.json
```

Open the file in a JSON viewer or supporting tool. Look for virtual threads in waiting states, repeated stack-trace groups, and active tasks. If the application finishes all tasks before the dump, the snapshot may no longer contain the virtual threads you wanted to inspect; take the dump while the workload is active.

## 9. Practice: identifying pinning

### 9.1 Illustrating a synchronized region with blocking

```java
final class PinnedExample {
    private final Object lock = new Object();

    void runTask() {
        synchronized (lock) {
            try {
                Thread.sleep(500);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

On JDK 21–23, a virtual thread blocking while holding a monitor can be pinned. On JDK 24 and later, JEP 491 allows virtual threads to unmount when blocking inside an intrinsic monitor; however, the monitor remains held during the sleep, so other threads needing `lock` can still be blocked.

This example uses `sleep()` to illustrate version differences, not to recommend placing sleeps or I/O inside critical sections. In real code, keep `synchronized` blocks short and avoid performing I/O while holding monitors.

### 9.2 Native/foreign calls

Native methods or foreign-function calls can keep a virtual thread attached to its carrier because the JVM cannot always detach the thread from active native state. If JFR reports `VirtualThreadPinned`, inspect the stack trace to locate native boundaries or libraries calling native code underneath.

### 9.3 Reading pinning events

When JFR records `jdk.VirtualThreadPinned`, examine:

- Timestamp and duration of the event.
- Virtual thread stack trace.
- Thread name/identifier and related business task if recorded.
- Event count over a window, not just a single isolated event.
- Correlation with CPU, request latency, carrier availability, and scheduler activity.

One long pin event can be a significant cause; many short events can accumulate into carrier pressure. Look at their ratio relative to total tasks and active time.

## 10. Reading JFR with JDK Mission Control

JDK Mission Control (JMC) can open `.jfr` files and present events across timelines, tables, histograms, and stack traces. When investigating virtual threads:

1. Open the recording in JMC.
2. Confirm the recording time window covers the incident.
3. Locate virtual-thread event groups if supported by the JDK/recording.
4. Check start/end rates to detect task creation bursts or long-lived tasks.
5. Check `VirtualThreadPinned` and stack traces; group by method or package if supported.
6. Correlate CPU usage, thread states, GC pauses, and monitor contention.
7. Compare normal and abnormal intervals.

JMC displays only events that were actually recorded. If a tab or event type does not appear, check `jfr metadata`, recording settings, and JDK version before concluding the runtime lacks support.

## 11. Analyzing virtual thread counts vs. carrier thread counts

### 11.1 Do not compare the two numbers as the same quantity

A virtual thread is a Java-level unit of concurrency; a carrier is a platform-thread execution resource. For instance, 50,000 virtual threads may require far fewer carriers if most are waiting on unmountable I/O.

A low platform thread count does not prove an application has few tasks. Conversely, a large virtual thread count is not automatically a bug if tasks are mostly waiting and downstream resources have reasonable limits.

### 11.2 What causes pressure on carriers?

- Virtual threads pinned while blocking.
- CPU-bound work occupying carriers for long durations.
- Native/foreign calls running long and holding carriers.
- Scheduler lacking enough available carriers for runnable virtual threads.
- Blocking tasks using APIs unable to unmount.

Virtual threads make modeling concurrency convenient, yet they do not increase CPU core count. CPU-bound work remains bounded by actual compute capacity.

### 11.3 Limiting downstream resources

If every virtual thread opens a database connection or calls a remote service simultaneously, the system can overwhelm the database or service. Use semaphores, connection pools, rate limiters, or bounded resource pools to cap concurrency at the resources that truly need limits.

Do not use a large fixed thread pool solely to cap virtual thread count. Virtual threads can exist in large numbers, whereas database/remote-call concurrency should be constrained by an abstraction representing that exact resource.

## 12. Workflow for investigating virtual thread incidents

1. Record JDK vendor, version, flags, and runtime environment.
2. Identify symptoms: elevated latency, reduced throughput, busy carriers, unfinished tasks, or prolonged native calls.
3. Start a JFR recording covering the incident window; enable needed virtual-thread events.
4. Use `jfr summary` and `jfr metadata` to confirm events were recorded and schemas are supported.
5. Analyze `VirtualThreadStart`/`End` to understand task creation rate and thread lifetimes.
6. Analyze `VirtualThreadPinned` alongside stack traces, durations, and JDK version.
7. Capture a JSON thread dump via `jcmd <pid> Thread.dump_to_file -format=json ...` while the issue is active.
8. Capture a traditional thread dump as well to inspect carrier/platform threads, VM threads, and monitor contention.
9. Correlate JFR, JSON dumps, classic dumps, application metrics, and downstream pool metrics.
10. Fix the specific root cause: native blocking, pinning, CPU-bound work, lock contention, or downstream limits; then re-measure.

## 13. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| `jstack` always shows all virtual threads. | Traditional thread dumps are incomplete sources; use JSON dumps via `jcmd` on supported JDKs. |
| `ThreadMXBean` reports total virtual thread count. | This API mainly tracks platform threads. |
| Carrier thread count equals virtual thread count. | Many virtual threads can be multiplexed onto a group of carriers. |
| Every blocking operation unmounts virtual threads. | Native/foreign calls and certain states can pin; unmounting depends on API/runtime. |
| `synchronized` always pins virtual threads on every JDK. | JDK 24 with JEP 491 eliminates pinning solely from blocking inside intrinsic monitors. |
| JDK 24 eliminates all pinning. | Native/foreign calls and special cases can still pin. |
| No `VirtualThreadPinned` means no issues exist. | The event might be disabled, threshold too high, or the cause lies in CPU/scheduler/downstream. |
| JFR only shows a current snapshot. | JFR records an event timeline; thread dumps are stack snapshots. |
| JSON thread dumps contain all monitor info of classic dumps. | Both formats serve different purposes; JSON focuses on virtual thread scale and should not be assumed to carry complete lock metadata. |
| Virtual threads are cheap so concurrency can be unbounded. | Databases, remote services, CPU, file descriptors, and memory remain finite. |

## 14. Data collection checklist

| Need to know | What to collect |
|---|---|
| Runtime version and features | `java -version`, JVM flags, vendor/build. |
| Virtual thread lifecycle | JFR `VirtualThreadStart` and `VirtualThreadEnd`. |
| Pinning | JFR `VirtualThreadPinned`, threshold, and stack trace. |
| Submit failures | JFR `VirtualThreadSubmitFailed` if supported by runtime. |
| Snapshot of all virtual threads | `jcmd <pid> Thread.dump_to_file -format=json <file>`. |
| Carrier/platform threads | `jcmd <pid> Thread.print -l` or `jstack -l`. |
| Actual events/schemas | `jfr summary` and `jfr metadata`. |
| Application impact | Request latency, throughput, queue depth, CPU, and downstream pool metrics. |

## 15. Key takeaways

- Virtual threads are mounted onto carriers to run Java code and can unmount when a blocking operation supports it.
- Carrier threads are platform threads; carrier count does not represent virtual thread count or active tasks.
- JFR provides lifecycle events such as `jdk.VirtualThreadStart` and `jdk.VirtualThreadEnd`, plus pinning and submit-failure events on supported JDKs.
- `jdk.VirtualThreadPinned` has thresholds/configurations; seeing no events does not prove absence of pinning.
- JDK 21–23 can pin virtual threads when blocking inside intrinsic monitors; JDK 24 with JEP 491 removes monitor-blocking pinning, yet native/foreign calls can still pin.
- JDK 21+ provides `jcmd <pid> Thread.dump_to_file -format=json ...` to capture virtual-thread-aware thread dumps.
- `jcmd Thread.print`, `jstack`, `ThreadMXBean`, and `Thread.getAllStackTraces()` are not complete sources for listing virtual threads.
- JSON thread dumps are snapshots; JFR is a timeline. Use both when state and history are needed.
- Inspect events/schemas with `jfr metadata`; event availability and fields vary across JDKs.
- JFR start/end events can generate large event volumes in short-task workloads; configure recordings selectively.
- Virtual threads do not increase CPU cores or downstream resource limits; rate limits, semaphores, and connection pools are still required.

When investigating applications using virtual threads, first identify the exact JDK and use the right tool for each question. JFR shows when virtual threads are created, terminated, or pinned; JSON thread dumps reveal which virtual threads are running or waiting at a snapshot; traditional thread dumps help examine carrier and platform threads. Combining these sources with latency and downstream metrics will reveal whether the bottleneck stems from pinning, CPU, the scheduler, or a resource tasks are waiting on.
