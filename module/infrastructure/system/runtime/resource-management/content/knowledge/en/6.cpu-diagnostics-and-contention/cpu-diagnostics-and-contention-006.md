# Distinguishing CPU Execution Time from Waiting Time

## 1. Why Separate CPU Time from Response Time?

A request might take 2 seconds to complete while using only 80 ms of CPU. The remaining time may be spent waiting for a pool connection, waiting on a database, waiting on a socket, waiting for a lock, sitting in an executor queue, or delayed by the OS scheduler. Looking solely at response time tells you the request is slow, not whether CPU is the cause.

Conversely, a request might finish quickly while consuming substantial CPU in a short burst. If many such requests arrive concurrently, CPU can become the bottleneck even when individual request latency still looks acceptable.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, CPU management must be evaluated alongside threads, heap/off-heap memory, files, sockets, and connection pools. This lesson distinguishes:

- **Wall-clock time:** elapsed real time from the start to the completion of an operation.
- **CPU time:** the amount of CPU time actually spent executing a thread or process.
- **Waiting time:** the portion of time work makes no progress because it is waiting for an event, a resource, or a scheduler turn to run.

These three quantities answer different questions. Wall-clock time tells you how long the caller had to wait. CPU time tells you how much compute capacity the work consumed. Waiting time and state metrics reveal what the request was waiting for.

## 2. The Three Time Types and Their Relationship

### 2.1. Wall-Clock Time

Wall-clock time is actual elapsed time. For a synchronous block of code, it can be measured using System.nanoTime():

    long startedAt = System.nanoTime();

    Result result = handleRequest();

    long elapsedNanos = System.nanoTime() - startedAt;
    recordLatency(elapsedNanos);

System.nanoTime() is suitable for measuring elapsed intervals because it uses a monotonic clock unaffected by system clock synchronization or wall-time adjustments. Do not use System.currentTimeMillis() to measure duration when precision and monotonicity are required.

A request's wall-clock time may include:

- Time waiting in a request queue.
- Time a thread waits for the scheduler to grant CPU.
- Time executing code on CPU.
- Time waiting on a lock or monitor.
- Time waiting on a connection pool or semaphore.
- Time waiting on a file, socket, database, or external service.
- Pause time due to GC, safepoints, or CPU throttling.
- Handoff latency between asynchronous tasks.

Therefore, high latency does not automatically imply high CPU usage.

### 2.2. CPU Time

CPU time is the time a thread or process actually executes on a CPU. A thread can exist for 10 seconds yet accumulate only 200 ms of CPU time if it spends most of its life blocked or waiting.

For a single thread, CPU time typically includes user-mode execution and may include kernel/system mode depending on how the OS and JVM expose metrics. It excludes time the thread spends sleeping, waiting on monitors, waiting on sockets, or sitting in queues.

Process CPU time is the sum of CPU time accounted across all threads in the process. On a multi-core host, total process CPU time can accumulate faster than wall-clock time when multiple threads execute in parallel.

### 2.3. Waiting Time

Waiting time is an analytical concept rather than always a single directly measurable metric. It can span several categories:

| Wait category | Example | Where to inspect |
|---|---|---|
| Queue wait | Request sits in an executor queue | Queue depth, task age, submit-to-start duration |
| Scheduler wait | Thread is runnable but has not received CPU | Run queue, CPU quota, throttling |
| Lock wait | Thread waits on synchronized or Lock | Thread dumps, monitor contention, lock profiles |
| Pool wait | Waiting for a connection, semaphore permit, or buffer | Active/idle/pending counts, acquire latency |
| I/O wait | Waiting on file, socket, database, or external service | I/O latency, socket metrics, client timeouts |
| Condition wait | Waiting for an event, message, or state transition | WAITING/TIMED_WAITING, queue/event metrics |
| Runtime pause | GC or safepoint pause | GC logs, JFR, safepoint logs |

For a request executing synchronously on a single thread, a useful mental approximation is:

    Wall-clock time
      ≈ CPU time
      + waiting time
      + handoff/measurement overhead

This is a conceptual model, not an exact additive identity in every system. An asynchronous request may hop across multiple threads; waiting time and CPU time must be aggregated by trace or task context. A GC pause can also stall a request even when its thread is not in the WAITING state.

## 3. Example: Slow Request with Low CPU

Suppose a request measures as follows:

| Component | Duration |
|---|---:|
| Total latency | 1,000 ms |
| Handler thread CPU time | 80 ms |
| Connection pool wait | 250 ms |
| Database wait | 500 ms |
| Queue and scheduler wait | 120 ms |
| Remainder | 50 ms |

In this example, CPU accounts for only about 8% of wall-clock time. Optimizing CPU algorithms will likely yield negligible latency improvement. Investigate the pool wait or database wait first.

Another scenario:

| Component | Duration |
|---|---:|
| Total latency | 100 ms |
| CPU time | 85 ms |
| I/O and pool wait | 10 ms |
| Remainder | 5 ms |

Here, CPU dominates total latency. Use a profiler to locate expensive methods, excessive allocations, serialization, compression, encryption, or inefficient data processing.

Both requests exhibit different latencies and require different diagnostic strategies. A single latency figure is never enough to pick an optimization direction.

### 3.1. CPU Time Is Not Tied to One Fixed Core

If a process has 4 threads running in parallel, within one wall-clock second its cumulative process CPU time can rise by nearly 4 CPU-seconds if all four threads run continuously with sufficient CPU available. Consequently, process CPU percentage can exceed 100% in tools normalized to a single core.

When comparing CPU usage, verify whether the tool normalizes per core, across all host cores, or against container CPU quota. Never compare percentages directly across differing normalizations.

### 3.2. Asynchronous Requests Cannot Be Measured on One Thread

A request may start on an HTTP thread, dispatch work to an executor, receive a callback on an event loop, and resume on yet another thread. The CPU time of the initial thread does not represent the whole request.

For asynchronous flows, use trace/span structures or correlation IDs to stitch execution segments together. Record enqueue, task start, dependency start/end, and response completion timestamps. When calculating per-request CPU time, sum CPU time only across execution segments belonging to that request—without counting waiting periods or unrelated background work.

## 4. Reading Thread States in the JVM

Java provides Thread.State with the following primary states:

| State | Meaning | Interpretation |
|---|---|---|
| NEW | Thread created but not yet started | Not executing yet |
| RUNNABLE | Thread is running or ready to run | May be burning CPU or waiting on OS-level resources |
| BLOCKED | Waiting to acquire an intrinsic monitor lock | Contention on synchronized |
| WAITING | Waiting indefinitely for another thread's action | E.g., Object.wait(), join(), or LockSupport.park() |
| TIMED_WAITING | Waiting with a timeout | E.g., sleep(), wait(timeout), join(timeout), parkNanos() |
| TERMINATED | Thread has finished | No longer executing |

Crucially, RUNNABLE does not prove a thread is currently executing on a CPU. It may be ready to run while waiting for the scheduler, or waiting inside an OS-level call. To verify whether a thread consumes CPU, cross-check CPU time or a profiler.

### 4.1. RUNNABLE with Low CPU

If many threads are RUNNABLE yet process CPU is low, possible reasons include:

- Threads are waiting on a syscall or OS resource.
- CPU quota or scheduler contention keeps threads from running frequently.
- The thread dump captured a brief transition moment between states.
- The workload executes native code or I/O with differing state representations.

Take multiple spaced thread dumps and compare CPU time. Never declare a busy loop from a single RUNNABLE snapshot.

### 4.2. BLOCKED: Monitor Contention

BLOCKED in Java indicates a thread waiting to acquire an intrinsic monitor lock, typically via synchronized. If many requests require a lock held for a long time, throughput can become bottlenecked by that critical section.

Thread dumps usually reveal where a thread is blocked and which monitor is held or awaited. Inspect the lock-holding thread, its stack trace, and lock hold duration.

For example:

    synchronized (sharedCache) {
        refreshCacheFromRemoteService();
    }

If refreshCacheFromRemoteService() performs network I/O while holding the monitor, all other threads needing sharedCache must wait for the entire network round-trip. Shorten the critical section: fetch data outside the lock, then update shared state inside a brief synchronized block if semantics permit.

### 4.3. WAITING and TIMED_WAITING

WAITING typically appears when a thread awaits a signal or completion of another task. TIMED_WAITING appears when waiting with a deadline, such as Thread.sleep() or parkNanos().

Not every WAITING state indicates a bug. A worker waiting at BlockingQueue.take() on an empty queue is normal. A thread waiting on Future.get() may be valid provided waits are bounded and subtasks can complete.

Ask what condition the thread is waiting on, who will wake it, and whether that condition might never be satisfied.

## 5. Measuring CPU Time with ThreadMXBean

ManagementFactory.getThreadMXBean() exposes ThreadMXBean for querying thread telemetry. When supported by the JVM and platform, per-thread CPU time can be retrieved.

Example:

    ThreadMXBean bean = ManagementFactory.getThreadMXBean();

    if (bean.isThreadCpuTimeSupported()) {
        if (!bean.isThreadCpuTimeEnabled()) {
            bean.setThreadCpuTimeEnabled(true);
        }

        long threadId = Thread.currentThread().getId();
        long cpuNanos = bean.getThreadCpuTime(threadId);

        if (cpuNanos >= 0) {
            recordThreadCpuTime(threadId, cpuNanos);
        }
    }

Key notes:

- isThreadCpuTimeSupported() checks whether the JVM supports CPU time tracking.
- isThreadCpuTimeEnabled() checks whether tracking is currently enabled.
- getThreadCpuTime() can return a negative value if the thread no longer exists or measurement is unavailable.
- Enabling CPU time tracking may require appropriate privileges in certain runtimes.
- Precision and overhead vary across JVMs and operating systems.

### 5.1. Computing CPU Time Over an Interval

A single CPU time sample does not show how busy a thread was over an interval. Capture two samples:

    long cpuStart = bean.getThreadCpuTime(threadId);
    long wallStart = System.nanoTime();

    performWork();

    long wallElapsed = System.nanoTime() - wallStart;
    long cpuEnd = bean.getThreadCpuTime(threadId);
    long cpuElapsed = cpuEnd - cpuStart;

    double oneCoreRatio =
        (double) cpuElapsed / (double) wallElapsed;

This ratio approximates the fraction of wall-clock time the thread spent executing on one CPU core. For example, 0.75 indicates the thread used roughly 75% of one core during the interval. If the thread blocked or waited, the ratio will be lower.

This pattern works best when work remains on the same platform thread. If performWork() dispatches asynchronously or hops threads, the current thread's CPU time does not capture the full operation.

### 5.2. Measuring Process CPU Time

ThreadMXBean can list thread IDs and query each thread's CPU time. Summing deltas across live threads approximates JVM process CPU time, though newly created threads, threads exiting between samples, and invalid IDs must be handled carefully.

In production environments, OS- or container-level process CPU metrics are usually better suited for total consumption. ThreadMXBean excels at isolating specific CPU-consuming threads.

### 5.3. Measuring Monitor Wait Time

ThreadMXBean can also provide contention metrics such as blocked and waited durations when contention monitoring is supported and enabled. This helps identify synchronized contention, though it does not cover all I/O waits or pool waits.

Do not enable detailed instrumentation system-wide without evaluating overhead. Enable it purposefully during diagnosis and disable it afterward if no longer needed.

## 6. Measuring Wall-Clock Time and Wait Time by Stage

To understand latency, break requests into meaningful spans or stages. For example:

    request received
       |
       v
    executor queue wait
       |
       v
    application processing
       |
       +----> connection pool acquire
       |             |
       |             v
       |         database query
       |
       +----> remote HTTP call
       |
       v
    response serialization
       |
       v
    response sent

For each stage, record start/end timestamps using a monotonic clock and a correlation ID. Avoid verbose per-call logging; histogram metrics and distributed tracing are usually far better suited.

A latency breakdown table might look like:

| Stage | Metric | Question |
|---|---|---|
| Queue | Submit-to-start duration | How long did the request wait for a worker? |
| Application | Handler duration | How long did application code take? |
| Pool acquire | Acquire duration | How long did acquiring a connection or permit take? |
| Database | Query duration | How long did the database take? |
| HTTP dependency | Client duration | How long did waiting on an external service take? |
| Lock | Contention duration | Which synchronized region delayed the thread? |
| Serialization | Encode duration | Was heavy CPU spent building the response? |

When reading traces, distinguish span duration from CPU time. Spans usually measure wall-clock duration, including waits. CPU profiling reveals actual CPU execution time inside methods.

## 7. Resource Contention vs. CPU-Bound Work

An application can slow down because many threads contend for a single shared resource. In that situation, adding more threads can make things worse.

### 7.1. Lock Contention

Symptoms:

- Many threads BLOCKED on the same monitor.
- Stack traces converge on a single synchronized method or block.
- CPU is not necessarily high because threads are waiting on the lock.
- Throughput barely grows when adding workers.

Remediation:

- Reduce lock hold duration.
- Remove I/O from critical sections.
- Split locks or adopt concurrent data structures where appropriate.
- Avoid global locks for partitionable data.
- Re-measure contention and throughput after changes.

### 7.2. Connection Pool Contention

Symptoms:

- Many requests waiting to acquire connections.
- Active connections consistently near the maximum limit.
- Application CPU may be low while latency is high.
- Database queries may be slow or connection leases overly long.

Distinguish insufficient pool capacity from connections held too long. Inspect acquire wait, active/idle/pending counts, lease duration, query duration, and total database capacity. Increasing pool size when the database is already overloaded can drive latency even higher.

### 7.3. Executor Queue Contention

While a request sits in a queue, it has not started running, so handler CPU time does not increase. Yet latency rises due to queueing delay before a worker begins processing.

Monitor queue depth, task age, submit-to-start latency, active workers, and rejected tasks. If queues grow continuously, arrival rate exceeds processing rate. Apply backpressure, bound queues, or add capacity only after verifying downstream dependencies can handle the load.

### 7.4. I/O Wait

Threads waiting on databases or sockets typically consume negligible CPU for most of that wait. Measure connect, read, write, and response durations separately, and check timeouts and connection health.

Do not confuse client response wait time with server CPU processing time. An external dependency may itself be delayed by queues, locks, or resource exhaustion.

### 7.5. GC and Safepoint Pauses

GC pauses can halt or stall application threads over an interval. Request latency increases even though handler CPU profiles do not explain the full pause duration.

Correlate GC logs, pause durations, allocation rates, heap occupancy, and JFR. Never blame every latency spike on GC; compare exact timestamps between request traces and runtime pauses.

### 7.6. Container CPU Throttling

A container with a CPU quota gets throttled once it exhausts its budget within a quota period. Threads may be runnable yet receive no CPU until the next period. As a result, wall-clock time increases without a proportional rise in CPU time.

Track CPU usage, quota, throttled periods, and throttled time. Evaluate both container CPU limits and actual available node cores. Do not rely solely on average CPU percentages, as throttling can cause sharp short-lived latency spikes.

## 8. Using Thread Dumps, JFR, and Profilers

### 8.1. Thread Dumps

A thread dump captures thread states at an instant. Take multiple spaced snapshots to see whether states persist or shift.

Look for patterns:

- Many threads BLOCKED on the same monitor.
- Many threads WAITING on the same queue or future.
- Many threads TIMED_WAITING inside sleep/polling.
- Specific RUNNABLE threads repeating identical stack traces.
- Workers staying unchanged across multiple snapshots.
- Threads holding locks while executing I/O or lengthy operations.

Thread dumps show wait sites and call stacks, not exact CPU time. Combine them with CPU profiles and pool metrics to confirm root causes.

### 8.2. Java Flight Recorder

JFR records events including execution samples, thread parks, monitor enters, socket I/O, file I/O, GC, and other runtime telemetry depending on configuration. It bridges execution time and waiting time.

Use JFR to answer:

- Which methods consume the most CPU?
- Which threads wait on monitors and for how long?
- Which socket or file I/O calls exhibit high latency?
- When did GC pauses occur and how long did they last?
- Did allocation bursts or lock contention coincide with latency spikes?

JFR runs with low overhead in many production profiles when configuration and duration are well chosen. Recording files may contain sensitive or system-identifying details; safeguard and restrict access.

### 8.3. CPU Profilers vs. Wall-Clock Profilers

CPU profilers sample stacks while threads execute on CPU. They excel at finding hot methods and CPU-heavy algorithms.

Wall-clock profilers sample threads over elapsed real time, including sleeping, blocked, or waiting threads. They excel at finding high-latency paths that consume little CPU.

These two profile modes answer different questions:

| Profile type | When are samples captured? | Best suited to find |
|---|---|---|
| CPU profile | While thread executes on CPU | Hot methods, heavy computation, CPU-intensive serialization/allocation |
| Wall-clock profile | Over elapsed real time | I/O wait, lock wait, pool wait, sleep, and long latency |

If a CPU profile shows no CPU-dominant methods yet a wall-clock profile shows request stacks lingering, investigate wait times across dependencies and shared resources.

## 9. Diagnostic Workflow from Symptom to Root Cause

### Step 1: Identify the Symptom

Classify the symptom:

- High CPU usage.
- High latency with low CPU.
- High CPU with low throughput.
- One hot thread or one hot core.
- Many blocked or waiting threads.
- Latency degrading as workers or replicas increase.

Define the affected process, container, endpoints, and time window.

### Step 2: Compare Wall-Clock Time Against CPU Time

Collect request latency, process CPU time or usage, and per-thread CPU time if possible. If wall-clock is high while CPU time is low, focus on waiting time. If CPU time approaches or scales alongside wall-clock parallelism, focus on CPU profiling.

### Step 3: Break Down Latency by Stage

Inspect queue wait, handler execution, pool acquisition, database queries, HTTP calls, lock contention, and serialization. Identify which stage dominates elapsed time.

### Step 4: Capture Thread Dumps and Profiles

Collect multiple thread dumps. Use JFR or profilers to separate CPU-executing threads from waiting threads. For hot threads, inspect stacks and CPU time; for blocked threads, identify lock owners.

### Step 5: Check Capacity and Contention

Cross-check:

- Executor active workers and queue depth.
- Connection pool active, idle, pending counts, and acquire timeouts.
- Semaphore permits and acquisition latency.
- Lock contention and lock hold duration.
- Socket/file I/O durations.
- CPU quota and throttling.
- GC pauses and allocation rates.

### Step 6: Apply Changes at the Right Layer

Examples:

- CPU-bound: optimize algorithms, cut allocations, batch work, or cap concurrency.
- Lock-bound: shrink critical sections, reduce sharing, or partition data.
- Pool-bound: fix leaks, shorten leases, or align pool sizing with dependency capacity.
- Queue-bound: apply backpressure, bound queues, or balance workers.
- I/O-bound: set timeouts, reuse connections, optimize queries, or improve dependencies.
- Throttling-bound: adjust CPU requests/limits or shed load to match quota.
- GC-bound: cut unnecessary allocations, review heap sizing and object retention.

### Step 7: Verify After the Change

Compare before and after under the same load profile:

- p50, p95, and p99 latency.
- CPU time and CPU usage.
- Throughput and error rates.
- Queue wait and pool acquire duration.
- Lock contention and I/O latency.
- GC pauses and CPU throttling.

A good fix improves the target symptom without shifting the bottleneck onto another dependency.

## 10. End-to-End Example: Diagnosing Rising Latency

Suppose after a deployment, p95 latency climbs from 200 ms to 1.2 seconds while container CPU sits around only 25%. Thread dumps show many workers waiting on the connection pool.

Further measurement reveals:

- Average request thread CPU time rose only slightly.
- Active pool connections are pinned at maximum.
- Acquire wait jumped from a few milliseconds to 700 ms.
- Database query duration rose from 50 ms to 300 ms.
- Some code paths hold database connections open while calling an external HTTP service.

Conclusion: requests are slow mainly due to pool waits and long connection lease durations. CPU optimization will not fix the primary bottleneck. Shorten lease scopes, stop holding connections during HTTP calls, and tune database queries. Afterward, verify that acquire wait, query duration, and p95 latency all drop together.

In a contrasting case: p95 latency rises, container CPU hits its quota, and thread dumps show many RUNNABLE threads. A CPU profile reveals a JSON serialization method dominating samples. Reducing payload size and optimizing serialization drops per-request CPU time and boosts throughput. That is CPU-bound, unlike the pool-bound scenario.

## 11. Common Interpretation Mistakes

1. **Seeing RUNNABLE and concluding the thread is using CPU.** RUNNABLE can also mean ready to run or waiting on OS resources. Verify with CPU time.
2. **Seeing low CPU and concluding the application is idle.** Threads may be waiting on databases, sockets, locks, or pools while latency stays high.
3. **Treating latency as CPU time.** Latency measures how long the caller waited, not compute capacity consumed.
4. **Comparing summed thread CPU time directly to wall-clock without accounting for parallelism.** Multi-threaded execution can produce total CPU time exceeding wall-clock time.
5. **Capturing only one thread dump.** One snapshot cannot show whether threads are progressing or stuck.
6. **Adding workers whenever requests slow down.** If the bottleneck is a pool or dependency, adding workers increases waiting threads and resource pressure.
7. **Relying solely on a CPU profiler for all latency issues.** CPU profilers miss most off-CPU waiting; use wall-clock profiles and tracing too.
8. **Ignoring CPU quotas.** A process may show under 100% by one convention yet still be throttled by container quota or cpuset.
9. **Measuring durations with a non-monotonic clock.** Use nanoTime for intervals to avoid skew from system clock jumps.
10. **Failing to stitch asynchronous spans.** Measuring a single thread or method misses CPU and wait time across child tasks.

## 12. Review and Operations Checklist

When investigating or reviewing a processing flow, confirm:

- Wall-clock latency metrics and histograms exist per endpoint or job type.
- Process/container CPU usage and CPU quota/throttling are measured.
- Per-thread CPU time can be queried when supported by the JVM.
- Traces or spans separate queue, application, pool, and dependency time.
- Multiple thread dumps are captured when investigating incidents.
- RUNNABLE is cross-checked against CPU time or profiler samples before concluding.
- BLOCKED threads are linked to monitor owners and critical sections.
- WAITING/TIMED_WAITING threads have valid wake-up conditions and timeouts.
- Connection pools, executor queues, and semaphores expose active/pending/wait metrics.
- I/O timeouts and latencies are measured per dependency.
- GC pauses and safepoints are correlated against latency spikes.
- CPU profilers and wall-clock profilers are matched to the right question.
- Changes are validated via p95/p99, throughput, CPU, and waiting metrics.
- When raising concurrency, downstream databases, HTTP services, and containers can sustain the load.

Separating CPU time from waiting time is the first step toward picking the right optimization. High CPU time shows the work genuinely requires significant compute; high wall-clock time with low CPU time shows time is dominated by waiting or resource limits. Combining metrics, thread dumps, tracing, and profiling pinpoints exactly where requests spend time so teams fix the real bottleneck.
