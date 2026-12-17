# Separating Resource Budgets for Interactive and Background Workloads

## 1. Why Separate Resource Budgets?

An application typically serves two groups of work with very different characteristics.

**Interactive workloads** are tasks where a user or another system is waiting for the result, such as reading a profile, searching, confirming an order, or calling an API. This group usually requires low latency, consistent response times, and availability even under rising load.

**Background workloads** usually run on a schedule or are triggered after an event, such as exporting reports, syncing data, sending bulk emails, processing images, computing metrics, importing data, or running cleanup. This group typically prioritizes overall throughput, resumability after errors, and completion within an allowed time window. Some background tasks can be deferred when the system is busy.

If both groups share a single executor, queue, connection pool, and memory budget without limits, a large batch can exhaust all resources. Interactive requests end up waiting behind background tasks, the database pool runs out of connections for APIs, and heap is retained by queued payloads. Users perceive the service as slow even though most CPU is busy performing background work.

The phenomenon where one workload consumes resources and degrades another is commonly called a *noisy neighbor*. Resource isolation bounds the blast radius: background tasks can be throttled or paused while the budget reserved for interactive requests remains intact.

The goal is not to split every resource 50/50. The goal is to establish budgets based on SLOs, workload characteristics, and dependency capacity, then ensure one group cannot consume the resources needed by the other.

## 2. Distinguishing the Two Workload Types

| Property | Interactive Workload | Background Workload |
|---|---|---|
| Result recipient | Waiting user or caller | System, scheduler, or user receiving results later |
| Primary objective | Latency and availability | Throughput, completion, and recoverability |
| Wait time | Usually short, tied to request deadline | Can be longer, but must still be bounded |
| Under overload | Fail fast, degrade, or use fallback | Pause, defer, throttle, or enqueue into durable queue |
| Retries | Must stay within deadline and retry budget | Can retry with backoff, checkpoints, and attempt caps |
| Resources | Requires protected capacity | Uses remaining capacity or dedicated quota |
| Shutdown behavior | Finishes quickly with request lifecycle | Can drain, checkpoint, or resume in a later run |

Not every background task is low importance. Some tasks, such as updating payment status, processing security events, or syncing data, have strict business deadlines. In those cases, classify by priority and impact of delay, not solely by whether the task runs synchronously or asynchronously.

Similarly, an interactive request may trigger long-running work. You can return a job ID after durably persisting the work, then process the heavy part in the background. The boundary between the two groups should be designed into the API contract.

## 3. At Which Layers Should Isolation Be Applied?

Isolation at the executor layer alone is not enough if both groups still share every resource behind it. You must examine the entire path.

| Resource Layer | Risk When Shared | How to Isolate or Bound |
|---|---|---|
| Thread/executor | Background tasks occupy workers, requests wait | Separate executors, worker caps, and bounded queues |
| Queue | Batch jobs fill the shared queue | Separate queues, byte budgets, and admission control |
| CPU | Background computation consumes CPU during peak hours | Concurrency limits, rate limits, and cgroup/container limits |
| Heap/direct memory | Background payloads retain memory for long periods | Byte budgets, max item size, pools, and process isolation |
| Database connections | Batch jobs hold all connections | Separate pools or quotas, total database cap |
| HTTP client connections | Background fan-out consumes sockets | Separate pools or per-host/workload limits |
| Disk/network I/O | Exports or syncs saturate I/O | Rate limits, concurrency caps, and scheduling |
| Retries | Background retries create traffic spikes | Separate retry budgets and backoff |
| Scheduler | Batch jobs run simultaneously after deploy | Jitter, max concurrent jobs, and priority scheduling |

Isolation can be implemented at multiple levels:

1. **Logical isolation within the same process**: separate executors, queues, semaphores, byte budgets, and limiters. This has low infrastructure cost, though heap, CPU, and native memory remain shared.
2. **Partitioned resource pools**: separate database pools, HTTP connections, buffers, or workers. This protects certain dependencies from having all slots consumed by the other group.
3. **Process/container isolation**: workloads run in separate processes or containers with dedicated CPU, memory, and PID limits. This provides a stronger boundary when protecting the interactive service runtime.
4. **Infrastructure isolation**: dedicated instances, nodes, or dependencies for workloads with special requirements.

Choose the isolation level based on failure impact, operational cost, and required independence. A semaphore inside a JVM does not create a hard memory boundary between two groups.

## 4. Building an Overall Budget

### 4.1. Do Not Allocate 100% of Available Capacity

A process needs resources for requests, background workers, frameworks, GC, monitoring, cleanup, and load fluctuations. If all CPU or heap is divided between the two groups, no headroom remains for shared activities.

You can model the budget as:

\[
R_{\text{available}} \ge
R_{\text{interactive}} +
R_{\text{background}} +
R_{\text{shared}} +
R_{\text{reserve}}
\]

Where \(R\) can be CPU capacity, memory, connection count, queue bytes, or a specific resource. All terms must use the same unit and measurement scope.

The reserve covers fluctuations, the OS, GC, health checks, administration, and cleanup work. Do not take the same reserve pool and double-count it across multiple budgets.

### 4.2. Memory Budget Example

Suppose a container has a 2 GiB memory limit. The operations team has measured and planned:

| Item | Illustrative Budget |
|---|---:|
| Runtime, framework, and shared objects | 600 MiB |
| In-flight interactive requests | 350 MiB |
| In-flight background tasks | 250 MiB |
| Allowed queued items and buffers | 300 MiB |
| Expected native/thread/side overhead | 250 MiB |
| Headroom | 298 MiB |
| **Total** | **2 GiB** |

This is a budget model, not a way for the JVM to automatically partition heap into separate regions. If all objects live in the same heap, a background task can still allocate beyond its planned share without admission control or application-level limits. For stronger hard limits, split processes/containers or use resource controls outside the JVM.

### 4.3. Connection Budget Example

Suppose the database allows the application at most 50 concurrent connections after subtracting capacity reserved for DBAs and other systems. You can allocate:

- 28 connections for interactive requests.
- 12 connections for background workers.
- 4 connections for administrative/health operations.
- 6 connections in reserve or for controlled bursts.

The total quota must not exceed what the database can handle. If there are 4 replicas, you must sum the connections of all pools across all 4 replicas; do not configure 28 + 12 per instance and forget to multiply by the replica count.

### 4.4. Budgets Must Be Based on Measured Workloads

To choose budgets, measure:

- Request rate, latency histogram, and concurrency.
- Background job arrival rate, duration, and payload size.
- CPU time and allocation per task type.
- Connection hold time and query latency.
- Queue depth, queue age, and outstanding bytes.
- Retry, timeout, cancellation, and job failure rates.
- Peak load, bursts, and backlog drain capacity.

Do not rely on averages alone. A batch with large payloads or long execution times can consume significantly more resources than typical tasks.

Little's Law helps estimate average concurrency: \(L = \lambda \times W\), where \(\lambda\) is actual throughput and \(W\) is the time a unit of work spends in the system. For example, 60 requests/second with an average processing time of 200 ms corresponds to about 12 active requests in steady state. This is a baseline average to start sizing; add headroom for tail latency, bursts, and the concurrency level dependencies can sustain.

## 5. Separating Executors and Queues

### 5.1. Why Not Share One Default Executor?

If interactive requests and batch jobs submit to the same executor, background tasks can fill workers and queues. Even fast incoming requests have to wait behind already accepted batch tasks.

A separate executor per group establishes boundaries for:

- Maximum worker count.
- Queue capacity.
- Rejection policy.
- Thread naming and metrics.
- Shutdown/drain behavior.
- Independent tuning.

Do not use `Executors.newFixedThreadPool()` by default for unbounded loads because its implementation typically uses an unbounded queue. An unbounded queue merely delays rejection while allowing backlog and memory to grow unchecked.

### 5.2. Example Creating Bounded Executors in Java

    import java.util.concurrent.ArrayBlockingQueue;
    import java.util.concurrent.ThreadFactory;
    import java.util.concurrent.ThreadPoolExecutor;
    import java.util.concurrent.TimeUnit;
    import java.util.concurrent.atomic.AtomicInteger;

    static ThreadPoolExecutor boundedExecutor(
            String prefix,
            int workerCount,
            int queueCapacity) {

        if (workerCount <= 0 || queueCapacity <= 0) {
            throw new IllegalArgumentException("invalid executor limits");
        }

        AtomicInteger sequence = new AtomicInteger();
        ThreadFactory factory = task -> {
            Thread thread = new Thread(
                task,
                prefix + "-" + sequence.incrementAndGet()
            );
            thread.setDaemon(false);
            return thread;
        };

        return new ThreadPoolExecutor(
            workerCount,
            workerCount,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(queueCapacity),
            factory,
            new ThreadPoolExecutor.AbortPolicy()
        );
    }

You can create two independent executors:

    ThreadPoolExecutor interactiveExecutor =
        boundedExecutor("interactive", 24, 120);

    ThreadPoolExecutor backgroundExecutor =
        boundedExecutor("background", 6, 80);

These numbers are only illustrative. Worker count must be chosen based on CPU, blocking ratio, execution time, and dependency capacity. Queue capacity must match latency/deadlines and memory budgets, not just exist to reduce rejections.

Place this helper in an executor management class and manage the executor lifecycle at application startup and shutdown. Non-daemon threads prevent the JVM from exiting silently while workers still have work; in return, the application must call shutdown, wait for drain within a timeout, and handle remaining tasks if forced to stop.

`AbortPolicy` causes `execute()` to throw `RejectedExecutionException` when the executor is full or shut down. The caller must handle that error according to workload type. For interactive requests, return an overload response. For background jobs, keep the job in a durable queue or mark it unaccepted so the scheduler retries according to policy.

### 5.3. Do Not Use CallerRunsPolicy Arbitrarily

`CallerRunsPolicy` runs the task on the submitting thread when the executor is full. This creates backpressure in some applications, but can defeat isolation:

- If the submitting thread is an event loop, the event loop is blocked by a background task.
- If the submitting thread serves an interactive request, it has to run a batch job and increases request latency.
- If the task runs inside the caller's lock or transaction, it can cause contention or deadlock.

Only use `CallerRuns` when you know the submitting thread type, bounded runtime, and resource impact. For event-driven servers, it is usually better to reject or schedule onto an appropriate executor.

### 5.4. Separate Queues Still Need Limits

Each executor's queue must have finite capacity. Additional limits can be set by bytes and item age. A queue of 80 tasks can still retain several GiB if each task holds a large payload.

When a worker dequeues a task, check its deadline. If the task has expired or is no longer valuable, skip it and release the payload/lease. Do not let workers process stale backlog just because the task was successfully enqueued earlier.

## 6. Partitioning Concurrency and CPU Budgets

### 6.1. Thread Count Does Not Equal CPU Reservation

Separating executors limits concurrent tasks within each group, but both executors still share CPU when running in the same JVM/container. Background workers can consume CPU when interactive requests need processing.

For CPU-bound tasks, concurrent worker count should align with effective CPU cores and the CPU share that must be protected for interactive requests. Start with a conservative limit and measure CPU utilization, run queues, throttling, and latency.

A simple estimate:

\[
N_{\text{background CPU}} \le
\max(0,\ C_{\text{effective}} - C_{\text{interactive reserve}} - C_{\text{system}})
\]

This is a starting model, not a formula guaranteeing CPU reservation. `availableProcessors()` tells you how many CPUs the JVM sees, but cannot create hard CPU partitions between two executors.

### 6.2. CPU-Bound and I/O-Bound Tasks Require Different Sizing

CPU-bound tasks compute continuously. Increasing workers past the CPU count can increase context switching, contention, and latency without improving throughput.

I/O-bound tasks typically wait on network, database, or disk. You may need more workers than CPUs, but each worker still holds a request context, buffer, socket, or connection while waiting. Therefore, concurrency must be bounded by held resources, not CPU alone.

Classifying workloads helps select appropriate worker counts and pools. Do not use a single thread-count formula for both CPU-bound image processing and network-waiting data synchronization.

### 6.3. Cgroups and Containers

If stronger CPU protection is required, run background workers in a separate container with appropriate CPU requests/limits or cgroup quotas/weights. CPU weight adjusts relative priority under contention; CPU quota limits how much CPU time a container can consume within an interval.

Understand your deployment platform's configuration. A container with a low CPU limit can experience throttling under sustained batch load; if both workloads live in the same container, the quota still applies to their combined CPU usage.

Separating containers creates a clearer CPU boundary, but does not automatically protect shared databases, networks, or storage. Those dependencies still need dedicated quotas and admission control.

## 7. Separating Database and Connection Pools

### 7.1. Why Can Batch Jobs Starve APIs of Connections?

A background task may run many queries, export data, or process batches. If it holds connections for a long time, interactive requests may fail to acquire a connection even when workers and CPU are still available.

Separate pools place a ceiling on how many connections each group can use. For example:

- Interactive pool has a limit sufficient for API load.
- Background pool is smaller so batch jobs cannot exhaust the database.
- Some capacity is reserved for migrations, health checks, or administrative operations.

### 7.2. Total Pools Must Not Exceed Database Capacity

Across multiple replicas, calculate total connections as:

\[
C_{\text{total}} =
N_{\text{replicas}} \times
(C_{\text{interactive}} + C_{\text{background}})
+ C_{\text{other}}
\]

Where \(C_{\text{other}}\) includes connections from other services, migrations, monitoring, and administration. Leave reserve capacity for failover or scaling replicas if the system needs to scale.

For example, 3 replicas, each with an interactive pool of 16 and a background pool of 4, produce 60 connections total. If the database only allocates 50 connections to the service, this configuration already exceeds capacity before counting other clients.

### 7.3. Do Not Hold Connections While Waiting on Other Work

A background task should not acquire a connection and then wait on a queue, rate token, network, or unrelated file I/O. Acquire the connection right before the query and return it as soon as the database operation completes.

For long batches, split work into bounded transactions/chunks. Avoid keeping transactions open while performing CPU work or calling remote services. Long transactions hold locks and connections, impacting interactive requests even when pools are separated.

### 7.4. Quotas by Query and Time

A separate pool does not prevent background tasks from running overly heavy queries. Combine with:

- Statement/query timeouts.
- Batch size limits.
- Concurrent query limits.
- Rate limits for background jobs.
- Scheduling outside peak hours if business rules allow.
- Proper query plans and indexes.
- Proper cancellation/rollback.

If the database is overloaded, reduce background concurrency or pause jobs before raising pool maximums.

## 8. Splitting Memory, Buffers, and Byte Budgets

### 8.1. Heap Within the Same JVM Remains Shared

The Java heap does not automatically divide into one region for requests and one for background work. An application-level semaphore or counter only bounds allocations that code explicitly registers. It does not stop a library or other code from allocating outside the budget.

To control memory within the same process:

- Limit individual payload size.
- Use byte budgets for queued and in-flight data.
- Limit the number of background tasks holding large object graphs.
- Stream instead of materializing entire files/responses.
- Return buffers and leases according to their lifecycle.
- Set separate cache limits.
- Measure retained heap and allocations using a profiler/JFR.

If background tasks need large amounts of memory or can spike unpredictably, running them in a separate process/container provides a stronger boundary.

### 8.2. Separating Byte Budgets by Workload

You can maintain two budgets:

- Interactive outstanding bytes: reserved for interactive requests and buffers needed for fast responses.
- Background outstanding bytes: bounds payloads of batches and queued jobs.

In addition, enforce a global cap so the sum of both groups does not exceed the pipeline budget. An admission controller can require both the workload-specific quota and the global quota before accepting a payload.

Hold the reservation until the data is no longer retained by the queue, consumer, or callbacks. If you release the reservation immediately upon dequeue while the consumer is still processing the buffer, metrics will underreport actual memory usage.

### 8.3. Direct Memory and Buffer Pools

If both groups share a direct buffer allocator, background work can hold many buffers in pools or in flight. Monitor allocator metrics, borrowed buffer counts, and hold durations.

Splitting allocators or pools by workload can help bound retained capacity, but check library APIs and overhead. Separate pools can also increase total memory because each pool keeps its own reserves/caches.

Do not treat direct memory as outside the container budget. RSS, direct memory, and native allocations still count toward the process/container memory limit.

## 9. Isolating I/O, Network, and Storage

### 9.1. HTTP Clients and Outbound Connections

Background sync or fan-out can open many outbound requests to the same dependency. If sharing a connection pool, background tasks can consume sockets and pending acquisition slots.

Use separate pools or per-host/per-workload limits. Total connections to a dependency must still stay within the quota accepted by the peer. Set connect, response, and acquisition timeouts; cancel expired requests and close response bodies to return connections.

### 9.2. Disk and Object Storage

Large exports or imports can saturate disk bandwidth, file descriptors, and network. Use concurrency limits, chunk sizes, byte rates, and scheduling to reduce impact.

If writing temporary files, enforce space quotas, file-count limits, and cleanup on job failure. A durable job queue can still fill the disk if total stored data is unbounded.

### 9.3. Logging and Telemetry

A batch generating logs or metrics at high rates can put pressure on CPU, heap, and disk. Use sampling, async appenders with bounded queues, and log event size limits. Never allow unbounded logging queues or block the event loop when a sink is slow.

Separate critical request and audit logs from high-volume diagnostic logs by retention policy and priority.

## 10. Priority, Fairness, and Protected Capacity

### 10.1. Reserved Capacity for Interactive Work

You can keep a portion of workers, connections, or byte budgets exclusively for interactive requests. Background work may only use its granted quota; it must not borrow from the reserved share when the system needs to guarantee latency.

Some systems allow background tasks to temporarily borrow idle capacity, provided there is a mechanism to reclaim it or stop admission when interactive load rises. Only allow borrowing if resources can be released fast enough and doing so does not strip resources from in-progress tasks mid-execution.

### 10.2. Avoiding Starvation of Background Work

If interactive work always gets absolute priority, background tasks may never run during sustained peak hours. The consequences are growing backlogs, stale data, and missed business SLAs.

You can set a minimum service rate or minimum capacity share for background work, as long as it does not violate interactive SLOs. As the system approaches saturation, step down the background rate gradually rather than halting every job indiscriminately.

### 10.3. Weighted Fair Scheduling

When multiple workload classes share a worker pool, you can use weighted fair scheduling or separate queues with weights. For instance, the scheduler allocates 80% of service turns to interactive and 20% to background when both have backlogs.

Weights represent service ratios under contention, not hard CPU reservations. For tasks with varying execution times, account by cost or resource usage time rather than task count alone.

### 10.4. Controlled Priority Classification

Do not allow clients to arbitrarily tag themselves as high priority. Priority must be determined server-side based on endpoint, tenant tier, or authorized work type. If every request can self-declare high priority, prioritization becomes meaningless.

Monitor wait times by class and alert when any group experiences starvation.

## 11. Backpressure and Degraded Modes

### 11.1. Shedding Background Load Before Interactive SLOs Break

When CPU, database, or memory approaches limits, the system can shed load in order:

1. Stop admitting new non-urgent batches.
2. Reduce background worker count or rate.
3. Pause consumers or reduce prefetch.
4. Temporarily pause large exports/reports.
5. Reduce retries and auxiliary tasks.
6. Preserve required capacity for interactive requests and cleanup.

The actual order depends on business requirements. A background task might be more critical than a non-essential interactive endpoint; define priorities and delay impacts upfront.

### 11.2. Do Not Silently Drop Durable Tasks

If a background job must complete, keep it in a durable queue or scheduler store with explicit retry state and deadlines when capacity is insufficient. Do not retain unbounded payloads in heap while waiting.

If a job cannot proceed before its deadline, mark it with an appropriate status and notify operational channels. Retries need backoff, jitter, max attempts, and idempotency to avoid duplicating business side effects.

### 11.3. Circuit Breakers and Dependency Health

If a database or downstream dependency is failing, background workers might keep retrying and amplify load. A circuit breaker can temporarily block new requests to a degraded dependency. When the circuit opens, background jobs should pause/defer by policy; interactive paths can use fallbacks or fail fast.

Do not let every layer retry independently. Retry budgets must be allocated so one job does not amplify load across the entire dependency chain.

### 11.4. Different Deadlines, All Finite

Interactive requests usually have short deadlines tied to user experience. Background jobs may have longer deadlines or hourly completion SLAs, but still require timeouts on individual dependency calls and limits on total job age.

Long background jobs should checkpoint progress so they can pause when capacity drops and resume later. Do not hold connections or buffers while waiting to be rescheduled.

## 12. Example Budget Design for a Service

An order-processing service has two flows:

- Interactive API reading and updating order status.
- Background workers aggregating reports and syncing data to an analytics warehouse.

After measuring representative load, the operations team sets an illustrative per-replica budget:

| Resource | Interactive | Background | Shared/Reserve |
|---|---:|---:|---:|
| Executor workers | 24 | 6 | 2 for housekeeping |
| Queue items | 120 | 80 | No shared queue |
| Outstanding payload | 96 MiB | 48 MiB | 32 MiB headroom |
| Database connections | 16 | 4 | 2 for health/admin |
| Concurrent downstream calls | 30 | 8 | 2 for retry/control |
| Rate | Per API quota | 120 cost/s | Global admission cap |

These numbers are hypothetical for illustration. Before deployment, the team must verify total connections across all replicas, heap/container budgets, and database throughput.

When batch reporting runs, it uses at most 6 workers, 4 database connections, and 48 MiB of outstanding payloads per replica. If the background queue fills, new jobs wait in the durable queue or are deferred. The interactive API retains its protected workers, connections, and byte budget.

When database latency rises and pool waiters increase, the system reduces background concurrency first. If the condition persists, background consumers pause; jobs stay in the durable queue and resume once the dependency recovers. Interactive requests can use timeouts/fallbacks matching the API contract.

After load subsides, the team inspects queue age, job completion lag, connection hold time, heap/direct memory, and drain time. The configuration is accepted only when the API meets its SLO and the background backlog still finishes within business SLAs.

## 13. In-JVM Implementation vs. When Hard Isolation Is Needed

### 13.1. Same JVM: Logical Bulkheads

Within the same process, bulkheads can be built with:

- Separate executors and queues.
- Separate semaphores/concurrency caps.
- Separate byte budgets.
- Separate connection pools.
- Separate rate limiters.
- Separate deadlines and retry budgets.

The advantage is simplicity, easy in-memory data sharing, and no inter-process communication. The disadvantage is that CPU, heap, GC, metaspace, thread stacks, and some native allocators remain shared. A memory leak or CPU loop in background work can still affect the entire JVM.

### 13.2. Separate Process/Container: Stronger Hard Boundary

If batches can allocate large amounts of memory, run untrusted code, or sustain high CPU usage, consider running them in a separate worker process/container.

You can configure:

- Separate CPU requests/limits.
- Separate memory limits.
- PID/thread limits.
- Network policies and connection quotas.
- Ephemeral disk storage quotas.
- Separate restart policies and health checks.

This prevents a worker OOM or crash from directly killing the request-serving JVM. However, databases, brokers, object storage, and networks may still be shared dependencies. Quotas and admission control are still needed at those systems.

### 13.3. Choosing Isolation Level by Risk

Use the same JVM when workloads are well-controlled, payloads are bounded, and efficient object sharing is needed. Use separate processes/containers when you need hard memory/CPU boundaries, fault containment, or independent deployment/scaling. Do not split infrastructure just because two task types have different names; base the decision on actual blast radius and cost.

## 14. Metrics to Monitor

| Group | Metric | Meaning |
|---|---|---|
| Interactive requests | Latency p50/p95/p99, SLO success ratio | Verifies user-facing serving path |
| Background | Queue age, completion lag, job duration | Tracks completion delay and backlog |
| Executor | Active workers, queue depth, rejected tasks | Identifies which group exhausts workers/queues |
| Memory | Heap, direct memory, outstanding bytes by class | Identifies workloads retaining memory |
| Database | Pool active/idle/waiters, acquisition latency | Detects connection contention |
| CPU | CPU usage, throttling, run queue | Identifies contention or quota saturation |
| I/O | Network/disk throughput, pending operations | Detects I/O bottlenecks caused by batches |
| Retries | Attempts, backoff, exhausted budget | Detects retry amplification |
| Fairness | Wait time by workload class/tenant | Detects starvation |
| Cleanup | Resource hold time, cancellation lag | Confirms resources are returned on time |

Use bounded-cardinality labels such as workload class, operation class, dependency, and pool instance. Do not attach unbounded request IDs or job IDs to metric labels; use trace/log correlation for specific investigations.

Do not look only at total CPU or total heap. Whenever possible, record separate metrics per executor, pool, queue, and workload class to pinpoint which group is creating pressure.

## 15. Testing Isolation and Fault Tolerance

### 15.1. Noisy Neighbor Testing

Generate high background load while maintaining steady interactive load. Observe API p95/p99 latency, error rate, and connection wait times. Gradually increase background concurrency or payload sizes until configured limits are hit.

Results must prove that background work is throttled/rejected/paused before interactive SLOs break.

### 15.2. Pool Exhaustion Testing

Slow down the database or downstream dependency so background workers hold connections longer. Verify:

- The background pool hits its limit.
- The interactive pool retains its reserved capacity.
- Background work cannot expand beyond its quota.
- Timeouts and cancellations return connections according to lifecycle.
- No transactions or connections remain held after tasks complete.

### 15.3. Memory Pressure Testing

Send large payloads or many concurrent batches. Confirm max item size, byte budgets, and queue capacities are enforced before heap/container memory runs out. Also verify direct memory, RSS, and buffer release times.

With hard isolation, trigger a worker OOM or restart in a test environment to confirm the interactive process continues serving.

### 15.4. Shutdown and Recovery Testing

During deployment or shutdown:

- Stop accepting new background jobs.
- Drain within the allowed time or checkpoint jobs.
- Cancel expired tasks.
- Close/roll back resources according to ownership.
- Leave unfinished jobs in the durable queue.
- Confirm interactive requests are not blocked by a long drain step.

After the dependency recovers, background workers must resume with bounded concurrency/rate rather than triggering a massive retry burst.

### 15.5. Fairness Testing

Generate load across multiple tenants or job classes. Verify one tenant cannot exhaust queues, connections, or byte budgets. Measure maximum wait times and minimum throughput per group against policy.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Separating executors but sharing an unbounded connection pool | Batch still exhausts database connections | Partition quotas/pools and sum across replicas |
| Using unbounded queues | Backlog grows heap indefinitely | Bounded queues, byte budgets, and deadlines |
| Using `CallerRuns` on the event loop | Event loop executes background task and blocks | Reject or schedule onto an appropriate executor |
| Treating worker count as CPU reservation | Both executors still contend for CPU | Cgroup/container limits or realistic CPU budgets |
| Splitting 100% of memory between the two groups | No headroom left for GC/runtime | Reserve shared headroom and measure RSS |
| Releasing byte budget immediately upon dequeue | In-flight payloads are uncounted | Hold reservation until processing completes |
| Running batches with long-held connections/transactions | Locks and pool slots stay occupied | Split into chunks, short transactions |
| Absolute priority for interactive work | Background starvation, ever-growing backlog | Set minimum service rates or scheduling windows |
| Allowing borrowing of reserved capacity without fast reclaim | Interactive loses capacity during bursts | Only lend resources that can be safely reclaimed |
| Configuring global quotas independently per replica | Total resources exceed capacity when scaling | Sum across replicas or use distributed quotas |
| Retrying background jobs without limits | Retry storm during dependency failure | Retry budgets, backoff, jitter, and circuit breakers |
| Separating containers while ignoring shared dependencies | Database/broker still overloads | Dependency quotas and admission control |
| Not measuring by workload class | Cannot tell which group causes saturation | Separate metrics per class/pool/queue |

## 17. Checklist for Designing Interactive and Background Budgets

- [ ] Classify workloads by SLO, delay impact, and deferrability.
- [ ] Measure latency, throughput, concurrency, payloads, and resource hold times for each group.
- [ ] Budget CPU, memory, threads, connections, queues, and I/O.
- [ ] Reserve headroom for runtime, GC, cleanup, and load fluctuations.
- [ ] Use separate executors and bounded queues for the two groups when scheduling isolation is needed.
- [ ] Avoid unbounded queues and `CallerRuns` on event loops.
- [ ] Bound concurrency by CPU or held dependencies.
- [ ] Allocate connection quotas and sum across all replicas.
- [ ] Use byte budgets and max item sizes for queued/in-flight payloads.
- [ ] Hold reservations until resources are actually freed.
- [ ] Set separate timeouts, deadlines, retry budgets, and cancellations by workload.
- [ ] Provide durable queues/checkpoints for background jobs that must complete.
- [ ] Define pause, defer, or reject policies when background hits quota.
- [ ] Configure fairness/minimum service for background jobs if they carry SLAs.
- [ ] Consider separate processes/containers when hard CPU/memory isolation is required.
- [ ] Track separate metrics per workload class.
- [ ] Test noisy neighbors, pool exhaustion, memory pressure, and shutdown.
- [ ] Confirm interactive work meets SLOs and background work still finishes within SLAs.

## 18. Conclusion

Separating resource budgets between interactive and background workloads prevents large batches from exhausting workers, connections, queues, and memory needed by waiting requests. Allocate limits per resource type, keep headroom for the runtime, and control total quotas across all replicas.

When designing:

1. Classify workloads by SLO and deferrability.
2. Measure actual resource usage before partitioning budgets.
3. Separate executors, queues, concurrency, and connection pools where they create contention points.
4. Bound memory using max item sizes, byte budgets, and explicit ownership.
5. Use backpressure to throttle or pause background work when interactive needs capacity.
6. Use separate processes/containers when hard CPU, memory, or fault containment isolation is required.
7. Monitor interactive latency, background backlog, saturation, and cleanup separately per workload.
8. Test noisy neighbors and dependency failures before deployment.

Isolation works when each group has clear limits, protected capacity is predictable, and every accepted unit of work has a controlled path to completion, deferral, or rejection.
