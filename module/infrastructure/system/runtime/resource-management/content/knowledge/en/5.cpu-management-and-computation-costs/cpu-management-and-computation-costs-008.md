# Breaking Down Long Tasks and Ensuring Fair Processing Opportunities

## Why Can Long CPU Tasks Make Other Requests Wait?

An application runtime frequently handles multiple types of work concurrently: report calculations, data compression, image transformations, batch analytics, scoring, interactive requests, and background jobs. If a CPU-bound task runs continuously for a long time on a worker thread, other tasks must wait in the executor queue or wait for a free worker.

Operating systems include schedulers to share CPUs across runnable threads. However, OS-level thread rotation does not automatically ensure that application **requests, tenants, or jobs** receive fair service. One worker thread can remain tied up on a huge job while dozens of short jobs sit queued behind it. If one tenant submits thousands of jobs, that tenant can monopolize workers and queues even though the OS schedules threads normally.

The solution is breaking large jobs into small units that can pause and resume. After each unit, the application scheduler gets a chance to pick other work. Combined with bounded queues, per-tenant quotas, deadlines, and wait-time telemetry, this lowers short-job wait times, curbs starvation, and keeps latency controlled under load.

In runtime resource management, this enables controlled CPU usage: capping how long a task occupies a worker, ensuring other tasks make progress, and preventing backlogs from exceeding budgets.

## 1. CPU Fairness Exists Across Multiple Layers

Before choosing an algorithm, identify which layer requires fairness.

| Layer | Scheduling Component | Scheduled Unit | Example Limits |
|---|---|---|---|
| Hardware / OS | CPU scheduler | Runnable thread | Scheduling policy, priority, CPU affinity |
| Container / cgroup | Kernel and container runtime | Process group in cgroup | CPU quota, period, CPU weight/shares |
| JVM / executor | Thread pool or `ForkJoinPool` | Runnable task | Worker count, queue capacity, rejection policy |
| Application | Task scheduler | Chunk, job, or request | Time slice, max items, deadline, cancellation |
| Multi-tenant | Tenant-aware scheduler | Tenant or customer | Round-robin, weighted fair queue, per-tenant quota |

These layers collaborate without replacing one another. Container CPU limits prevent a workload from exceeding its container budget; they do not divide CPU among tenant A and tenant B inside the same process. A bounded-worker executor protects thread counts; it does not prevent short jobs from queuing behind long jobs.

### 1.1. Thread Scheduling Does Not Equal Task Fairness

On mainstream operating systems, a running thread can be preempted so others run. That prevents one thread from hogging physical CPU endlessly at the OS layer, yet if a thread executes a long loop, that worker stays occupied by the same task. Other tasks in the executor queue cannot run on that worker until the active task yields control.

For example, suppose a pool has four workers. Four large jobs start first, each computing for 30 seconds. A new request needing 20 ms of CPU may wait nearly the entire duration of a large job if no worker is free and the application does not split jobs.

### 1.2. Throughput and Fairness Are Distinct Goals

Throughput measures work completed per unit time. Fairness evaluates service opportunity or share across groups. A throughput-optimized scheduler may favor huge tasks to cut switching overhead, forcing short jobs to wait. A round-robin scheduler improves fairness while adding management and handoff overhead.

Designs must balance:

- **Throughput:** jobs or work units completed per second.
- **Latency:** time from arrival to completion, especially p95/p99.
- **Fairness:** each tenant or priority class receives its due share of service.
- **Utilization:** workers stay busy without spawning excessive runnable tasks.
- **Overhead:** costs of splitting, enqueueing/dequeueing, checkpointing, and handoffs.

No single algorithm fits every workload. Pure CPU tasks, large batches, interactive requests, and tiered tenants may require separate policies.

## 2. Task Chunking

Chunking splits a large job into small units. Each chunk processes a bounded slice of data or work, then yields control back to the scheduler.

```mermaid
flowchart TD
    A[Receive long job] --> B[Create continuation state / cursor]
    B --> C[Execute bounded chunk]
    C --> D{Completed?}
    D -->|Yes| E[Complete job and release state]
    D -->|No| F[Re-enqueue continuation at tail]
    F --> G[Scheduler picks next job or tenant]
    G --> C
```

Continuation state may be the next item index, a file offset, a cursor, a partition being processed, or a progress object. Chunks must be independent enough to pause at safe boundaries without losing data or leaving inconsistent partial updates.

### 2.1. Choosing Chunk Size

Two limiting methods are common:

- **Count limit:** each turn processes at most N items, records, pixels, messages, or nodes.
- **Time limit:** each turn runs until a time budget expires, such as a few milliseconds, then creates a continuation.

Combining both prevents a single unusually expensive item from overrunning the slice, and prevents loops over tiny items from running unchecked.

No fixed chunk size suits all systems. Oversized chunks inflate wait times for other jobs. Undersized chunks inflate enqueue/dequeue, scheduling, state-saving, and queue overhead. Measure real chunk durations under representative load and tune to latency targets.

An empirical starting point for CPU-bound turns might be roughly 5–20 ms, though this is only an initial experimental range, not a rule. Workloads with highly variable per-item costs should combine both time and item-count caps.

### 2.2. Example: Time-Sliced Batch Processing

The example below illustrates a job resumable from a cursor. `scheduleContinuation` should enqueue the next turn onto a shared scheduler queue; never invoke continuations recursively on the same call stack.

```java
import java.util.concurrent.Executor;

final class BatchJob {
    private final Executor executor;
    private final long sliceNanos;
    private int cursor;
    private final int total;
    private volatile boolean cancelled;

    BatchJob(Executor executor, int total, long sliceNanos) {
        this.executor = executor;
        this.total = total;
        this.sliceNanos = sliceNanos;
    }

    void start() {
        executor.execute(this::runSlice);
    }

    void cancel() {
        cancelled = true;
    }

    private void runSlice() {
        long deadline = System.nanoTime() + sliceNanos;
        int processed = 0;
        int maxItemsPerSlice = 500;

        while (cursor < total && !cancelled
                && processed < maxItemsPerSlice
                && System.nanoTime() < deadline) {
            processItem(cursor);
            cursor++;
            processed++;
        }

        if (cancelled) {
            onCancelled();
        } else if (cursor < total) {
            scheduleContinuation();
        } else {
            onCompleted();
        }
    }

    private void scheduleContinuation() {
        executor.execute(this::runSlice);
    }

    private void processItem(int index) {
        // Perform a unit of computation that can complete independently.
    }

    private void onCompleted() { }
    private void onCancelled() { }
}
```

This is a skeleton illustrating chunking, not a production-ready scheduler. Real implementations must ensure at most one `runSlice()` of the same job runs at a time; cursors are safely read/persisted; processing errors have retry or failure policies; cancellation frees state and resources; and `RejectedExecutionException` when enqueueing continuations triggers backpressure rather than dropping the job.

When multiple workers run concurrently, enqueueing continuations at the tail gives other tasks a turn to run. That is chunking's benefit, yet it only works if queues and schedulers prevent one job group from repeatedly jumping ahead of others.

### 2.3. Chunks Need Consistent Boundaries

Not every computation can pause at an arbitrary instruction. Pick checkpoints where state can be persisted safely:

- After finishing a record or record batch.
- After completing a partition or file segment.
- After committing a small transaction.
- After updating a durable cursor/checkpoint.
- After releasing buffers, locks, or connection leases for the current chunk.

Never hold database connections, locks, or direct buffers across an entire long job when the current chunk is done and work can resume later. Holding resources across turns undercuts yielding workers and risks pool exhaustion.

## 3. Fair Scheduling Opportunities Across Jobs

### 3.1. Plain FIFO Has Limits

FIFO processes in arrival order. It is simple and predictable, yet not always fair:

- One tenant can enqueue thousands of jobs before another submits one.
- One long job at the queue head causes head-of-line blocking if unchunked.
- One job group can fill queue capacity, forcing rejections for other groups.

Chunking curbs head-of-line blocking because jobs yield after each slice. Ensuring cross-tenant fairness additionally requires per-tenant or per-class queues and an explicit selection policy.

### 3.2. Per-Tenant Round-Robin

Round-robin maintains one queue per tenant and a list of ready tenants. Each turn, the scheduler takes one chunk from the current tenant and moves that tenant to the back of the list if work remains.

```mermaid
flowchart LR
    A[Tenant A queue] --> S[Scheduler]
    B[Tenant B queue] --> S
    C[Tenant C queue] --> S
    S --> W[Execute one chunk]
    W --> R{Tenant has more work?}
    R -->|Yes| T[Move tenant to back of ring]
    R -->|No| U[Remove tenant from ready list]
    T --> S
    U --> S
```

Example: A has 100 chunks, B has 2 chunks, and C has 5 chunks. Serving one chunk per turn and rotating tenants gives B and C turns even while A has deep backlog. Once B finishes, the scheduler rotates solely between A and C.

Per-tenant round-robin differs from per-job round-robin. If tenant A submits 100 jobs and tenant B submits 1, putting all jobs into one shared queue still gives A most turns. Per-tenant queues group each tenant's load into a single shared turn.

### 3.3. Weighted Round-Robin and Deficit Round Robin

Tenants do not always have equal entitlements. Higher-tier tenants or interactive classes may warrant larger weights. Weighted round-robin grants more turns to higher-weight groups.

When chunk costs vary unevenly, **Deficit Round Robin (DRR)** is an option. Each queue holds a deficit counter. Each round, the scheduler adds a weight-scaled quantum to the deficit; while the head chunk's estimated cost does not exceed the deficit, it dispatches the chunk and subtracts its cost. Unused deficit carries over to the next round.

Simple sketch:

```text
for each tenant in cyclic order:
    deficit[tenant] += quantum * weight[tenant]

    while tenant.queue is not empty:
        cost = estimatedCost(tenant.queue.peek())
        if cost > deficit[tenant]:
            break

        chunk = tenant.queue.remove()
        deficit[tenant] -= cost
        dispatch(chunk)
```

In application CPU schedulers, chunk cost is usually estimated from history. Record counts, input size, pixel counts, or average CPU time serve as cost proxies. When actual cost fluctuates sharply, combine with time slices per turn and update estimates gradually from observations.

### 3.4. Priority-Class Fairness

Systems may divide queues into interactive, normal, and background tiers. Interactive requests demand low latency; batch work tolerates longer waits. Strict priority for interactive traffic can starve background work under sustained interactive load.

Ways to mitigate starvation:

- Reserve a minimum worker share or quota for background work.
- Use weighted fair scheduling instead of strict priority.
- Aging: gradually raise effective priority of waiting jobs over time.
- Set deadlines and drop or demote expired jobs per policy.
- Cap concurrent jobs per tenant or class.

Do not rely on thread priority as a primary fairness mechanism. Java thread priorities are merely hints to the JVM/OS with platform-dependent behavior; they do not replace tenant- or job-level scheduling.

## 4. Mechanisms That Do Not Guarantee Application-Level Fairness

### 4.1. `Thread.yield()`

`Thread.yield()` merely hints to the scheduler that the current thread is willing to yield CPU. The JVM or OS may ignore it. It does not guarantee another thread runs, does not move the task to the tail of the executor queue, and does not cap how long a job holds a worker.

Therefore, never patch a long CPU loop by calling `Thread.yield()` per element expecting request fairness. Split tasks into chunks and re-enqueue continuations via the scheduler.

### 4.2. `Thread.sleep()`

`Thread.sleep()` pauses the thread for the requested interval (possibly longer due to scheduling). It is not a work-distribution algorithm. Using sleep for fairness lowers utilization, inflates latency, and behaves unpredictably.

Sleep suits intentional delays or backoff in control flows, not replacing chunking or queue scheduling.

### 4.3. ForkJoinPool and Work Stealing

`ForkJoinPool` supports task splitting and work stealing to boost worker utilization across independent work. It excels at parallel computation, yet work stealing optimizes progress and utilization; it does not inherently guarantee equal CPU shares or wait times per tenant.

To enforce per-tenant fairness, place tenant-aware admission/scheduling in the application layer ahead of the pool or use dedicated queues. Also avoid long blocking I/O on compute pool workers; blocking reduces active parallelism unless managed appropriately.

## 5. Bounding Load So Fairness Remains Meaningful

A fair scheduler cannot create extra CPU. If total demand persistently exceeds processing capacity, queues grow and every tenant waits longer. Combine fairness with admission control and backpressure.

### 5.1. Bounding Job Counts and Queue Capacity

Bound:

- Total active jobs.
- Global waiting jobs.
- Concurrent jobs and queued items per tenant.
- Maximum payload size or estimated cost.
- Queued chunk continuations.

Unbounded queues merely convert overload into creeping latency and memory growth. Bounded queues force systems to explicitly reject, defer, drop, or tell callers to retry.

### 5.2. Backpressure and Rejection

When queues fill, you can:

- Return retryable overload errors with backoff.
- Return accepted status and spill jobs into a bounded durable queue.
- Slow producers via demand/flow control.
- Throttle intake from tenants exceeding quotas.
- Cancel or coalesce stale tasks when semantics allow.

Avoid blind caller-runs policies. `CallerRunsPolicy` can force request-receiving threads to execute heavy CPU work directly, spiking HTTP latency or exhausting request pools. Use it only as an evaluated part of backpressure design.

### 5.3. Deadlines and Cancellation

Every interactive job should carry a deadline. Once expired, the scheduler stops dispatching further chunks and marks the job canceled/expired. CPU-bound jobs must check cancellation at chunk boundaries or checkpoints; a cancel flag cannot halt a loop unless code reads it.

Use `System.nanoTime()` for elapsed intervals and in-process relative deadlines. Never use `currentTimeMillis()` for durations, as wall clocks can jump.

Example deadline check:

```java
final class WorkContext {
    private final long deadlineNanos;
    private volatile boolean cancelled;

    WorkContext(long timeoutNanos) {
        this.deadlineNanos = System.nanoTime() + timeoutNanos;
    }

    boolean shouldStop() {
        return cancelled || System.nanoTime() >= deadlineNanos
                || Thread.currentThread().isInterrupted();
    }

    void cancel() {
        cancelled = true;
    }
}
```

For very long timeouts or calculations prone to numeric overflow, compute deadlines carefully against overflow and define behavior when jobs start after expiration. The snippet above illustrates short intra-process timeouts.

## 6. Designing a Tenant-Aware Fair Scheduler

A tenant-aware scheduler can be structured with these components:

1. **Admission controller:** enforces quotas, queue capacities, and deadlines before admitting jobs.
2. **Per-tenant queues:** store each tenant's jobs or chunks.
3. **Ready-tenant ring:** tracks tenants with pending work.
4. **Policy selector:** picks tenants using round-robin, weighted round-robin, or DRR.
5. **Worker pool:** runs chunks within time and count limits.
6. **Completion coordinator:** handles outcomes, saves checkpoints, enqueues continuations, or finishes jobs.
7. **Metrics:** track queue wait, CPU time, chunk duration, rejections, cancellations, and service shares.

Example coordination flow:

```mermaid
flowchart TD
    A[Request / Job arrives] --> B[Admission control]
    B -->|Quota exceeded or queue full| C[Reject / defer / backpressure]
    B -->|Admitted| D[Per-tenant queue]
    D --> E[Fair selector]
    E --> F[Worker runs one chunk]
    F --> G[Completion coordinator]
    G --> H{More work and not expired?}
    H -->|Yes| D
    H -->|No| I[Complete / cancel / fail]
    F --> J[Metrics and checkpoint]
    J --> G
```

### 6.1. Avoiding Duplicate Tenant Enqueueing

If a tenant receives multiple chunks simultaneously, do not insert that tenant into the ready ring multiple times. Maintain a `scheduled` or `inReadyRing` state ensuring each tenant appears at most once in the rotation. When a worker pops the last chunk and empties the queue, remove the tenant from the ready ring; synchronize queue checks and state transitions so concurrent arrivals are not missed.

### 6.2. Single Decision Point for Next Turn

If multiple workers independently add tenants or jobs to the ready ring without synchronization, lost signals, duplicate tenants, or stranded non-empty queues can happen. Use a dedicated dispatcher thread, brief locks around queue operations, or concurrent structures tailored to this state transition.

Never hold the scheduler lock while executing a chunk. Locking should wrap only tenant selection, chunk pop, and ready-state updates; run computation outside the lock.

### 6.3. One Chunk per Turn and In-Flight Limits

After selecting a tenant, dispatch one chunk or bounded unit of work and rotate the tenant to the back if more remains. Bound concurrent in-flight chunks per tenant so a tenant cannot occupy the entire worker pool across parallel turns.

If multiple chunks of the same tenant run concurrently, evaluate fairness on total concurrency and CPU time consumed by the tenant, not merely scheduler selection turns. Without per-tenant in-flight caps, one tenant could occupy 8 workers while another gets one chunk.

## 7. Weighted Fairness and Quotas

### 7.1. Weighted Shares

Suppose three tenants have weights 1, 2, and 1. When all three stay continuously busy, the scheduler targets turn or CPU service ratios near 1:2:1. Actual ratios also depend on chunk costs, worker counts, container limits, and I/O waits.

Do not confuse weights with hard quotas. Weights determine relative shares when queues compete; hard quotas cap maximum consumption a tenant may never exceed. A high-weight tenant with little work simply does not use its full share.

### 7.2. Per-Tenant Concurrency Limits

Capping concurrent chunks per tenant stops one tenant from monopolizing workers. For example, a 16-worker pool might cap each tenant at 4 in-flight chunks. With multiple active tenants, workers stay well utilized; with a single active tenant, a cap of 4 lowers utilization when no other work exists. Pick limits based on fairness goals and desired isolation.

### 7.3. Token Buckets for Admission Rates

Token buckets throttle job or CPU work-unit admission rates over time. Tenants accrue tokens at a configured rate up to burst capacity. Each job spends tokens per estimated cost; once depleted, jobs wait or get rejected.

Token buckets govern admission rates rather than dividing workers fairly post-admission. Pair them with per-tenant queues and fair selectors.

## 8. Measuring Fairness and Detecting Starvation

Fairness cannot be judged from aggregate CPU usage. Collect metrics per job, tenant, and service class:

| Metric | Meaning |
|---|---|
| Queue wait time | Time from enqueue to chunk execution start |
| Chunk duration | CPU/elapsed time per chunk turn |
| CPU time per tenant | CPU time delivered to each tenant |
| Completed work units | Work units completed per tenant |
| In-flight chunks | Concurrently executing chunks |
| Queue depth / oldest age | Queue backlog and age of oldest waiting job |
| Reject / timeout / cancel | Overload pressure and unserved jobs |
| p95/p99 job latency | End-to-end tail latency by tenant/class |
| Starvation duration | Duration a tenant/job has pending work without being scheduled |

### 8.1. Comparing Entitlements Against Delivered Service

When tenants have equal entitlement and continuous backlogs, compare CPU service or work units across tenants. With unequal weights, normalize delivered service by entitlement. Never compare raw completed job counts directly if jobs vary in CPU cost.

Jain's fairness index measures balance across groups with equal entitlement:

\[
J(x_1,\ldots,x_n)=\frac{(\sum_{i=1}^{n}x_i)^2}{n\sum_{i=1}^{n}x_i^2}
\]

Values near 1 indicate balanced distribution; lower values indicate wider disparity. For unequal weights, normalize service by entitlement before computing, and measure only across tenants with continuous demand over the window. This index complements—and does not replace—monitoring per-job latency and starvation.

### 8.2. Using JFR and Application Metrics

Java Flight Recorder helps inspect CPU samples, thread states, execution hotspots, lock contention, and thread blocking intervals. Application metrics should add queue wait, chunk duration, controlled tenant labels, and completed work units.

Avoid unbounded-cardinality tenant IDs as metric labels when tenant counts are huge. Use tenant tiers, top-N buckets, aggregate histograms, or sampled logs/traces to avoid overloading the monitoring system itself.

### 8.3. Distinguishing Starvation from CPU Throttling

If one tenant is never picked despite idle workers or non-empty queues, suspect a scheduler bug. If all tenants experience rising queue wait, CPU approaches quota, and cgroup throttling climbs, the container likely lacks CPU budget. If CPU usage stays low while queue wait climbs, inspect lock contention, blocking I/O, exhausted pools, or a stalled dispatcher.

## 9. Real-World Scenario

A reporting service serves multiple customers. Tenant A submits a massive multi-million-record report; tenant B submits a small report; tenant C sends short interactive requests. Running each report whole on a worker ties up workers on job A for extended periods.

Improved design:

1. Split reports into chunks bounded by record count and time budget.
2. Give each tenant an isolated queue and a cap on in-flight jobs/chunks.
3. Rotate tenants in round-robin, or apply weights when entitlements differ.
4. After each chunk, persist the cursor and enqueue the continuation at the tail of the tenant's turn.
5. Give interactive requests short deadlines and a higher-weight queue while keeping a minimum share for batch work.
6. When queues fill, have the admission controller return overload or throttle producers.
7. Monitor queue wait, CPU time, p99 latency, and starvation duration per tenant.

Illustrative turn sequence when all three tenants have backlogs and chunks are comparable:

| Turn | Served Tenant | State After Turn |
|---:|---|---|
| 1 | A | A has many chunks left, moved to back of ring |
| 2 | B | B may finish and leave ring if empty |
| 3 | C | C has work left, moved to back of ring |
| 4 | A | A runs another chunk |
| 5 | C | C continues if work remains |
| 6 | A | A continues once B's backlog clears |

With weighted scheduling, turn counts differ yet preserve entitlements. Crucially, tenant A never holds a worker for the entire duration of its huge report; B and C make progress between A's chunks.

## 10. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Single CPU task looping for tens of seconds | Short jobs wait for a free worker | Split into checkpointed chunks |
| Calling `Thread.yield()` inside loops for fairness | No guarantee other tasks run | Re-enqueue continuations via scheduler |
| One shared queue for all tenants | High-volume tenant hogs turns | Per-tenant queues and fair selector |
| Chunks too small | Heavy scheduling overhead | Measure duration and tune time slices |
| Chunks too large | Head-of-line blocking and high p99 | Cap time and item count per chunk |
| Unbounded queues | Heap growth and rising latency | Bound capacity, reject, and apply backpressure |
| Strict priority for interactive requests | Background batch starvation | Weighted shares, aging, or minimum service |
| No per-tenant in-flight caps | One tenant fills all workers | Per-tenant concurrency limits |
| Cancellation sets a flag never checked by tasks | CPU continues burning | Poll cancellation at checkpoints |
| Holding connections/locks across chunks | Pool exhaustion or lock contention | Release resources at chunk boundaries |
| Watching only aggregate CPU usage | Hides per-tenant wait times | Measure queue wait and CPU time by group |
| Confusing CPU quota with internal fairness | Tenants still contend inside container | Pair cgroup limits with app scheduler |

## 11. Implementation and Tuning Workflow

1. **Measure baseline:** capture job durations, size distributions, CPU time, queue wait, p95/p99, and tenants with backlogs.
2. **Define chunk units:** select safe pause checkpoints; measure mean cost and variance.
3. **Set time slices and max items:** start with small budgets, check overhead and latency under load.
4. **Structure queues:** separate by tenant or class; add a ready ring preventing duplicate entries.
5. **Choose policy:** round-robin for equal entitlements; weighted round-robin/DRR for weighted sharing.
6. **Apply bounds:** queue capacity, per-tenant in-flight caps, admission rates, deadlines, and cancellation.
7. **Define cleanup:** each chunk releases locks, connections, buffers, and permits before yielding; continuations carry minimal state.
8. **Test fairness:** run one tenant with a massive job alongside many tenants with small jobs; confirm small jobs start and finish within targets.
9. **Test overload:** push offered load past capacity; verify queues stay bounded, rejections/backpressure engage, and recovery works after spikes.
10. **Monitor production:** watch queue wait, chunk duration, CPU throttling, p99, rejections, and starvation; adjust from real telemetry.

## Conclusion

Breaking up long tasks lets workers yield control regularly so the scheduler can serve other work. True fairness must be built at the right layer: OS thread schedulers share CPU among threads; cgroups bound containers; executors manage workers; application schedulers distribute chunks across jobs and tenants.

Select safe checkpoints, bound chunks by time and count, return continuations to the back of the turn, isolate queues per tenant where needed, apply weights/quotas, and enforce backpressure on backlogs. Measure queue wait, CPU time, p95/p99, and starvation to confirm every group receives fair processing opportunities. `Thread.yield()` or raw CPU limits alone cannot replace an application-level scheduler.
