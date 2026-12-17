# Distinguishing Thread Contention, Pool Saturation, and Downstream Bottlenecks

When a Java service is slow, a high CPU chart or a thread dump with many `WAITING` threads is not enough to identify the cause. Requests may be waiting for a worker thread in an executor, waiting for a connection from a pool, waiting on a lock, waiting for CPU scheduling, or waiting for a database/HTTP service response. These situations produce similar external symptoms yet require different investigation steps and different fixes.

To diagnose accurately, determine where requests are spending time:

1. **Thread contention:** multiple threads contend for CPU, monitors/locks, or a synchronization resource; threads may be `RUNNABLE`, `BLOCKED`, `PARKED`, or delayed by the scheduler.
2. **Pool saturation:** work cannot obtain a worker, connection, or resource lease because the pool has exhausted capacity; requests must wait in a queue or wait to acquire.
3. **Downstream bottleneck:** a thread has been allocated to execute the operation, yet is waiting on a database, HTTP service, broker, filesystem, or another external system to respond.

A single request can encounter multiple bottlenecks in sequence. For example, an executor's queue grows because workers are waiting on the database; the root cause may be a slow database, while executor saturation is a cascading effect. Trace the critical path and timestamps rather than looking solely at where the queue appears.

This lesson belongs to the **Threads and CPU Profiling** chapter of module RUNTIME_JVM_RUNTIME. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to thread mechanics and resource management; this lesson focuses on distinguishing thread contention, pool saturation, and downstream bottlenecks using thread dumps, metrics, JFR, and tracing.

After this lesson, you will be able to:

- Distinguish CPU saturation, lock contention, blocking wait, and scheduler delay.
- Interpret `RUNNABLE`, `BLOCKED`, `WAITING`, and `TIMED_WAITING` states in thread dumps.
- Recognize executor queue saturation, worker starvation, and nested-task deadlocks.
- Distinguish waiting for a worker thread from waiting for a connection/client resource.
- Measure acquire time, queue wait, service time, and end-to-end latency.
- Use multi-point thread dumps, JFR, pool metrics, and distributed traces to locate bottlenecks.
- Apply Little's Law to understand the relationship between throughput, concurrency, and wait time.
- Select appropriate remediations instead of blindly increasing pool sizes.
- Distinguish the impact of platform threads and virtual threads on pool saturation.
- Build a repeatable, verifiable investigation workflow.

## 1. Three Places a Request Can Wait

A request traverses multiple execution layers. Example:

~~~mermaid
flowchart TD
    A[Request arrives] --> B[Ingress / request executor]
    B --> C[Application code]
    C --> D{Needs worker or resource?}
    D -->|Worker| E[Executor queue / worker]
    D -->|Connection| F[Connection pool]
    E --> G[Database / HTTP / broker]
    F --> G
    G --> H[Response returns]
    H --> I[Request completes]
~~~

In practice, an application may stay on the same thread throughout or hand off to another executor. The key is isolating each duration:

| Time interval | Question | Example symptom |
|---|---|---|
| Ingress queue wait | How long does the request wait to be dispatched? | Request executor queue grows. |
| Worker queue wait | How long does the task wait for a worker? | Executor active count hits max, queue grows. |
| Lock wait | Which monitor/lock is the thread waiting on? | `BLOCKED` or JFR monitor contention. |
| Resource acquire wait | How long does it wait for a connection/permit/buffer? | Rising pool pending borrowers or high acquire latency. |
| Downstream service time | How long does the external operation take? | Long DB query/HTTP spans. |
| CPU execution time | How long does the thread actually use CPU? | High CPU samples and thread CPU time. |
| Scheduler delay | Is the thread runnable yet not scheduled in time? | Run queue/CPU throttling/CPU pressure. |

Measuring only end-to-end latency lumps all of these together. Instrument boundaries to pinpoint which segment consumes the time.

## 2. What Is Thread Contention?

Thread contention occurs when work progress is constrained by thread execution or coordination. Causes vary:

- **CPU saturation:** threads demand more CPU than available capacity.
- **Lock contention:** multiple threads contend for the same monitor, `ReentrantLock`, or synchronization primitive.
- **Thread starvation:** tasks need a worker, yet workers are occupied by other tasks or the pool lacks capacity.
- **Blocking I/O:** threads hold workers while waiting on sockets, files, databases, or remote calls.
- **Scheduler delay:** runnable threads are delayed by CPU contention, quotas, or host scheduling.
- **Deadlock/livelock:** threads make no forward progress or continually contend without finishing work.

Do not label every `WAITING` thread a bottleneck. `WAITING` can be normal when threads wait on queues, conditions, or events. Inspect stack traces, thread counts, wait durations, and request impact.

### 2.1. CPU-Bound Threads

A CPU-bound thread spends most of its time executing instructions. In thread dumps, it typically appears `RUNNABLE` with a stack trace inside computational loops, parsers, compression, cryptography, or data processing.

Additional signs:

- High process/container CPU usage or hitting quota.
- CPU samples concentrated in specific methods.
- Throughput stops rising when concurrency increases.
- Rising run queue or CPU pressure.
- High thread CPU time relative to wall-clock time.

`RUNNABLE` does not guarantee the thread was running on CPU at the exact instant of the dump; it may be runnable yet waiting for the scheduler to allocate CPU. Correlate dumps with OS/cgroup metrics and JFR.

### 2.2. Lock Contention

When one thread holds a lock for a long time, other threads must wait on the monitor or explicit lock. For intrinsic monitors, waiting threads typically have state `BLOCKED`. For `LockSupport`/`Condition`, threads may appear as `WAITING` or `TIMED_WAITING`.

Example:

~~~java
public final class SharedCache {
    private final Map<String, String> values = new HashMap<>();

    public synchronized String getOrLoad(String key) {
        String value = values.get(key);
        if (value != null) {
            return value;
        }

        // Suppose loadFromRemote can take hundreds of ms.
        value = loadFromRemote(key);
        values.put(key, value);
        return value;
    }

    private String loadFromRemote(String key) {
        return key;
    }
}
~~~

If `loadFromRemote` performs I/O inside a `synchronized` method, the lock is held for the entire I/O duration. Other threads simply trying to read the cache must wait. A slow downstream service turns into lock contention and stalls the entire cache.

A better design usually holds the lock only for short updates, or uses a cache/loading mechanism with appropriate concurrency semantics. Never place remote calls, sleeps, or unbounded work inside a critical section.

### 2.3. Deadlock and Starvation

Deadlock occurs when threads hold resources and wait on one another in an unbreakable cycle. Starvation occurs when a thread/task continually fails to receive sufficient resources or execution turns to advance.

Thread dumps can report Java-level deadlocks when the JVM detects a monitor cycle. However, not all deadlocks involving native locks or external resources are detected this way.

If one task holds lock A and waits for lock B while another holds B and waits for A, both can stall permanently. Keep lock ordering consistent, narrow lock scope, and apply timeouts/cancellation to waits where appropriate.

## 3. Reading Thread States Properly

Java thread dumps typically show these states:

| State | Meaning | What to check |
|---|---|---|
| `RUNNABLE` | Thread may be running or ready to run; some native I/O can also appear `RUNNABLE`. | CPU samples, stacks, OS scheduling, throttling. |
| `BLOCKED` | Thread waiting on an intrinsic monitor to enter a `synchronized` region. | Lock owner, monitor address, lock hold time. |
| `WAITING` | Thread waiting indefinitely for a condition/event. | Object/condition/park point and which thread can wake it. |
| `TIMED_WAITING` | Thread waiting with a timeout. | Sleep, timed park, timed wait, socket/client timeouts. |
| `TERMINATED` | Thread has finished; generally absent from live dumps. | Lifecycle and task completion. |

State is a snapshot, not a root cause. A thread `WAITING` in `LinkedBlockingQueue.take()` may simply be an idle worker waiting for tasks. If all workers are `WAITING` on a downstream future while the queue fills with new tasks, that may indicate starvation or a blocked async design.

### 3.1. Stack Traces Matter More Than a State Name Alone

Example stack patterns:

~~~text
java.lang.Thread.State: BLOCKED
  at com.example.Cache.update(Cache.java:82)
  - waiting to lock <0x00000000...> (a com.example.Cache)
~~~

This signals a thread waiting on a monitor. Locate the thread holding that monitor and inspect what the critical section does.

~~~text
java.lang.Thread.State: WAITING
  at jdk.internal.misc.Unsafe.park(Native Method)
  at java.util.concurrent.locks.LockSupport.park(...)
  at java.util.concurrent.ArrayBlockingQueue.take(...)
~~~

This stack may simply be an idle worker waiting for tasks in a queue. Do not treat it as an error if queue depth and worker utilization are normal.

~~~text
java.lang.Thread.State: TIMED_WAITING
  at java.net.SocketInputStream.socketRead0(Native Method)
~~~

This may be a blocking network read. Inspect socket timeouts, remote service latency, and call sites.

Specific class/stack names depend on the JDK and libraries; treat them as diagnostic leads rather than standalone conclusions.

## 4. Pool Saturation: Worker Pools and Resource Pools

A pool is a finite set of reusable or bounded resources. Two pool categories are easily confused:

1. **Execution pool:** manages threads or workers to run tasks.
2. **Resource pool:** manages connections, sessions, buffers, or handles to a system/resource.

A request may wait in an executor queue before getting a worker, then wait in a connection pool, and then wait on the database. Each stage needs its own metrics.

### 4.1. Executor Saturation

An executor is saturated when no worker capacity remains to accept new tasks immediately and the queue begins growing or tasks are rejected.

Signs:

- Active thread count stays near maximum pool size over extended intervals.
- Queue size and queue wait time increase.
- Task completion rate lags behind task submission rate.
- `RejectedExecutionException` or rejection counters increase.
- Request latency climbs before tasks even start executing.
- Worker threads are blocked on I/O, locks, or futures.

A full pool is a symptom. Inspect what workers are doing. If workers are tied up by slow database calls, increasing executor size can generate more connection demand and overload the database further.

### 4.2. Resource Pool Saturation

Database connection pool example:

- Active connections hit max.
- Idle connections drop to 0.
- Pending borrowers increase.
- Acquire latency climbs.
- Acquire timeouts or connection timeouts appear.

This means requests reached database-calling code without obtaining a connection. They may be holding worker threads while waiting on the pool. Thus, thread pool saturation can be a consequence of connection pool saturation.

### 4.3. Essential Pool Metrics

| Metric | Executor | Connection/client pool |
|---|---|---|
| Capacity/max | max workers | max connections/leases |
| Active/in-use | active workers | active connections |
| Idle | usually not directly applicable | idle connections |
| Pending/queue | queued tasks | pending borrowers/acquirers |
| Wait duration | time from submit to task start | acquire latency |
| Completion/release | completed tasks | returned/closed leases |
| Timeout/rejection | rejected tasks, queue timeouts | acquire timeouts, connection failures |
| Utilization | active/max | in-use/max |

Measuring p50/p95/p99 wait durations is far more informative than averages alone. A pool averaging 50% utilization can still suffer short bursts that spike pending wait times.

## 5. Executor Queue Saturation and Worker Starvation

### 5.1. Queues Grow When Arrival Rate Exceeds Service Rate

When tasks arrive faster than workers finish them, queues grow. Briefly, queues absorb bursts; under sustained imbalance, unbounded queue growth leads to memory pressure, timeouts, and high latency.

Bounding queues provides backpressure and protects memory, though overly small queues can cause premature rejections. Size capacity based on latency budgets, task size, and downstream throughput.

### 5.2. Little's Law

Little's Law describes the steady-state relationship between items in a system, throughput, and residence time:

~~~text
L = λ × W
~~~

Where:

- `L`: average number of work items in the system.
- `λ`: average arrival/completion rate in steady state.
- `W`: average time a work item spends in the system.

For example, a service processes 200 tasks/s and each task waits in the executor queue for 0.1 s on average:

~~~text
L = 200 × 0.1 = 20 tasks
~~~

If average queue depth rises to 100 tasks at the same 200/s throughput, average queue wait approaches 0.5 s under this relationship. This applies to steady-state averages; it does not replace latency distributions or queueing behavior under unstable conditions.

### 5.3. Long Queues Inflate Latency

A queue does not make a service faster. It only holds waiting work. If a request has a 300 ms deadline yet sits in a queue for 500 ms, the task may already be worthless before execution even starts.

Bounded queues, submit/acquire timeouts, cancellation, and load shedding help reject work early instead of accumulating unbounded backlogs.

### 5.4. Worker Starvation from Nested Tasks

A common bug occurs when a task running inside a bounded executor submits a child task to the very same executor and blocks on the `Future`:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);

Future<Integer> parent = pool.submit(() -> {
    Future<Integer> child = pool.submit(() -> 42);
    return child.get();
});
~~~

If both workers run parent tasks like this and each awaits its child, no worker remains to execute the child tasks. This is a thread starvation deadlock.

Never block a bounded pool's worker waiting on another task that requires the same pool. Compose using `CompletableFuture`/asynchronous pipelines, use a separate executor with sufficient capacity, or design tasks without nested blocking dependencies.

### 5.5. Rejection Policies

When the queue is full and the pool is at maximum, `ThreadPoolExecutor` applies its rejection handler. Policies such as `AbortPolicy`, `CallerRunsPolicy`, `DiscardPolicy`, and `DiscardOldestPolicy` have distinct semantics.

`CallerRunsPolicy` can exert backpressure by running the task on the caller thread while the executor is active; however, it can block the submitting thread and propagate latency upstream. When the executor is shut down, the policy may skip running the task. Discard policies can silently drop work without accounting.

Choose a policy aligned with task semantics, durability, and retry behavior; never let rejections silently become data loss.

## 6. Waiting on Downstream Services: Databases, HTTP, and Brokers

Downstream bottlenecks happen when dependent services respond slowly or lack capacity. Application threads can be held in socket reads, JDBC calls, client futures, or retries/backoff.

### 6.1. Slow Databases

Signs:

- Rising DB query durations in traces/DB metrics.
- High active connections and rising pending borrowers.
- JDBC threads showing stacks in driver/socket reads.
- Rising DB CPU, lock waits, I/O, or connection counts.
- Application executor active counts may also rise as workers hold connections or await queries.

Separate connection acquisition time from query execution time. If acquire wait is high while query duration is normal, pool capacity or connection leaks may be the issue. If acquire is fast while query duration is high, investigate the database, queries, locks, or network.

### 6.2. Slow HTTP Services

Signs:

- High HTTP client span durations.
- Prolonged socket reads or response body consumption.
- Rising connection pool pending acquire counts.
- Increasing remote error statuses or timeouts.
- Rising retry attempts and in-flight requests.

Separate connection acquisition, DNS/connect/TLS, time-to-first-byte, response transfer, and application processing. Do not lump everything into "HTTP is slow."

### 6.3. Slow Message Brokers or Queues

Growing consumer lag can stem from:

- Message arrival rate exceeding processing rate.
- Insufficient consumer thread/pool capacity.
- Slow handlers due to downstream DB/HTTP calls.
- Partition/ordering constraints limiting parallelism.
- Broker/network fetch latency.
- Retries or poison messages slowing progress.

Check lag, fetch rate, processing duration, ack/commit latency, retry counts, and partition assignments.

### 6.4. Downstream Timeouts and Retry Amplification

When a dependency slows down, callers may retry. Retries increase request rate against an already overloaded dependency, hold more in-flight operations, and consume extra worker/connection capacity.

Apply:

- End-to-end deadlines and per-hop timeouts.
- Bounded retries with exponential backoff and jitter.
- Circuit breakers or load shedding where appropriate.
- Bulkheads to isolate dependencies.
- Concurrency limits toward downstream services.
- Idempotency for operations with side effects.

Timeouts do not automatically stop every operation on the remote server. Client-side and server-side cancellation require clear contracts.

## 7. Distinguishing the Three Bottleneck Types via Evidence

| Observation | Thread/CPU/lock contention | Executor/resource pool saturation | Downstream bottleneck |
|---|---|---|---|
| CPU usage | Can be high if CPU-bound; low if lock/blocking. | Can be low if workers wait; high if tasks are CPU-bound. | Usually low or fluctuating while threads wait on I/O. |
| Thread dump | `RUNNABLE` in compute, `BLOCKED` on locks, or many parks/waits. | Busy workers/queued wait; callers waiting on acquire/submit. | Stacks in socket/JDBC/client waits. |
| Queue/pending | May not grow if lock is local. | Executor queue or pool pending grows clearly. | Downstream in-flight/remote queue/lag grows. |
| Pool utilization | Not necessarily high. | Active/in-use hits max. | May be secondarily high because calls hold workers/connections. |
| Trace spans | Long lock/CPU or app processing spans. | Long queue/acquire wait spans. | Long external dependency spans. |
| Root cause to inspect | CPU, lock owners, scheduler, critical sections. | Capacity, queues, leaks, worker behavior. | Remote service, queries, network, timeouts/retries. |

No single signal is sufficient to classify. Combine at least thread dumps, pool metrics, and trace/remote metrics within the same time window.

## 8. Capturing and Reading Thread Dumps

On HotSpot, `jcmd` is the standard tool:

~~~bash
jcmd <pid> Thread.print -l
~~~

The `-l` option requests extra lock information on supported versions. You can also run:

~~~bash
jcmd <pid> help Thread.print
jcmd <pid> VM.version
~~~

In some environments `kill -3 <pid>` requests the JVM to dump threads to stdout/stderr; exact behavior and destination depend on OS/runtime/container logging.

### 8.1. Taking Multiple Dumps

One dump is only a snapshot. Take 3–5 dumps spaced a few seconds apart during an incident to see:

- Which threads remain on the same stack?
- Which threads advance through stack frames?
- Does the lock owner change?
- Are pool workers all waiting on the same dependency?
- Are any threads stuck in the same native call?

Avoid taking dumps so frequently that you add overhead or flood logs during severe incidents.

### 8.2. Grouping Threads by Stack

Group threads by:

- Thread name/pool prefix.
- State.
- Top application frame.
- Lock/monitor identity.
- Socket/JDBC/client library frame.
- Executor worker queue take/park.

If hundreds of request threads share the same stack waiting on connection pool acquisition, that evidences pool saturation. If they are all inside socket reads to the same dependency, investigate downstream.

### 8.3. Finding Deadlocks

HotSpot thread dumps may include a `Found one Java-level deadlock` section. You can also use `ThreadMXBean`:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;

public final class DeadlockCheck {
    public static void main(String[] args) {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        long[] ids = bean.findDeadlockedThreads();
        if (ids != null) {
            Arrays.stream(ids).forEach(System.out::println);
        }
    }
}
~~~

`findDeadlockedThreads` can detect deadlocks involving monitors and ownable synchronizers supported by the JVM. It does not detect all distributed deadlocks or external resource cycles.

## 9. JFR to Distinguish CPU, Locks, and Blocking

JFR records multiple runtime event types with overhead controllable via recording settings. Event names and fields depend on the JDK.

Useful events include:

- `jdk.ExecutionSample`: sampled Java execution stacks.
- `jdk.NativeMethodSample`: native execution samples on supported runtimes.
- `jdk.JavaMonitorEnter`: monitor contention.
- `jdk.ThreadPark`: thread parks/waits.
- `jdk.ThreadCPULoad`: per-thread CPU load if provided by runtime/profile.
- `jdk.SocketRead` and `jdk.SocketWrite`: socket I/O durations/data per event semantics.
- `jdk.JavaThreadStatistics`: runtime thread statistics.
- `jdk.GarbageCollection`: collection events to check pause/GC overlap.

Verify event availability with:

~~~bash
jcmd <pid> JFR.start name=thread-analysis settings=profile duration=120s filename=thread-analysis.jfr
jfr summary thread-analysis.jfr
jfr metadata thread-analysis.jfr
~~~

Read metadata before filtering events. A `profile` recording may omit certain events or apply thresholds/sampling; never treat a missing event as proof an operation did not occur.

### 9.1. CPU-Bound Signature

If `ExecutionSample` events cluster in a computational method and thread CPU time is high, CPU-bound work is likely. Cross-check CPU usage/cgroup throttling and throughput.

### 9.2. Lock Contention Signature

If `JavaMonitorEnter` durations are high or many threads await the same monitor, locate the lock owner and critical section. For explicit locks using park, inspect `ThreadPark` and synchronizer stack frames.

### 9.3. I/O Wait Signature

If socket read/write durations are high and matching trace spans are long, investigate the remote endpoint, network, and client timeouts. If threads are waiting on pool acquisition before the socket operation even begins, the bottleneck is client pool capacity.

### 9.4. Thread Parking Is Not Automatically a Bottleneck

`ThreadPark` can represent normal idle queues, condition waits, synchronizers, or backoff. Evaluate thread counts, durations, stacks, throughput, and queue state. Do not optimize simply because JFR records many park events.

## 10. Application-Level Metrics and Tracing

Thread dumps show where threads are at an instant; metrics show trends; distributed traces show per-hop timing for requests.

### 10.1. Executor Metrics

Track:

- Pool size and maximum pool size.
- Active workers.
- Queue size and remaining capacity.
- Task submission/completion rates.
- Queue wait duration.
- Task execution duration.
- Rejection counts.
- Task timeout/cancellation counts.

`ThreadPoolExecutor` exposes counters like `getActiveCount`, `getPoolSize`, `getQueue().size()`, `getCompletedTaskCount`, and `getTaskCount`. These can be snapshots/estimates under concurrency; do not treat them as transactionally consistent counters.

Simple instrumentation example:

~~~java
long submittedAt = System.nanoTime();
executor.execute(() -> {
    long startedAt = System.nanoTime();
    recordQueueWaitNanos(startedAt - submittedAt);
    try {
        process();
    } finally {
        recordExecutionNanos(System.nanoTime() - startedAt);
    }
});
~~~

In production, avoid wrapping every `Runnable` in a way that skews allocations if you are profiling allocations; use framework or metrics-library instrumentation where appropriate. Ensure submit/start timestamps are captured thread-safely and cancellations/rejections are also accounted for.

### 10.2. Resource Pool Metrics

For connection pools, collect:

- Total/max connections.
- Active/idle counts.
- Pending borrowers.
- Acquire latency histograms.
- Acquire timeout counts.
- Connection usage duration.
- Leak detection warnings.
- Validation/creation failures.

If active connections stay at max and pending counts climb, inspect connection usage duration and downstream query times. If connections are held long due to open transactions or missed closes, that may be a resource leak rather than an undersized pool.

### 10.3. Distributed Tracing

Each request should have spans for key steps:

- Ingress/dispatch.
- Executor queue wait if present.
- Connection acquire.
- Database queries.
- Outbound HTTP.
- Broker publish/consume.
- Application processing.

Record trace IDs, dependency names, and timeout/retry information. Never place credentials, sensitive payloads, or personal data in span attributes.

### 10.4. Measuring Queue Wait and Service Time Separately

An external call breaks down into:

~~~text
total dependency latency
  = client pool acquire wait
  + DNS/connect/TLS (if applicable)
  + remote service processing / network wait
  + response read / decode
~~~

Similarly, an executor task:

~~~text
task lifecycle
  = submit-to-start queue wait
  + task execution
  + completion/dispatch overhead
~~~

Measuring only total duration makes it hard to tell pool acquisition apart from remote service processing.

## 11. Analyzing Real-World Examples

### 11.1. Growing Executor Queue, Low CPU

Observations:

- Executor max workers = 100.
- Active workers = 100.
- Queue size steadily climbs.
- CPU usage = 25%.
- Thread dumps show most workers in socket reads to one HTTP dependency.
- Traces show outbound HTTP p99 rose from 80 ms to 2 s.

Interpretation:

Workers are not starved of CPU; they are held in blocking I/O. Executor saturation is a consequence of the slow HTTP dependency. Raising max workers could increase outbound requests and worsen pressure on the dependency. Inspect remote latency, concurrency limits, timeouts, retries, and bulkheads.

### 11.2. Rising Connection Pool Pending, Normal Query Duration

Observations:

- DB pool max = 30, active = 30, idle = 0.
- Pending borrowers climbing.
- Query p95 stays near baseline.
- Connection usage duration climbs.
- Thread dumps show many request threads waiting on pool acquisition.

Interpretation:

Connections may be held too long, transaction scopes may be too broad, or code may be waiting on other operations while holding a connection. Check connection lease durations, transaction boundaries, close paths, and leak detection. Increase max pool size only when the database has spare capacity and real demand warrants it.

### 11.3. `BLOCKED` Threads on One Monitor

Observations:

- Many request threads `BLOCKED` on the same monitor.
- One thread holds the monitor and sits inside a method making a remote call.
- Low CPU usage.
- Long remote span.

Interpretation:

A remote call sits inside a critical section. Downstream latency extends lock hold time, turning into monitor contention. Move the remote call outside the `synchronized` section and lock only the brief state update.

### 11.4. High CPU, Growing Queue, No Long Downstream Spans

Observations:

- CPU near container limit.
- JFR `ExecutionSample` focused in parser/compression.
- Threads `RUNNABLE`.
- Executor active count and queue growing.
- External spans normal.

Interpretation:

This points to CPU-bound work or CPU throttling. Optimize hot methods, reduce per-request work, and tune concurrency/CPU limits after measuring. Do not increase worker count if CPU is already saturated.

## 12. What Do Virtual Threads Change?

Virtual threads enable running many concurrent tasks at lower thread overhead than platform threads across many blocking workloads. They remove the need to tie up one platform thread per task waiting on I/O, yet they do not make downstream capacity infinite.

### 12.1. Do Not Use Virtual Threads to Bypass Dependency Limits

If a service has only 30 database connections, spawning 10,000 virtual threads will not let the database execute 10,000 queries concurrently. Semaphores, connection pools, or concurrency limiters are still needed to protect dependencies.

### 12.2. Pooling Platform Threads and Limiting Concurrency Are Separate Concerns

With platform threads, a pool often caps both worker threads and concurrent tasks. With a virtual-thread-per-task executor, do not pool virtual threads just for reuse; instead, bound genuinely scarce resources such as DB connections, remote calls, or CPU-intensive work.

### 12.3. Pinning and Blocking

A virtual thread can become pinned to its carrier thread in certain situations depending on the JDK, such as specific `synchronized`/native interactions on older versions. Use JFR events or diagnostics for your target JDK to investigate pinning. Do not assume every `synchronized` block pins on every version.

### 12.4. Thread Dumps and Tooling

Visibility of virtual threads in thread dumps, `jcmd`, and monitoring APIs depends on the JDK version and command. Use tools appropriate for the runtime; high virtual thread counts do not necessarily mean platform thread exhaustion.

## 13. Remediations by Bottleneck Type

| Bottleneck type | Potentially appropriate actions | Risks to watch |
|---|---|---|
| CPU saturation | Optimize hot paths, reduce serialization/copying, adjust CPU capacity/concurrency. | Adding threads can worsen contention and queueing. |
| Lock contention | Shorten critical sections, reduce shared state, use suitable concurrent structures. | Changing locks can complicate consistency. |
| Executor saturation from blocking I/O | Set timeouts, bulkheads, split executors by workload, async I/O, or virtual threads. | Splitting pools can raise total resource usage. |
| Executor queue overload | Bounded queues, backpressure, load shedding, deadline-aware rejection. | Early rejection requires clear retry/durability semantics. |
| Connection pool saturation | Check lease duration/leaks, query latency, transaction scope; resize pool if DB has capacity. | Larger pools can overload the DB. |
| Downstream latency | Query/index tuning, remote capacity, caching, timeout/retry budgets, circuit breakers. | Cache consistency and retry amplification. |
| Worker starvation | Avoid nested blocking on the same pool, separate execution domains, async composition. | Extra executors can mask dependency cycles. |
| CPU throttling | Review cgroup quota/period, CPU requests/limits, and JVM ergonomics. | Raising limits impacts cluster cost and node capacity. |

Do not apply multiple changes at once. Change one variable, rerun the same workload, and compare the same metrics.

## 14. Systematic Investigation Workflow

1. **Identify symptoms:** are latency, throughput, timeouts, error rates, or consumer lag worsening?
2. **Select the incident window:** align timestamps across application, JVM, database, broker, and node.
3. **Read request traces:** determine which span accounts for the largest share of time.
4. **Read pool metrics:** executor active/queue/rejections; connection pool active/idle/pending/acquire wait.
5. **Capture multiple thread dumps:** group by thread name, state, and stack trace.
6. **Pinpoint CPU/locks/I/O:** combine JFR `ExecutionSample`, `JavaMonitorEnter`, `ThreadPark`, and socket events.
7. **Check downstream systems:** query latency, remote service p95/p99, broker lag, connection errors.
8. **Check scheduler/container:** CPU usage, cgroup throttling, run queues, and memory pressure.
9. **Build the causal chain:** e.g., slow DB query → long-held connections → rising pending borrowers → waiting request threads → growing executor queue.
10. **Propose one targeted change:** fix query, timeout, lock scope, queue policy, or concurrency limit.
11. **Canary/load test:** keep workload and environment comparable.
12. **Verify both symptom and root cause:** latency drops, queues/pending drop, and downstream remains healthy.

## 15. Common Hasty Conclusions

| Hasty conclusion | Why it is wrong | Additional evidence needed |
|---|---|---|
| Many `WAITING` threads mean a thread leak. | Idle workers normally wait on queues. | Stacks, queue size, thread lifecycle, and task completion. |
| `RUNNABLE` means CPU-bound. | Thread may await scheduler or be in native I/O. | CPU samples, thread CPU time, and stacks. |
| Growing executor queue means the pool is too small. | Workers may be tied up by slow downstream calls. | Worker stacks, task duration, and dependency spans. |
| Full connection pool means increase max connections. | Connections may be leaked or held inside long transactions. | Lease durations, query times, close paths, DB capacity. |
| Low CPU means no bottleneck. | Lock, I/O, and pool waits consume little CPU. | Thread states, queue/acquire waits, and traces. |
| `BLOCKED` always means deadlock. | May simply be transient contention. | Lock owner, duration, and progress across dumps. |
| Increasing thread count always increases throughput. | CPU/downstream capacity may not increase; context switching and queueing rise. | Throughput scaling, CPU, downstream load, and latency. |
| Virtual threads solve all pool saturation. | They do not expand DB/HTTP/broker capacity. | Dependency concurrency, semaphore/pool pending counts, remote metrics. |
| One thread dump suffices to find root cause. | Snapshots do not show progress or duration. | Multiple dumps, JFR, metrics, and traces in the same window. |
| Long downstream spans always mean a slow remote server. | Client pool acquisition, network, or response decoding can dominate time. | Split acquire/connect/remote/read/decode timings. |

## 16. Diagnostic Checklist

- Which step in the trace shows rising request latency?
- Has queue wait time been separated from task execution time?
- What are executor active count, queue size, and rejection rate?
- What are resource pool active/idle/pending counts and acquire latency?
- Do thread dumps show many `RUNNABLE`, `BLOCKED`, or `WAITING` threads?
- Do stack traces point to the same lock, queue, socket, or JDBC call?
- What is the lock owner doing and how long does it hold the lock?
- Are workers blocking on child tasks submitted to the same executor?
- Have CPU usage, CPU throttling, and run queues changed?
- What CPU samples, monitor contention, parks, or socket waits does JFR show?
- Is database query duration separated from connection acquire wait?
- Do HTTP spans separate pool acquire, connect, and response read?
- Are retries/timeouts multiplying in-flight requests?
- Are there connection/resource leaks or abnormal lease durations?
- Does the proposed fix protect downstream capacity and deadlines?
- After canary deployment, did queues, pool waits, downstream latency, and p99 all improve?

## 17. Practical Exercise: Finding the Cause of a Slow Request

The goal is classifying a simulated incident into thread contention, pool saturation, or downstream bottleneck.

### 17.1. Scenario A: Saturated Executor

Metrics:

- pool size: 40/40.
- queue size: 600 and climbing.
- CPU: 30%.
- task p95 execution: 1.8 s.

Thread dumps show most workers waiting on socket reads. Traces show outbound HTTP p99 is 1.5 s.

Questions:

1. Is executor queue wait or the HTTP span consuming the time?
2. Could increasing worker count push extra load onto the remote dependency?
3. Where should timeouts, concurrency limiters, and bulkheads be placed?

Expected outcome: identify executor saturation as a symptom, and the HTTP dependency as the primary bottleneck to investigate.

### 17.2. Scenario B: Exhausted Connection Pool

Metrics:

- DB pool max: 20.
- active: 20.
- idle: 0.
- pending: 70.
- query p95: 30 ms.
- connection lease p95: 1.2 s.

Questions:

1. Why is lease duration much higher than query duration?
2. Are transactions or application logic holding connections outside queries?
3. Are any code paths failing to close/release connections?

Expected outcome: investigate connection ownership, transaction scope, and lease hold duration before increasing pool size.

### 17.3. Scenario C: Lock Contention

Metrics:

- CPU: 15%.
- request p99: 2.4 s.
- 80 request threads `BLOCKED` on the same monitor.
- Lock owner calling a remote configuration service.

Questions:

1. Which critical section contains the remote call?
2. Can the remote value be fetched before acquiring the lock?
3. Can an immutable snapshot update or shorter lock be used?

Expected outcome: pull the remote call out of the critical section and re-measure monitor contention.

### 17.4. Writing Evidence-Based Conclusions

For each scenario, document:

- Symptom.
- Evidence from traces.
- Evidence from pool metrics.
- Evidence from thread dumps/JFR.
- Root cause or hypotheses still needing verification.
- Smallest change to validate.
- Confirmation metrics after canary.

Do not write "not enough threads" or "slow database" without evidence separating pool wait from service time.

## 18. Self-Check

**Scenario 1:** Executor active threads hit max, queue grows, CPU is low, and workers sit in socket reads. What should you investigate first?

**Hint:** Outbound dependency, socket timeouts, remote latency, and concurrency; executor saturation may be a consequence of I/O wait.

**Scenario 2:** DB pool pending rises while query duration stays flat. What should you check?

**Hint:** Connection lease duration, transaction scope, connection release/close paths, and work holding connections outside queries.

**Scenario 3:** One thread is `BLOCKED` on a monitor. Can you conclude deadlock?

**Hint:** No. Locate the lock owner, inspect the critical section, and take multiple dumps to check whether progress occurs or a deadlock cycle exists.

**Scenario 4:** Many workers are `WAITING` in queue `take`. Is this pool saturation?

**Hint:** Likely normal idle workers. Inspect queue size, active tasks, throughput, and latency.

**Scenario 5:** Two parent tasks fill a fixed pool and block waiting on child tasks submitted to the same pool. What bug is this?

**Hint:** Thread starvation deadlock from nested blocking; compose asynchronously or separate execution pools.

**Scenario 6:** Virtual threads rise from 1,000 to 20,000 while the DB pool has only 20 connections. What still limits throughput?

**Hint:** Database connection capacity and query service time; bound concurrency toward the DB.

**Scenario 7:** Traces show an 800 ms outbound span. Can you conclude the remote server spent 800 ms processing?

**Hint:** Not yet. Separate client pool acquire, DNS/connect/TLS, remote processing/network, response read, and decoding.

**Scenario 8:** Low CPU, high p99, many threads `BLOCKED` on one lock. Which metrics should you inspect?

**Hint:** Monitor contention duration, lock owner stacks, critical section time, and request traces.

## Conclusion

Thread contention, pool saturation, and downstream bottlenecks can produce the same symptom of slow requests, yet sit in different segments of the critical path. Thread contention requires separating CPU execution, lock contention, blocking, and scheduler delay; pool saturation requires measuring worker/resource utilization, queues, pending acquires, and wait durations; downstream bottlenecks require isolating client acquisition, network, and remote service time. Thread dumps provide snapshots, JFR provides CPU/lock/park/I/O events, pool metrics show capacity, and traces show per-hop timing. Combine sources within the same incident window, take multiple snapshots, follow the causal chain, and change one targeted factor. Increasing thread or pool sizes only works when downstream capacity can sustain it; otherwise, it amplifies load, queueing, and tail latency.
