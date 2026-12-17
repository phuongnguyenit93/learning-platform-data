# Reading Multiple Thread Dumps Over Time Instead of a Single Snapshot

## Lesson Objectives

After this lesson, you will be able to:

- Explain a thread dump as a point-in-time snapshot of thread states, stack traces, and synchronization information.
- Collect multiple thread dumps within the same incident window with correlatable timestamps, uptime, and metadata.
- Identify threads by name, Java thread ID, native thread ID, and stack signature, and understand the limitations of each identifier.
- Compare states, stack traces, monitor owners, synchronizers, and thread counts across snapshots.
- Distinguish CPU-bound execution, monitor contention, deadlock, I/O wait, thread-pool starvation, and idle workers.
- Understand why `RUNNABLE` state does not automatically mean a thread is consuming CPU.
- Measure per-thread CPU time using `ThreadMXBean` and cross-check it with OS-level thread metrics.
- Combine thread dumps with JFR, GC logs, request latency, and executor metrics to verify hypotheses.
- Investigate growing thread counts, thread leaks, and virtual-thread-related issues.
- Write conclusions based on observed changes over time rather than extrapolating from a single snapshot.

## 1. What Is a Thread Dump?

A thread dump is a snapshot of the state of threads in a JVM at the moment of collection. A dump typically includes thread names, states, stack traces, and information about monitors or synchronizers that threads hold or wait on.

A thread dump helps answer:

- What code is a thread executing?
- Is a thread waiting on a monitor, condition, queue, future, or I/O?
- Are multiple threads waiting on the same lock?
- Does a thread pool still have active workers, or are all of them tied up?
- Is there a deadlock cycle?
- Is the thread count growing over time?

A single dump is only one moment in time. It does not tell you how long a thread has been in that state, what state it just transitioned from, or what it will do next.

For example, a worker `WAITING` on a queue may be completely normal when the system is idle. If many workers are in this state while the queue is empty, that usually indicates an idle pool. Conversely, if all workers are `BLOCKED` or waiting on downstream calls while the queue grows, the system may be suffering from thread-pool starvation.

## 2. Why Do You Need Multiple Snapshots?

### 2.1. A Snapshot Does Not Show Progression

A thread may be `BLOCKED` in the first dump and released immediately afterward. A `RUNNABLE` thread may be executing on CPU, running in native code, or just marked runnable by the scheduler.

By taking multiple dumps over an interval, you can observe:

- Does a thread stay on the same stack or progress through methods?
- Does a thread remain in the same state across captures?
- Are a group of threads waiting on the same monitor?
- Is the lock owner making progress or stuck in another operation?
- Do new threads keep appearing?
- Do queue depth and request latency grow at the same time?

### 2.2. Three Typical Patterns Over Time

~~~text
A. CPU-bound: same thread, repeating call path

T0: RUNNABLE  -> PriceEngine.calculate -> Rule.evaluate
T1: RUNNABLE  -> PriceEngine.calculate -> Rule.evaluate
T2: RUNNABLE  -> PriceEngine.calculate -> Rule.evaluate

B. Lock contention: multiple threads waiting on the same monitor

T0: worker-1 BLOCKED -> waiting for Cache.lock
    worker-2 BLOCKED -> waiting for Cache.lock
    worker-3 RUNNABLE -> Cache.refresh (holding lock)

T1: worker-1 BLOCKED -> waiting for Cache.lock
    worker-2 BLOCKED -> waiting for Cache.lock
    worker-3 RUNNABLE -> RemoteClient.read (still holding lock)

C. Worker idle: normal queue waiting

T0: worker-1 WAITING -> LinkedBlockingQueue.take
    worker-2 WAITING -> LinkedBlockingQueue.take
T1: worker-1 WAITING -> LinkedBlockingQueue.take
    worker-2 WAITING -> LinkedBlockingQueue.take
~~~

These diagrams are illustrative. Conclusions must be grounded in actual stacks, states over time, and application metrics.

### 2.3. Multiple Dumps Are Not Automatically a Profiler

Thread dumps are sparse samples of stacks and states. Three snapshots showing the same stack suggest a thread may be stuck in a code path, but they do not reveal the exact CPU percentage of that method.

To quantify CPU usage, use per-thread CPU time or a profiler/JFR. To measure wall-clock latency, use request tracing, duration events, and application metrics.

## 3. Collecting Comparable Thread Dumps

### 3.1. Confirm the Exact Process

Before capturing, confirm the PID and runtime:

~~~bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
~~~

Ensure the PID belongs to the right service, container/host, and time window. Inside a container, a PID seen from the host can differ from the PID inside the container's namespace. Record both process identity and container/pod identity.

### 3.2. Using `jcmd`

On HotSpot, the standard command is:

~~~bash
jcmd <pid> Thread.print
~~~

To request additional information about ownable synchronizers on supported runtimes:

~~~bash
jcmd <pid> Thread.print -l
~~~

Check the syntax on the running JDK:

~~~bash
jcmd <pid> help Thread.print
~~~

Some options and output formats vary by JDK/vendor. Do not assume every runtime produces identical output.

### 3.3. Using `jstack`

You can use:

~~~bash
jstack -l <pid>
~~~

`jstack` typically ships with the JDK. Use a tool version compatible with the target JVM. Depending on the environment, attaching may require the same user or appropriate privileges.

### 3.4. Signals and Console

On Unix-like systems, HotSpot can usually generate a thread dump when receiving SIGQUIT:

~~~bash
kill -3 <pid>
~~~

The dump is typically written to the JVM's stdout/stderr, depending on how the service was started and how logs are redirected. SIGQUIT is used in HotSpot to request a dump; still verify behavior on your specific JVM/vendor.

On Windows, Ctrl+Break in an appropriate console can trigger the JVM to print a thread dump. For background services, use a supported attach tool instead of assuming an interactive console exists.

### 3.5. Capturing in Sequence

A starting workflow can be:

1. Capture snapshot T0 while symptoms are occurring.
2. Wait a short interval, such as 5–10 seconds.
3. Capture T1.
4. Capture T2 after a similar interval.
5. If needed, capture additional snapshots when load drops or after a dependency recovers.

The interval depends on the issue type. A CPU loop may need snapshots spaced by a few seconds; a persistent deadlock may need only a few snapshots to confirm; brief incidents require tighter spacing, though overhead and size must be weighed.

Do not capture continuously at very high frequency without evaluating impact. Large thread dumps can generate I/O, incur attach overhead, and inflate log volume.

### 3.6. Saving Each Snapshot Separately

Name files with PID and timestamp:

~~~bash
jcmd <pid> Thread.print -l > thread-2026-12-05T101500.txt
jcmd <pid> Thread.print -l > thread-2026-12-05T101510.txt
jcmd <pid> Thread.print -l > thread-2026-12-05T101520.txt
~~~

The example illustrates a naming convention. In real scripts, generate unique timestamps and record exit codes. Never overwrite a previous dump using a fixed filename.

## 4. Metadata to Record Alongside Thread Dumps

Each snapshot should have an accompanying record:

| Metadata | Why it is needed |
|---|---|
| Timestamp with timezone | Correlate with logs, traces, and metrics |
| JVM uptime | Distinguish same process from process restarts |
| PID/process start time | Avoid confusion if a PID is reused |
| Host/container/pod | Identify the exact runtime instance |
| JDK vendor/version/build | Output and behavior can differ |
| GC/heap flags | Explain pauses or memory pressure |
| Request rate and concurrency | Know the load at capture time |
| p50/p95/p99 latency | Link thread state to symptoms |
| Process/container CPU | Distinguish CPU saturation from waiting |
| Queue depth/active workers | Assess executor saturation |
| Downstream latency/errors | Detect slow dependencies |
| Recent GC events near capture | Identify pauses or CPU contention |

If thread dump and metric timestamps are unsynchronized, correlation can be wrong. Synchronize clocks and record timezone/uptime.

## 5. Reading Thread Dump Structure

### 5.1. Thread Header

A HotSpot thread header might look like:

~~~text
"api-worker-17" #84 prio=5 os_prio=0 cpu=1250.00ms elapsed=52.00s tid=0x00007f... nid=0x2a17 waiting on condition
   java.lang.Thread.State: WAITING (parking)
~~~

Fields may include:

- **Thread name:** name set by the application or runtime.
- **Java thread number/ID:** thread identifier within the JVM, depending on format.
- **prio/os_prio:** Java/OS priority levels if displayed.
- **cpu:** accumulated CPU time if provided by the format/runtime.
- **elapsed:** elapsed time as defined by the output format.
- **tid:** internal JVM thread identification info in HotSpot output.
- **nid:** native thread ID; usually displayed in hex on HotSpot.
- **State:** Java thread state.

Not every JDK prints the same fields. Some fields may be omitted, renamed, or have different semantics.

### 5.2. Identifying Threads Across Multiple Dumps

Do not match threads by a single field alone:

- Thread names can collide if a pool creates multiple workers with the same pattern.
- Native IDs can be reused by the OS after a thread terminates.
- Java thread IDs are not stable across process restarts.
- Stacks change depending on the task currently executing.

When correlating, combine thread name, Java ID, native ID, process uptime, pool identity, and stack signature. Confirm the threads belong to the same process instance.

### 5.3. Stack Traces

Stack traces typically show the active method and caller frames. The top frame is closest to the current execution or waiting point; deeper frames are callers.

Comparing stacks across multiple dumps:

- Identical stacks across snapshots may indicate a long-running operation.
- Continuously changing stacks may reflect normal progress or varied workloads.
- Identical stacks across different workers may indicate multiple requests hitting the same code path.
- A native frame can prevent the Java stack from fully explaining wait time.

A stack signature can be formed from the top meaningful frames, ignoring line numbers or noisy volatile frames.

## 6. Understanding Thread States Properly

### 6.1. `RUNNABLE`

`RUNNABLE` means the thread is executing or able to execute as defined by the JVM. It does not prove the thread is continuously consuming CPU.

A `RUNNABLE` thread may be:

- Executing Java bytecode.
- Inside native code.
- Performing an operation that can wait at the OS level.
- Ready to run but not yet scheduled onto a CPU.

If the same thread is `RUNNABLE` with the same stack across multiple dumps, that is a signal to check CPU time, JFR execution samples, and OS thread metrics.

### 6.2. `BLOCKED`

`BLOCKED` in Java thread state typically means the thread is waiting to acquire an intrinsic monitor to enter a `synchronized` block or method.

A dump may show:

~~~text
- waiting to lock <0x00000007...> (a com.example.Cache)
- locked <0x00000008...> (a java.lang.Object)
~~~

Many `BLOCKED` threads waiting on the same monitor indicate contention. Identify the owner holding the monitor and see whether the owner is making progress or performing I/O/remote calls inside the critical section.

### 6.3. `WAITING`

`WAITING` is an indefinite wait state per the API, such as `Object.wait()`, `Thread.join()`, or `LockSupport.park()`.

This can be normal for:

- A worker waiting for a task from a queue.
- A thread waiting on a condition.
- A thread waiting on a future or synchronizer.
- An idle background service.

Read the stack to understand what the thread is waiting for and check whether a task or condition should have woken it up.

### 6.4. `TIMED_WAITING`

`TIMED_WAITING` is waiting with a timeout, such as `sleep`, `wait(timeout)`, `join(timeout)`, or `parkNanos`.

Many `TIMED_WAITING` threads may be timers, schedulers, polling workers, or retry loops. If the thread count grows and each thread waits long-term, check for unbounded thread creation or unclosed lifecycles.

### 6.5. `NEW` and `TERMINATED`

`NEW` threads have not started executing; `TERMINATED` threads have finished. Standard thread dumps focus on live threads, so these two states generally do not appear among live threads.

### 6.6. Do Not Conclude from State Alone

| State | Can be normal when | Needs investigation when |
|---|---|---|
| `RUNNABLE` | Worker processing requests | High CPU and repeating stack with no progress |
| `BLOCKED` | Brief monitor wait | Many threads waiting on the same lock for a long time |
| `WAITING` | Idle worker on queue | Tasks need processing but workers are not advancing |
| `TIMED_WAITING` | Scheduler/sleep | Tight polling, retries, or unbounded thread growth |

States must be read alongside stacks, duration across snapshots, lock owners, and metrics.

## 7. Comparing Multiple Dumps by Thread Identity and Stack

### 7.1. Building a Thread Table Across Snapshots

After reading T0, T1, and T2, build a table:

| Thread | T0 | T1 | T2 | Initial interpretation |
|---|---|---|---|---|
| api-worker-17 | RUNNABLE, Cache.load | RUNNABLE, Cache.load | RUNNABLE, Cache.load | Repeating code path; measure CPU |
| api-worker-18 | BLOCKED, Cache.lock | BLOCKED, Cache.lock | BLOCKED, Cache.lock | Prolonged contention |
| api-worker-19 | WAITING, queue.take | RUNNABLE, Handler.run | WAITING, queue.take | Appears to process a task then go idle |
| scheduler-1 | TIMED_WAITING, sleep | TIMED_WAITING, sleep | TIMED_WAITING, sleep | Likely a normal timer |

This is an illustrative example, not a fixed state pattern.

### 7.2. Comparing Stack Signatures

A straightforward grouping method:

1. Select the top meaningful frames of each stack.
2. Normalize line numbers if unnecessary.
3. Group threads sharing the same stack signature.
4. Count the threads in each group at each snapshot.
5. Observe which groups grow, shrink, or persist continuously.

For example, if 30 workers are all paused in `RemoteClient.readResponse()` across multiple snapshots, check downstream latency, socket timeouts, and connection pools.

### 7.3. Tracking Thread Counts

Record total thread count and break it down by group:

- Application workers.
- HTTP server workers.
- Schedulers/timers.
- GC/compiler/service threads.
- Virtual threads if displayed by the tool.
- Threads from libraries or drivers.

Continuously growing thread counts can indicate a thread leak, unshutdown thread-per-request execution, repeated executor creation, or unclosed schedulers.

Total thread count alone is insufficient. Categorize by name prefix, stack, thread group, and owning component.

### 7.4. Threads Appearing and Disappearing

New threads appearing at T1 and gone by T2 may be short-lived task threads or on-demand workers. That is not necessarily a leak.

Watch for abnormally long-lived threads, high thread creation rates, and concurrent counts rising beyond expectations. Compare thread start/termination metrics if available.

## 8. Distinguishing CPU-Bound Work from Waiting

### 8.1. Signs of CPU-Bound Work

- High process/container CPU in the same window.
- Many `RUNNABLE` threads.
- Same thread or group of threads repeating computational stacks across dumps.
- Significant increase in per-thread CPU time between snapshots.
- JFR `ExecutionSample` events concentrated in the same call tree.

A thread with a repeating stack whose CPU time barely increases may be getting descheduled or sitting in a native path. Cross-check further.

### 8.2. Measuring CPU Time with `ThreadMXBean`

`ThreadMXBean` can provide accumulated per-thread CPU time if supported and enabled by the JVM:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();

if (bean.isThreadCpuTimeSupported()
        && !bean.isThreadCpuTimeEnabled()) {
    bean.setThreadCpuTimeEnabled(true);
}

long[] ids = bean.getAllThreadIds();

for (long id : ids) {
    long cpuNanos = bean.getThreadCpuTime(id);
    if (cpuNanos >= 0) {
        System.out.printf("threadId=%d cpuMs=%.3f%n",
                id, cpuNanos / 1_000_000.0);
    }
}
~~~

CPU time is an accumulated value. To tell whether a thread consumed CPU during an observation window, take two samples:

- `cpu0` at T0.
- `cpu1` at T1.
- `deltaCpu = cpu1 - cpu0`.
- `deltaWall` = elapsed real time between the two samples.

Estimate the percentage of one logical CPU used by the thread:

\[
\text{CPU percent per thread}
=
\frac{\Delta \text{CPU time}}{\Delta \text{wall time}}
\times 100
\]

If a thread consumes one logical CPU continuously throughout the window, the value is close to 100%. The sum across multiple threads can exceed 100% on a multi-core process.

A value of `-1` can indicate CPU time is unsupported or unavailable. Enabling CPU time may incur overhead; enable it only when needed and check permissions/runtime support.

### 8.3. CPU Time Is Not Wall-Clock Time

An operation taking 2 seconds of wall-clock time while using only 10 ms of CPU may be spending most of its time waiting on I/O, locks, or the scheduler. Conversely, a continuously computing method may use CPU for nearly the entire elapsed duration.

Do not rank bottlenecks solely by stack trace or the `elapsed` time in the header.

### 8.4. Correlating OS-Level Thread CPU

On Linux, useful commands include:

~~~bash
top -H -p <pid>
pidstat -t -p <pid> 1
ps -L -p <pid> -o pid,tid,psr,stat,pcpu,comm
~~~

Some tools display OS TID in decimal while HotSpot dumps display `nid` in hex. Convert properly before matching threads; confirm by thread name, process, and time window.

In containers, check CPU quota, throttling, and cgroup metrics. A thread may be `RUNNABLE` yet starved of CPU due to quota or host contention.

## 9. Analyzing Monitor Contention and Deadlocks

### 9.1. Finding Multiple Waiters on the Same Monitor

When multiple threads are `BLOCKED`, compare monitor identities in the dump. If they are waiting on the same object monitor, that group may be contending for a critical section.

Find the owner thread holding that monitor. The owner's stack reveals whether it is:

- Computing inside a `synchronized` block.
- Waiting on I/O while still holding the monitor.
- Invoking a callback that might block.
- Waiting on another lock, forming a lock chain.
- Running normal code inside an overly long critical section.

### 9.2. Tracking the Owner Across Snapshots

If the same owner keeps holding the monitor with the same stack across dumps, the lock may be held too long. If the owner changes and waiters clear, contention may be a short burst.

Cross-check with p95/p99 latency and waiter counts. A lock blocking one thread might be minor; a monitor blocking most request workers can stall the service.

### 9.3. Deadlocks

A deadlock is a circular wait on resources: thread A holds lock 1 and waits for lock 2, while thread B holds lock 2 and waits for lock 1.

A thread dump can print a deadlock summary and lock ownership chain. Use:

~~~bash
jcmd <pid> Thread.print -l
~~~

`ThreadMXBean` also provides APIs to find deadlocked threads across monitors and synchronizers. Deadlocks typically persist across multiple snapshots with the same cycle; verify exact monitor ownership and thread identities.

### 9.4. AQS and Ownable Synchronizers

`ReentrantLock`, `Semaphore`, and other synchronizers can rely on `AbstractQueuedSynchronizer` and `park`. They do not necessarily show up as intrinsic monitor `BLOCKED` threads.

Use `Thread.print -l` when supported by the runtime to inspect ownable synchronizers. Combine with JFR `ThreadPark`, stack traces, and application-level lock metrics.

Do not conclude there is no contention just because you do not see many `waiting to lock` lines.

## 10. Distinguishing I/O Wait, Queue Wait, and Pool Starvation

### 10.1. I/O Wait

Threads may be inside socket or file operations. Stacks may pass through socket read/write or native I/O methods.

Signs:

- Low CPU relative to wall-clock latency.
- Many workers waiting on the same endpoint or client call.
- Long JFR `SocketRead`/`SocketWrite` durations if events are enabled.
- Elevated downstream latency/errors or connection pool wait times.

Verify timeouts, retries, connection pools, DNS, network, and downstream metrics. A thread dump alone does not tell you which remote service is at fault.

### 10.2. Normal Queue Wait

Workers `WAITING` on a queue like `LinkedBlockingQueue.take()` can be normal idle behavior when there are no tasks.

If the queue is empty, idle waiting workers are healthy. Do not try to force every thread to be `RUNNABLE`.

### 10.3. Thread-Pool Starvation

Pool starvation can occur when:

- All workers are blocked on a dependency.
- Tasks need a worker to finish, while existing workers wait on other tasks in the same pool.
- The queue grows while active workers make no progress.
- `CallerRuns` or nested submissions create circular dependencies.
- The thread pool is too small for the blocking workload.

Compare queue depth, active count, completed task count, oldest task age, and worker stacks across snapshots. Increasing pool size is not a default fix; it can overload downstream services or increase contention.

### 10.4. `ForkJoinPool` and Common Pool

`ForkJoinPool` uses workers and work-stealing. Thread dumps can show workers running tasks, parked, or waiting on joins. Unmanaged blocking operations can reduce effective parallelism.

Inspect worker count, queued submissions, steals, and task behavior. If using blocking I/O inside `ForkJoinPool`, evaluate managed blocking or a separate executor tailored to the workload.

## 11. Combining JFR and Thread Dumps

Thread dumps provide stack/state snapshots. JFR records events on a timeline and via sampling. The two sources complement each other:

| Question | Thread dump | JFR |
|---|---|---|
| Which stack is the thread on? | Yes | Yes, in events with stacks |
| What is the current state? | Yes | Related events exist, though not a full state snapshot |
| Which methods consume the most CPU? | Only hinted via repeated stacks | Execution samples provide relative quantification |
| Prolonged monitor contention? | Owner/waiter snapshot | `JavaMonitorEnter` duration and stack if enabled |
| Thread parking? | Stack/state snapshot | `ThreadPark` events |
| Socket/file I/O duration? | Stacks can suggest it | I/O duration events if enabled |
| Thread count changes? | Count per snapshot | Thread lifecycle events depending on settings |

Common JFR events depending on JDK/settings include:

- `jdk.ExecutionSample`.
- `jdk.ThreadCPULoad`.
- `jdk.JavaMonitorEnter`.
- `jdk.ThreadPark`.
- `jdk.SocketRead` and `jdk.SocketWrite`.
- Thread start/end events.

Check event metadata and recording settings. Missing events may be due to disabled events, thresholds, or lack of runtime support.

## 12. Multi-Thread-Dump Investigation Workflow

### Step 1: Confirm Symptoms

Record CPU, latency, timeouts, throughput, queue depth, error rate, and start time.

### Step 2: Confirm the Process

Record PID, process start time, JDK, host/container, and JVM uptime.

### Step 3: Capture T0, T1, T2

Use the same command on the same process at an appropriate interval. Record exact timestamps for each file.

### Step 4: Count and Group Threads

Group by pool/name prefix, state, stack signature, and native ID. Record total thread count and per-group counts.

### Step 5: Compare States and Stacks

Identify threads holding the same stack, changing stacks, changing states, disappearing, or newly appearing. Do not treat a single state as a conclusion.

### Step 6: Trace Lock Chains

Group `BLOCKED` threads by monitor. Locate the owner and check whether the owner advances across snapshots. Check ownable synchronizers if present.

### Step 7: Measure CPU

Use `ThreadMXBean` or OS per-thread metrics to compute CPU time deltas. Correlate with process/container CPU and quota.

### Step 8: Inspect I/O and Queues

Cross-reference stacks, JFR I/O events, downstream metrics, executor active count, and queue age.

### Step 9: Verify with Independent Sources

Use JFR, GC logs, request traces, application metrics, and thread pool metrics to corroborate.

### Step 10: Document Conclusions and Actions

Every conclusion should state:

- Snapshot/time window.
- Thread identity or thread group.
- State/stack/lock pattern across dumps.
- CPU/queue/I/O/latency evidence.
- Primary hypothesis and alternative explanations.
- Corrective action and metrics used for verification.

## 13. Practical Examples

### 13.1. CPU-Bound Loop

An endpoint is slow and process CPU is high. Three dumps spaced seconds apart show the same worker group `RUNNABLE`, with repeating stacks at `RuleEngine.evaluate()` and `PricingService.calculate()`.

`ThreadMXBean` shows the workers' CPU time increasing nearly equal to elapsed time. JFR `ExecutionSample` events cluster in the same call tree.

The CPU-bound hypothesis is reinforced. Next, use a profiler/benchmark to pinpoint the loop or algorithm, then re-measure CPU/request and latency.

### 13.2. Lock Contention from a Remote Call Inside `synchronized`

Three dumps show 20 request workers `BLOCKED` waiting on the same cache monitor. One owner holds the monitor across all three snapshots; the owner's stack is inside a remote HTTP call.

Process CPU is not high, yet p99 latency spikes. JFR `JavaMonitorEnter` shows long contention durations.

The likely cause is performing a remote call inside the critical section. Move the remote fetch outside the `synchronized` region using single-flight refresh or snapshot updates; verify that contention and p99 drop.

### 13.3. Slow Downstream Causing Pool Starvation

Queue depth grows and active worker count equals pool size. Multiple dumps show worker stacks in socket reads to the same downstream service. Process CPU is low and request timeouts increase.

This indicates workers are held up by I/O. Inspect downstream latency, timeouts, connection pools, and retries. Bounded queues and backpressure protect the heap; dedicated executors or async designs can isolate workloads where appropriate.

### 13.4. Normal Idle Workers

Many workers are `WAITING` at queue `take` across snapshots, queue depth is 0, CPU is low, and latency is normal. This is an idle pool, not a hang.

Do not add workers simply because you see many `WAITING` threads. Examine workload and queue metrics.

### 13.5. Thread Leak

Thread count grows from 80 to 300 over cycles. New threads are named `report-worker-*`, with stacks waiting on their own queues and never disappearing after jobs finish.

Source code and metrics show each report generation creates a new executor without shutting it down. Shut down executors according to lifecycle, reuse pools appropriately, and verify that thread count plateaus over multiple cycles.

## 14. Virtual Threads and Limitations of Platform-Thread Dumps

Virtual threads can exist in very large numbers and mount/unmount across platform threads. Thus, dumps focused only on platform threads cannot fully show every virtual thread's state.

When an application uses virtual threads:

- Identify the JDK version and how dumps support virtual threads.
- Check `Thread.dump_to_file` and its help output on the target JDK if structured dumps are needed.
- Use JFR virtual-thread events if supported by the runtime.
- Track live virtual thread counts and lifecycles.
- Distinguish waiting virtual threads from occupied carrier/platform threads.
- Investigate pinning when a virtual thread holds a carrier in situations recorded by the runtime.

Do not directly apply platform-thread worker counting to infer active task counts in a virtual-thread-per-task application.

## 15. Common Mistakes

| Mistake | Why it is wrong | Proper approach |
|---|---|---|
| Concluding from one dump | Cannot tell if state persists | Capture multiple timestamped snapshots |
| Assuming `RUNNABLE` means high CPU | May be in native code or waiting for scheduler | Measure CPU time/JFR/OS metrics |
| Assuming `WAITING` always means hung | Idle workers commonly wait on queues | Inspect stacks and queue depth |
| Assuming `BLOCKED` always means deadlock | May just be brief contention | Compare owners/waiters over time |
| Matching threads by name alone | Names can collide or be reused | Combine IDs, process uptime, and stack |
| Assuming `nid` is always decimal | HotSpot usually prints `nid` in hex | Convert before matching OS TIDs |
| Assuming identical stacks prove a CPU loop | Thread might be blocked or descheduled | Cross-check per-thread CPU deltas |
| No monitor contention means no lock wait | AQS/park does not appear as intrinsic monitor | Check synchronizers, `ThreadPark`, and metrics |
| Increasing pool size always fixes starvation | May overload downstream services | Find where workers are held and add backpressure |
| Using thread dumps instead of JFR | Snapshots lack timelines and sampling | Use both sources complementarily |
| High thread count always means a leak | Pool may legitimately be configured large | Track trends, owners, and lifecycles |
| Faster dump cadence is always better | Increases overhead and log volume | Choose cadence to match the incident |

## 16. Data Protection and Safe Operations

Thread dumps can contain internal package/class names, thread names, endpoints, file paths, and partial data in stacks/local representations depending on the tool. Always:

- Store files in restricted-access directories.
- Do not upload dumps publicly or attach them to unauthorized tickets.
- Redact sensitive information before sharing.
- Record metadata without embedding tokens/passwords in thread names or custom labels.
- Limit snapshot counts and file retention periods.
- Avoid repeatedly running attach commands on heavily overloaded instances.
- Ensure dumps belong to the right process and do not confuse PIDs after restarts.

Thread dumps are generally lighter than heap dumps, yet still incur cost and can become very large in thread-heavy applications.

## 17. Multi-Thread-Dump Reading Checklist

- [ ] Confirmed exact PID, process start time, host/container, and JDK.
- [ ] Collected at least two snapshots in the same incident window; usually three to observe trends.
- [ ] Recorded timestamps, timezone, and uptime clearly.
- [ ] Selected an appropriate interval between captures for the issue.
- [ ] Matched threads using multiple signals, not just thread name.
- [ ] Compared states and stack signatures.
- [ ] Counted threads by pool/name prefix.
- [ ] Grouped `BLOCKED` threads by monitor and identified owners.
- [ ] Inspected `WAITING`/park stacks to distinguish idle workers from starvation.
- [ ] Measured CPU time deltas for suspected CPU-bound threads.
- [ ] Cross-checked OS/container CPU and throttling.
- [ ] Checked I/O duration, downstream latency, and queue metrics.
- [ ] Reviewed JFR/GC logs where needed.
- [ ] Documented alternative explanations and evidence limits.
- [ ] Stored and shared dumps in compliance with security policies.

## 18. Post-Lesson Self-Check

1. What information is captured in a thread dump snapshot?
2. Why is a single dump insufficient to determine if a thread is stuck?
3. What metadata should be recorded with each snapshot?
4. Distinguish Java thread ID, native thread ID, and thread name.
5. Why can a native ID be reused?
6. Does `RUNNABLE` prove a thread is consuming CPU?
7. Distinguish `BLOCKED`, `WAITING`, and `TIMED_WAITING`.
8. How do you identify CPU-bound behavior across multiple snapshots?
9. How do you compute per-thread CPU percentage from two `ThreadMXBean` measurements?
10. Why can CPU time and wall-clock time differ significantly?
11. How do you locate the monitor owner when multiple threads are `BLOCKED`?
12. Why might AQS contention not show up as intrinsic monitor `BLOCKED`?
13. Which metrics distinguish idle workers from thread-pool starvation?
14. How do thread dumps and JFR complement each other?
15. Why do virtual-thread applications require different observability than platform-thread pools?
16. What precautions are needed when capturing and sharing production thread dumps?

## References

- [jcmd tool documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [jstack tool documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jstack.html)
- [ThreadMXBean API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Thread.State API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.State.html)
- [Java Flight Recorder documentation](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-configurations.html)

## Key Takeaways

A thread dump is a snapshot; only a timestamped sequence of snapshots shows whether threads are progressing, holding the same stack/state, waiting on locks, or stuck in an operation. Match threads using name, Java/native IDs, process uptime, and stack signature; interpret states alongside stacks and lock ownership. `RUNNABLE` does not equate to high CPU, `WAITING` can indicate idle workers, and `BLOCKED` does not automatically mean deadlock. Measure CPU time deltas with `ThreadMXBean` or OS metrics, and cross-reference queue/active workers, downstream latency, JFR, and GC logs. For virtual threads, check whether your tools/JDK support full virtual-thread dumps. Conclusions should state the time window, thread patterns, independent evidence, and limitations; store dumps securely and capture only at the necessary cadence.
