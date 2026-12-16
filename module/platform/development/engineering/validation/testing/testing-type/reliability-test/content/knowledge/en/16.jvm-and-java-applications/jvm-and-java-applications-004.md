# Thread Leaks, Deadlocks, and Non-Terminating Tasks

A Java application can keep accepting requests while gradually losing its ability to serve because the thread count climbs continuously, a group of threads gets stuck waiting on locks, or background tasks never finish. These bugs rarely stop the process immediately. They exhaust thread pools, hold connections and memory, increase latency, build ever-longer queues, and eventually cascade into availability incidents.

Reliability testing must detect thread and task lifecycle issues under normal load, sustained load, and dependency failures. This lesson focuses on thread leaks, deadlocks, starvation, hung or unresponsive-to-cancellation tasks, how to observe the JVM, and how to prove system recovery. The content ties into SLI/SLOs, fault injection, long-running testing, and RTO/RPO evidence in the reliability testing module.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish thread leaks, deadlocks, livelocks, starvation, and hung tasks.
- Identify common causes in thread pools, executors, locks, and asynchronous code.
- Design task lifecycles with explicit timeouts, cancellation, and shutdown.
- Collect thread dumps, JFR, and JVM metrics to pinpoint stuck or abnormally growing threads.
- Build fault injection scenarios and soak tests to uncover bugs that surface only over long durations.
- Verify recovery after slow dependencies, stuck workers, or stalled thread groups.
- Measure SLI/SLOs, detection time, resource release time, and RTO/RPO with traceable evidence.

## 1. Distinguishing Thread and Task Failure Modes

Symptoms can look similar: slow requests, growing queues, and changing CPU or memory. Classify accurately to choose the right measurements and fixes.

| Issue | Meaning | Common Signs |
|---|---|---|
| Thread leak | Threads are created or retained without terminating per expected lifecycle | Thread count rises over time or fails to return to baseline after load spikes |
| Deadlock | Two or more threads wait on resources held by each other, forming a wait cycle | Threads sit motionless in `BLOCKED` or `WAITING`; zero progress |
| Starvation | A thread or group of tasks repeatedly fails to acquire CPU, locks, or execution slots | Certain tasks wait a long time even though the system still processes other tasks |
| Livelock | Threads stay active yet continuously react to each other without completing work | CPU may be high, logs repeat, operation attempts rise while state makes no progress |
| Hung/stuck task | A task blocks on I/O, locks, dependencies, or a loop without an exit condition | Certain tasks exceed execution limits significantly and hold resources |
| Thread pool exhaustion | The pool has no free threads left to accept new work | Queues grow, requests are rejected or wait long even when thread count does not grow |
| Thread-bound resource leak | Threads retain `ThreadLocal`, context, classloaders, or resources after work finishes | Heap grows, connections/file descriptors go unreleased, redeploys fail |

A thread leak does not necessarily mean a new thread is spawned per request. An unclosed executor, a scheduled task holding long-lived references, or an uncleaned `ThreadLocal` in a thread pool can also retain resources across many cycles. Conversely, a high but stable thread count can be a valid design; compare against baseline, pool configuration, and load level.

## 2. Thread Leaks in Java Applications

### 2.1. Unbounded Thread Creation

One anti-pattern is creating a new thread per request or per task without bounding concurrency. Under rising load, thread count can outpace processing capacity. Each platform thread consumes a stack and native resources; too many threads increase context-switching overhead, memory usage, and scheduler pressure.

Unsafe example:

```java
void handle(Request request) {
    new Thread(() -> process(request)).start();
}
```

This code lacks thread count management, backpressure, timeouts, and shutdown. If a dependency slows down, threads accumulate and hold requests along with associated resources.

Use a bounded executor, a suitably sized queue, and an explicit rejection policy. Illustrative example:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    8,
    16,
    30,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.AbortPolicy()
);
```

These numbers are examples only. Pool and queue sizes must be based on processing time, concurrency, downstream resources, and SLOs. Rejection policies must translate into observable responses; never silently drop tasks.

### 2.2. Unclosed Executors

Executors spawn threads that can stay alive after the business task finishes. A common scenario is creating an executor inside a method or per request without calling `shutdown`, or starting a scheduler without managing its lifecycle.

```java
void startWork() {
    ExecutorService executor = Executors.newFixedThreadPool(4);
    executor.submit(this::runBackgroundWork);
    // No shutdown or clear lifecycle owner.
}
```

Define who owns the executor, when it is created, when it stops accepting new tasks, and who waits for running tasks to complete. Application-wide shared executors generally need to be managed by the application/container lifecycle.

### 2.3. Retained ThreadLocal and Context

`ThreadLocal` is useful for storing per-thread context, yet thread pools reuse threads across many requests. Without calling `remove()` in `finally`, data from a previous request can persist when the thread handles a subsequent request. Large values or references to classloaders can grow the heap and break redeploys.

```java
try {
    requestContext.set(context);
    processRequest();
} finally {
    requestContext.remove();
}
```

Testing must verify that context is cleared on success, exceptions, timeouts, and cancellations. Do not check thread counts alone; inspect heap, retained objects, and whether context leaks across requests.

### 2.4. Periodic Tasks and Listeners

Scheduled executors, listeners, callbacks, or consumers can keep threads alive longer than intended. Ensure unregister/close mechanisms run when components stop. For periodic tasks, define behavior when one execution runs longer than the next interval, when a task throws an exception, and when shutdown occurs mid-execution.

A failing scheduled task may stop running future iterations depending on the API and exception wrapping. Conversely, a task that never finishes can cause subsequent schedules to lag indefinitely. Both cases require metrics for last-success time, duration, failures, and missed executions.

## 3. Deadlocks, Starvation, and Livelocks

### 3.1. Lock-Ordering Deadlocks

Deadlocks often occur when threads acquire multiple locks in different orders.

```text
Thread A: holds Lock 1 -> waits for Lock 2
Thread B: holds Lock 2 -> waits for Lock 1
```

Neither thread can proceed because each waits for a resource held by the other. A deadlock may affect only a subset of requests or a background flow, making the system appear alive overall.

Design mitigations:

- Enforce a consistent lock acquisition order across the entire codebase.
- Keep critical sections short and avoid calling external dependencies while holding locks.
- Use `tryLock` with timeouts where appropriate, and handle failures explicitly.
- Reduce the number of locks held simultaneously or replace them with suitable concurrent data structures.
- Do not invoke uncontrolled callbacks or execute arbitrary code while holding a lock.

Example using timeout with `ReentrantLock`:

```java
if (lock.tryLock(200, TimeUnit.MILLISECONDS)) {
    try {
        updateState();
    } finally {
        lock.unlock();
    }
} else {
    recordLockContention();
    throw new LockUnavailableException();
}
```

Timeouts prevent indefinite waiting but do not fix the underlying contention by themselves. Measure timeout rates and ensure failure paths do not drop updates or create invalid business states.

### 3.2. Deadlocks Across Other Resources

Deadlocks are not restricted to `synchronized` or `Lock`. They can occur when a thread holds a database connection while waiting for another task in the same pool, and that subtask needs a connection or pool slot currently held. A thread may block on `Future.get()` when the task was submitted to the same executor that has no free threads left.

Example: all threads in a parent pool submit child tasks to the same pool and wait for their results. No threads remain to run the child tasks. This is a thread starvation deadlock. Avoid blocking waits within the same pool when child tasks require slots from that pool; consider separating executors, using asynchronous composition, or sizing limits based on resource analysis.

### 3.3. Starvation

Starvation occurs when a task repeatedly fails to receive needed resources. Causes can include:

- Long-running tasks occupying the entire thread pool.
- Low-priority tasks never getting picked while high-priority load keeps arriving.
- A thread holding a lock too long or unfair lock behavior.
- Blocking I/O occupying workers designed for short tasks.
- Unpartitioned queues or lack of fairness across work types.

Tests should measure queue wait time and oldest task age, not just task duration. A high-throughput system can still violate SLOs if a subset of requests waits indefinitely.

### 3.4. Livelock

In a livelock, threads keep running yet repeatedly yield, retry, or mutate state in ways that produce no forward progress. For example, two processes repeatedly detect a conflict, roll back together, and retry almost simultaneously. CPU may be high while completed transactions remain low.

Jittered backoff, retry caps, arbitration, or deterministic yielding rules help break the cycle. Tests must observe business progress, not just verify that threads remain `RUNNABLE`.

## 4. Non-Terminating Tasks and Cancellation

### 4.1. Why Don't Tasks Stop?

A task may fail to terminate because it:

- Waits on I/O with no timeout.
- Waits indefinitely on a lock or semaphore.
- Loops without checking a stop condition.
- Ignores interrupts or swallows `InterruptedException`.
- Waits endlessly on a `Future`/`CountDownLatch`/`BlockingQueue`.
- Calls a hung dependency whose client does not support cancellation.
- Waits on a subtask that has no threads available to run.

Every blocking operation requires a timeout or cancellation policy. In long loops, check interruption or cancellation tokens at safe points.

### 4.2. Interruption Is a Cooperative Signal

`Thread.interrupt()` does not forcibly kill a thread. It sets the interrupt status or causes certain blocking operations to throw `InterruptedException`. Code must respond properly, release resources, and terminate or propagate the interruption to the caller.

```java
void pollUntilDone() throws InterruptedException {
    while (!isComplete()) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task cancelled");
        }
        pollOnce();
        Thread.sleep(100);
    }
}
```

If you catch `InterruptedException` and cannot rethrow it, usually restore the interrupt status via `Thread.currentThread().interrupt()` after cleanup. Never swallow interruption and continue running as if nothing happened.

### 4.3. Future.cancel and Limits of Cancellation

`Future.cancel(true)` requests interrupting the task if it is currently running. It does not guarantee the task stops immediately. If the task is inside a library that ignores interrupts or executing a native call, it may keep running. Therefore, tests must verify actual dependency and driver behavior, not just check that `cancel()` returns `true`.

For each task, record:

- Timestamp when cancellation was requested.
- Timestamp when the task actually terminated.
- Time to release connections, locks, and resources.
- Whether side effects already committed.
- Final operation state and safety of retrying.

### 4.4. Shutting Down Executors

A controlled shutdown procedure typically includes:

1. Stop accepting new tasks.
2. Wait for current tasks to finish within a finite deadline.
3. If time expires, request cancellation or interruption per policy.
4. Wait an additional bounded grace period for tasks to release resources.
5. Record tasks still running and decide handling according to the application lifecycle.

Example:

```java
executor.shutdown();
if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
    List<Runnable> pending = executor.shutdownNow();
    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
        log.warn("Executor did not terminate");
    }
}
```

Wait durations must fit the workload and application shutdown deadline. `shutdownNow()` only attempts to interrupt threads and returns not-yet-started tasks; it cannot forcibly terminate uncooperative code. If a task cannot stop safely, isolate or bound its impact at the process/container level.

## 5. Thread Pools, Queues, and Backpressure

Thread pools bound concurrency and reuse threads. Improper pool settings can induce starvation or mask incidents behind unbounded queues.

### 5.1. Pool Too Small or Too Large

Too small a pool makes tasks wait long, especially when threads block on I/O. Too large a pool increases context switching, consumes stack memory, and can overload downstreams. For CPU-bound tasks, thread counts generally stay close to usable cores; for I/O-bound tasks, size based on wait time, target throughput, and dependency limits.

Do not apply one universal formula to every pool. Measure queue wait, active threads, task duration, CPU utilization, blocking time, and downstream concurrency to tune.

### 5.2. Unbounded Queues

An executor using an unbounded queue may never spawn threads beyond core size while continuing to accept tasks. When arrival rate exceeds processing rate, the queue grows unboundedly, raising memory usage and latency. The system may appear not to reject requests while actually unable to complete them within SLO.

Queues should have appropriate bounds and full-queue policies: reject, caller-runs (if safe), shed load, or route into a durable queue. Record rejections and queue age as SLIs.

### 5.3. Blocking and Pool Isolation

Do not let a single pool serve short tasks, long blocking tasks, and critical background jobs simultaneously if they can block one another. Use bulkheads or separate executors by workload class and dependency. Cap concurrency per provider to prevent one downstream failure from consuming all application threads.

### 5.4. Virtual Threads

Virtual threads reduce the cost of creating and managing many I/O-waiting tasks in suitable applications. However, they do not eliminate limits on database connections, file descriptors, API quotas, or CPU. A million virtual threads can still generate excessive concurrent requests to a dependency.

When using virtual threads, test actual concurrency, gate scarce resources with semaphores or bulkheads, and observe pinning/blocking according to the JDK version. Do not treat migrating to virtual threads as an automatic fix for deadlocks, starvation, or cancellation-unresponsive tasks.

## 6. JVM Observation and Diagnostics

### 6.1. Thread Dumps

Thread dumps reveal thread states, stack traces, awaited monitors/locks, and inter-thread relationships at a point in time. Use `jcmd` or `jstack` in authorized environments.

Example diagnostic commands:

```text
jcmd <pid> Thread.print
jstack <pid>
```

Collect multiple thread dumps spaced at short intervals when suspecting hung tasks. A single dump shows only a snapshot; multiple snapshots establish whether threads progress or stay stuck at the same stack frames.

When reading dumps, look for:

- Threads in `BLOCKED`, `WAITING`, `TIMED_WAITING`, or `RUNNABLE` states.
- Stack frames repeated at the same line across multiple dumps.
- Lock owners and threads waiting on those locks.
- Pool workers waiting on the queue vs. blocked in a dependency.
- Unusually named threads or thread counts rising in a pattern.
- Deadlock reports if the JVM detects monitor/ownable synchronizer cycles.

Do not conclude every `RUNNABLE` thread is using CPU; this state can include threads waiting in native I/O depending on how the JVM reports it. Cross-reference CPU samples and JFR for accuracy.

### 6.2. ThreadMXBean

`ThreadMXBean` exposes current thread count, peak thread count, daemon thread count, and deadlock detection. Example:

```java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
int live = bean.getThreadCount();
int peak = bean.getPeakThreadCount();
long[] deadlocked = bean.findDeadlockedThreads();

if (deadlocked != null && deadlocked.length > 0) {
    ThreadInfo[] info = bean.getThreadInfo(deadlocked, true, true);
    // Send filtered information to diagnostic system.
}
```

Do not emit sensitive data or unbounded stack traces into metrics. Store dumps in access-controlled log/diagnostic systems and use aggregated metrics for alerting.

### 6.3. Java Flight Recorder (JFR)

JFR observes thread scheduling, contention, monitor waits, parks, socket I/O, allocations, and other JVM events typically with low overhead when properly configured. Use JFR to correlate when threads started waiting, lock contention rose, and request latency degraded.

In long-running tests, use time-bounded recordings or suitable continuous recording settings. Watch storage size, retention, and sensitive data that may appear in events. Define access controls and retention before enabling in production.

### 6.4. Operational Metrics

Recommended metrics to track:

| Group | Metrics | Signs Requiring Investigation |
|---|---|---|
| JVM threads | Live, peak, daemon, started thread count | Continuous climb or failure to return to baseline after load |
| Executor | Pool size, active count, completed tasks, rejected tasks | Active hits max, completions drop, rejections climb |
| Queue | Queue depth, oldest task age, wait time | Queue climbs continuously or oldest task exceeds threshold |
| Locks | Contention count/time, blocked threads | Lock wait time increases or one lock dominates |
| Tasks | Duration, timeouts, cancellations, tasks still running | Tasks miss deadlines or fail to stop after cancel |
| CPU | Process CPU, thread CPU, run queue | Livelock or CPU-burning loop |
| Memory | Heap, native memory, thread stacks, GC | Growth alongside thread count or retained contexts |
| Resources | DB connections, file descriptors, sockets | Threads hold resources too long or leak alongside |
| Business | Request success, throughput, queue age, operation completion | Threads stay alive yet work fails to complete |

Tag metrics with service, pool name, and workload class. Never use thread IDs or request IDs as high-cardinality labels.

## 7. Designing Fault Injection and Soak Tests

Some bugs appear only when multiple factors combine or after extended periods. Therefore, both targeted short tests and long-running tests are needed.

### 7.1. Thread Leaks Under Repeated Load

Generate cyclic workloads: ramp load up, hold steady, ramp down, and let the system idle. After each cycle, measure live threads, peak, pool size, queue depth, and heap. If thread count increases after each cycle even after load drops, investigate executors, schedulers, listeners, and non-terminating tasks.

The pass criterion should not be zero threads after load stops. Pools may retain threads for reuse. The right criterion is that thread counts return to or stabilize around a defined baseline rather than scaling linearly with request or cycle count.

### 7.2. Controlled Deadlocks

In a test environment, create two tasks acquiring two locks in opposite orders to verify deadlock detection and alerting work. Also test high lock contention without deadlock to avoid false alerts. Afterward, stop the test process or release the fixture; do not inject deadlocks into unisolated production workloads.

### 7.3. Slow Dependencies Hanging Tasks

Slow down a dependency or hold sockets unresponsive in the test environment. Verify client timeouts fire, tasks exit within deadlines, threads return to pools, and connections close or are safely reused. Also test cases where the dependency recovers after timeout and late responses arrive.

### 7.4. Interrupts and Cancellation

Trigger cancel requests while tasks are:

- Waiting in `sleep`, `wait`, or `BlockingQueue`.
- Waiting for locks via timed APIs.
- Reading sockets or calling HTTP/database.
- Running CPU-bound loops.
- Waiting on `Future` or semaphores.

Verify each task type responds per contract. Some APIs cannot abort immediately; document the limitations and ensure resource caps are not breached.

### 7.5. Executor Saturation and Starvation

Occupy all threads with long blocking tasks, then send short tasks needed for health checks or critical requests. Verify bulkheads, isolated executors, queue limits, and rejection policies protect critical functionality. Measure queue wait per workload class to detect starvation.

### 7.6. Scenario Matrix

| Scenario | Controlled Fault Injection | What to Verify |
|---|---|---|
| Per-request thread creation | Step up load and repeat cycles | Thread count stays bounded; admission control works |
| Unclosed executor | Repeat component lifecycle in tests | Threads terminate when component stops |
| Uncleaned `ThreadLocal` | Attach large context and reuse pool | Context does not leak across requests; heap stays normal |
| Two-lock deadlock | Two tasks acquire locks in opposite order | Thread dump/alerts detect cycle; runbook captures evidence |
| Thread starvation | Saturate pool with blocking tasks | Critical tasks are not starved or timeout/reject cleanly |
| Livelock | Induce continuous retry/yield conflict | Rising CPU and attempts with low progress are detected |
| Hung dependency | Hold responses or I/O incomplete | Timeouts and cancellation free threads/resources |
| Ignored interrupts | Use test task that ignores interrupts | Resource caps and shutdown timeouts verified |
| Queue growth | Drive arrival rate above processing rate | Queue bounds, oldest age, and rejections alert |
| Shutdown mid-task | Stop app while tasks run | Tasks complete or cancel within deadline; no ambiguous lost state |
| Failing scheduled task | Make periodic task throw exceptions | Next execution and alerts follow policy |
| High virtual thread concurrency | Spawn many I/O-waiting tasks in test | Downstream limits hold; no connection/quota overload |

## 8. Example Test Campaign: Payment Service Thread Pool

Suppose a payment service uses a 16-thread executor to call a provider. When the provider slows down, tasks hold threads longer and queues grow. If tasks ignore cancellation, a brief failure can prevent the service from accepting new transactions even after the provider recovers.

Test procedure:

1. Record baseline live/peak threads, pool active count, queue depth, queue wait, task duration, connection count, p95/p99, and success rate.
2. Run steady load long enough to establish normal variance.
3. Inject latency into the provider in steps; observe active threads, queue age, and timeouts.
4. Hold some requests past deadline; verify cancellation and return of threads/connections to pools.
5. Submit blocking tasks to occupy the pool; send health checks and priority transactions to test bulkheads or separate pools.
6. Run load-up/load-down cycles repeatedly; compare thread counts and heap after each cycle.
7. Capture thread dumps and JFR as the queue begins growing; correlate stack traces with task durations and provider latency.
8. Remove the fault, verify queue drains, active threads return to stable levels, and request success recovers.
9. Reconcile timed-out transactions to determine whether the provider processed them; retries must use idempotency keys.

Pass criteria include: thread count stabilizes around baseline; tasks do not hold threads indefinitely; queues remain within limits; critical tasks do not starve; cancellation takes effect within target time; and transactions are not duplicated when responses are lost.

## 9. Long-Running Testing

Soak tests must run long enough to observe trends, not just single measurements. Duration depends on workload cycles, job schedules, and resource accumulation rates. If a bug triggers on hourly schedules or per redeploy, a few-minute test will miss it.

During a soak test:

- Maintain representative workloads including peak/off-peak cycles.
- Repeat component start/stop operations if the application has dynamic lifecycles.
- Include periodic jobs, retries, reconnects, and rotations if in scope.
- Track thread counts, pools, queues, heap, native memory, and file descriptors over time.
- Measure task completion rate, oldest task age, and lock wait time.
- Save thread dumps/JFR at baseline, upon anomaly signs, and after recovery.
- Compare trends across cycles rather than only comparing overall test averages.

A system can show stable thread counts while queue age grows, meaning the pool is not leaking yet throughput cannot keep up with load. Conversely, rising thread counts with a stable queue may reflect policy-driven pool scaling. Interpret metrics alongside their relationships and actual configuration.

## 10. SLI/SLOs for Threads and Tasks

Reliability is not measured solely by thread count. Measure the ability to complete work on time and keep resources bounded.

Useful SLIs:

- Fraction of tasks completing within deadline by workload class.
- Task timeout rate, cancellation rate, and rate of cancellations failing to finish in time.
- Thread count, peak threads, and thread creation rate over time.
- Pool utilization, queue depth, queue wait, and oldest task age.
- Rejected task rate and missed scheduler runs.
- Lock contention time, blocked thread count, and detected deadlocks.
- Ratio of completed tasks to accepted tasks (progress/completion rate).
- Time from cancellation until threads/resources are released.
- Business request success rate while a pool or dependency is degraded.

An example SLO might require 99% of request tasks to complete within deadline; queue age not exceeding an agreed threshold; zero deadlocks during the test cycle; and post-load thread counts returning to the baseline band. Specific thresholds must come from service requirements, baselines, and JVM/container limits.

Do not alert solely on a fixed thread threshold if the pool is allowed to scale. Combine trends, growth rate, active/idle ratio, queue age, and task progress. For deadlocks, alert on event occurrence and involved thread count; for starvation, alert when task wait times breach SLO even when overall throughput remains high.

## 11. RTO, RPO, and Recovery Evidence

When a deadlock or thread leak occurs, recovery may require restarting the process, draining traffic, shifting to another instance, or restarting workers. RTO must be measured from detection/procedure trigger until the service reaches its defined operating level, covering both requests and background tasks.

RPO relates to accepted work whose outcome is not yet confirmed. If a process restarts, in-flight tasks may already have created side effects in dependencies. You must know which operations committed, which never started, and which remain indeterminate. Use durable queues, operation IDs, idempotency, and reconciliation to prevent lost or duplicated work.

Evidence to preserve:

- Timestamped thread dumps before, during, and after the incident.
- JFR or CPU/lock profiles sufficient to explain thread behavior.
- Thread counts, pool/queue metrics, task durations, and cancellation latency.
- Request IDs, operation IDs, job states, and dependency side-effect logs.
- Timestamps of detection, drain/restart/failover, and service recovery.
- Reconciliation results for in-flight tasks, un-ACKed messages, and indeterminate transactions.
- Actual RTO/RPO, deviations from targets, and manual intervention decisions.

A test passes when the service recovers within RTO, confirmed work suffers no loss exceeding RPO, tasks produce no duplicate side effects, threads/queues return to steady state, and evidence suffices to explain the cause and verify the outcome.

## 12. Common Testing Pitfalls

- **Looking only at thread count:** ignores queue age, task progress, lock contention, and retained resources.
- **Treating `WAITING` threads as bugs:** pool workers waiting on queues can be normal.
- **Taking only one thread dump:** cannot distinguish normal waiting from long-term hangs.
- **Assuming interrupts forcibly stop threads:** tasks may ignore interrupts or reside in uncooperative libraries.
- **Using unbounded queues:** masks saturation until memory or latency breaches limits.
- **Not testing shutdown:** executors and schedulers remain alive after components stop.
- **Not testing repeated load:** leaks only appear across multiple cycles or redeploys.
- **Not reconciling side effects:** timed-out tasks may have already committed at dependencies.
- **Measuring only throughput:** low-priority tasks can starve while overall throughput looks fine.
- **Assuming virtual threads eliminate concurrency limits:** databases and providers still have finite capacity.

## 13. Comprehensive Practice Workflow

Before testing:

1. Inventory critical thread pools, executors, schedulers, listeners, and task types.
2. Record baseline thread counts, pools, queues, task durations, lock waits, and related resources.
3. Define deadlines, cancellation, interruption, shutdown, and rejection policies.
4. Identify side effects, idempotency, and how indeterminate tasks are reconciled.
5. Set SLI/SLOs, stop conditions, and recovery criteria.

During testing:

1. Run steady workload then step up load.
2. Inject dependency latency, blocking tasks, lock contention, and cancellations.
3. Repeat load/idle cycles to uncover thread or resource accumulation.
4. Capture multiple thread dumps and JFR at meaningful moments.
5. Measure queue age, task progress, cancellation latency, and side effects.

After testing:

1. Remove faults, stop test tasks, and verify executors shut down cleanly.
2. Compare threads/pools/queues against baseline; verify no stray test tasks remain running.
3. Reconcile transactions or jobs with unknown outcomes.
4. Compare actual SLI/SLOs and RTO/RPO against targets.
5. Archive dumps, recordings, configs, experiment IDs, and updated runbooks.

A reliable Java application does more than keep thread counts bounded. It ensures tasks have clear lifecycles, locks form no wait cycles, pools enforce backpressure, cancellation is honored, and accepted work remains traceable after incidents. Long-running tests combined with thread dumps, JFR, and business reconciliation provide evidence that the service can continue or recover safely when threads and tasks misbehave.
