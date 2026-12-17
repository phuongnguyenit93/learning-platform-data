# Queue Depth, Task Age, and Queue Wait Time

## 1. Three metrics that answer three different questions

When a system uses a queue or executor to process asynchronous work, three operational questions are often conflated into one:

- **Queue depth:** how many tasks are currently waiting or held in the queue?
- **Task age:** how long has the oldest task existed since it was enqueued?
- **Queue wait time:** how long does a task wait from enqueue until a worker actually starts processing it?

These three metrics are related, but none can replace the others. Queue depth is a count at a point in time; task age is the age of a specific item; wait time is the duration of one stage in a task's lifecycle. To understand whether a system is bottlenecked, you also need arrival rate, completion rate, processing time, in-flight task count, and business deadlines.

For example, a queue with 10,000 tasks while workers process 20,000 tasks/second may just be a brief burst. Conversely, a queue with only 30 tasks where the oldest task has waited 45 minutes could indicate a stuck partition, a poison task blocking FIFO order, or dead workers.

In the RUNTIME_RESOURCE_MANAGEMENT module, queues and pending tasks also consume heap, objects, threads, buffers, files, sockets, and connection pools. Measuring the right metrics distinguishes normal backlog from sustained overload and informs proper memory and concurrency limits.

## 2. Distinguishing ready, in-flight, and completed

Not every unfinished task is sitting in a waiting queue. A common lifecycle model:

    CREATED
       |
       | enqueue
       v
    READY / PENDING
       |
       | worker claims task
       v
    IN_FLIGHT / RUNNING
       |
       +---- success ----------> COMPLETED / ACKED
       |
       +---- transient error --> RETRY / READY
       |
       +---- permanent error --> DEAD_LETTER
       |
       +---- cancel -----------> CANCELLED

States must be measured separately:

- Ready depth: number of tasks waiting to be picked up by a worker.
- In-flight count: number of tasks handed to workers that have not yet finished.
- Delayed/retry count: tasks not yet eligible to run due to backoff or scheduling.
- Completed/acked: tasks completed according to contract.
- Dead-letter count: tasks isolated after exceeding policy limits.
- Rejected/dropped: tasks denied admission or discarded per policy.

Some brokers call the sum of ready and unacknowledged messages "queue depth"; others report only ready messages. A JVM executor may expose only queue size, excluding running tasks. Always read the exact metric definitions of your broker, library, or dashboard before comparing numbers.

### 2.1. Pending does not mean ready

A task can be pending because it is:
- Waiting for its scheduled execution time.
- Waiting on a dependency or semaphore.
- Waiting in retry backoff.
- Waiting for a worker slot.
- Waiting for partition assignment.
- Prefetched into the client but not yet started.

If you only read a single aggregate pending number, you cannot tell whether the bottleneck is in the broker queue, client prefetch, executor, or downstream dependency.

## 3. Queue depth: volume of accumulating work

Queue depth is the number of items waiting in a queue at the time of measurement. It is usually expressed as tasks, messages, or Runnables.

Depth is useful for:
- Detecting producers generating work faster than workers can process it.
- Observing bursts and backlog accumulation.
- Estimating memory/disk retained by the queue.
- Deciding whether backpressure or rejection of new work is needed.
- Tracking the rate of backlog growth or drain.

Depth does not directly indicate latency. A large queue can still meet deadlines if worker throughput is high and tasks are short. A small queue can cause severe delays if individual tasks are slow or a single item blocks the line.

### 3.1. Ready depth and in-flight count

For example, a broker reports:
- Ready = 700.
- Unacknowledged = 300.
- Total outstanding = 1,000.

If a dashboard displays only ready, operators may miss 300 tasks held by workers without acking. If workers are hung, in-flight may be where the backlog is actually stuck.

For `ThreadPoolExecutor`:
- Queue size reflects waiting tasks.
- Active count reflects workers currently running tasks.
- Completed task count reflects tasks finished since the executor was created.
- Rejected count must be instrumented separately if the application wants to measure it.

Do not add metrics with different definitions into a single "depth" figure without explicitly documenting the components.

### 3.2. Snapshots and rate of change

Depth is usually a snapshot or gauge. Two snapshots one minute apart can miss a burst that happened in between. Alongside depth, measure enqueue rate, dequeue/start rate, and completion rate to understand flow.

Approximate backlog growth rate:

    backlog growth rate = arrival rate - completion rate

If positive over a sustained period, the backlog is growing. If negative, the backlog is draining. If near zero, the system is processing at roughly the arrival rate, though you still need to check task age and latency.

## 4. Task age: how long has the oldest task waited?

Task age is typically measured as:

    task age = current time - enqueue time

For a `READY` task, this age is close to how long it has waited for processing. For an `IN_FLIGHT` task, age since enqueue includes both queue wait and processing time. Always specify whether a dashboard measures the age of ready items or all outstanding items.

Oldest task age is often better than depth at detecting certain bottlenecks:
- Workers not picking up new tasks.
- An unconsumed partition.
- A poison task being retried continuously.
- Low-priority task starvation.
- A scheduled task stuck in pending state.
- A consumer losing its lease or failing to ack.

### 4.1. Oldest age and age distribution

A high oldest age in a queue might be caused by a single failing task while the rest process normally. Also track:
- Oldest ready age.
- p50/p95/p99 age of ready tasks if supported.
- Count of tasks exceeding an age threshold.
- Age by partition, priority, tenant, or task type.
- Count of in-flight tasks exceeding expected processing duration.

Do not conclude the entire system is slow solely from one oldest task. Yet do not ignore it if SLAs require every task to start within a bounded time.

### 4.2. Timestamps must be trustworthy

For durable queues, enqueue timestamps are usually stored as UTC wall-clock time. When computing durations within the same process, a monotonic clock like `System.nanoTime()` avoids clock-adjustment artifacts. When comparing timestamps across hosts, clock skew can produce negative or distorted ages.

If a broker provides a broker-recorded enqueue timestamp, use it where appropriate. Document the timestamp source and precision; do not mix producer creation time with broker ingestion time without distinction.

## 5. Queue wait time: time from enqueue to start

Queue wait time measures how long a task waits before a worker begins processing it:

    queue wait = processing start time - enqueue time

This metric directly answers: "How long will a new piece of work wait before being processed?" It is usually tracked as a histogram to extract p50, p95, and p99.

Do not confuse queue wait with:
- Enqueue latency: time for a producer to send a task and the broker to confirm receipt.
- Processing/service time: time a worker spends executing the task after starting.
- End-to-end latency: from when the business event occurred until the outcome is complete.
- Ack latency: from when a worker starts or finishes processing until the broker confirms the ack.

A task with 2 seconds of queue wait and 100 ms of processing time finishes in roughly 2.1 seconds plus overhead. A task with 10 ms wait and 30 seconds processing time causes high end-to-end latency due to a slow worker or dependency.

### 5.1. Recording start time accurately

Start time should be recorded when the worker actually begins executing business logic, not when a client prefetches a message or when a task enters an executor queue.

If a consumer pulls a message from a broker and pushes it into an executor, distinguish:
- Broker enqueue to consumer delivery.
- Consumer delivery to executor start.
- Executor start to processing complete.
- Processing complete to ack.

Measuring only enqueue to delivery hides time spent waiting inside the local executor queue.

### 5.2. Wait time of unstarted tasks

A `READY` task has no start time yet. You can measure current age via `current time - enqueue time` to estimate how long it has already waited, but that is not final queue wait. When the task starts, record the actual wait duration in the histogram.

Do not record a wait time of 0 for tasks that have not started; measure oldest age or pending age separately.

## 6. Processing time and end-to-end latency

Processing time (service time) is how long a worker actually spends handling a task, from start to completion/failure. It may include CPU work, database calls, HTTP calls, file I/O, and lock waits.

End-to-end latency should be defined around the business goal. Examples:
- From user submission to email sent.
- From order commit to downstream inventory updated.
- From file upload completion to thumbnail ready.

A possible breakdown:

    End-to-end latency
      = enqueue latency
      + queue wait
      + processing time
      + retry/backoff time
      + completion/ack overhead

Components may overlap or depend on system architecture, so this formula is an observational model rather than a guarantee that individual metrics sum cleanly. Record timestamps at boundaries to determine actual elapsed times.

### 6.1. Retries increase task age

A retried task may experience:
- Initial queue wait.
- Processing attempt 1.
- Backoff.
- Re-enqueue or redelivery.
- Processing attempt 2.
- Ack.

Distinguish age since the original enqueue from the wait time of each attempt. Resetting the enqueue timestamp on every retry makes old tasks appear fresh on dashboards. Keep original enqueue time and attempt enqueue time separate.

## 7. Arrival rate and completion rate

Arrival rate is the number of tasks admitted to the queue per unit of time. Completion rate is the number of tasks finished per contract in the same unit of time.

Measure separately:
- Enqueue accepted rate.
- Enqueue rejected/dropped rate.
- Worker start rate.
- Successful completion/ack rate.
- Failed attempt rate.
- Retry rate.
- Dead-letter rate.

If arrival rate exceeds completion rate over an extended period, the backlog grows. If completion rate drops to 0 while arrivals continue, the queue accumulates rapidly.

Do not count every dequeue as a completion. A message handed to a worker but not yet acked is still unfinished work. Retries or redeliveries can produce a high dequeue rate while the successful completion rate stays low.

### 7.1. Windowed rates

Rates are commonly computed over windows like 1 minute or 5 minutes. Short windows react quickly but are noisy; longer windows are smoother but mask bursts.

Display both short-term rates and longer-term trends. Use monotonic counters and compute rates from deltas, handling counter resets on process restarts.

## 8. Little's Law: relating depth, throughput, and time

Little's Law describes a stable system:

    L = lambda × W

Where:
- L is the average number of items in the system.
- lambda is the average throughput through the system.
- W is the average time an item spends in the system.

If looking only at the `READY` queue, use the average number of waiting items and the corresponding processing start rate to estimate average queue wait:

    Average queue depth ≈ arrival/start throughput × average queue wait

If looking at both `READY` and `IN_FLIGHT`, W must be the time from entering the system to leaving it, and lambda must be the completion throughput across the same boundary.

For example, a stable system has an average of 120 tasks in the queue and starts processing 40 tasks/second. Approximate average queue wait:

    W = L / lambda = 120 / 40 = 3 seconds

This is a steady-state average, not a p95 figure or a guarantee that every task waits exactly 3 seconds.

### 8.1. Conditions for applying it

Little's Law requires:
- Measuring the exact same system boundary for L, lambda, and W.
- Sufficient system stability over the observation window.
- Not omitting dropped, retried, or rerouted items.
- Using appropriate averages, not substituting p95 for the average and treating the formula as identical.

During rapid backlog growth or post-incident drain, the system is not in steady state; use results only as rough estimates.

### 8.2. Do not pair current queue depth with another boundary's throughput

For example, taking ready depth and dividing by a completion rate that includes fast tasks on other partitions underestimates wait time. Always verify that queue, consumer group, partition, priority, and task type refer to the same dataset.

## 9. Estimating wait time and drain time

A simple estimate for a FIFO queue with relatively uniform task types:

    estimated wait ≈ tasks ahead / effective service rate

If 600 tasks are ahead and workers effectively start 30 tasks/second, rough wait time is about 20 seconds. This assumes no higher-priority tasks cut ahead, stable service rate, and no complex partition/priority scheduling.

Backlog drain time while new tasks continue arriving:

    drain time ≈ backlog / (completion rate - arrival rate)

This formula is meaningful only when completion rate exceeds arrival rate. If completion rate is equal to or lower than arrival rate, the backlog will not drain on its own under current conditions.

Example:
- Backlog = 12,000 tasks.
- Completion rate = 500 tasks/second.
- Arrival rate = 200 tasks/second.
- Net drain rate = 300 tasks/second.
- Drain time ≈ 40 seconds.

With no new arrivals, 12,000 / 500 is roughly 24 seconds. In practice, use the measured service rate under the current backlog, accounting for retries, task sizes, concurrency, and dependency limits.

### 9.1. Heterogeneous task costs

A queue of 1,000 tiny tasks is not equivalent to 1,000 heavy tasks. If one task takes 5 ms and another takes 5 minutes, depth poorly represents remaining work.

You can track:
- Estimated work units or cost classes.
- Queue depth by task type.
- Payload bytes.
- Historical expected processing duration.
- Number of tasks near their deadline.

Do not treat a CPU or duration estimate as absolute truth. Use it for capacity planning and verifiable alerting.

## 10. Multiple workers and effective service capacity

With c workers, capacity is not always c times a single worker's throughput. Workers may contend on CPU, database connections, file I/O, locks, or downstream quotas.

If each worker averages 10 tasks/second and there are 8 workers, naive math gives 80 tasks/second. Yet if the database sustains only 50 tasks/second, scaling workers to 20 will not yield 200 tasks/second; it may just increase connection wait and query latency.

Measure effective completion rate under realistic load. Scale workers only when the bottleneck still has headroom and scaling will not push a dependency over budget.

### 10.1. Worker utilization

Sustained utilization near 100% makes the queue sensitive to bursts and service-time variance. If utilization is low while queue age is high, workers may not be polling the right partitions, the queue may be paused, tasks may be mis-scheduled, or consumers may be blocked on an unmeasured dependency.

Measure active workers, idle workers, task start rate, service time, and dependency wait together.

### 10.2. Head-of-line blocking

In a FIFO queue, a very slow or repeatedly retried task can stall subsequent tasks if the implementation enforces strict ordering. Even if workers can pull multiple tasks in parallel, a slow task can still occupy a worker slot or prefetch slot.

Separate task types with different costs, bound processing times, and prevent poison tasks from blocking the whole queue.

## 11. Partitions, shards, and hot keys

A partitioned queue distributes load across multiple partitions. Total depth can look normal while one partition accumulates a massive backlog.

Example:
- Partition A has 100 tasks.
- Partition B has 120 tasks.
- Partition C has 18,000 tasks.
- Total depth is 18,220.

If a dashboard shows only the total, the hot partition is hidden. Track depth, oldest age, consumer lag, and completion rate per partition.

A hot key can route all tasks for the same aggregate to one partition to preserve ordering. This is a trade-off between ordering and parallelism. Do not increase global worker count if a single partition is constrained to one consumer.

### 11.1. Consumer assignment and rebalancing

When partitions move between consumers, processing can pause, in-flight tasks may redeliver, or consumers must restore offsets. Track rebalance count/duration and age spikes during those windows.

Do not interpret an age spike during rebalancing as a sustained throughput failure if the queue recovers quickly afterward; do alert if a partition remains unassigned.

## 12. Priority queues and starvation

Priority queues let critical tasks run ahead of normal tasks. This protects deadlines for critical work, but low-priority tasks can starve if high-priority work arrives continuously.

Track separately:
- Depth and oldest age by priority.
- Wait p95/p99 by priority.
- Arrival/completion rate by priority.
- Number of tasks promoted due to long waits.
- Share of worker time spent per class.

Mitigations:
- Weighted fair scheduling.
- Aging: boosting priority as wait time grows.
- Reserved worker capacity for critical classes.
- Producer quotas per tenant/priority.
- Deadline-aware scheduling if semantics permit.

Do not measure only queue-wide average wait; it can hide low-priority tasks never running.

## 13. Delayed tasks, retries, and scheduling

Waiting tasks may not yet be eligible to run. Scheduled queues and retry queues must be separated from ready queues.

For example, a task retrying after 60 seconds:
- It is stored with a not-before timestamp.
- During those 60 seconds, the task is not ready.
- When the deadline arrives, it moves to ready or is dispatched to a worker by a scheduler.
- If it fails again, attempt count and backoff increase.

Lumping delayed tasks into ready depth makes dashboards report queue overload even though workers are not permitted to process those tasks before their scheduled time.

Track:
- Ready depth.
- Delayed/retry depth.
- Earliest scheduled time.
- Oldest ready age.
- Original task age.
- Attempt count and retry backoff.
- Tasks past their deadline.

A retry storm can cause many tasks to arrive simultaneously once backoffs expire. Use jitter and bound retry concurrency.

With brokers using visibility timeouts or leases, a task running longer than its lease may be redelivered while the old worker is still running. Renew leases with bounded heartbeats, monitor in-flight age, and make handlers idempotent. Visibility timeout expiration does not prove the old worker stopped; two workers can execute duplicate side effects without fencing or deduplication.

## 14. JVM executor queues and pending tasks

In Java, `ThreadPoolExecutor` commonly uses a work queue holding `Runnable` or `Callable` instances waiting for workers. This queue consumes heap because each task can retain:
- Lambdas/callbacks and captured object graphs.
- Request/response contexts.
- Payloads or buffers.
- Trace/logging contexts.
- Futures and completion handlers.
- References to services or other resources.

An unbounded queue can grow indefinitely if producers submit faster than workers execute. A fixed thread count does not mean memory is bounded.

Use finite-capacity queues, admission control, and explicit rejection policies. Measure queue size, active count, task wait time, task duration, and rejected executions.

### 14.1. Rejection is a required metric

When the queue is full, the executor may throw `RejectedExecutionException` or apply another policy. With `CallerRunsPolicy`, the producer thread may run the task and block; this creates backpressure but can stall an event loop or request thread.

Never swallow rejections and treat tasks as accepted. If a task is not accepted, fail explicitly, retry per policy, or persist durably elsewhere.

### 14.2. Queue depth does not equal thread count

For example, a `ThreadPoolExecutor` has:
- pool size = 32.
- active = 32.
- queue size = 500.
- remaining queue capacity = 500.

Depth 500 represents pending tasks; the 32 running tasks are not in the queue. If tasks take an average of 2 seconds, worker utilization and service time must be inspected to estimate wait time for new tasks.

## 15. Backpressure and bounded queues

Queues absorb bursts, not create throughput. If producers continuously emit 1,000 tasks/second while workers complete only 700 tasks/second, the backlog grows by 300 tasks/second.

A stable system must throttle producers or increase processing capacity within dependency limits:
- Bounded queues.
- Semaphores/admission limits.
- Producer rate limits.
- Fast rejection on overload.
- Pause/resume consumption.
- Bounded batch sizes and prefetch.
- Shedding low-priority work if policy allows.
- Durable spillover if work must survive restarts.

Do not expand queue capacity unboundedly to avoid rejections. That simply trades explicit errors for long latency, memory growth, and tasks expiring before execution.

### 15.1. Queue capacity based on target wait time

If a service steadily processes 100 tasks/second and the target max queue wait is around 5 seconds, an initial cap might be around 500 tasks for uniform workloads. Still leave room for variance, task cost, retries, and worker count.

This is only a heuristic; validate with p95/p99 wait under load. If task costs vary widely, capacity by estimated work or bytes may fit better than item count.

### 15.2. Pending-task memory budgets

Rough estimate:

    pending memory ≈ queue depth × average retained bytes per task

If 20,000 tasks retain an average of 24 KiB across object graphs, payloads, and metadata, the queue can retain about 480 MiB before additional overhead. Actual payloads can exceed the average; use p95/p99 or maximum bounded sizes.

Reduce memory by storing IDs/references to durable storage instead of large blobs inside Runnables, minimizing captured object graphs, and materializing payloads only when workers start.

## 16. Deadlines and tasks expiring before execution

A task may still sit in the queue after its deadline has passed. Running it wastes CPU/database capacity for an obsolete result.

Upon enqueue, you can record:
- Created/enqueue time.
- Deadline or expires-at timestamp.
- Priority.
- Retry attempt.
- Tenant/partition.
- Estimated cost or task class.

Before starting, the worker checks the deadline. If expired, transition to an expired/cancelled state per contract and emit a metric. Do not silently drop if the caller expects an outcome.

Deadlines differ from processing timeouts:
- Queue deadline limits waiting time before start or total valid lifetime.
- Processing timeout limits how long a worker is allowed to execute.
- Dependency timeout limits a single DB/HTTP call.
- End-to-end deadline covers the entire workflow.

Propagate remaining deadline downstream so an expired task does not keep occupying resources.

## 17. Alerting on SLOs, not just depth

Alerts should tie to business impact and recovery time.

Examples:
- Oldest ready age exceeds 30 seconds for 5 minutes.
- p95 queue wait exceeds 10-second SLO for 10 minutes.
- Arrival rate exceeds completion rate continuously for 5 minutes.
- Estimated backlog drain time exceeds 15 minutes.
- In-flight task exceeds processing timeout.
- One partition's oldest age is multiples higher than others.
- Rejected tasks spike or DLQ grows sharply.
- Queue memory exceeds 70% of budget.

These thresholds are illustrative. Choose thresholds based on deadlines, task types, baselines, and criticality.

### 17.1. Multi-window alerts

A brief burst can raise depth yet drain within seconds. Alerting immediately on a single snapshot causes noise. You can use:
- Short windows to detect severe spikes.
- Longer windows to confirm sustained backlogs.
- Age thresholds to detect stuck old tasks.
- Rate imbalances to detect growing backlog trends.

Do not wait for depth to become huge before alerting if oldest age has already breached SLA.

### 17.2. Alerting by task class

Emails, thumbnails, payments, and data syncs have different deadlines. Using a single age threshold for all tasks will be too sensitive for best-effort jobs and too lax for critical work.

Attach bounded-cardinality task type/priority labels; never use message IDs or user IDs as metric labels.

## 18. Minimum dashboard and metrics

A queue dashboard should include these groups:

**Backlog**
- Ready depth.
- In-flight count.
- Delayed/retry count.
- DLQ depth.
- Rejected/dropped count.

**Age and latency**
- Oldest ready age.
- Oldest message age per broker definition, distinguishing ready vs. in-flight.
- p50/p95/p99 queue wait.
- p50/p95/p99 processing time.
- End-to-end completion latency.
- Retry/backoff time.
- Expired-before-start count.

**Throughput**
- Enqueue accepted rate.
- Worker start rate.
- Success completion/ack rate.
- Failure/retry rate.
- Net backlog growth rate.

**Capacity and resources**
- Worker active/idle.
- Executor queue capacity utilization.
- Consumer prefetch/in-flight.
- Heap/RSS and bytes retained by pending tasks.
- CPU, GC pauses, thread count.
- DB/HTTP connection pool wait.
- File/socket usage if tasks hold resources long.

**Fairness and distribution**
- Depth/age by partition.
- Wait by priority/task type.
- Oldest age by tenant class if needed.
- Worker assignment/rebalance.

## 19. Diagnosing from metric combinations

| Observation | Likely cause | Where to inspect |
|---|---|---|
| Depth rising, age rising, completion rate dropping | Slow or stalled workers/dependencies | Thread dumps, CPU, GC, DB/HTTP latency |
| High depth, low age, high completion rate | Burst being actively processed | Watch net growth and drain time |
| Low depth, high oldest age | Poison task, stuck partition, priority starvation | Inspect task state, partitions, and retries |
| High in-flight, low ready, slow acks | Workers holding tasks long or failing to finish | Processing time, blocked threads, dependencies |
| High ready, idle workers | Consumer paused, assignment error, or admission bug | Consumer health, selector/queue state |
| Low broker queue depth, high executor pending | Bottleneck in client-side executor | Executor metrics and task submission |
| Sustained arrival > completion | System accumulating backlog | Backpressure, controlled scaling, throttle producer |
| Stable depth but rising p95 wait | Changing task cost or fairness shift | Service time distribution and priority |
| DLQ rising while success rate normal | A class of poison messages | Failure classes, schema/version, replay |

Never draw conclusions from a single metric. Use tracing or sampled task IDs in logs to correlate enqueue, start, retry, completion, and ack.

## 20. Common pitfalls

1. Treating queue depth as latency.
2. Combining ready and in-flight without stating definitions.
3. Counting dequeues instead of successful completions.
4. Failing to preserve original enqueue timestamps across retries.
5. Measuring start time at prefetch instead of when the worker starts processing.
6. Not separating queue wait from processing time.
7. Monitoring only total depth and missing partitions/hot keys.
8. Ignoring priority starvation.
9. Mixing delayed tasks into ready queues.
10. Applying Little's Law to metrics from mismatched boundaries.
11. Using p95 instead of averages in Little's Law.
12. Estimating drain time when completion rate does not exceed arrival rate.
13. Expanding queue capacity to mask producer overload.
14. Using unbounded executor queues and retaining payloads in heap.
15. Not measuring in-flight or unacked tasks.
16. Alerting solely on single depth snapshots.
17. Not checking deadlines before running expired tasks.
18. Excluding retries, prefetch, and pending tasks from memory budgets.

## 21. Operational runbook for growing backlogs

When queue depth or task age increases, proceed in order:

1. Identify which queue and the exact semantics of depth.
2. Separate ready, in-flight, delayed, retry, and dead-letter counts.
3. Compare arrival, start, and completion rates over the same window.
4. Check oldest age and p95/p99 wait by task type/partition/priority.
5. Check active/idle workers, assignments, pauses, and rejections.
6. Check processing time, retry/backoff, and dependency latency.
7. Check CPU, GC, heap/RSS, threads, connection pools, and sockets.
8. Estimate net drain rate and drain time if completions exceed arrivals.
9. Apply backpressure or reject producers if dependencies are saturated.
10. Scale workers only if the bottleneck has capacity.
11. Handle poison tasks or stuck partitions via safe replay procedures.
12. Monitor oldest age and p95 wait until back within SLO.

Do not manually purge backlogs or bulk-ack messages just to make dashboards look clean. Before dropping or replaying, determine whether side effects already ran and whether handlers are idempotent.

## 22. Testing and capacity planning

Tests should cover:
- Burst enqueues followed by drain-time measurement.
- Arrival rates below, equal to, and above completion capacity.
- One slow task mixed among many fast tasks.
- Poison tasks and retry/backoff.
- Worker crashes before processing, mid-processing, and after side effects but before ack.
- Consumer pause/rebalance or unassigned partitions.
- Queue full causing producer backpressure/rejection.
- Executor queue full and `RejectedExecutionException`.
- Tasks expiring before workers start.
- Priority starvation and fairness.
- Small/large payloads to measure retained memory.
- Slow downstream DB/HTTP to verify worker scaling does not trigger cascading overload.

Use fault injection to simulate broker disconnects, worker crashes, ack timeouts, consumer rebalances, and slow dependencies at different boundaries. Verify backlog recovery, redelivery of unfinished tasks, and safe duplicate handling.

During load tests, record arrival rate, completion rate, queue depth, oldest age, wait histograms, processing histograms, memory, and dependency saturation. Run long enough to observe steady state and post-burst drain rather than just measuring throughput in the first few seconds.

Capacity planning must answer:
- What are normal and peak arrival rates?
- What is actual worker completion capacity?
- How many tasks/bytes can the queue hold?
- By what deadline must tasks start?
- How quickly can a backlog drain after an incident?
- How many workers can run before DB/HTTP dependencies saturate?
- How much capacity do retries and scheduled work consume?
- How does the system behave when the queue or broker is unavailable?

Queue depth shows how much work is accumulating; task age shows how long the oldest work has existed; queue wait time shows how long tasks actually wait before starting. Combining them with arrival/completion rates, processing time, in-flight counts, and deadlines reveals whether a backlog is growing, draining, or stuck. Bound queues and memory, measure by partition and task class, and apply backpressure and controlled scaling to keep wait times within SLO.
