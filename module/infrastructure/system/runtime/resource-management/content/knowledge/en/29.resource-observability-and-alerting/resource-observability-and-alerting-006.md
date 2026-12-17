# Measuring Executor Queues, Task Age, and Task Rejection Counts

## 1. Why Measure Executor Queues?

An executor receives tasks from producers and dispatches them to workers for execution. When producers submit work faster than workers finish it, tasks accumulate in the queue. If the queue is unbounded, it can retain huge numbers of `Runnable`s, callbacks, payloads, and request contexts, inflating the heap. If the queue is bounded, the system must eventually reject tasks or exert backpressure.

Three key metric groups answer three questions:
- **Queue depth/capacity:** how many tasks are waiting, and how much room remains in the queue?
- **Task age/wait time:** how long have queued tasks been waiting, and how long will a new task have to wait?
- **Rejection count/rate:** how many times did the executor decline a task because capacity was exhausted or the executor stopped accepting work?

These metrics must be read alongside active workers, completion rate, processing time, timeouts, CPU, heap, and downstream pools. Low queue depth does not prove an executor is healthy if old tasks are stuck; high rejections do not automatically mean you need more threads; high queue utilization during a brief burst is very different from a continuously growing backlog.

In the `RUNTIME_RESOURCE_MANAGEMENT` module, executor queues are part of your memory and concurrency budgets. This lesson focuses on how to define, instrument, read, and alert on queue depth, task age, and rejected tasks in JVM services.

## 2. Task Lifecycle in an Executor

A task typically transitions through these states:

    SUBMITTED
       |
       | accepted by executor
       v
    QUEUED
       |
       | worker takes task
       v
    RUNNING
       |
       +---- success ----> COMPLETED
       |
       +---- failure ----> FAILED
       |
       +---- timeout/cancel -> CANCELLED
       |
       +---- executor rejects before acceptance -> REJECTED

Distinguish:
- Submitted: producer calls `submit`/`execute`.
- Accepted: executor accepts the task per contract.
- Queued: task is waiting for a worker.
- Running/active: a worker is executing the task.
- Completed: task has finished, whether with success or failure.
- Cancelled: task was cancelled per `Future`/task semantics.
- Rejected: executor did not accept the task.

Do not count a rejected task in queue depth. Do not count a running task as queued. Do not treat a successfully returned `Future` as proof that the task was accepted or completed by the executor.

### 2.1. A Task Can Leave the Queue Without Completing

When a worker picks up a task, queue depth drops while active count rises. If the task then blocks on a database connection, it is no longer in the queue yet still occupies a worker and may retain a request context, socket, or buffer.

Therefore, queue depth alone does not show total outstanding work. Track both active count and task completions/failures.

## 3. Queue Depth: Waiting Tasks

Queue depth is the number of items currently sitting in the work queue. With Java's `ThreadPoolExecutor`, you can read:

    executor.getQueue().size()

This is a snapshot, not a cumulative counter. It can change immediately after being read as workers dequeue tasks or producers submit new ones.

Queue depth helps:
- Spot backlogs.
- Observe bursts and accumulation rates.
- Estimate how many tasks are retaining heap.
- Check whether the executor is keeping pace with producers.
- Trigger admission control or backpressure.

Do not conclude sustained overload from a single snapshot. Record time series and correlate arrival/completion rates, task age, and rejection rates.

### 3.1. Queue Depth Is Not Outstanding Task Count

For an executor:
- Queue depth: tasks waiting.
- Active count: tasks running.
- Outstanding accepted: queued + running, plus any intermediate states depending on implementation.
- Completed count: tasks finished per the executor's counter.
- Rejected count: tasks not accepted.

If a dashboard displays "pending tasks", specify explicitly whether it includes running tasks or only queued entries.

### 3.2. Queue Size May Not Be Strictly Exact

`getQueue().size()` is typically a snapshot of a concurrent queue. It is useful for monitoring, but should never be used as a synchronization mechanism or check-then-submit admission gate:

    if (executor.getQueue().size() < limit) {
        executor.execute(task);
    }

Another producer can submit concurrently after the check and exceed the limit. Let a bounded queue and the executor's rejection policy enforce admission atomically per contract.

## 4. Queue Capacity and Utilization

Queue capacity is the maximum number of tasks a bounded queue can hold. Queue utilization:

    queue utilization = queue depth / queue capacity

For example, queue capacity 500 and depth 400 yields 80% utilization.

Utilization normalizes across executors of different capacities. However, with unbounded queues, capacity may be undefined or practically meaningless; do not fabricate utilization by dividing by an arbitrary number.

Track:
- Current depth.
- Configured capacity.
- Remaining capacity.
- Utilization percentage.
- High-water mark.
- Time spent above threshold.

### 4.1. Remaining Capacity

For a bounded queue, `remainingCapacity()` shows how many slots are left at read time. It is also a snapshot, not a reservation for the next producer.

A queue with `remainingCapacity() == 0` shows it cannot accept another task at that instant, though a worker may dequeue one moments later. Use the metric for trends and alerts rather than replacing actual submit/rejection handling.

### 4.2. Unbounded Queues

A default `LinkedBlockingQueue` can be created with a huge capacity if no explicit capacity is passed. With `ThreadPoolExecutor`, an unbounded queue can keep pool threads near `corePoolSize` while the queue grows indefinitely.

A flat thread count does not imply flat memory. If each task retains a large object graph, an unbounded queue can trigger OOM before the executor ever spawns additional workers.

## 5. Task Age and Queue Wait Time

Task age is usually measured from enqueue time to the current time:

    queued task age = now - enqueue timestamp

Queue wait time is the actual duration a task spent in the queue:

    queue wait = worker start time - enqueue time

These are distinct metrics:
- Age of a waiting task is how long it has waited so far.
- Queue wait is the final wait recorded when a worker starts the task.

For tasks still queued, final wait is unknown; measure current age or oldest age separately. Do not record queue wait as 0 when a task has not yet been picked up by a worker.

### 5.1. Oldest Task Age

Oldest task age is the age of the longest-waiting queued task. This metric often catches stalled queues better than depth.

For example:
- Executor A: depth 2,000, oldest age 100 ms—likely a burst actively draining.
- Executor B: depth 20, oldest age 8 minutes—possibly stuck workers, task starvation, or an undrained queue partition.

Track both oldest age and the wait distribution p50/p95/p99. One abnormally old task can raise oldest age while most tasks remain fast; break down by task class/priority when applicable.

### 5.2. Measuring Timestamps at the Right Boundary

Record enqueue timestamp right before submitting the task to the executor, and start timestamp at the beginning of `run()`/`call()` when the worker actually starts business logic.

Do not substitute request creation time or broker receipt time for the executor's enqueue time if another queue sits in between. If tasks traverse multiple queues, instrument each boundary to isolate where waiting occurs.

### 5.3. Clock Source

Within the same JVM, use a monotonic clock such as `System.nanoTime()` to measure durations, avoiding wall-clock jumps. Do not use `nanoTime` as a cross-process timestamp or persist it.

If you need wall-clock timestamps in logs for tracing, record `Instant.now()`/UTC separately. Duration metrics should use monotonic elapsed time.

## 6. Processing Time and End-to-End Latency

Task processing time measures how long the worker executes after starting:

    processing time = finish time - start time

End-to-end latency can include:
- Producer preparation.
- Submit/enqueue overhead.
- Queue wait.
- Processing time.
- Retry/backoff.
- Result delivery or ack.

Do not fold processing time into queue wait. If queue wait is low while processing time climbs, the bottleneck lies in the task or a dependency; if processing time is flat while wait climbs, executor capacity or producer rate is likely the culprit.

Track separate histograms for queue wait and processing time, keyed by executor/task class with controlled cardinality.

## 7. Rejection Count: Declined Tasks

Rejection occurs when an executor declines a task per its policy. In `ThreadPoolExecutor`, the rejection handler is invoked when:
- The executor is shut down.
- Worker/queue capacity cannot accept more tasks under scheduling rules.
- The bounded queue is full and the pool cannot add workers.

Rejection count is a cumulative counter. Rejection rate is rejections per unit time:

    rejection rate = rejected tasks / second

You can also track rejection ratio:

    rejection ratio = rejected / (accepted + rejected)

Measure at the exact same boundary and task unit. If a producer retries submission multiple times, one logical task can generate multiple rejection attempts; distinguish submission attempts from unique logical operations when needed.

### 7.1. Rejection Policy Affects Metrics

Standard `ThreadPoolExecutor` policies:
- `AbortPolicy`: throws `RejectedExecutionException`.
- `CallerRunsPolicy`: runs the task on the submitting thread if the executor is not shut down; creates backpressure but can block the caller.
- `DiscardPolicy`: drops the new task silently without throwing.
- `DiscardOldestPolicy`: drops the head of the queue and retries submitting the new task.

The rejected metric should increment whenever the handler is invoked, even if the policy throws no exception. Counting only `RejectedExecutionException` lets `DiscardPolicy` and `DiscardOldestPolicy` drop tasks invisibly to dashboards.

### 7.2. CallerRunsPolicy Is Not Always Safe

If the submitter is an event loop, `CallerRunsPolicy` can execute blocking tasks directly on the event loop. Rejections then spike latency across many connections.

Tag rejection reason and caller context where possible. For event-loop producers, prefer fast rejection or pausing rather than running tasks synchronously on the loop.

### 7.3. Rejection Does Not Equal System Failure

A bounded queue may intentionally reject work to protect memory and downstream systems. If rejections rise during a brief burst while SLOs remain intact, admission control may be working as intended.

Evaluate by task type:
- Mandatory tasks: rejections must be returned to the caller or persisted durably.
- Best-effort tasks: may be dropped per policy.
- Coalescible tasks: merge new triggers with a pending task.
- Expired-deadline tasks: rejecting/expiring may be better than queuing.

## 8. Instrumenting ThreadPoolExecutor

`ThreadPoolExecutor` exposes several counters/gauges:
- `getPoolSize()`: current worker count.
- `getActiveCount()`: approximate active workers.
- `getLargestPoolSize()`: peak worker count.
- `getTaskCount()`: approximate total tasks scheduled.
- `getCompletedTaskCount()`: completed tasks.
- `getQueue().size()`: queue depth snapshot.
- `getQueue().remainingCapacity()`: remaining slots in a bounded queue.
- `isShutdown()` and `isTerminated()`: lifecycle state.

Values like active count and task count are approximate or concurrently updated; use them for monitoring, not as exact invariants for business logic.

### 8.1. Custom Counting Rejection Handler

Wrap the handler to increment a counter before delegating to the policy:

    class CountingRejectionHandler
            implements RejectedExecutionHandler {
        private final RejectedExecutionHandler delegate;
        private final Counter rejected;

        CountingRejectionHandler(
                RejectedExecutionHandler delegate,
                Counter rejected) {
            this.delegate = delegate;
            this.rejected = rejected;
        }

        @Override
        public void rejectedExecution(
                Runnable task, ThreadPoolExecutor executor) {
            rejected.increment();
            delegate.rejectedExecution(task, executor);
        }
    }

This snippet shows how to count handler invocations. Metrics must include the executor identity and rejection reason. If the delegate runs `CallerRunsPolicy`, incrementing the rejection counter is still accurate even though the task subsequently runs on the caller thread.

### 8.2. Counting Accepted Tasks

You can instrument the producer prior to submission and record accepted/rejected outcomes according to API/policy. Be careful: `execute()` can return normally under `DiscardPolicy` even though the task was dropped, so a non-throwing return does not prove acceptance.

To measure acceptance accurately, use an executor wrapper or admission API whose contract explicitly returns `ACCEPTED`/`REJECTED`/`COALESCED`. Never infer acceptance from a `void` call.

### 8.3. Measuring Queue Wait with a Task Wrapper

Record enqueue time in a wrapper and start time when the worker executes:

    final class TimedTask implements Runnable {
        private final long enqueuedAt = System.nanoTime();
        private final Runnable delegate;
        private final Timer queueWait;

        TimedTask(Runnable delegate, Timer queueWait) {
            this.delegate = delegate;
            this.queueWait = queueWait;
        }

        @Override
        public void run() {
            queueWait.record(
                System.nanoTime() - enqueuedAt,
                TimeUnit.NANOSECONDS
            );
            delegate.run();
        }
    }

In production code, ensure the wrapper works properly with `FutureTask`, periodic tasks, cancellation, and multi-layered decoration. If a task is cancelled before starting, it has no queue wait completion; measure cancelled-before-start separately or use an age gauge while queued.

### 8.4. Oldest Age Is Not Built Into Every Queue

`ThreadPoolExecutor` does not expose the enqueue timestamp of the queue head. You can:
- Use task wrappers carrying enqueue timestamps and an instrumented queue.
- Use a custom `BlockingQueue`/task registry with tracking.
- Maintain an age structure synchronized with enqueue/dequeue/cancel.
- Take controlled queue snapshots to locate the minimum timestamp.

Do not scan large queues too frequently; full scans cost CPU and add contention. When task age is critical, instrumenting lifecycle transitions at submit/start/cancel is generally more reliable.

## 9. Instrumenting Per Executor

An application often runs multiple executors:
- HTTP blocking I/O pool.
- CPU computation pool.
- Scheduler.
- Async database pool.
- Background maintenance pool.
- Per-tenant worker groups.

Do not merge everything into a single application-wide queue metric. A stalled executor can be masked by healthy pools.

Each executor should have:
- Stable executor name.
- Workload class/dependency.
- Configured max threads.
- Queue type and capacity.
- Active/idle workers.
- Queue depth/utilization.
- Queue wait and processing histograms.
- Accepted/rejected/completed/failed/cancelled counts.
- Shutdown state.

Executor names must be stable—never include request IDs, user IDs, or dynamic per-task names.

## 10. Metric Types: Gauge, Counter, and Histogram

| Metric | Type | Meaning |
|---|---|---|
| `executor_queue_depth` | Gauge | Tasks waiting at scrape time |
| `executor_queue_capacity` | Gauge | Configured capacity or limit |
| `executor_queue_utilization` | Gauge | Depth divided by capacity |
| `executor_active_threads` | Gauge | Active workers |
| `executor_pool_size` | Gauge | Current workers |
| `executor_rejected_total` | Counter | Total rejection handler invocations |
| `executor_accepted_total` | Counter | Total confirmed accepted tasks |
| `executor_completed_total` | Counter | Total completed tasks |
| `executor_queue_wait_seconds` | Histogram | Distribution of wait times |
| `executor_task_duration_seconds` | Histogram | Distribution of execution durations |
| `executor_oldest_task_age_seconds` | Gauge | Age of longest-waiting queued task |

Gauges can rise and fall; counters only increase and reset on process restart; histograms aggregate distributions via buckets/counts/sums. Never compute p99 from averages or counters alone.

### 10.1. Counter Resets

When a process restarts, local counters reset. Prometheus `rate()`/`increase()` handles counter resets along a time series if exported properly as a counter type. Do not manually subtract two snapshots while ignoring restarts.

### 10.2. Histogram Buckets

Choose buckets covering the real latency budget. For instance, target queue wait may range from milliseconds to seconds; buckets should be dense around SLO boundaries plus higher buckets to capture long-stalled tasks.

Do not define too many buckets because each label combination multiplies the number of time series.

## 11. Label Cardinality and Metric Hygiene

Metric labels should have finite value sets:
- executor name.
- workload class.
- dependency name.
- priority class.
- result/rejection reason.
- region/instance per metrics platform conventions.

Avoid unbounded labels:
- task ID.
- request ID.
- user ID.
- email.
- raw URLs with path parameters.
- exception messages.
- arbitrary tenant IDs when tenant count is large.

Per-task details belong in sampled, access-controlled logs/traces. Metrics are for aggregation and alerting.

### 11.1. Do Not Create Metrics per Task

Creating a gauge or timer per task explodes backend cardinality and memory. Record histograms per executor/task class; task IDs belong only as trace attributes or structured log fields.

### 11.2. Do Not Use Executor Object Hashes as Labels

Object identities change across restarts and are unreadable. Register stable configured names such as `blocking-io`, `cpu-work`, or `scheduler`. Across multiple instances, the instance label is managed by the metrics platform.

## 12. Reading Metrics Together

Common patterns:

| Observation | Possible Interpretation | Next Check |
|---|---|---|
| Depth rising, oldest age rising, rejections rising | Producers persistently exceed throughput | Arrival/completion rates, workers/dependencies |
| High depth, low age, high completions | Burst actively draining | Net growth, capacity headroom |
| Low depth, high oldest age | A task is stuck or starved | Task type, queue ordering, worker state |
| Active threads = max, depth rising | Pool saturated | Processing time, downstream wait |
| Low active, high depth | Workers not pulling tasks or scheduling bug | Executor lifecycle, pauses, locks |
| Rejections rising while queue not full | Executor shut down or policy/custom admission reject | `isShutdown`, rejection reason |
| High completion rate, low business progress | Tasks failing/retrying or wrong completion boundary | Failure count, retries, acks |
| Queue wait rising, processing stable | Capacity/arrival mismatch | Producer rate, pool sizing |
| Processing rising, queue wait rising | Tasks or downstream slow | DB/HTTP latency, CPU, locks |
| Low queue utilization, high rejections | Rejected due to shutdown/custom cap/another queue | Lifecycle, handler path |

Do not immediately increase thread count when queue depth rises. If tasks are waiting on database connections, adding workers increases waiters and memory without boosting throughput.

## 13. Queue Age and Fairness

Oldest task age detects forgotten tasks, yet does not reveal the whole distribution. Also track:
- p50/p95/p99 queue wait.
- Age by priority/task class.
- Number of tasks exceeding deadline.
- Longest in-flight task duration.
- Queue age per partition if the executor is sharded.

Low-priority tasks can starve if high-priority tasks arrive nonstop. Overall p95 wait may still look fine if low-priority tasks are a small share. Track per-class fairness metrics or separate age thresholds.

Do not use task IDs as labels. You can log sampled top-N task ages or export per-class histograms.

## 14. SLO-Aligned Multi-Signal Alerting

Useful alerts specify impact and sustained conditions. Examples:
- Queue utilization above 80% for 5 minutes.
- Oldest task age exceeds 30-second deadline for 3 minutes.
- p95 queue wait exceeds 500 ms for 10 minutes.
- Rejection rate exceeds 1% for 5 minutes for mandatory tasks.
- Total rejections spike sharply after a deployment.
- Active threads hit max while queue depth keeps climbing.
- Queue depth rises steadily because arrival rate exceeds completion rate.
- Unusual rise in cancelled-before-start or expired tasks.

These thresholds are examples; tune to SLOs, workloads, and deadlines. A best-effort executor may tolerate rejections, whereas payment or state-transition tasks need stricter alerts.

### 14.1. Alerting on Both Ratio and Absolute Count

At very low traffic, a single rejection can yield a 100% ratio without being a major incident. Combine:
- Minimum request volume.
- Absolute rejected count.
- Rejection ratio.
- Duration/window.
- Task criticality.

At high traffic, a 0.1% rejection rate can affect thousands of tasks; a small percentage does not guarantee small impact.

### 14.2. Do Not Alert on Queue Depth Alone

High queue depth that drains quickly can be a normal burst. Oldest age or p95 wait crossing deadlines indicates user-visible delay. Use depth as a leading indicator, age/wait as the impact signal, and rejections as the capacity boundary.

## 15. Executor Dashboards

A practical dashboard can be structured into:

**Capacity**
- Queue depth, capacity, utilization, remaining slots.
- Active/max threads.
- Pool size/largest pool.
- Estimated retained queue bytes.

**Latency**
- Oldest queued task age.
- Queue wait p50/p95/p99.
- Processing duration p50/p95/p99.
- Longest in-flight duration.
- Deadline-expired-before-start count.

**Flow**
- Submitted/accepted/rejected rates.
- Started/completed/failed/cancelled rates.
- Net backlog growth.
- Retry attempts and retry exhaustion.

**Lifecycle**
- Executor running/shutdown/terminated.
- Worker creation/rejection.
- Cancelled task retention.
- Queue clear/purge counts if applicable.

**Dependencies**
- DB/HTTP connection pool active/idle/pending.
- Downstream latency/error rates.
- CPU, GC pauses, heap/RSS, and thread count.

Use synchronized time ranges and overlay deploy/incident markers to spot pre/post-release shifts.

## 16. Capacity Planning from Queues and Task Age

In steady state, Little's Law states:

    L = lambda × W

Where:
- `L` is average tasks inside the queue/system boundary.
- `lambda` is the corresponding throughput.
- `W` is average time spent inside the boundary.

When looking strictly at the queue, use average queue depth and worker start throughput to estimate average queue wait. Keep the same boundary and use averages, not p95.

For example, a queue averaging 120 waiting tasks with workers starting 40 tasks/second:

    average queue wait ≈ 120 / 40 = 3 seconds

This is not a p95 or a deadline guarantee.

### 16.1. Arrival and Completion Rates

Approximate backlog growth:

    backlog growth = accepted arrival rate - completion rate

If accepted rate is 900 tasks/second and completion rate is 750 tasks/second, the queue grows by 150 tasks/second. With 30,000 remaining slots, the system can hit full capacity in ~200 seconds if rates hold and no tasks are dropped or cancelled.

Adjust estimates for retries, task cost variance, rejections, priorities, and fluctuating worker throughput.

### 16.2. Queue Memory Budget

Estimate:

    queue retained bytes ≈ queue depth × average retained bytes per task

If 5,000 tasks retain an average of 40 KiB each, the queue retains roughly 200 MiB before overhead. Use p95 retained size or byte-weighted limits when payload sizes vary widely.

Task wrappers can inadvertently retain entire requests, security contexts, tracing baggage, or `ByteBuffer`s; keep only the data needed for the worker to execute the operation.

## 17. Rejection Policies and Business Outcomes

Rejection metrics must align with producer contracts:
- Fail fast and return 429/503.
- Pause producer/disable auto-read.
- Persist durable task and ack request.
- Drop best-effort task and increment counter.
- Coalesce tasks sharing a logical key.
- Route to a bounded fallback.

Do not assume every rejection means a lost task. Under `AbortPolicy`, callers catch exceptions; under `DiscardPolicy`, tasks vanish silently; under `CallerRunsPolicy`, tasks run synchronously. Instrument the policy to reflect actual outcomes.

For mandatory tasks, the producer must know whether the task was accepted or rejected. Since `execute()` returns `void`, wrappers or admission APIs must expose explicit outcomes whenever policies can drop or run on the caller.

## 18. Diagnosing Rising Rejections

When rejections climb:
1. Identify which executor and policy.
2. Verify whether the executor is `RUNNING` or shut down.
3. Check queue depth, capacity, remaining capacity, and high-water mark.
4. Check active/max threads and worker utilization.
5. Compare accepted, started, completed, and rejected rates.
6. Check queue wait, oldest age, and processing duration.
7. Inspect CPU, GC, lock contention, and thread dumps.
8. Inspect DB/HTTP pool pending counts and downstream latency.
9. Check task sizes/retained bytes and heap.
10. Determine whether rejections stem from intentional overload protection, misconfiguration, or a lifecycle bug.
11. Choose backpressure, conditional scaling, load shedding, or calculated capacity increases.
12. Confirm mandatory tasks are not being silently dropped.

Do not expand queue capacity indefinitely just to reduce rejections. Deeper queues often cause tasks to sit until deadlines expire while inflating heap.

## 19. Testing Instrumentation and Alerts

Tests should verify:
- Burst submissions raise queue depth and update the high-water mark.
- Blocking workers raises queue depth and oldest age.
- Releasing workers lowers age/depth and increases completions.
- Filling a bounded queue counts every rejection policy accurately.
- `AbortPolicy` throws and increments the rejected counter once.
- `DiscardPolicy`/`DiscardOldestPolicy` are still instrumented despite throwing no exception.
- `CallerRunsPolicy` is detected and never executes blocking work on event loops.
- Submitting after executor shutdown distinguishes lifecycle rejections.
- Cancelling a queued task before start updates queue age and cleans up retained state.
- Process restarts reset counters without producing negative dashboard rates.
- Multiple executors maintain separate metrics and stable labels.
- Cardinality does not grow with task IDs or user IDs.
- Alerts do not fire on a single rejection at low traffic.
- p95 wait/oldest age alerts fire during sustained backlogs.
- Metric collection adds negligible overhead when queues are large.

Use controllable executors/latches and fake clocks for deterministic scenarios. Do not rely on long `Thread.sleep` calls to guess when workers pull tasks.

## 20. Common Mistakes

1. Measuring queue depth without capacity.
2. Merging queued and running tasks into an undefined single metric.
3. Treating a queue-size snapshot as an atomic admission check.
4. Using unbounded queues and assuming a stable thread count means safety.
5. Not measuring oldest task age.
6. Recording queue wait as 0 for tasks that never started.
7. Capturing enqueue timestamps at the wrong boundary.
8. Using wall-clock time to measure in-process durations.
9. Counting only `RejectedExecutionException` and missing discard policies.
10. Assuming a normal `execute()` return means accepted.
11. Failing to distinguish full-queue rejections from executor shutdown.
12. Using `CallerRunsPolicy` on an event loop.
13. Alerting on a single depth snapshot or low-traffic rejection ratios.
14. Using task IDs/user IDs as metric labels.
15. Merging all executors together, hiding failing pools.
16. Neglecting processing time and downstream waits.
17. Enlarging queue capacity without calculating retained bytes and deadlines.
18. Failing to test cancellation, shutdown, and rejection policies.

## 21. Design and Operations Checklist

Before taking executor metrics to production, confirm:
- Each executor has a stable name and dedicated metrics.
- Queue type and bounded capacity are documented.
- Queue depth, capacity, remaining capacity, and utilization are clearly defined.
- Active threads, pool size, and lifecycle state are measured.
- Queue wait histograms and oldest task age are instrumented.
- Processing duration is separated from queue wait.
- Accepted, started, completed, failed, cancelled, and rejected have clear semantics.
- Rejection handler invocations are counted across all policies.
- Discard/CallerRuns behavior is never hidden from metrics.
- Task IDs and user IDs never become metric labels.
- Alerts combine age/wait, depth/utilization, and rejections per SLO.
- Memory budgets account for retained bytes, not just task counts.
- Rejections return explicit outcomes to producers of mandatory tasks.
- Dashboards cover executors and dependencies.
- Bursts, saturation, cancellation, shutdown, and counter resets are tested.
- Metric collection does not scan large queues too frequently.

Queue depth tells you how many tasks are waiting; task age and queue wait tell you how backlogs affect processing latency; rejection counts tell you when the executor hits its admission boundary. Measuring all three alongside capacity, active workers, completion rates, and processing times separates brief bursts from sustained overload. Use bounded queues, instrument every rejection policy, alert on deadlines/SLOs, and budget retained memory so executors protect resources instead of becoming unbounded task accumulators.
