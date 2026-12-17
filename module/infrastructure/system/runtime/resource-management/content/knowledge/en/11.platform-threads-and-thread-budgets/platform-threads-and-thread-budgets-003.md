# Sizing Thread Limits by CPU, Memory, and Workload Type

Platform threads enable Java to perform concurrent work, but every thread consumes resources. A thread requires its own stack, management structures in the JVM and operating system, a slot in the scheduler, and references to the task or request being processed. Creating too many threads can cause an application to exhaust native memory, hit the container's PID limit, increase context switching, or create enough CPU contention to reduce throughput.

Sizing thread limits is therefore a resource-budgeting problem. You must account for the CPUs actually allocated, the type of work (CPU-bound or I/O-bound), stack memory, and operating system limits. The budget must include threads from the application, frameworks, the JVM, and native libraries; counting only workers in a single thread pool misses most of the real demand.

## 1. What Resources Do Platform Threads Consume?

Platform threads are traditional Java threads, usually mapped one-to-one with native operating system threads. The JVM and OS jointly manage thread creation, scheduling, state transitions, and termination.

Each platform thread can consume:

- **Stack memory:** memory region used for stack frames, local variables, function calls, and control information.
- **Native thread structures:** JVM and OS thread management structures.
- **CPU time:** time granted by the scheduler for execution.
- **Scheduler overhead:** cost of context switching, waking, blocking, and state tracking.
- **Heap references:** `ThreadLocal`, tasks, contexts, callbacks, and objects held by the thread can keep heap data alive longer.
- **Associated resources:** sockets, connections, file descriptors, or buffers used by the task.

Consequently, increasing thread count can simultaneously increase native memory, heap retention, open connections, and CPU contention.

### 1.1. Total Process Thread Budget

One budgeting approach is to divide total threads into groups:

\[
T_{total} = T_{application} + T_{framework} + T_{JVM} + T_{native} + T_{reserve}
\]

Where:

- `T_application`: worker pools, request handlers, schedulers, and tasks created by the application.
- `T_framework`: threads from the web server, HTTP client, database driver, logging, metrics, and frameworks.
- `T_JVM`: GC, JIT compiler, service threads, and runtime threads.
- `T_native`: threads created by JNI or native libraries.
- `T_reserve`: reserve headroom for startup, deployment, operational tasks, and load fluctuations.

This is an allocation model, not a fixed list of threads across every JVM. Runtime thread counts vary by JDK, collector, configuration, and workload. Measure actual thread counts on the running application.

### 1.2. One Pool Does Not Represent the Entire Process

An application may have a request-processing executor, an I/O executor, a scheduler, `ForkJoinPool`, server threads, and library-created threads. If each group picks its maximum independently without a shared budget, total threads can exceed limits even when each individual pool looks reasonable.

Maintain an inventory table covering all pools and thread groups, recording owner, purpose, min/max, queue capacity, idle timeout, and shutdown policy. Every thread pool must have an owner responsible for its lifecycle.

## 2. Three Constraints That Must Be Satisfied

A safe platform thread count is constrained by memory, OS/container limits, and workload-appropriate concurrency. CPU determines how many runnable workers are useful for CPU-bound work; it is not a hard cap on total platform threads because I/O-bound workers may be waiting. The general constraint can be expressed as:

\[
T_{platform,max} \leq \min(T_{memory}, T_{OS}, T_{workload})
\]

`T_workload` is determined by CPU-bound concurrency, wait/compute ratio, downstream limits, and SLOs. The terms on the right depend on deployment configuration; do not use core count as a ceiling for every thread or pick the highest limit of one component while ignoring the rest.

### 2.1. CPU Limit

CPU determines how many threads can execute simultaneously without waiting for time-slicing. A host may have many cores, while a container only receives a smaller quota or cpuset. The JVM may see a different processor count than the host's physical cores.

For CPU-bound tasks, increasing workers past available CPUs generally does not increase throughput proportionally. Many runnable workers competing for CPU can increase run queues, context switches, and latency.

For I/O-bound tasks, workers can block waiting on network, database, or disk. While one thread waits, the CPU can run another thread; thus concurrent threads can outnumber CPUs. Even so, ultimate limits still come from memory, downstreams, and OS limits.

### 2.2. Memory Limit

Platform thread stacks sit outside the Java heap. `-Xss` configures the stack size for Java threads on HotSpot, though defaults depend on platform/JVM. Stacks may be reserved and committed according to implementation; not all of the maximum size is necessarily resident upon thread creation.

Initial estimate for stacks:

\[
M_{stack,budget} \approx T_{platform} \times S_{stack}
\]

Where `S_stack` is the configured stack size or a conservative per-thread estimate. This is a reserve budget, not an exact RSS forecast. You must also add native thread structures, JNI/native allocations, metaspace, code cache, direct memory, and other off-heap components.

For example, if a process has 300 platform threads and a configured maximum stack of 1 MiB, the simple multiplicative stack address budget is around 300 MiB. Actual RSS may be lower because not every stack page is touched, yet reservation/commitment and native overhead must not be ignored when setting container memory limits.

### 2.3. OS and Container Limits

Creating a platform thread requires native resources and an OS task/thread slot. Thread count can be bounded by:

- Cgroup `pids.max` in containers.
- User or OS process/thread limits, such as `ulimit -u` on Linux.
- Available memory for stacks and native structures.
- Runtime/container platform limits.
- Internal JVM or native library limits.

On Linux, the cgroup PID controller counts threads as tasks in the cgroup. Therefore, the Java process's thread count must fit within the PID limit together with all other processes in the same container. A container can hit thread creation errors even when plenty of heap remains.

A common error is `java.lang.OutOfMemoryError: unable to create native thread`. This does not necessarily mean the Java heap is full; the cause can be exhausted native memory, reaching the PID/thread limit, or OS limits.

## 3. Determining Available CPU in the Deployment Environment

Do not use a developer workstation's core count to size production thread pools. Measure or read the actual configuration of the host, VM, and container.

In Java:

```java
int available = Runtime.getRuntime().availableProcessors();
System.out.println("Available processors: " + available);
```

`availableProcessors()` returns the processor count the JVM sees as available. This is a useful starting point, but it still must be checked against container CPU quota, cpuset, and throttling status.

### 3.1. CPU Quota and `cpuset`

CPU quota caps the total CPU time a container may consume within a period. `cpuset` restricts the set of CPUs on which the process is allowed to run. Both mechanisms can make effective capacity lower than the host's logical processor count.

For example, a host has 32 logical processors while a container has a quota equivalent to 2 CPUs. A 16-worker CPU-bound pool does not have 16 CPUs to run on; the workers must share quota equivalent to 2 CPUs.

Monitor:

- Container CPU request/limit.
- `cpuset` or list of allowed CPUs.
- CPU usage, throttled periods, and throttled time.
- Processor count seen by the JVM.
- Node-level CPU contention.

If a container is frequently throttled, adding workers can lengthen the runnable queue without increasing capacity. Review quota, concurrency, or algorithms.

### 3.2. Reserving Capacity for Other CPU Work

Not all available CPU should be assigned to one pool. GC, JIT, request routing, logging, metrics, health checks, and other executors also need CPU. If one CPU-bound pool consumes the entire quota, those operational activities can slow down as well.

You can start by reserving a portion of capacity for non-pool work, then benchmark to calibrate. There is no fixed reserve ratio suitable for every service; reserve levels depend on collector, pool count, and load variability.

## 4. Choosing Limits by Workload Type

### 4.1. CPU-Bound Tasks

CPU-bound tasks spend most of their time computing with little I/O waiting. Examples: encryption, compression, image processing, numerical computation, heavy parsing, or in-memory data transformation.

For this group, worker count usually starts near the available CPU count allocated to the pool. If there are multiple CPU-bound pools, split the budget among them rather than giving every pool `availableProcessors()` workers.

A starting point can be:

\[
T_{cpuPool} = \max(1, C_{effective} - C_{reserve})
\]

Where `C_effective` is the container's effective available CPU and `C_reserve` is the headroom for runtime, frameworks, and other work. The formula is only a starting point; benchmark against SLOs.

If a CPU-bound pool has more workers than useful, common symptoms include near-saturated CPU, growing run queues, flat throughput, rising p95/p99, and high context switching. In that case, reducing workers can improve latency without reducing throughput.

### 4.2. I/O-Bound Tasks

I/O-bound tasks spend significant time waiting. A thread waiting on DB or HTTP may use no CPU most of the time. Hence, worker count can exceed core count.

A common heuristic for initial estimation:

\[
T_{threads} \approx C_{effective} \times U_{target} \times \left(1 + \frac{W}{C}\right)
\]

Where:

- `C_effective`: available CPUs.
- `U_target`: target CPU utilization for this workload, between 0 and 1.
- `W`: average I/O wait time per task.
- `C`: average CPU execution time per task.

For example, a workload with 4 effective CPUs, 70% CPU target, 90 ms wait time, and 10 ms CPU time:

\[
T \approx 4 \times 0.7 \times (1 + 90/10) = 28
\]

About 28 workers is a hypothesis to test, not a guaranteed optimal setting. The formula does not fully account for bursts, tail latency, memory per task, downstream capacity, lock contention, or other pools.

If each worker holds a DB connection while waiting, worker count must also be capped by the system-wide connection budget. Do not spawn 28 workers just because the formula suggests it if the DB only allows 12 concurrent operations from the service.

### 4.3. Mixed Workloads

Real requests often involve both computation and I/O. Stages can be separated into different executors, or async/non-blocking I/O can be used for waiting phases. Separating pools isolates work types, but each pool needs its own bound and total threads must stay within the process budget.

Avoid creating a separate pool for every minor task type without clear operational need. Too many pools increase thread counts, queues, context switches, and shutdown complexity.

### 4.4. Starting-Point Reference Table

| Workload type | Starting point | Additional constraints |
| --- | --- | --- |
| CPU-bound | Near CPUs allocated to the pool | CPU quota, GC/runtime reserve, total workers across pools |
| I/O-bound | Can exceed CPU; estimate via wait/compute ratio | Connection pools, sockets, memory/task, timeouts |
| Mixed | Separate CPU and I/O if measurably beneficial | Total threads, queues, and dependency capacity |
| Scheduled/background | Bound by execution duration and frequency | Prevent unbounded overlapping tasks or queue buildup |
| Batch | Bound concurrency and batch size | Peak memory, disk/network, and completion window |

## 5. Calculating Stack and Memory Budgets per Thread

Thread counts must be checked against the container memory limit. Heap (`-Xmx`) is only part of the budget; platform thread stacks and native structures sit off-heap.

A general model:

\[
M_{container} \geq M_{heap} + M_{stack} + M_{native} + M_{metaspace} + M_{codecache} + M_{reserve}
\]

`M_stack` must be estimated from platform thread count and configured stack size. `M_native` includes native libraries, direct allocations, JNI, and other runtime structures. Measured components may overlap depending on tooling; use this model to budget and then verify with RSS/cgroup metrics.

### 5.1. `-Xss` and the Risk of Setting Stacks Too Low

`-Xss` adjusts Java thread stack size in HotSpot. Lowering `-Xss` reduces per-thread reservation and allows creating more threads within the same memory budget. However, too small a stack can trigger `StackOverflowError`, especially with deep recursion, long call chains, or stack-heavy JNI/native calls.

Do not shrink `-Xss` merely to configure higher thread counts. Check real workloads, call stack depth, frameworks, native libraries, and test under load. Default values can also vary across OS and architecture.

### 5.2. Stack Is Not All of a Thread's Memory

Beyond the stack, each thread has native structures, scheduler metadata, and may retain objects through local references, `ThreadLocal`, or task contexts. When threads wait for long periods, those references can pin large payloads on the heap.

Therefore, per-thread memory budgeting should consider both stack/native overhead and heap retained by running tasks. For queues, also account for memory of tasks not yet assigned to workers.

### 5.3. Rough Calculation Example

Suppose a service has:

- 180 total platform threads.
- Configured stack size of 1 MiB.
- Maximum heap of 1 GiB.
- Additional budget needed for native memory, metaspace, code cache, and other regions.

The simple multiplicative stack budget is roughly 180 MiB. This is not an exact RSS prediction because stacks may not be fully committed. Still, if the container limit is 1.5 GiB, looking only at `-Xmx 1 GiB` and assuming 512 MiB is free is unsafe. Measure RSS, native memory, and actual stack usage under peak load.

## 6. OS-Level Thread Limits

A process can run out of native thread creation capacity before the Java heap fills up. This frequently happens when thread counts grow unchecked, stack size is large, or container PID limits are low.

### 6.1. PID Limits in Containers

In container environments using cgroups, `pids.max` caps the number of tasks in the cgroup. JVM threads also consume PID/task slots. If a container runs sidecars or helper processes, they share the same limit.

Thread budgets must leave room for helper processes and startup/rolling-update fluctuations. Do not set pool max equal to `pids.max`; the JVM needs runtime threads and the application may also spawn short-lived threads.

### 6.2. User and Host Limits

On Linux, `ulimit -u` or equivalent limits can cap processes/threads per user. Hosts also have kernel and memory limits. Multiple JVMs sharing a node compete against shared host limits as well.

When encountering `unable to create native thread`, check:

- Java process thread count.
- Task count in the cgroup and `pids.max`.
- User process/thread limits.
- RSS, native memory, and memory pressure.
- Stack size and long-lived thread counts.
- Thread leaks or un-shutdown pools.

## 7. Designing Bounded Thread Pools

Thread pools must bound both worker count and pending work. A pool with a finite worker count but an unbounded queue can still cause memory exhaustion via backlog.

### 7.1. CPU-Bound Pool Example

```java
int available = Runtime.getRuntime().availableProcessors();
int reserve = 1;
int workers = Math.max(1, available - reserve);

ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
        workers,
        workers,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy());
```

This is an illustrative configuration. `reserve = 1` is not a universal rule; it simply represents leaving CPU for runtime and other work. Queue size 200 must also be chosen based on memory/task, acceptable wait time, and burst load. In services with multiple executors, divide the CPU budget instead of having each pool independently subtract one core.

### 7.2. I/O-Bound Pool Example

```java
ThreadPoolExecutor ioExecutor = new ThreadPoolExecutor(
        16,
        32,
        30L,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(300),
        new ThreadPoolExecutor.AbortPolicy());
```

This pool allows up to 32 workers and queues 300 tasks. The numbers only illustrate a bounded pool; check connection counts, sockets, payloads, and dependency wait times before choosing values. If workers hold DB connections, concurrency must not exceed the connection budget allocated to the pool.

### 7.3. Avoiding Unbounded Queues

`Executors.newFixedThreadPool(n)` uses a fixed worker count with an unbounded queue. When submission rate exceeds completion rate, the backlog can grow continuously.

`Executors.newCachedThreadPool()` can create additional platform threads on demand and retains idle threads according to its policy; if load spikes rapidly or tasks block for long periods, thread count can grow very large. Do not use these two factories without understanding their bounds and behavior.

For services under variable load, `ThreadPoolExecutor` with a bounded queue and explicit rejection policy usually provides better control.

### 7.4. Choosing a Rejection Policy

| Policy | Behavior | When to consider |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Need to signal overload clearly to callers |
| `CallerRunsPolicy` | Calling thread executes the task | Can create backpressure; avoid on event loops or latency-sensitive request threads |
| `DiscardPolicy` | Drops the new task | Only when tasks are droppable and metrics exist |
| `DiscardOldestPolicy` | Drops head of queue and retries submission | Risks dropping important work |

If tasks carry side effects or business obligations, never discard silently. Return overload errors, use a durable queue, or apply bounded retries.

## 8. Thread Budgets and Downstream Resources

Worker count cannot be chosen independently of the resources workers use. A worker can hold a DB connection, HTTP socket, file descriptor, buffer, and request context for the duration of a task.

If each worker can hold a DB connection, max concurrent workers must be compatible with the connection pool and total DB limits. If each task holds a 2 MiB payload, 100 running or queued tasks can retain substantial heap.

### 8.1. Estimating Concurrency from Arrival Rate

Little's Law relates average concurrency to throughput and time in the system:

\[
L = \lambda \times W
\]

If a service receives 120 requests/second and average time in the system is 0.25 seconds, average concurrency is roughly 30. This is average concurrency, not the maximum thread count to configure. You must account for bursts, latency distribution, actually blocked threads, and downstream limits.

### 8.2. Total Connections Across the Fleet

If each replica has a pool of at most `K` connections and there are `N` replicas, total maximum connections from the service can be approximately:

\[
K_{total} = N \times K + K_{other}
\]

`K_other` includes background workers, other services, and operational tools. Raising threads per replica can raise active connections and push the DB to its limit. Account for replicas during autoscaling and rolling deployments.

### 8.3. Do Not Hold Resources During Unnecessary Waits

Do not hold a DB connection while waiting on an external API unless transaction semantics strictly require it. Do not hold locks during long I/O waits. Reducing resource hold times lets the same thread budget serve higher throughput.

## 9. How Do Virtual Threads Differ from Platform Threads?

Virtual threads were officially introduced in Java 21. A virtual thread is managed by the JVM and scheduled onto a set of platform threads called carrier threads. An application can create many virtual threads at lower cost than creating the same number of platform threads.

Virtual threads fit many blocking I/O tasks, making synchronous-style code easier to write while reducing the number of platform threads maintained. However, virtual threads do not make CPU-bound tasks run faster than available cores.

### 9.1. Do Not Apply the Same 1:1 Budget

Creating 10,000 virtual threads does not mean the process creates 10,000 native threads. Carrier platform threads are usually far fewer. Still, virtual threads retain execution state and can hold request contexts, payloads, connections, or object graphs on the heap.

Therefore, virtual threads ease native thread/stack pressure compared to the platform thread model, but do not eliminate memory budgets for live tasks or downstream limits.

### 9.2. Bounding Resources with Semaphores or Admission Control

With virtual threads, instead of limiting all tasks with a platform thread pool, bound the actual resources needing protection. For example, if a DB permits only 30 concurrent queries:

```java
Semaphore dbPermits = new Semaphore(30);

Result query(Query query) throws InterruptedException, SQLException {
    dbPermits.acquire();
    try {
        return database.execute(query);
    } finally {
        dbPermits.release();
    }
}
```

In real applications, consider `tryAcquire(timeout, unit)` or deadlines to avoid waiting forever. Permits must be released in `finally`, even if the query fails. The limit of 30 must be summed fleet-wide if the DB has a shared quota.

### 9.3. Virtual Threads Still Have Limits

Virtual threads are not meant for spawning unbounded tasks without admission control. Each task can retain heap objects, sockets, connections, or buffers. Blocking inside certain `synchronized` regions or native calls can affect unmounting depending on JDK and scenario; check documentation for your deployed version.

Do not use virtual threads as an excuse to drop timeouts, queue budgets, or dependency concurrency limits.

## 10. `ThreadLocal` and Per-Thread Retained Data

Platform threads are typically long-lived in pools. `ThreadLocal` attaches data to a thread and can keep objects alive across multiple requests if not cleared.

```java
try {
    requestContext.set(context);
    handleRequest(context);
} finally {
    requestContext.remove();
}
```

Omitting `remove()` lets worker threads retain request contexts, security data, or payloads beyond the request lifecycle. Thread count stays flat while retained heap grows with data kept in `ThreadLocal`.

With virtual threads, `ThreadLocal` attaches to each virtual thread rather than the carrier similarly to platform threads, yet if virtual threads live long or hold large data, memory still rises. Avoid storing large data in `ThreadLocal` when explicit passing or an appropriate scoped context is feasible.

## 11. Measuring and Monitoring Thread Budgets

Thread budgets must be verified under realistic load. Monitor thread count, states, wait times, and resources held by threads.

| Group | Metrics/tools | Purpose |
| --- | --- | --- |
| Thread count | `ThreadMXBean`, JMX, `jcmd Thread.print` | Track total threads and growth trends |
| Thread state | RUNNABLE, BLOCKED, WAITING, TIMED_WAITING | Spot lock, I/O, or pool waiting |
| CPU | Process/container CPU, run queue, throttling | Identify oversubscription or quota limits |
| Pool | Active, pool size, queue depth, completed, rejected | Identify pool saturation and backlog |
| Latency | Task wait time, task duration, p95/p99 | Separate worker queueing from execution time |
| Memory | RSS, native memory, stack size, retained heap | Measure pressure by thread and task count |
| OS/container | `pids.current`, `pids.max`, process/thread limits | Detect risk of failing to create native threads |
| Dependency | Connection pool active/pending, DB latency, socket count | Ensure workers do not exceed downstream capacity |

### 11.1. Thread Dumps

Thread dumps show what states threads are in, stack traces at capture time, and locks being waited on/held. You can run:

```text
jcmd <pid> Thread.print
```

Take multiple thread dumps spaced meaningfully apart to separate threads making progress from threads stuck long-term. A thread in `WAITING` is not necessarily an error; idle workers routinely wait on queues. Read stack traces and pool states in context.

### 11.2. `ThreadMXBean`

The Java Management API provides `ThreadMXBean` for retrieving thread count, peak thread count, daemon thread count, and thread details. Use JMX or application code for periodic collection.

```java
ThreadMXBean threads = ManagementFactory.getThreadMXBean();
int current = threads.getThreadCount();
int peak = threads.getPeakThreadCount();
int daemon = threads.getDaemonThreadCount();
```

These metrics are JVM snapshots. To see which executor owns which threads, add per-pool metrics or use a naming convention for easier thread dump analysis.

### 11.3. Trend-Based Alerting

Alerts should watch for:

- Thread count approaching budget or PID limit.
- Pool active continuously at maximum with growing queue.
- Rising rejected tasks.
- Thread creation failures or `unable to create native thread`.
- Thread count steadily climbing after each load wave.
- Unusual spikes in `BLOCKED` threads or detected deadlocks.
- CPU throttling/run queue rising alongside latency.
- RSS rising with thread count or task contexts.

Do not alert solely on one static thread threshold across all services. Calibrate by CPU, memory, OS limits, and application baseline.

## 12. Process for Choosing and Verifying a Thread Budget

A repeatable process for designing or tuning a service:

1. **Enumerate threads:** measure runtime, framework, native, and all executor threads.
2. **Determine CPU:** inspect `availableProcessors`, quota, `cpuset`, and throttling.
3. **Classify tasks:** CPU-bound, I/O-bound, mixed, scheduled, or batch.
4. **Estimate concurrency:** use CPU heuristics, wait/compute ratio, and Little's Law as starting points.
5. **Calculate memory:** platform threads times stack budget, plus native overhead and task heap retention.
6. **Check OS/container:** PID limit, user limit, memory limit, and helper processes.
7. **Set bounded pools/queues:** configure workers, queues, timeouts, and rejection policies.
8. **Account for dependencies:** connection pools, sockets, file descriptors, and downstream limits.
9. **Benchmark:** increase concurrency stepwise, measuring throughput, p95/p99, CPU, queues, and RSS.
10. **Degradation testing:** slow dependencies, replica loss, rollouts, and shutdown.
11. **Document the budget:** owner, max threads, stack size, queue capacity, assumptions, and alert thresholds.

### 12.1. Comprehensive Example

Suppose a Java service runs in a container with a 4 CPU quota, 2 GiB memory limit, and 512 PID limit. The service has a web server, one CPU executor, one I/O executor, a scheduler, and JVM/framework threads.

Selection workflow:

- Measure baseline to learn how many threads frameworks/JVM use before adding application pools.
- Reserve CPU for GC, request dispatch, and operational work; start the CPU executor near but below available CPU, then benchmark.
- Pick I/O concurrency from the wait/compute ratio, bounded by DB/HTTP connection budgets.
- Calculate stack budget from `-Xss` and max platform threads; add native overhead and request/task heap retention.
- Keep total threads comfortably below the PID limit to leave space for JVM, sidecars/helpers, and startup surges.
- Use bounded queues; set capacity by memory/task and acceptable wait duration.
- Monitor active workers, queue wait, completed/rejected counts, thread count, RSS, pids usage, and CPU throttling.

An optimal worker count cannot be deduced solely from a 4 CPU quota and 512 PID limit. You need workload characteristics, `-Xss`, background threads, connection limits, and replica counts. After benchmarking, pick the point meeting SLOs with headroom, not the point spawning the most threads.

## 13. Shutdown and Thread Pool Lifecycle

A thread pool is an owned resource. The component that creates a pool usually owns shutdown; components receiving an executor from outside normally only borrow it and should not close it themselves.

A common shutdown sequence:

1. Stop accepting new tasks.
2. Call `shutdown()` so the executor stops taking tasks.
3. Wait for running tasks to complete within a bounded timeout.
4. On timeout, call `shutdownNow()` per policy.
5. Handle remaining queued tasks if they hold payloads or resources.
6. Log incomplete tasks and clean up component-owned resources.

```java
executor.shutdown();
try {
    if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();
        recordCancelledTasks(neverStarted.size());
    }
} catch (InterruptedException e) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

`shutdownNow()` only attempts to interrupt workers and return unstarted tasks; it does not guarantee running tasks stop if tasks ignore interruption. Task code must support cancellation and release resources in `finally`.

Do not create a new executor per request without a clear lifecycle owner. Forgotten or un-shutdown thread pools can retain threads, context class loaders, and object graphs longer than expected.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sizing workers to host core count | Exceeds container CPU quota | Use runtime available CPUs and verify quota/cpuset |
| Every pool uses `availableProcessors()` | Total workers exceed CPU budget | Split budget across pools |
| Adding threads to clear a long queue | CPU/downstreams saturate further | Inspect service rate, queue wait, and dependencies |
| Budgeting heap only, ignoring stack | Native memory pressure or thread creation failure | Budget stack/native memory and RSS |
| Lowering `-Xss` too far | `StackOverflowError` or native call failures | Benchmark stack depth before changing |
| Using unbounded queues | Backlog retains payloads and inflates heap | Bounded queues, deadlines, and backpressure |
| Using unbounded cached pools | Thread count surges when tasks block | Pools with max bounds and explicit queue/rejection |
| Not shutting down executors | Threads and contexts outlive lifecycle | Owner manages time-bounded shutdown |
| Not clearing `ThreadLocal` | Request data retained across tasks | `remove()` in `finally` |
| Treating virtual threads as free resources | Heap, connections, and downstreams still exhaust | Bound concurrency by real resources |

## 15. Practical Principles

- Sum threads across JVM, frameworks, native libraries, and all executors.
- Use actual CPU quota/cpuset rather than host core count to start sizing workers.
- Distinguish CPU-bound from I/O-bound; do not apply one formula to all tasks.
- Budget stack/native memory alongside task and `ThreadLocal` heap retention.
- Verify container PID limits, user thread limits, and memory limits.
- Share one CPU budget across pools; prevent each pool from claiming all CPUs.
- Bound both worker count and queue capacity; define rejection/backpressure.
- Bound I/O concurrency by connection pools and fleet-wide downstream capacity.
- Use virtual threads where appropriate for blocking workloads, while still enforcing downstream resource limits.
- Measure thread count/state, queue wait, task duration, CPU throttling, RSS, and PID usage.
- Shut down executors by owner and lifecycle; ensure task cleanup on errors or cancellation.
- Choose configurations via benchmarks and SLOs, then preserve headroom for fluctuations and incidents.

A sound thread budget is an overall limit derived from CPU, memory, and the runtime environment's native thread creation capacity. CPU-bound tasks generally need worker counts close to allocated CPU capacity; I/O-bound tasks can use higher concurrency but are bounded by stacks, payloads, connections, and downstreams. When every pool is bounded, queues enforce backpressure, and metrics reflect reality, applications maintain stable throughput without exhausting native memory or thread capacity.
