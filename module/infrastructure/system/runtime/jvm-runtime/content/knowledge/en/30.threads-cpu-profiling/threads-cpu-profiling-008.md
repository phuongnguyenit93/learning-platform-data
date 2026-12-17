# Monitoring Virtual Threads with JDK-Version-Appropriate Tooling

A virtual thread is a Java `Thread` object that does not map permanently to a single OS thread. The JVM schedules many virtual threads onto a smaller pool of platform threads called carrier threads. When a virtual thread waits on a JVM-supported blocking operation, it can typically unmount from its carrier so the carrier can execute another virtual thread. As a result, virtual thread counts can vastly exceed carrier and OS thread counts.

Observing virtual threads must match the JDK version. Legacy thread dump tools like `jstack`, `Thread.print`, and `ThreadMXBean` primarily reflect platform threads and are insufficient for inspecting all virtual threads. Starting in JDK 21, `jcmd Thread.dump_to_file` can generate plain or JSON thread dumps capable of listing virtual threads. Java Flight Recorder (JFR) adds events for virtual thread start/end, pinning, and submission failures; JDK Mission Control helps inspect those events on a timeline.

A key principle is never relying on thread count as a standalone metric. Combine thread dumps, JFR, CPU, queue latency, downstream wait times, and application metrics to distinguish healthy I/O-waiting workloads from scheduler saturation, pinning, or CPU saturation.

This lesson explains the virtual thread and carrier model, tooling changes across JDK versions, generating thread dumps, enabling JFR, reading pinning events, monitoring the scheduler, and building an investigation workflow for virtual-thread applications.

## 1. Virtual Thread and Carrier Thread Model

Virtual threads are managed and scheduled by the JVM. While running, a virtual thread is mounted onto a platform thread acting as its carrier. The carrier is the OS thread executing Java code at that moment.

~~~mermaid
flowchart TD
    A["Many virtual threads"] --> B["Virtual thread scheduler"]
    B --> C["Carrier platform thread 1"]
    B --> D["Carrier platform thread 2"]
    B --> E["Carrier platform thread N"]
    C --> F["OS thread"]
    D --> G["OS thread"]
    E --> H["OS thread"]
    I["Virtual thread awaits supported I/O"] --> J["Unmount from carrier"]
    J --> B
    K["Virtual thread ready to run"] --> B
~~~

A virtual thread does not own a dedicated OS thread for its lifetime. Upon unmounting, its Java execution state is saved so it can resume on another carrier when rescheduled.

### 1.1. Blocking and Unmounting

For JDK-supported blocking operations, a virtual thread can yield its carrier instead of tying up an OS thread while waiting. Common examples include many operations in `java.net`, `java.nio`, and `LockSupport`.

This makes virtual threads well suited for workloads with high concurrency where tasks spend most of their time awaiting I/O. Applications can sustain many waiting tasks without spawning a platform thread per task.

Not every blocking operation can unmount. Some native or foreign function calls hold the virtual thread attached to its carrier while running. On older JDKs, blocking inside `synchronized` code while holding a monitor could also cause pinning.

### 1.2. Virtual Threads Do Not Make CPUs Faster

Virtual threads improve organizing large numbers of concurrently waiting tasks. They do not add CPU cores and do not make a CPU-bound task run faster in parallel simply by using virtual threads.

If thousands of virtual threads execute CPU-bound computation simultaneously, they still contend for a finite pool of carriers and CPU cores. For CPU-heavy work, bound concurrency appropriately and optimize algorithms just as with platform threads.

### 1.3. Carrier Threads Are Platform Threads

A carrier is a platform thread belonging to the virtual thread scheduler. It has a native stack and is scheduled by the OS like any ordinary thread.

A single carrier can execute many virtual threads over time. Consequently:
- Running carrier count does not equal live virtual thread count.
- One virtual thread can run on different carriers at different times.
- A virtual thread's `ThreadLocal` belongs to the virtual thread, not the carrier.
- A carrier's `ThreadLocal` is not the place to store business context for a virtual thread.

## 2. Tooling Changes by JDK Version

Virtual threads were finalized in JDK 21 via JEP 444. Earlier preview releases had changing APIs and behaviors, so tooling and analysis must match the actual runtime.

| Version | Virtual thread status and monitoring approach |
|---|---|
| JDK 19 | First preview of virtual threads; do not use as a baseline for production tooling |
| JDK 20 | Second preview; APIs and implementation continued evolving |
| JDK 21 | Finalized virtual threads; includes JFR events and `jcmd Thread.dump_to_file` for virtual-thread-aware dumps |
| JDK 22–23 | Virtual thread APIs stable; continue using new thread dumps and JFR to observe virtual threads |
| JDK 24 | JEP 491 changes monitor implementation so virtual threads can unmount when waiting in `synchronized` code; native/foreign calls still require inspection |
| JDK 25+ | Continue using standard APIs and matching JDK tooling; check event metadata, command help, and build release notes |

If an application runs on JDK 19 or 20, verify the exact preview version it targets. Never assume an example thread dump or JFR event from JDK 21+ works identically on preview runtimes.

### 2.1. JDK 21 Is a Major Tooling Milestone

JDK 21 delivers the finalized virtual thread API and a new thread dump format via a diagnostic command:

~~~shell
jcmd <pid> Thread.dump_to_file -format=json /tmp/threads.json
~~~

This command creates a dump that can include virtual threads. Plain format is also available:

~~~shell
jcmd <pid> Thread.dump_to_file -format=plain /tmp/threads.txt
~~~

Check the command on your target runtime before using:

~~~shell
jcmd <pid> help Thread.dump_to_file
~~~

The new thread dump is designed to handle large virtual thread counts and writes to a file rather than printing everything to the terminal.

### 2.2. JDK 24 and Pinning Changes

Prior to JDK 24, a virtual thread could be pinned to its carrier when blocking inside a `synchronized` method or block while holding a monitor. JEP 491, integrated in JDK 24, alters JVM monitor handling so virtual threads can unmount in many cases that previously pinned solely due to holding a monitor.

This eliminates a common pinning source, though it does not mean every native interaction can unmount. When a virtual thread executes a native method or certain foreign functions, the carrier can still remain pinned during the native call. Use JFR and inspect stack traces rather than assuming pinning just from seeing `synchronized` in source code.

## 3. Why Traditional Thread Dumps Are Insufficient

Long-standing thread APIs and tools were designed around platform threads. They remain useful for inspecting carriers, GC workers, compiler threads, and other platform threads, yet cannot fully enumerate hundreds of thousands of virtual threads.

Tools to distinguish:

| Tool/API | Best used for | Limitations with virtual threads |
|---|---|---|
| `jstack` | Traditional platform-thread dumps | Not a complete way to list virtual threads |
| `jcmd Thread.print` | Traditional dump, useful for platform threads and monitors | Does not replace virtual-thread-aware dumps |
| `Thread.getAllStackTraces()` | Stack traces of threads managed under traditional semantics | Does not enumerate all virtual threads |
| `ThreadMXBean` | Counts, states, and CPU metrics for platform threads | Not a total virtual thread counter |
| `jcmd Thread.dump_to_file` | New dump format supporting virtual threads since JDK 21 | Files can become very large; format differs from traditional dumps |
| JFR | Event timelines, pinning, lifecycles, and runtime activity | Requires enabling proper events and understanding thresholds |
| JDK Mission Control | Analyzing recordings, events, stacks, and timelines | Requires recordings with suitable event data |

### 3.1. `ThreadMXBean` Is Not a Virtual Thread Counter

`ThreadMXBean` and legacy thread-management APIs mainly reflect platform threads. Thus, JMX `ThreadCount` cannot be interpreted as total logical threads running if the app uses virtual threads.

An application can have tens of thousands of virtual threads while running only a few dozen platform threads/carriers. Low `ThreadCount` does not prove the app lacks high task concurrency.

When visibility into virtual-thread workloads is needed, add application-level metrics: active tasks, waiting tasks, queue wait, task duration, timeouts, and per-dependency concurrency.

### 3.2. Traditional Thread Dumps Still Have Value

Traditional dumps remain useful for:
- Inspecting carrier threads and platform thread states.
- Finding blocked or deadlocked platform threads.
- Inspecting GC workers, JIT compilers, and system threads.
- Checking monitor ownership where provided by the tool.
- Inspecting native stacks or platform threads executing JNI code.

Use traditional dumps alongside the new dump format when investigating the whole application. Each format answers different questions.

## 4. Generating Virtual-Thread-Aware Thread Dumps with `jcmd`

First find the JVM PID:

~~~shell
jcmd -l
~~~

Verify version and command:

~~~shell
jcmd <pid> VM.version
jcmd <pid> help Thread.dump_to_file
~~~

Create a JSON dump:

~~~shell
jcmd <pid> Thread.dump_to_file -format=json /tmp/virtual-threads.json
~~~

Or plain text:

~~~shell
jcmd <pid> Thread.dump_to_file -format=plain /tmp/virtual-threads.txt
~~~

If the destination file already exists, the command may refuse to overwrite by default. Use the overwrite option if confirmed supported by runtime `help` and intentional.

### 4.1. Choosing JSON or Plain Text

| Format | Advantages | When to use |
|---|---|---|
| JSON | Structured, convenient for filtering and automated processing | When aggregating states, thread names, stacks, or comparing snapshots |
| Plain | Easy to read directly and share during investigations | When quickly inspecting stacks or sending to operators |

Do not treat JSON output as an immutable schema across all JDKs. If writing parsers, verify the format of your specific JDK and handle optional fields safely. Avoid relying on fixed field ordering or rigid stack string formats.

### 4.2. Thread Dumps Can Grow Very Large

Virtual threads are created per task, so dumps can contain vast numbers of entries. A dump can:
- Produce large files.
- Take noticeable time to write and parse.
- Contain thousands of near-identical stacks.
- Expose internal class names, URLs, or business info in stacks.
- Exceed size limits if pasted raw into issue trackers or tools.

Capture dumps only to answer specific questions. Filter by task name, state, stack frame, or component group. Protect dump files as internal diagnostic artifacts and purge per retention policy.

### 4.3. Reading Virtual Thread States

Common states:

- `RUNNABLE`: thread may be executing or ready to run; does not always prove continuous CPU usage.
- `WAITING`: thread is waiting on a condition or parked.
- `TIMED_WAITING`: thread is waiting with a timeout, such as sleep or timed wait.
- `BLOCKED`: thread is waiting on monitor entry per Java thread-state semantics.

Many virtual threads in `WAITING` or `TIMED_WAITING` can be completely normal in an I/O-bound service. Look for anomalous clusters: tasks waiting abnormally long, rising queue wait, many tasks waiting on one dependency, or stacks piled on one lock.

Do not infer CPU saturation solely from the number of `RUNNABLE` virtual threads. Cross-check JFR execution samples and OS CPU metrics.

## 5. Reading Dumps for Scheduler or Dependency Bottlenecks

Once you have a dump, group by stack and state rather than reading threads one by one.

### 5.1. Many Virtual Threads Awaiting Sockets or Databases

If many stacks pause in socket reads, HTTP clients, or JDBC calls:
- Downstream may be slow.
- The connection pool may be exhausted.
- Requests may be legitimately awaiting responses.
- Overly long timeouts may let tasks hold resources too long.

Cross-check with:
- Connection pool active/idle/pending metrics.
- HTTP client connection pool metrics.
- Downstream latency and error rates.
- Request timeouts.
- Queue wait and in-flight request counts.

Virtual threads let you keep more waiting tasks at lower platform-thread cost, yet do not expand database or downstream service capacity.

### 5.2. Many Virtual Threads Awaiting a Semaphore or Lock

Large numbers of virtual threads waiting on the same semaphore or lock can indicate an active concurrency limiter or a contended critical section.

Distinguish:
- Intentional semaphore waiting protecting downstream capacity.
- Unexpected lock contention.
- Locks held too long by I/O or heavy work.
- Deadlocks or wait cycles.

If semaphores bound requests to a dependency, monitor permits in use, waiting task counts, and permit wait times.

### 5.3. Many Virtual Threads Submitted but Not Started

If submit-to-start latency climbs, the scheduler or carriers may lack capacity for the workload. Causes include:
- Carriers busy executing CPU-bound tasks.
- Many virtual threads pinned.
- CPU quota throttling.
- Tasks executing blocking native calls.
- Traffic bursts exceeding application or downstream capacity.

Use JFR events and application metrics to separate scheduler delay from application-level queue delay.

## 6. JFR Events for Virtual Threads

JFR provides events to monitor virtual thread lifecycles and pinning. On JDKs with finalized virtual threads, key events generally include:

| Event | Meaning |
|---|---|
| `jdk.VirtualThreadStart` | Virtual thread starts executing |
| `jdk.VirtualThreadEnd` | Virtual thread terminates |
| `jdk.VirtualThreadPinned` | Virtual thread was pinned to its carrier for a duration |
| `jdk.VirtualThreadSubmitFailed` | Scheduler failed to submit a virtual thread under runtime conditions |

Event availability, fields, and default settings depend on the JDK. Inspect the metadata of the actual recording:

~~~shell
jfr metadata recording.jfr
~~~

Do not assume every event is enabled in the default `profile`. You may need to enable events explicitly in a `.jfc` config or via the Recording API.

### 6.1. `VirtualThreadStart` and `VirtualThreadEnd`

These events track virtual thread creation and termination over time. They help when:
- Identifying excessive thread creation.
- Checking workload spikes.
- Comparing task creation against completion.
- Detecting stalled tasks that fail to finish as expected.

Lifecycle events can generate massive data if the app spawns millions of virtual threads. Enable them only during targeted investigations, use bounded durations, and monitor overhead.

### 6.2. `VirtualThreadPinned`

`VirtualThreadPinned` fires when a virtual thread is pinned to its carrier during a recorded blocking condition. Events may have a threshold; pins shorter than the threshold may not appear in the recording.

Pinning matters because the carrier is tied up and unavailable to run other virtual threads during that span. If many carriers pin simultaneously, the scheduler can run short on usable carriers despite large virtual thread counts.

Read the event alongside its stack trace to pinpoint the cause. On JDK 21–23, inspect `synchronized` blocks/methods and native calls. On JDK 24+, monitor pinning from `synchronized` is addressed by JEP 491; native/foreign calls still warrant inspection.

### 6.3. `VirtualThreadSubmitFailed`

This event indicates the scheduler failed to accept a virtual thread for execution. If it occurs, inspect:
- Timing and frequency.
- Scheduler configuration.
- Carrier availability.
- CPU saturation/throttling.
- Concurrent task creation volume.
- Native blocking or pinning.

Never jump to a scheduler-bug conclusion from one isolated event. Check JDK build, recording metadata, and process resource health.

## 7. Starting a JFR Recording for Virtual Threads

Use `jcmd` to start a time-bounded recording:

~~~shell
jcmd <pid> JFR.start name=virtual-thread-analysis settings=profile duration=120s filename=virtual-thread-analysis.jfr
~~~

Check active recordings:

~~~shell
jcmd <pid> JFR.check
~~~

Once complete, read summary and metadata:

~~~shell
jfr summary virtual-thread-analysis.jfr
jfr metadata virtual-thread-analysis.jfr
~~~

Filter virtual thread events:

~~~shell
jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed virtual-thread-analysis.jfr
~~~

Event names must exist in your runtime and recording metadata. If the command reports unknown events, check JDK version and available event lists instead of assuming all builds match.

### 7.1. Using JDK Mission Control

JDK Mission Control (JMC) can analyze:
- Event timelines.
- Virtual thread lifecycles.
- Pinning events and stack traces.
- Execution samples.
- CPU load and thread activity.
- GC, allocation, and safepoints.
- Correlations between application events and JVM events.

Use a JMC version compatible with your recording format and target JDK. Older JMC builds may fail to display newer events or metadata properly.

### 7.2. Creating Focused Recording Configurations

When focusing solely on virtual threads, create a custom `.jfc` configuration enabling only needed events and thresholds. Verify event names in metadata before editing config files.

Avoid leaving verbose event sets running continuously for long periods. Start with an appropriate profile, then selectively enable extra events for short diagnostic windows.

## 8. Pinning: Causes and Fixes by JDK

Pinning happens when a virtual thread cannot unmount from its carrier while blocking. The carrier platform thread remains occupied, reducing the scheduler's capacity to run other virtual threads.

### 8.1. JDK 21–23: `synchronized` and Native Calls

On JDK 21–23, a virtual thread can pin if it blocks inside a `synchronized` method or block while holding a monitor. Native methods can also keep a virtual thread attached to its carrier.

Example to investigate:

~~~java
synchronized (lock) {
    // If the operation inside blocks for a long time,
    // the virtual thread may pin on JDK 21–23.
    remoteClient.call();
}
~~~

If `remoteClient.call()` blocks, the monitor remains held and the carrier may not be freed for other virtual threads.

Remediations:
- Avoid holding monitors during slow I/O.
- Narrow `synchronized` regions.
- Separate brief state updates from downstream calls.
- Use an appropriate lock if semantics permit.
- Audit native libraries and native call durations.
- Use JFR `VirtualThreadPinned` to confirm actual stacks.

Do not mechanically replace every `synchronized` with `ReentrantLock`. Only switch when lock semantics, reentrancy, conditions, and memory visibility align.

### 8.2. JDK 24+: JEP 491

JEP 491 changes monitor implementation so virtual threads no longer pin solely for holding a Java monitor while blocking in `synchronized` code. This removes a major pinning source on JDK 24 and newer.

However:
- Native methods can still hold carriers.
- Foreign function calls may carry similar constraints.
- Native libraries or unsupported blocking code may still need separate investigation.
- CPU-bound code still occupies the carrier while running.
- Lock contention still delays tasks even without monitor-induced pinning.

Do not treat JDK 24 as a reason to skip JFR pinning monitoring. Measure on your exact JDK/vendor and inspect actual stacks.

### 8.3. Pinning Differs from Lock Contention

Lock contention is multiple threads competing for the same lock. Pinning is a virtual thread being unable to unmount from its carrier while blocking.

A virtual thread waiting on a lock can park and unmount without holding a carrier. Conversely, a native call can pin a carrier with zero monitor contention. Read stacks and events instead of treating both concepts as identical.

## 9. Monitoring the Scheduler and Carrier Capacity

The virtual thread scheduler typically uses a dedicated `ForkJoinPool` to schedule virtual threads onto carrier platform threads. Default parallelism ties to the available processors seen by the JVM; settings can be adjusted via system properties.

Common properties on HotSpot include:

- `jdk.virtualThreadScheduler.parallelism`
- `jdk.virtualThreadScheduler.maxPoolSize`

Inspect a process's system properties with:

~~~shell
jcmd <pid> VM.system_properties
~~~

Do not tune scheduler properties solely based on virtual thread counts. Measure CPU, carrier availability, pinning, task start delay, and workload first. These are implementation configurations; consult the documentation of your specific JDK/vendor before using them in production.

### 9.1. Scheduler Parallelism Does Not Cap Virtual Thread Count

Parallelism controls how many carriers can execute tasks concurrently per the scheduler. It does not cap the total number of virtual threads created.

If the app spawns excessive tasks, enforce limits at the business layer:
- Semaphores for finite-capacity downstreams.
- Bounded queues or admission control.
- Rate limiting.
- Timeouts and cancellation.
- Bounded batch sizes and payloads.
- Backpressure when downstreams slow down.

Virtual threads lower the cost of waiting tasks, yet do not give databases, connection pools, or downstream APIs extra capacity.

### 9.2. Signs of Scheduler or Carrier Pressure

Look for combined signals:
- Rising task submit-to-start latency.
- CPU near saturation or container throttling.
- Many carriers busy with CPU-bound work.
- JFR showing `VirtualThreadPinned` events.
- `VirtualThreadSubmitFailed` appearing.
- Throughput failing to grow despite rising virtual thread counts.
- Rising request timeouts or queue backlogs.

Never rely on thread count as a lone signal. Scheduler pressure can occur while carrier count stays fixed if task start delays spike.

## 10. Monitoring the Application with Metrics

JVM tooling provides runtime visibility; application metrics reveal business-level workload behavior.

Metrics to consider:
- Active virtual tasks.
- Submitted/completed/failed virtual tasks.
- Task start delay.
- Queue wait duration.
- Task duration.
- I/O wait duration where measurable.
- Requests awaiting each dependency.
- Semaphore permits in use and waiters.
- Timeout/cancellation rates.
- Retry rates.
- Throughput and p95/p99/p999 latency.

### 10.1. Counting Tasks in Application Scope

If using a per-task `ExecutorService`, wrap tasks to increment/decrement a counter:

~~~java
final LongAdder activeTasks = new LongAdder();

void submitTask(ExecutorService executor, Runnable task) {
    executor.submit(() -> {
        activeTasks.increment();
        try {
            task.run();
        } finally {
            activeTasks.decrement();
        }
    });
}
~~~

This is an illustrative snippet; real implementations must account for submitted, started, completed, pre-start cancelled, and rejected tasks. If sharing an executor, tag metrics with bounded labels like service or workload—never request IDs.

### 10.2. Using `isVirtual()` in Instrumentation

JDK 21 introduces `Thread.isVirtual()`:

~~~java
Thread current = Thread.currentThread();

if (current.isVirtual()) {
    // Record that the task is running on a virtual thread.
}
~~~

This classifies threads reliably at execution points. Never rely on thread names to deduce virtual vs. platform threads, since applications can customize names.

## 11. Combining CPU Profiling with Virtual-Thread Diagnostics

Thread dumps show where threads are at snapshot time; JFR and CPU profilers show activity over time.

When virtual thread counts are high yet throughput is low:
1. Check process/container CPU usage.
2. Capture a JFR recording with execution samples.
3. Inspect CPU-consuming stacks.
4. Correlate carrier threads and task start delays.
5. Check pinning events and native calls.
6. Check downstream waits and connection pools.

If CPU is high with stacks in computation, the issue is likely CPU-bound workload. If CPU is low while task wait is long, investigate I/O, locks, queues, or downstreams.

### 11.1. Do Not Equate `RUNNABLE` with CPU Usage

`RUNNABLE` is a Java thread state, not a measurement of CPU time. A thread can be `RUNNABLE` while executing native code or awaiting certain runtime actions. To determine which code actually consumes CPU, use JFR execution samples, virtual-thread-compatible profilers, and OS metrics.

### 11.2. Check Profiler Compatibility

Third-party profilers vary in virtual-thread support by version. Before deploying in production:
- Read the profiler version's documentation.
- Verify how it represents virtual threads and carriers.
- Test under heavy virtual-thread workloads.
- Measure overhead and stack capture accuracy across unmounts.
- Cross-check results against JDK JFR and thread dumps.

Do not assume a profiler built prior to JDK 21 accurately displays logical virtual-thread stacks.

## 12. Investigation Examples

### 12.1. Thousands of Virtual Threads Awaiting Database

Symptoms:
- Virtual-thread dump shows many stacks at JDBC calls or connection acquisition.
- Low CPU.
- Rising request latency.
- Rising connection pool pending counts.

Primary hypothesis is a database/connection pool bottleneck, not a lack of carrier threads.

Investigation:
1. Inspect pool active/idle/pending counts.
2. Measure connection acquisition time.
3. Inspect query durations and database saturation.
4. Review timeouts and transaction lifetimes.
5. Bound concurrency to the database using pools/semaphores.
6. Apply backpressure to prevent unbounded backlogs.

### 12.2. Carrier Pressure from Native Calls

Symptoms:
- JFR reports `VirtualThreadPinned`.
- Stack traces enter a native library.
- Carrier availability drops.
- Task start delay rises.

Investigation:
1. Identify the native function and execution duration.
2. Check whether the native call blocks on I/O or locks.
3. Look for non-blocking or async APIs if available.
4. Isolate native work inside a bounded platform-thread executor if suitable.
5. Re-measure pinning and task start delay.

Do not use an unbounded pool for native calls; the goal is isolation with explicit capacity limits.

### 12.3. Many `RUNNABLE` Virtual Threads and High CPU

Symptoms:
- Process/container CPU near 100% of quota.
- JFR execution samples clustered in computational methods.
- Few pinning events.
- Task latency climbs as concurrency rises.

This points to CPU saturation. Optimize algorithms, reduce CPU-bound concurrency, or provision appropriate CPU quota. Adding virtual threads does not add CPU capacity.

### 12.4. `ThreadMXBean` Reports Few Threads While App Runs Many Tasks

Symptoms:
- JMX `ThreadCount` is only a few dozen.
- Application metrics show tens of thousands of concurrent tasks.
- `jstack` only shows platform threads.

This can be completely normal when using virtual threads. Use `jcmd Thread.dump_to_file` and JFR events to observe logical threads. Do not treat `ThreadMXBean` count as total virtual threads.

## 13. JDK-Version-Aware Monitoring Workflow

1. **Identify runtime:** capture `java -version`, `VM.version`, vendor, build, and OS.
2. **Confirm API status:** on JDK 21+, virtual threads are finalized; JDK 19/20 use preview APIs with differing tooling.
3. **Establish platform-thread baseline:** use `ThreadMXBean` and `jcmd Thread.print` to inspect carriers and system threads.
4. **Take virtual-thread dump:** on JDK 21+, use `jcmd Thread.dump_to_file` in JSON or plain format.
5. **Start JFR:** enable needed virtual thread lifecycle/pinning events and execution samples.
6. **Verify event metadata:** run `jfr metadata` to confirm events and fields exist in the runtime.
7. **Analyze dump:** group by state, stack, task type, and dependency.
8. **Analyze pinning:** inspect stacks and distinguish monitor pinning on JDK 21–23 from native/foreign calls on JDK 24+.
9. **Measure scheduler pressure:** task start delay, CPU, throttling, carrier activity, and submit failures.
10. **Combine application metrics:** queue wait, downstream pools, request latency, timeouts, and throughput.
11. **Reproduce under control:** hold workload, concurrency, JDK, and CPU quota constant.
12. **Change one factor:** native boundary, lock scope, concurrency limit, timeout, or scheduler setting.
13. **Re-measure:** JFR, thread dumps, CPU, and tail latency.
14. **Archive artifacts:** retain recordings, dumps, and runtime flags per retention/security policy.

## 14. Security and Collection Overhead

Thread dumps and JFR recordings can contain:
- Internal class, package, and method names.
- URLs or endpoints.
- Application-assigned thread names.
- Stack traces revealing business context.
- Custom application event fields.
- Correlation identifiers.

Never embed passwords, access tokens, cookies, raw request bodies, or unnecessary personal data. Restrict access permissions, retention periods, and upload locations.

Collection incurs overhead:
- Large thread dumps take time to write and parse.
- High-frequency JFR lifecycle events inflate recording size.
- Stack trace capture adds CPU cost and storage footprint.
- Profiler sampling adds overhead based on settings.

Start with short recordings, selective settings, and a well-timed thread dump. Expand only when initial evidence is inconclusive.

## 15. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Every virtual thread has an OS thread | Virtual threads are scheduled onto carrier platform threads |
| `ThreadMXBean` count equals total app threads | `ThreadMXBean` primarily reflects platform threads, not all virtual threads |
| `jstack` shows every virtual thread | Use `Thread.dump_to_file` on JDK 21+ for virtual-thread-aware dumps |
| More virtual threads mean the scheduler needs more carriers | Virtual thread counts can be huge; measure task start delay and carrier pressure |
| `RUNNABLE` always means consuming CPU | Must cross-check CPU profiling and OS metrics |
| `WAITING` virtual threads are hung | Many I/O-bound tasks waiting is normal; inspect duration and dependencies |
| Pinning is the same as lock contention | Pinning holds a carrier; lock contention is competing for a lock |
| JDK 24 eliminates all pinning | JEP 491 addresses monitor pinning; native/foreign calls still require investigation |
| Raising scheduler parallelism always fixes issues | CPU quota and downstream capacity remain finite |
| Virtual threads increase CPU parallelism | They improve scalability for waiting tasks, not add CPU cores |
| JFR records every virtual-thread event by default | Check recording settings and metadata; events may require explicit enabling |
| Thread dumps replace JFR | Dumps are snapshots; JFR provides timelines and events over time |
| Dumps can be captured without limits | Dumps can become huge and expose internal data; capture with discipline |

## 16. Key Takeaways

- A virtual thread is a logical Java thread; a carrier is the platform thread executing it.
- A virtual thread is not permanently bound to one OS thread across its lifecycle.
- JDK 21 finalized virtual threads and introduced `jcmd Thread.dump_to_file` for virtual-thread-aware dumps.
- `jstack`, `Thread.print`, and legacy `ThreadMXBean` are not complete tools for enumerating virtual threads.
- JSON dumps suit automated parsing; plain dumps suit direct reading, though both can become very large.
- JFR offers virtual thread lifecycle, pinning, and submit-failure events; verify event metadata for your exact JDK.
- JDK 21–23 can pin when blocking in `synchronized` code; JDK 24 improves this under JEP 491.
- Native/foreign calls can still hold carriers; use JFR `VirtualThreadPinned` and stack traces to identify them.
- Pinning differs from lock contention; `WAITING` virtual threads are not automatically errors.
- Scheduler parallelism does not cap virtual thread counts; enforce backpressure aligned with dependency capacity.
- Low JMX thread counts do not prove few virtual threads exist.
- Combine thread dumps, JFR, CPU, task start delay, queue wait, and downstream metrics to pinpoint bottlenecks.
- Capture recordings/dumps deliberately because files can be large and contain sensitive details.

When monitoring virtual threads, use tools that understand the logical threads of your running JDK. The newer thread dumps reveal tasks and stacks at an instant; JFR captures lifecycles, pinning, and runtime activity over time; application metrics reveal pressure on queues and dependencies. Combining these three views separates normal I/O waits, pinning, scheduler pressure, and CPU saturation.

## References

- JEP 444 — Virtual Threads: https://openjdk.org/jeps/444
- JEP 491 — Synchronize Virtual Threads without Pinning: https://openjdk.org/jeps/491
- Java Thread API: https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Thread.html
- jcmd command reference: https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html
- Java Flight Recorder API: https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jfr/jdk/jfr/package-summary.html
- JDK Mission Control: https://www.oracle.com/java/technologies/jdk-mission-control.html
