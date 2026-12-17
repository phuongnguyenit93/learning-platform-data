# Distinguishing CPU Computation, Busy-Wait Loops, and I/O Wait

When a service responds slowly, the cause may lie in threads performing computation, continuously checking a condition in a busy-wait loop, or waiting for data from the network, disk, or external systems. All three can produce the same application-level symptom—incomplete requests—yet they consume CPU and resources in very different ways.

- **CPU computation (CPU-bound):** the thread executes instructions and calculations most of the time. CPU time increases nearly at the pace of wall-clock time when running continuously.
- **Busy-wait loop (busy-wait/spin):** the thread repeatedly checks a condition or state even though there is no useful work to perform. It burns CPU to wait for an event.
- **I/O wait (I/O-bound):** the process needs data or operations from sockets, files, databases, or devices. The thread spends most of its time waiting for completion, so wall-clock time can be high while CPU time remains low.

Distinguishing these properly guides the choice of diagnostic tools and fixes. CPU-bound work usually calls for profiling and algorithm optimization; busy-waiting requires revisiting synchronization/wait mechanisms; I/O-bound work requires measuring latency, throughput, connection pools, queues, and dependent systems. Adding threads or increasing heap does not automatically solve any of the three.

This lesson belongs to the **Threads and CPU Profiling** chapter of module RUNTIME_JVM_RUNTIME. It focuses on identifying these three activity patterns using CPU time, wall time, thread dumps, JFR, and OS tools, along with Java examples and practical investigation workflows.

## 1. Three Activity Types Viewed Through CPU and Time

### 1.1 CPU-Bound Computation

A CPU-bound task spends most of its time executing code on the CPU. Examples:

- Encryption/decryption, data compression.
- Arithmetic computation, hashing, or signature verification.
- Parsing or transforming large in-memory data structures.
- Rendering, image processing, or model computation.
- Sorting, searching, or graph processing over large datasets.

When the CPU can grant runtime to the thread, CPU time rises rapidly. If a single-threaded task runs uninterrupted for one second, its CPU time can be roughly one second. If it is preempted, quota-limited, or sharing CPUs with other threads, CPU time may be lower than wall time.

### 1.2 Busy-Wait or Spin Loops

A busy-wait occurs when a thread continuously reads state to detect an event:

~~~java
while (!ready) {
    // keep checking
}
~~~

While the condition remains false, the thread stays runnable and consumes CPU. Logically it is waiting, yet it does not yield the CPU. If multiple threads spin simultaneously, they can contend for cores, increase context switching, and slow down the thread that actually needs CPU to complete the event.

Spinning can be useful in extremely brief, ultra-low-latency, tightly controlled synchronization regions. Using an unbounded spin to wait for I/O, network responses, or work of indeterminate duration wastes CPU.

### 1.3 I/O-Bound

An I/O-bound task typically spends significant time waiting for an external operation:

- Reading responses from a socket or calling an HTTP service.
- Waiting for a database query to complete.
- Reading/writing files or object storage.
- Waiting on a message broker or device.
- Waiting on a lock or semaphore representing a limited resource; this is synchronization waiting, not necessarily I/O.

Example:

~~~java
byte[] response = inputStream.readNBytes(4096);
~~~

The thread may have to wait for data to arrive. While waiting, the thread's CPU time usually grows much less than wall time. With blocking APIs, the thread may not execute Java code for most of that interval.

### 1.4 Quick Comparison

| Characteristic | CPU-bound | Busy-wait | I/O-bound |
|---|---|---|---|
| Primary activity | Useful computation | Repeatedly checking to wait | Waiting on external operation/data |
| CPU time | High | High despite little progress | Typically low while waiting |
| Wall time | Depends on computation amount and CPU | Can stretch out while spinning | Usually dominated by I/O latency |
| Observed thread state | Usually `RUNNABLE` | Usually `RUNNABLE` | May be `WAITING`, `TIMED_WAITING`, or `RUNNABLE` depending on API/runtime |
| System signal | High CPU utilization | High CPU, little useful throughput | High I/O latency/queue or wait duration |
| Investigation path | Hot methods, algorithms, allocations | Polling loops, synchronization | Socket/file/DB latency, pools, and downstream |

Do not classify solely from a single column in a thread dump. Combine CPU time, repeated stack traces, JFR events, and dependent system metrics.

## 2. CPU Time and Wall-Clock Time

### 2.1 Two Measurements Answering Two Different Questions

- **Wall-clock time** is the real elapsed time from start to finish.
- **CPU time** is the total time the CPU actually spent executing the thread or process.

For example, one request takes 800 ms wall time, during which the thread uses 40 ms CPU and waits 760 ms on the database. That request is primarily I/O/database-limited. Another request taking 800 ms and using 760 ms CPU is much more likely CPU-bound or spinning.

### 2.2 Ratio of CPU Time to Wall Time

For a single thread:

\[
CPU\ ratio = \frac{Thread\ CPU\ time}{Elapsed\ wall\ time}
\]

A ratio near 1 indicates the thread used nearly an entire core for most of the interval. A low ratio indicates the thread was mostly waiting, descheduled, or not granted CPU. A thread suffering from CPU quota throttling can also show a low CPU ratio even if it wants to run continuously.

For a multi-threaded process, total CPU time can exceed wall time because multiple threads run in parallel. For instance, 4 CPU-seconds during one wall-clock second corresponds to an average of roughly four busy cores in that interval, barring measurement artifacts or quota effects.

### 2.3 Do Not Confuse CPU Percentages Across Tools

Some tools display 100% as one busy logical CPU; others normalize across the entire machine or container quota. Before interpreting, determine:

- Whether percentage is per-core or machine-wide.
- How many logical CPUs the machine has.
- How much CPU quota/cpuset the container is allocated.
- Whether the metric is process CPU, thread CPU, or host CPU.

In a container, a process can hit its quota even while the host still has idle CPUs. CPU throttling can increase wall time while depriving threads of CPU time needed to make progress.

## 3. CPU-Bound Does Not Mean High Machine-Wide CPU Utilization

A single-threaded task can occupy nearly 100% of one core while representing only a small fraction of a multi-core machine's total CPU. Conversely, many concurrent CPU-bound requests can saturate all cores.

Common signs:

- High process CPU with thread CPU time concentrated in a few threads.
- Many JFR `ExecutionSample` events repeating the same call stack.
- Multiple thread dumps showing the same threads in computational methods.
- Throughput stops scaling as concurrency increases because CPU is saturated.
- Rising run queue or CPU throttling.

If CPU is low while latency is high, inspect I/O, lock contention, queueing, rate limiting, and downstream services. Low CPU alone does not prove I/O; threads may be waiting on monitors, parks, semaphores, or the scheduler.

## 4. Identifying Busy-Wait and Spin Loops

### 4.1 Busy-Wait in Code

A busy-wait loop typically looks like:

~~~java
while (!completed) {
    // poll state
}
~~~

If `completed` is not updated for a long time, the thread keeps running continuously. A timeout variant:

In Java, the condition variable must guarantee cross-thread visibility, such as `volatile`, `AtomicBoolean`, or access under the same lock. Otherwise, the loop may read stale values due to data races and compiler/JIT optimizations.

~~~java
long deadline = System.nanoTime() + timeoutNanos;
while (!completed && System.nanoTime() < deadline) {
    // spin until completed or expired
}
~~~

The timeout prevents an infinite loop, but does not make it free. While spinning, the thread still consumes CPU and can cause contention with the thread trying to update `completed`.

### 4.2 Busy-Waits Can Be Masked

In a thread dump, busy-waits typically appear in `RUNNABLE` state with stack traces repeating inside the same loop. A single dump cannot show how long the thread has been there. Take multiple thread dumps spaced apart and compare:

- Are the same thread IDs/names on the same stack?
- Does the stack repeat across captures?
- Does the thread's CPU time climb rapidly?
- Does throughput or event progress increase accordingly?

If the stack stays identical and CPU time climbs without business-state progress, that points to ineffective spinning/polling.

### 4.3 `Thread.onSpinWait()`

Java provides `Thread.onSpinWait()` to hint to the runtime/CPU that the thread is in a spin-wait loop:

~~~java
while (!ready) {
    Thread.onSpinWait();
}
~~~

This hint can help CPU architectures optimize spin behavior, but it does not convert the loop into a blocking wait and does not guarantee lower CPU usage on all platforms. Use it when the spin is genuinely brief and justified by latency requirements; do not use it to excuse long waiting loops.

### 4.4 Using `wait`/`notify`, `LockSupport`, or Synchronization Constructs

If a thread must wait for an event that is not extremely short-lived, use a parking/blocking wait mechanism:

~~~java
synchronized (monitor) {
    while (!ready) {
        monitor.wait();
    }
}
~~~

Calling `wait()` releases the monitor and transitions the thread into a waiting state until `notify`/`notifyAll`, interruption, or timeout. Check the condition in a `while` loop because wakeups can be spurious or the condition may not yet be satisfied.

With concurrent utilities, prefer `BlockingQueue`, `CountDownLatch`, `Semaphore`, `CompletableFuture`, or appropriate abstractions instead of hand-rolled polling loops.

### 4.5 Polling Can Be a Design Requirement

Periodic polling may be appropriate when an external system only provides a status-check API, changes must be detected on a fixed cadence, rate/backoff/timeout limits are enforced, and detection latency is acceptable.

Polling should not run in a tight loop. Use intervals, exponential backoff with jitter, time bounds, and cancellation when requests expire. If the system supports callbacks, events, notifications, or long polling, consider those to reduce polling requests.

## 5. Identifying I/O Wait

### 5.1 Blocking I/O

With blocking socket/file APIs, the thread invokes the operation and does not proceed until data or a result is ready:

~~~java
try (InputStream in = socket.getInputStream()) {
    byte[] buffer = new byte[8192];
    int count = in.read(buffer);
    process(buffer, count);
}
~~~

If the peer sends data slowly or stalls, request wall time rises while the thread's CPU time can stay very low. The thread may be waiting inside a native I/O path.

### 5.2 Non-Blocking and Asynchronous I/O

Non-blocking I/O lets one thread check or receive notifications when channels are ready, rather than dedicating a separate thread to wait on each socket. Java NIO provides `SocketChannel`, `Selector`, and asynchronous APIs.

~~~java
SocketChannel channel = SocketChannel.open();
channel.configureBlocking(false);
// Register channel with Selector and handle keys on readiness.
~~~

Non-blocking does not mean never waiting. Selectors and event loops can still park while waiting for readiness; the difference is that one thread can manage many channels without busy-polling each channel.

### 5.3 I/O Wait Differs from Lock Wait

A thread can have low CPU because it is waiting on socket/file/database I/O, a monitor lock, `LockSupport`/synchronizer, a queue/semaphore/latch/future, or a scheduled sleep. Different wait types have different causes and remedies. Read stack traces and event timelines rather than lumping every non-running thread into I/O-bound.

### 5.4 Databases and Remote Services

When code calls JDBC or a synchronous HTTP client, wait time typically sits inside the driver/client or socket layer. Measure:

- Connection acquisition time.
- DNS/connect/TLS latency if applicable.
- Time to first byte and response body read.
- Database execution time and database-side lock waits.
- Retry counts, timeout counts, and connection pool pending queues.
- Downstream saturation and rate limits.

If threads are waiting to borrow a connection from a pool, the request may not have even sent I/O to the database yet. That is pool wait; adding threads can lengthen the queue if the pool or database is already saturated.

## 6. Java `Thread.State` and Limitations When Reading Thread Dumps

### 6.1 Six Java States

Java defines these thread states:

| State | Meaning |
|---|---|
| `NEW` | Created but not yet started. |
| `RUNNABLE` | Executing in the JVM or ready to run; may include threads waiting on OS resources like I/O. |
| `BLOCKED` | Waiting to acquire an intrinsic monitor lock to enter/re-enter a `synchronized` block. |
| `WAITING` | Waiting indefinitely for another thread to perform a specific action. |
| `TIMED_WAITING` | Waiting up to a specified time limit, e.g., sleep, timed wait, or timed park. |
| `TERMINATED` | Finished execution. |

### 6.2 `RUNNABLE` Does Not Mean Using CPU

A thread dump can show a thread as `RUNNABLE` while it is inside a native socket read or OS call. Therefore:

- `RUNNABLE` does not prove a thread is busy on CPU.
- `WAITING` does not prove a thread is waiting on I/O.
- `BLOCKED` in Java specifically refers to waiting on an intrinsic monitor, not all forms of blocking.
- `TIMED_WAITING` can be sleep, timed park, or timed wait.

To know whether a thread is truly consuming CPU, measure per-thread CPU time or use OS thread-level metrics/profilers.

### 6.3 Reading Stack Traces by Cause

Stack examples can suggest directions:

| Stack/operation | Investigation path |
|---|---|
| Repeating computational methods | CPU-bound or busy-wait; check CPU time and JFR samples. |
| `SocketInputStream`/socket read | Network I/O or slow peer; check socket/client metrics. |
| `FileChannel`/native read | File/storage I/O; check device latency and throughput. |
| `Object.wait` | Monitor wait/condition; check `notify` and predicate. |
| `LockSupport.park` | Synchronizer, queue, future, or executor; identify who unparks. |
| `Thread.sleep` | Intentional delay, retry/backoff, or polling; check cadence. |
| `BLOCKED` at `synchronized` | Contended monitor; find owner and lock hold duration. |

Stack frames are clues, not conclusions. A thread may be inside a framework method while the true cause lies in a peer, lock owner, or upstream queue.

## 7. Measuring Per-Thread CPU Time in Java

### 7.1 `ThreadMXBean`

`ThreadMXBean` can provide per-thread CPU time on supported JVMs:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threads = ManagementFactory.getThreadMXBean();
if (threads.isThreadCpuTimeSupported()) {
    if (!threads.isThreadCpuTimeEnabled()) {
        threads.setThreadCpuTimeEnabled(true);
    }

    long id = Thread.currentThread().threadId();
    long cpuNanos = threads.getThreadCpuTime(id);
    System.out.println("thread CPU ns = " + cpuNanos);
}
~~~

`Thread.currentThread().threadId()` was added in Java 19; older JDKs can use `getId()`. CPU time may be unsupported or disabled by runtime/security policy. Negative values can indicate data is unavailable.

### 7.2 Measure Deltas, Not Just Single Readings

CPU time is typically a cumulative counter since thread start. To measure an interval:

~~~java
long cpuBefore = threads.getThreadCpuTime(id);
long wallBefore = System.nanoTime();

runTask();

long wallElapsed = System.nanoTime() - wallBefore;
long cpuElapsed = threads.getThreadCpuTime(id) - cpuBefore;
~~~

If a task spans multiple threads, measure the executing threads' CPU time or aggregate relevant threads. Measure over a representative interval and avoid adding heavy instrumentation to hot paths.

### 7.3 Measuring Process CPU Time

`ThreadMXBean` only measures thread CPU time. To measure process/host CPU, use OS metrics, container metrics, or appropriate runtime telemetry. Do not take one thread's CPU time and treat it as total process CPU.

### 7.4 Overhead and Accuracy

Enabling CPU-time measurement incurs a small cost that varies across platforms. Use sampling or targeted measurement rather than polling every thread too frequently in production. Verify support and configuration on your specific JDK.

## 8. Diagnosing with Thread Dumps

### 8.1 Taking a Thread Dump with `jcmd`

~~~bash
jcmd <pid> Thread.print -l
~~~

This prints thread stack traces and monitor/lock information according to runtime capabilities. Save timestamps alongside dumps for comparison. On some JDKs you can use `jstack`; verify exact syntax and attach permissions in your environment.

### 8.2 Capturing Multiple Times

One thread dump is a snapshot. To distinguish running threads from spinning or waiting threads:

1. Capture the first dump and record its timestamp.
2. Wait a short interval suited to system latency.
3. Capture the second dump.
4. Compare thread names, Java thread IDs, native thread IDs, and stack frames.
5. Cross-check with CPU time or OS thread CPU.

Repeating stacks in a computational method paired with rising CPU time indicate CPU-bound work. Repeating stacks in a polling loop with rising CPU time and no progress suggest busy-waiting. Repeating stacks in socket reads with low CPU may indicate I/O wait, though client/OS metrics should confirm.

### 8.3 `BLOCKED` and Deadlocks

Threads in `BLOCKED` are typically waiting on an intrinsic monitor. Inspect the monitor owner, lock identity, and lock acquisition chain. If multiple threads wait on the same lock, the owner may be the bottleneck.

A deadlock is a lock-wait cycle where threads cannot progress; it differs from slow I/O or CPU-bound work. Thread dumps can usually report deadlocks if the JVM detects a monitor deadlock. Lock contention can also cause high latency even when CPU is low.

### 8.4 Do Not Conclude from a Single Thread State

Thread state does not preserve history. A thread can flip between `RUNNABLE` and `WAITING` rapidly between two dumps. Capture multiple snapshots and combine with JFR/CPU metrics for a timeline.

## 9. Per-Thread Observation at the Operating System Level

The commands below are Linux examples; options and permissions depend on distribution and container settings:

### 9.1 Inspecting Thread CPU

~~~bash
top -H -p <pid>
~~~

`top -H` shows process threads. Threads with high CPU may be CPU-bound or busy-waiting. Note the thread's TID and correlate it with the native thread ID in the thread dump.

You can also use:

~~~bash
pidstat -t -p <pid> 1
ps -L -p <pid> -o pid,tid,psr,stat,pcpu,comm
~~~

`pidstat` shows per-thread CPU usage over intervals; `ps` can show state and CPU per LWP. These commands depend on `sysstat`/`procps` and container permissions.

### 9.2 Matching Native TIDs with Thread Dumps

In HotSpot thread dumps, the `nid` field typically represents the native thread ID in hexadecimal. OS tools often show TIDs in decimal. Convert bases properly before matching records; do not confuse `nid` with Java thread ID.

Threads showing high CPU in `top -H` should be mapped to their corresponding stacks. If CPU concentrates in a native thread without a clear Java stack, inspect native frames, JNI, or a profiler supporting native sampling.

### 9.3 Checking CPU Saturation and Throttling

~~~bash
vmstat 1
mpstat -P ALL 1
~~~

Observe run queues, CPU idle, system/user time, and per-core utilization. In containers, check cgroup CPU quota/throttling metrics and cpuset. A process may be throttled even when the host has spare CPU.

### 9.4 Checking I/O

~~~bash
iostat -xz 1
~~~

Correlate device latency, queue depth, throughput, and utilization with slow request timestamps. For networking, inspect socket metrics, retransmits, connection counts, and downstream latency. High device utilization alone does not prove it is the bottleneck; correlate it with application latency.

### 9.5 Tracing Tools

`perf`, eBPF tools, or `strace` can supply additional evidence on CPU samples, scheduling, syscalls, and I/O. Attaching tracing in production can add overhead or require elevated privileges; start with low sampling/trace levels and test on staging whenever possible.

## 10. Analyzing with Java Flight Recorder

### 10.1 Recording with Profile Settings

Start a short recording on a running JVM:

~~~bash
jcmd <pid> JFR.start name=thread-cpu settings=profile duration=5m filename=/var/tmp/thread-cpu.jfr
~~~

Inspect the recording:

~~~bash
jcmd <pid> JFR.check
jfr summary /var/tmp/thread-cpu.jfr
~~~

JFR `profile` typically collects execution samples and other diagnostic events. Events, thresholds, periods, and stack traces depend on the JDK/settings. Recordings also incur overhead; choose duration and events based on the question.

### 10.2 Execution Samples

`ExecutionSample` captures the stack of an executing thread at sampling points. If a method or loop appears frequently in samples, it likely consumes significant CPU. Sampling is a statistical estimate, not an instruction-by-instruction trace or exact timing of every method.

A busy loop can appear repeatedly on the same stack without producing useful throughput. Cross-check samples against CPU time and business progress to tell computation apart from spinning.

### 10.3 Thread CPU Load

On supported runtimes, `jdk.ThreadCPULoad` provides per-thread CPU load across sampling intervals. Use it to identify which threads consume CPU, then check execution samples for the stacks. Events and fields can vary by JDK; inspect recording metadata.

### 10.4 Events for I/O and Waiting

Useful events include:

| JFR event | Investigates |
|---|---|
| `jdk.SocketRead` / `jdk.SocketWrite` | Socket I/O duration and details per supported event. |
| `jdk.FileRead` / `jdk.FileWrite` | File I/O duration and call site if stack trace is present. |
| `jdk.ThreadPark` | Thread parking due to synchronizers, executors, futures, or queues. |
| `jdk.JavaMonitorEnter` | Intrinsic monitor waiting and contention. |
| `jdk.ExecutionSample` | Stacks of executing threads. |
| `jdk.ThreadCPULoad` | Per-thread CPU load on supported runtimes. |

Event names and fields depend on the JDK. Duration events can be filtered by thresholds; absence of an event in a recording does not prove the activity never occurred.

### 10.5 Reading the Recording

~~~bash
jfr print --events jdk.ExecutionSample,jdk.ThreadCPULoad,jdk.SocketRead,jdk.FileRead,jdk.ThreadPark,jdk.JavaMonitorEnter /var/tmp/thread-cpu.jfr
~~~

If your JDK lacks a given event, inspect `jfr metadata` or open the file in JMC to see actual events. Do not assume one fixed event list works identically across all vendors/versions.

### 10.6 CPU Sampling Does Not Measure I/O Wait

Execution samples mainly reflect actively executing threads. Socket/file wait times typically do not show up as running CPU stacks. To understand I/O wait, examine corresponding duration events, thread states, client metrics, and dependent systems.

## 11. Combining Data Sources

| Source | Question answered |
|---|---|
| Process CPU / container CPU | Is the process consuming CPU or hitting quota? |
| Per-thread CPU | Which threads are using CPU? |
| Thread dump | What stacks/states are threads in at snapshot time? |
| JFR `ExecutionSample` | Which stacks are running most often when sampled? |
| JFR I/O events | How long do socket/file operations take? |
| JFR `ThreadPark`/`MonitorEnter` | Where are threads parking or waiting on monitors? |
| Application metrics | How are request latency, throughput, queues, pools, and timeouts behaving? |
| OS I/O/network metrics | Do devices, sockets, or downstream services show saturation? |

A solid conclusion requires matching time windows and matching workloads. If a thread dump was taken at 10:00 while CPU metrics are an hourly average, they cannot be correlated as the same event.

## 12. Choosing Remediation by Bottleneck Type

### 12.1 When Tasks Are CPU-Bound

If profiling confirms CPU-bound behavior:

- Locate hot methods via JFR `ExecutionSample` or a CPU profiler.
- Inspect algorithms, complexity, and data structures.
- Eliminate redundant calculations and unnecessary data conversions.
- Reduce hot-path allocations if allocation/GC contributes to CPU.
- Consider batching, vectorization, or optimized libraries.
- Parallelize only when sufficient CPU exists and work splits cleanly.

Increasing thread count when CPU is already saturated typically increases context switching and contention. More concurrency does not make a single-threaded calculation run faster.

### 12.2 When Busy-Waiting

If threads are spinning:

- Identify the condition the loop is waiting on.
- Check which thread updates the condition and why the event arrives slowly.
- Replace with `wait`/`notify`, `LockSupport`, `BlockingQueue`, latches, or futures as appropriate.
- If polling is required, add intervals, backoff, jitter, timeouts, and cancellation.
- Keep brief spins only with clear latency justification measured on target hardware.

Do not blindly insert `Thread.sleep(1)` into every loop. Sleeping can lower CPU, yet introduces latency and remains polling; choose cadence based on event-detection needs.

### 12.3 When I/O-Bound

If most time is spent in I/O:

- Measure latency per dependency individually.
- Inspect connection pools, queues, and timeouts.
- Use proper connection reuse and pooling.
- Reduce round trips or payload sizes where possible.
- Use async/non-blocking APIs when high concurrent I/O is needed.
- Apply backpressure and bound concurrency to downstream capacity.
- Configure reasonable timeouts, retry budgets, and circuit breakers.

Adding threads helps only when waiting threads can execute independently and downstream systems have spare capacity. If the database is already saturated, more threads usually increase queues and latency.

## 13. Thread Pools and Concurrency by Workload Type

### 13.1 CPU-Bound Pools

For CPU-bound tasks, worker count typically starts near available logical CPUs, then is measured and tuned for the workload. There is no single universal formula: GC threads, event loops, kernel work, container quotas, and neighboring processes also use CPU.

If a process has N actual CPUs allocated, a pool with far more than N workers can grow the runnable queue and context switches without improving throughput.

### 13.2 I/O-Bound Pools

For blocking I/O tasks, more concurrent tasks than cores may be needed because many workers are waiting. However, practical limits are connection pool capacity, downstream concurrency limits, file descriptor/socket limits, per-thread/task memory, queue capacity/timeouts, and rate limits/backpressure.

Do not grow pool size indefinitely to mask slow I/O. Identify the slow dependency and size concurrency to its capacity.

### 13.3 Virtual Threads

Virtual threads allow running many concurrent blocking I/O tasks at lower management overhead than creating a platform thread per task. When a virtual thread waits on a supported blocking operation, the runtime can generally unmount it from its carrier platform thread.

Virtual threads are well suited to simplifying I/O-bound code with many waiting tasks. They do not make CPU-bound computations run faster than available cores, do not expand database capacity, and do not remove connection/socket limits.

Do not spawn millions of tasks without business-level limits. Semaphores, rate limits, bounded queues, or admission control are still needed to protect downstream services.

### 13.4 Event Loops and Non-Blocking I/O

Event loops work well when a few threads manage many channels/sockets. Never execute lengthy CPU-bound work or unexpected blocking I/O on an event-loop thread, as it stalls every connection managed by that loop.

Offload heavy computation to a bounded worker pool; for I/O, use non-blocking/asynchronous APIs compatible with your framework.

## 14. Combined Example: Three Requests with Identical Latency

Suppose three requests each take roughly 1 second of wall time:

| Scenario | Wall time | Worker CPU time | Primary signal |
|---|---:|---:|---|
| Heavy hash calculation | 1,000 ms | 930 ms | Execution samples cluster in hash/loop. |
| Spinning on a flag | 1,000 ms | 900 ms | Repeating stack in polling loop, state not advancing. |
| Waiting on HTTP response | 1,000 ms | 25 ms | High socket read duration, low CPU while waiting. |

Latencies are identical while causes differ. Looking only at wall time makes all three look alike. Looking only at `RUNNABLE` thread state can mistake I/O wait for CPU work. Combining CPU time, stack samples, and I/O durations tells them apart.

### 14.1 Investigating CPU-Bound Requests

1. Capture process/thread CPU during the latency spike.
2. Use JFR `ExecutionSample` to find hot stacks.
3. Check allocation/GC if CPU is driven by allocation or collection.
4. Optimize hot methods and re-benchmark throughput/latency.

### 14.2 Investigating Busy-Waits

1. Capture multiple thread dumps.
2. Find threads with repeating stacks in a polling loop.
3. Measure the thread's CPU time delta.
4. Identify why the condition is not updated or why the producer is slow.
5. Replace with a wait/event mechanism or polling with backoff.
6. Confirm CPU drops while event-detection latency stays within requirements.

### 14.3 Investigating I/O-Bound Requests

1. Inspect thread dumps for socket/file/driver frames.
2. Use JFR `SocketRead`/`FileRead` and client metrics to measure duration.
3. Check pool pending queues, timeouts, retries, and downstream services.
4. Determine whether latency is in connect, server processing, transfer, or pool acquisition.
5. Tune dependencies, timeouts, pools, and concurrency to capacity.

## 15. Common Misinterpretations

| Misconception | Correct understanding |
|---|---|
| `RUNNABLE` means the thread is using CPU. | `RUNNABLE` can include ready-to-run threads or threads in native I/O. |
| `WAITING` always means I/O wait. | May be monitor condition, park, future, queue, or latch. |
| `BLOCKED` covers every kind of blocked thread. | `BLOCKED` in Java typically means waiting on an intrinsic monitor. |
| Low CPU proves the app is waiting on I/O. | It may be waiting on locks, pools, scheduler, quota, or rate limiters. |
| High CPU always means useful computation. | Busy-waits can burn CPU while making little progress. |
| One thread dump is enough to classify. | Multiple snapshots plus CPU/I/O metrics in the same interval are needed. |
| `ExecutionSample` measures exact durations of every method. | It is statistical sampling of executing threads. |
| No `SocketRead` event means no I/O occurred. | Event may be disabled, filtered by threshold, or unsupported by runtime. |
| Increasing thread pool always raises throughput. | It can increase contention, queueing, and downstream saturation. |
| Virtual threads make CPU-bound work faster. | They reduce concurrency overhead for waiting tasks; CPU remains core-limited. |
| Non-blocking means zero waiting. | Event loops/Selectors can still park waiting for readiness. |
| Adding `sleep` solves every busy loop. | Sleep reduces spin yet remains polling and can add latency. |

## 16. Diagnostic Workflow from Symptom to Cause

1. **Define the symptom:** high latency, low throughput, high CPU, or exhausted thread pool?
2. **Select the measurement window:** record timestamps, request mix, and load.
3. **Measure process/container CPU:** check for CPU saturation or throttling.
4. **Measure per-thread CPU:** find threads burning CPU or having low CPU time despite high wall time.
5. **Take multiple thread dumps:** compare stacks, states, lock owners, and native TIDs.
6. **Record JFR:** capture appropriate execution samples, thread CPU load, I/O durations, park, and monitor events.
7. **Correlate OS metrics:** inspect run queues, per-thread CPU, device/network latency, and cgroup quota.
8. **Correlate application metrics:** request latency, queue depth, connection pools, retries, and downstream metrics.
9. **Classify:** CPU-bound, busy-wait, I/O wait, lock/pool wait, or a combination.
10. **Formulate hypothesis:** identify the specific method, loop, lock, dependency, or queue.
11. **Make targeted change:** optimize computation, replace spin with wait, or address I/O/dependency.
12. **Re-benchmark:** run the same workload and compare CPU time, wall time, throughput, latency, queues, and error rate.

## 17. Pre-Conclusion Checklist

- Is the CPU metric process, thread, host, or container quota?
- Have core counts/cpuset and CPU throttling been determined?
- Have CPU time and wall-clock time been separated?
- Were multiple thread dumps captured in the same incident window?
- Were native TIDs mapped to thread dumps in the proper number base?
- Do repeating stacks coincide with rising CPU time?
- Are JFR `ExecutionSample` events showing hot methods?
- Are appropriate JFR I/O, `ThreadPark`, or monitor events present?
- Are threads waiting on sockets or on connection pools/locks/queues?
- Is a downstream service saturated or rate-limiting?
- Do workloads and timestamps align across data sources?
- After changes, did you re-benchmark with the same request mix and concurrency?

## 18. Key Points to Remember

- CPU-bound work spends most of its time computing; busy-wait repeatedly checks state and burns CPU with little progress; I/O-bound work spends most of its time waiting on external operations.
- Wall time measures real elapsed time; CPU time measures time the thread/process actually ran on CPU.
- `RUNNABLE` does not mean actively consuming CPU; socket/native I/O can still appear `RUNNABLE`.
- `WAITING`, `TIMED_WAITING`, and `BLOCKED` describe different forms of waiting; `BLOCKED` specifically indicates waiting on an intrinsic monitor.
- Busy-waits can be identified by repeating stacks across dumps with rising CPU time; `Thread.onSpinWait` is a hint, not a blocking mechanism.
- Blocking I/O typically shows low CPU while waiting; measure socket/file/client durations and inspect downstream services.
- `ThreadMXBean` can measure per-thread CPU time; measure deltas over a representative window and verify runtime support.
- JFR `ExecutionSample` finds actively running stacks; I/O, `ThreadPark`, and monitor events reveal wait times.
- `top -H`, `pidstat`, and OS profilers help map thread CPU; `nid` in HotSpot dumps is a hexadecimal native ID.
- CPU-bound work usually needs hot-path optimization; busy-waits need proper wait mechanisms; I/O-bound work needs latency, pool, timeout, and backpressure fixes.
- Virtual threads help concurrency for blocking I/O tasks but do not increase CPU power or downstream capacity.
- Conclusions must align CPU time, wall time, thread dumps, JFR, OS, and application metrics within the same window.
