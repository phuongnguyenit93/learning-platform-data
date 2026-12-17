# Preventing Unbounded Accumulation of Scheduled and Delayed Tasks

## 1. Why can scheduled tasks accumulate?

A scheduled task is work requested to run at a future time or repeat on a schedule. A delayed task is work not yet eligible to run until a delay, backoff, or due timestamp elapses. Schedulers hold these tasks to wake workers when due.

A scheduler can continue admitting tasks faster than they execute, cancel, or expire. Pending task counts then climb even while worker counts remain fixed. Each task can retain a `Runnable`, lambda captures, request contexts, payloads, tracing state, callbacks, timer nodes, and references to services or buffers. Consequently, a huge backlog of future tasks can exhaust heap long before any of them start running.

Accumulation typically occurs when:
- Producers create a new recurring schedule per request without replacing old schedules.
- Retries spawn new delayed tasks without capping attempts or total tasks.
- Users cancel schedules while the scheduler retains cancelled nodes.
- The scheduler materializes all future runs upfront instead of storing one recurrence rule.
- Workers process slower than tasks arrive.
- Downtime leaves millions of misfires demanding catch-up.
- Expired tasks are never swept.
- No limits exist per tenant, job type, or future scheduling horizon.

In the RUNTIME_RESOURCE_MANAGEMENT module, scheduled tasks must be managed as finite runtime resources: each task pins memory and, when running, can pin timers, threads, connections, files, or buffers. This lesson covers task lifecycles, admission control, cancellation, recurrence, misfires, retries, durable scheduling, capacity caps, and backlog observability.

## 2. Distinguishing scheduled, delayed, ready, and running

Common states:

    CREATED
       |
       | accept schedule
       v
    SCHEDULED / DELAYED
       |
       | due time reached
       v
    READY
       |
       | worker claims task
       v
    RUNNING
       |
       +---- success ------------> COMPLETED
       |
       +---- transient failure --> RETRY / SCHEDULED
       |
       +---- permanent failure --> DEAD_LETTER
       |
       +---- cancel/expire ------> CANCELLED / EXPIRED

Never collapse all states into a single queue depth:
- Scheduled/delayed: execution time is still in the future.
- Ready/due: due time arrived, not yet claimed by a worker.
- Running/in-flight: claimed by a worker, not yet finished.
- Retry-wait: waiting through backoff after a failure.
- Cancelled/expired: no longer needs to run, possibly awaiting cleanup.
- Completed: finished per contract.

Some schedulers label a delayed queue simply "task queue," even though workers cannot yet touch items inside it. Dashboards must explicitly define which tasks depth counts.

## 3. Scheduled tasks vs. recurrence rules

A common design mistake is materializing every future occurrence as a separate task.

For instance, a per-minute schedule over one year generates over half a million occurrences for a single job. Across thousands of jobs, the scheduler pins hundreds of millions of tasks even though most are months away.

Usually, store the recurrence rule or parent schedule and materialize only the next occurrence when needed:
1. Persist schedule definition, timezone, and job state.
2. Compute the next occurrence timestamp.
3. Enqueue only the upcoming occurrence into the scheduler.
4. Once that occurrence finishes or is handled by the misfire policy, compute the next one.
5. Keep pending occurrences per schedule small and bounded.

If business logic requires pre-materializing multiple occurrences, enforce an explicit horizon—such as 24 hours or 7 days ahead—never infinitely.

### 3.1. Recurring schedules need stable identities

Give every schedule a stable ID and version/generation. When a user edits a schedule, update the same schedule or increment its generation so stale occurrences invalidate.

If every edit inserts a brand-new schedule without cancelling the old one, a single user action can spawn parallel duplicate runs.

### 3.2. Do not confuse recurrence with retries

Recurrence creates business-scheduled runs, such as daily reports. Retries re-run a failed attempt. Both need distinct metadata and budgets:
- Schedule ID and occurrence ID.
- Retry attempt and next retry timestamp.
- Original due time.
- Current due time.
- Deadline/expiry.
- Generation/version.

Never let retries shift or duplicate the underlying recurrence rule.

## 4. Unbounded queues in schedulers

Schedulers often use a priority queue ordered by due time. When the queue is unbounded, submitted tasks grow with producers without backpressure.

In Java's `ScheduledThreadPoolExecutor`:
- The internal delayed work queue is unbounded.
- Core pool size governs how many threads execute tasks.
- Raising `maximumPoolSize` adds no useful scaling capacity as it does with bounded-queue `ThreadPoolExecutor`s, because the delayed queue never fills to force thread expansion.
- Many scheduled tasks does not mean they are executing; future tasks simply sit in the delayed queue.
- Application-level admission control is required whenever schedule creation can grow unboundedly.

Never assume a scheduler rejects on overload. A successful `schedule()` call only means the task entered the queue, not that capacity exists to run it on time.

## 5. ScheduledThreadPoolExecutor and cancelled tasks

`ScheduledThreadPoolExecutor` supports one-shot schedules, `scheduleAtFixedRate`, and `scheduleWithFixedDelay`. Delayed tasks remain in the delayed queue until due or removed.

By default, cancelled tasks can remain in the queue until their scheduled delay elapses. This leaves cancelled nodes pinned in memory, especially when apps frequently create and replace long-horizon schedules.

Enable the remove-on-cancel policy:

    ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(4);

    scheduler.setRemoveOnCancelPolicy(true);

When enabled, cancelled tasks are unlinked from the queue promptly rather than waiting for their delay to expire. If disabled, periodic `purge()` calls can clear cancelled tasks, though `purge()` scans the queue and becomes expensive on large queues.

### 5.1. Cancellation does not mean the task stopped

`ScheduledFuture.cancel(false)` prevents an unstarted task from running; if already running, it does not interrupt it. `cancel(true)` requests interrupting the executing thread, yet the task must cooperate with interrupts and underlying APIs must support cancellation.

Cancellation can also race with a worker dequeuing the task. Distinguish:
- Cancelled cleanly before start.
- Cancelled while running.
- Cancelled after already completing.
- Cancellation requested while underlying operations have not stopped yet.

Never free resources in use by a task solely because its `Future` reports cancelled.

### 5.2. Shutdown policies

`ScheduledThreadPoolExecutor` has distinct shutdown policies for delayed and periodic tasks:
- `executeExistingDelayedTasksAfterShutdownPolicy` defaults to allowing already-scheduled delayed tasks to run after shutdown; set `false` if unwanted.
- `continueExistingPeriodicTasksAfterShutdownPolicy` defaults to stopping periodic tasks on shutdown; confirm alignment with application lifecycle.

Choose policies matching graceful shutdown needs. For local process-scoped timers, cancel future tasks on stop. If schedules must survive restarts, persist them outside heap and reload on startup.

## 6. scheduleAtFixedRate and scheduleWithFixedDelay

The two periodic scheduling APIs carry different semantics:

| API | Next execution timing | Consequence |
|---|---|---|
| `scheduleAtFixedRate` | Anchored to initial fixed cadence | If one run takes long, the next may start late; runs of the same periodic task do not overlap |
| `scheduleWithFixedDelay` | Delay measured from previous completion | Execution cadence slows down when runs take longer |

Do not spawn a brand-new one-shot task on each tick when a periodic API suffices. Self-rescheduling inside callbacks without ensuring a single active schedule can produce overlapping duplicate schedules.

### 6.1. Exceptions in periodic tasks

If an execution of a periodic task terminates with an uncaught exception, subsequent executions of that periodic task are suppressed per `ScheduledThreadPoolExecutor`'s contract. Log failures explicitly and decide whether to continue or halt the schedule.

Never catch `Throwable` and silently swallow it. Classify errors, log with sampling, emit metrics, and control stop/resume behavior per business policy.

### 6.2. Periodic tasks are not durable schedules

Periodic tasks in `ScheduledThreadPoolExecutor` live only in-process. Restarts wipe them. If schedules must survive deployments, crashes, or node rescheduling, persist recurrence definitions in a database or durable scheduler.

## 7. Admission control before creating tasks

Enforce limits before the scheduler accepts a task. Useful controls:
- Global maximum scheduled task count.
- Per-tenant or per-user task limits.
- Maximum active schedules per job type.
- Maximum future scheduling horizon.
- Maximum pending retries.
- Maximum payload bytes or captured state.
- Rate limits on schedule creation/updates.
- Reserved quotas for high-priority tasks.

Example quota check before persisting:

    if (!scheduleQuota.tryAcquire(tenantId)) {
        throw new ScheduleCapacityExceededException();
    }

    try {
        scheduleRepository.insert(schedule);
    } catch (RuntimeException failure) {
        scheduleQuota.release(tenantId);
        throw failure;
    }

This illustrates the pattern. In durable schedulers, quotas must update atomically or reconcile across replicas so multiple instances cannot overshoot limits together. Never rely on a local in-memory counter when multiple replicas accept schedules.

Once inserted, quota stays pinned while the schedule remains active and is released only on a single terminal transition (completion, cancellation, or expiration). In durable storage, update state and quota in the same transaction or run reconciliation to prevent quota leaks after crashes.

### 7.1. Capping the scheduling horizon

A task scheduled 20 years out still occupies metadata and possibly timer-queue nodes the entire time. Unless business rules require long horizons, reject or confirm due times past the allowed window.

Storing long-term recurrence rules in a database is fundamentally different from pinning every future occurrence in memory. Materialize only occurrences close to execution.

### 7.2. Bounding task count, bytes, and cost

Count caps alone fail when payloads vary widely. One task may hold a few hundred bytes while another pins a huge object graph or buffer.

Bound by:
- Task count.
- Estimated retained bytes.
- Tenant quotas.
- Task class/cost.
- Timer counts.
- Tasks due within the same time window.

Never store large blobs inside scheduler nodes; keep objects in durable storage and hold bounded references.

## 8. Deduplication, coalescing, and schedule replacement

Some workflows emit repeated scheduling intents. For example, each time a user edits settings, the app schedules a refresh 30 seconds out. If 100 edits spawn 100 tasks, most older tasks are obsolete.

Patterns:
- Deduplication: admit at most one task per idempotency key.
- Coalescing: merge multiple triggers into one execution.
- Debouncing: run only after a quiet period with no new triggers.
- Replacement: new schedule supersedes old schedule sharing a logical key.
- Throttling: cap executions per time window.

Example debounce:
- Each edit increments the config generation.
- Cancel the prior delayed task if still pending.
- Schedule a new task carrying the current generation.
- When the task executes, check generation; if stale, exit without side effects.

### 8.1. Never deduplicate independent operations

Two distinct payment orders must never be merged merely because they share a tenant or task type. Idempotency keys must represent a single logical business intent.

Key by aggregate/job identity and occurrence ID, never by overly broad labels.

### 8.2. Fencing tokens against stale tasks

If a cancel race allows an older task to run after a newer schedule was created, workers can check current generation/version before committing side effects. Stale tokens are rejected.

Perform the check where side effects are guarded, not merely at callback entry, because a task might stall before writing data.

## 9. Expiration and cleaning up obsolete tasks

Tasks can lose value past a deadline:
- Notifications past their delivery window.
- Cache refreshes for deleted keys.
- User-cancelled reminders.
- Retries exceeding total business lifetime.
- Jobs referencing deleted entities.

Attach `expiresAt` or deadlines and check before execution. Expired tasks transition to `EXPIRED`/`CANCELLED` per contract rather than lingering in delayed queues.

### 9.1. TTL vs. due time

`dueAt` is when the task becomes eligible to run. `expiresAt` is when the task becomes invalid. A task due at 10:00 might expire at 10:05; if a worker first frees up at 10:20, do not execute it unless business rules permit.

### 9.2. Periodic cleanup must be bounded

A sweeper can locate expired or cancelled tasks and delete them in batches:
- Index on `expiresAt` and `status`.
- Cap batch size.
- Cap runtime per sweep pass.
- Avoid full-table scans inside one long transaction.
- Emit metrics for cleaned records and errors.
- Retain audit/compliance history if required.

Never delete `RUNNING` tasks merely because their deadline passed if operations are still using resources; issue cancellation and wait for actual termination.

## 10. Retries and delayed tasks

Retries are often implemented by rescheduling after backoff. During prolonged outages, if each attempt spawns a new delayed node without terminating the prior attempt, task counts surge.

A retry policy needs:
- Maximum attempts.
- Exponential backoff.
- Jitter so tasks do not wake simultaneously.
- Maximum backoff.
- Overall deadline/TTL.
- Classification of transient vs. permanent failures.
- DLQ or manual-intervention state.
- Idempotency keys for side effects.

Example:

    delay = min(baseDelay * 2^attempt, maxDelay)
    delay = applyJitter(delay)

This is a conceptual formula; guard against exponentiation overflow and cap attempts before computing delays. Retries should advance a single next-attempt record linked to the original task rather than multiplying copies endlessly.

### 10.1. Never retry permanent errors

Bad schemas, denied permissions, or invalid payloads rarely fix themselves by waiting. Route them to failed/dead-letter storage for investigation instead of keeping delayed tasks alive indefinitely.

### 10.2. Release resources during backoff

Before scheduling a retry, close response bodies, files, sockets, buffer leases, and database transactions, and return connections to pools. Delayed tasks should retain only minimal metadata needed to reconstruct the operation.

Never sleep a thread with `Thread.sleep()` instead of using a delayed queue. Sleeping pins threads and task contexts for the entire wait.

## 11. Misfires after scheduler downtime or lag

A misfire occurs when a task's due time passes without the scheduler running it—due to process downtime, broker outages, overloaded workers, or unassigned partitions.

If a restarted scheduler blindly tries to execute every missed occurrence, a once-per-second job down for three days generates hundreds of thousands of catch-up tasks for one job.

Choose misfire policies by workload type:

| Policy | Behavior | Suitable when |
|---|---|---|
| Skip | Discard missed occurrences; wait for next scheduled time | Work needs only the latest state |
| Fire once now | Run once immediately to catch up state | Reports/refreshes that coalesce cleanly |
| Bounded catch-up | Run at most N recent missed occurrences | Partial historical replay is needed |
| Full catch-up | Run every missed occurrence | Only when every occurrence is mandatory and capacity was provisioned |

Never default to full catch-up. For coalescible jobs, a single catch-up run normally restores current state.

### 11.1. Rate-limit catch-ups

If 50,000 jobs misfire together, never dump all of them into the ready queue at once. Batch them, cap concurrency, and prioritize by business deadline. Reserve capacity for fresh tasks so catch-up backlogs do not starve live traffic.

## 12. Time, timezones, and clocks

Scheduled tasks depend on time, so distinguish:
- `Instant`/`dueAt`: an absolute point in time, typically stored in UTC.
- Local schedule: wall-clock cadence, e.g., 09:00 daily in a given timezone.
- Duration/delay: elapsed interval from now.
- Monotonic elapsed time: in-process duration measurement.

A "09:00 daily" schedule requires an explicit timezone. DST transitions create skipped or repeated local hours. Define policies for non-existent or ambiguous local times.

Use UTC wall-clock time to persist `dueAt` durably. Use monotonic clocks for elapsed times and timeouts in-process. Synchronize clocks across nodes; clock skew causes tasks to fire early, late, or be claimed out of order.

### 12.1. Never compute delays from untrusted timestamps

If producers submit timestamps from skewed clocks, `dueAt` can fall unexpectedly in the past or far future. Validate horizons and normalize against server/broker time per contract.

## 13. Durable schedulers for jobs that must survive restarts

`ScheduledThreadPoolExecutor` suits local timers inside a single process. If tasks must survive crashes, deploys, or multi-replica scaling, persist schedules durably.

A database-backed scheduler pattern:
1. Persist tasks with ID, `dueAt`, status, attempt, `expiresAt`, and payload/reference.
2. Workers poll due tasks in bounded batches.
3. Claim tasks atomically via row locks, leases, or compare-and-set.
4. Commit the short claim transaction, then execute outside the transaction.
5. Record outcomes/next attempts in a separate transaction.
6. Purge completed/expired records per retention policy.

Conceptual query example:

    SELECT task_id, due_at, payload_ref
      FROM scheduled_task
     WHERE status = 'READY'
       AND due_at <= CURRENT_TIMESTAMP
       AND expires_at > CURRENT_TIMESTAMP
     ORDER BY due_at
     LIMIT 100;

Safe claim syntax depends on the database engine. Use `SELECT ... FOR UPDATE SKIP LOCKED` or conditional updates so multiple workers never claim the same task.

### 13.1. Leases to recover from worker crashes

Upon claiming, record `leaseOwner` and `leaseUntil`. If the worker crashes, the lease expires and another worker can reclaim the task. Since stalled old workers can still run across pauses or network partitions, pair leases with fencing tokens or idempotent side effects.

Never hold a database transaction open for the entire task execution. Keep claim/transition transactions brief, execute outside transactions, and record final state afterward.

### 13.2. Outbox when schedules originate in business transactions

When an order update must create a scheduled task, write the schedule/outbox record inside the same DB transaction as the order. Workers materialize or publish the task after commit.

Never commit an order and send a separate schedule message without an outbox or reconciliation; crashing between the two loses the schedule.

## 14. Bounded polling and indexing

Durable schedulers cannot scan all tasks every second. Ensure:
- Proper indexes on `status` and `dueAt`.
- Small bounded poll batches.
- Caps on tasks claimed per poll cycle.
- Polling intervals with backoff when idle.
- Partitioning/sharding by tenant or hash at scale.
- No long-running transactions holding locks.
- Priority/deadline ordering for overdue tasks.

Continuous large-table scans merely shift bottlenecks from heap queues to database CPU and I/O. Inspect query plans, rows scanned, lock waits, and poll latency.

### 14.1. Capping prefetch

If a worker claims 10,000 tasks and buffers them locally before processing, even a durable queue accumulates in-flight tasks inside worker memory. Size prefetch/batch limits to worker concurrency and processing duration.

Never claim more tasks than workers can safely start within the lease window.

## 15. Concurrency and resource limits when tasks fire

Capping scheduled task counts is insufficient; when many tasks share a due time, they can wake up together and saturate CPU, heap, databases, HTTP connection pools, or sockets.

Enforce:
- Global concurrent execution caps.
- Per-tenant/per-job concurrency caps.
- Per-dependency semaphores.
- Bounded executor queues.
- Maximum execution times/deadlines.
- Side-effect rate limits.
- Reserved capacity for critical tasks.

A scheduler can store millions of durable schedules on disk while materializing/dispatching only small batches at a time. Durable storage capacity and execution concurrency are separate budgets.

### 15.1. Avoiding thundering herds

When many tasks share one `dueAt`, they create spikes. Use bounded jitter, staggered dispatch, partitioned batches, or token buckets. Never add jitter if business rules mandate exact execution times; instead cap concurrency and prioritize by deadline.

### 15.2. Keep timer threads decoupled from long work

Timer threads should do minimal work: mark tasks due or enqueue them. Never run blocking HTTP calls, DB queries, or CPU-heavy work on a timer thread, because one slow task delays all subsequent timers.

Hand off execution to a bounded worker executor with explicit queues and rejection policies.

## 16. Cancellation, rescheduling, and race conditions

A task can be cancelled right as a worker begins running it. Cancellation requires atomic state transitions or generation tokens.

Scenarios:
- Cancel while `SCHEDULED`: unlink from timer queue and mark `CANCELLED`.
- Cancel while `READY`: block worker claims if unstarted.
- Cancel while `RUNNING`: issue cancellation signal; worker stops safely.
- Reschedule: increment generation and set new `dueAt`.
- Completion racing cancel: only one transition wins terminal state per state machine.

Never delete a queue node and assume no worker is executing it. A worker may have dequeued it moments before removal.

### 16.1. Generation tokens

Every schedule/reschedule increments a version. Tasks carry their creation version; before applying side effects, workers verify the version is still current. Stale tasks cannot overwrite newer schedules.

For DB side effects, include the version predicate in updates. For external APIs, use idempotency/fencing keys when supported.

### 16.2. Cancellation must clean up

Once the task actually stops:
- Close files/sockets/response bodies.
- Return buffer leases.
- Cancel subscriptions or child tasks.
- Release semaphore permits.
- Delete unpublished temp files.
- Record terminal state.
- Drop references to large payloads.

Never release resources from a cancel callback while a worker is still using them.

## 17. Retention and metadata cleanup

Even completed and cancelled tasks accumulate in databases or scheduler stores. Define retention:
- How long completed task metadata stays.
- How long cancelled/expired audit records stay.
- How many retry attempts are kept in history.
- When referenced payloads are deleted.
- How long DLQs retain items and who triages them.
- Whether recurring schedules are still active or deleted.

Sweep in bounded batches and use time-based partitions where helpful. Avoid deleting metadata still referenced by active workers or reconciliation jobs.

Never delete unfinished tasks just to shrink depth. Any drop requires business policy, auditing, and outcome reporting.

## 18. Capacity planning and memory estimation

A simple estimate for in-memory schedulers:

    retained memory ≈ pending task count × average retained bytes per task

If 2 million tasks retain an average of 1.5 KiB across object graphs and metadata, that alone takes roughly 3 GB before queue-node overhead, object headers, allocator overhead, and extra references.

In durable schedulers, local memory tracks batch/prefetch sizes and execution concurrency, while disk/databases retain schedule metadata. Both require explicit budgets.

Measure:
- Scheduled task counts by horizon.
- Due/ready backlog.
- Cancelled-but-retained task counts.
- Average/p95 retained bytes.
- Poll batch sizes and prefetch.
- Running task concurrency.
- Retry and misfire backlogs.
- Heap, RSS, direct memory, and database storage.

### 18.1. Projecting task growth

If producers schedule 5,000 tasks/second while the scheduler completes/cancels/cleans up 4,000/second, pending counts climb by roughly 1,000/second—adding 600,000 tasks in 10 minutes.

Do not track only total tasks; break down by tenant, schedule type, due-time horizon, and state to spot runaway producers.

## 19. Metrics and alerting

Minimum dashboard panels:

**Volume**
- Scheduled/delayed count.
- Ready/due count.
- Running/in-flight count.
- Retry-wait count.
- Cancelled-but-retained count.
- Retained expired/completed count.
- Active schedules and materialized occurrences.

**Time**
- Oldest due task age.
- Due lag: current time minus `dueAt` of unstarted tasks.
- Schedule-to-start latency.
- Processing duration.
- Cancel-to-cleanup duration.
- Misfire age and catch-up duration.

**Flow**
- Schedule accepted/rejected rates.
- Due/start/completion rates.
- Cancel/reschedule rates.
- Retry and DLQ rates.
- Cleanup/eviction rates.
- Net pending growth.

**Capacity**
- Scheduler queue size.
- Timer thread utilization.
- Active/idle workers.
- Executor queue depth/rejections.
- Heap/RSS/direct memory.
- Durable store size, poll query latency, and rows scanned.
- Per-tenant quota utilization.

Base alerts on SLOs and trends:
- Continuously climbing pending counts.
- Due lag or oldest due age crossing deadlines.
- Rising schedule admission rejections.
- Abnormal growth in retained cancelled tasks.
- Misfire backlogs failing to drain.
- Spiking retry rates.
- Blocked scheduler timer threads.
- Saturated worker concurrency or dependency pools.

## 20. Common pitfalls

1. Scheduling a brand-new task on each update without cancelling/replacing the prior schedule.
2. Materializing all future occurrences of recurring schedules.
3. Using unbounded schedulers without admission control.
4. Adding threads to cure queue growth without checking dependency capacity.
5. Cancelling `Future`s without enabling remove-on-cancel or purging.
6. Assuming `cancel` always stops running tasks.
7. Scheduling infinite retries with no TTL or attempt caps.
8. Missing misfire policies after downtime.
9. Catching up every missed occurrence and causing a thundering herd.
10. Failing to deduplicate/coalesce duplicate triggers.
11. Missing generation tokens for reschedule races.
12. Capturing large payloads inside delayed `Runnable`s.
13. Running blocking work on timer threads.
14. Claiming too many tasks into local prefetch.
15. Holding database transactions open for entire task runs.
16. Missing leases/fencing for durable workers.
17. Failing to sweep completed, cancelled, and expired metadata.
18. Tracking only queue depth while ignoring due lag and oldest age.

## 21. Testing scheduled tasks and delayed queues

Tests should cover:
- Scheduling faster than execution speed to verify admission limits work.
- Long-term recurring schedules materializing only within the configured horizon.
- Rescheduling the same logical key leaving only one active schedule.
- Cancelling long-delay tasks and verifying queue nodes are removed/purged per policy.
- Cancellation racing worker start.
- Cancelling running tasks and verifying resources clean up only after operations stop.
- Transient retries respecting max attempts, backoff, and jitter.
- Permanent failures routing to DLQs.
- Process restarts recovering durable schedules.
- Misfire skip/fire-once/bounded-catch-up honoring configured policies.
- Clock skew, timezones, and DST boundaries.
- Broker/database outages and outbox recovery.
- Full queues/poll batches, worker rejections, and backpressure.
- Large task payloads measuring retained heap.
- Tenant quotas and fairness.
- Shutdown with remaining delayed, ready, and running tasks.

Use fake clocks or clock abstractions for time-based tests; avoid long `Thread.sleep` calls that make suites slow and flaky. Use latches/barriers to orchestrate cancel/start/completion races.

Fault injection should simulate process restarts with pending delayed tasks, broker/DB outages, worker crashes after claiming, cancellations right at start, and post-downtime misfire bursts. Verify durable tasks recover per policy, expired leases reclaim cleanly, stale tasks get fenced, and backlogs drain within provisioned capacity.

## 22. Runbook when scheduled tasks accumulate

When pending tasks grow abnormally:

1. Separate future scheduled, ready/due, running, retry, cancelled, and expired counts.
2. Inspect counts by tenant, job type, and due-time horizon.
3. Compare schedule acceptance rates against completion/cancel/cleanup rates.
4. Check oldest due age and due lag.
5. Check whether cancelled tasks remain pinned in queues.
6. Check whether recurring jobs materialized too many occurrences.
7. Check for retry loops, misfire catch-ups, and duplicate reschedules.
8. Inspect timer threads, worker executors, and dependency pools.
9. Measure retained bytes, heap/RSS, and payload captures.
10. Enforce admission control, quotas, or coalescing.
11. Throttle catch-ups and retries; never arbitrarily delete mandatory tasks.
12. Sweep cancelled/expired/completed records in batches per retention.
13. Monitor pending growth, due lag, and resource usage until stable.

Never raise queue limits or wipe delayed tasks just to make dashboards drop. Before dropping or rescheduling, confirm what business intent each task represents and whether side effects already ran.

## 23. Design and operational checklist

Before deploying a scheduler to production, confirm:
- Recurrence rules are stored separately; future occurrences are not materialized infinitely.
- Every schedule has stable IDs, occurrence IDs, and generations.
- Limits cap task count, bytes, tenant quotas, and future horizons.
- Deduplication, coalescing, or replacement is applied where business rules allow.
- Cancellation policies promptly unlink pending tasks from memory queues.
- Running cancellations do not free resources before completion.
- Retries enforce max attempts, backoff, jitter, deadlines, and DLQs.
- Misfire policies specify skip, fire-once, or bounded catch-up per task type.
- Clock, timezone, and DST policies are explicit.
- Durable schedules persist safely and claim via leases/fencing.
- Poll batches, prefetch, and execution concurrency are all bounded.
- Timer threads never execute blocking work.
- Completed/cancelled/expired metadata has retention and batch cleanup.
- Metrics cover scheduled counts, due lag, oldest age, cancel retention, retries, misfires, and memory.
- Tests cover restarts, cancellation races, outages, catch-ups, overload, and resource cleanup.

Scheduled tasks do not stop accumulating merely by adding timer threads. You must bound accepted schedules, materialized occurrences, cancel/expire/retry lifecycles, and worker dispatch rates. Store recurrence rules instead of all future runs, enforce quotas and horizons, evict cancelled tasks, cap misfires/retries, and measure due lag alongside pending growth. For schedules needing restart durability, use a durable scheduler with bounded batches, leases, and concurrency caps to protect heap, databases, and downstream dependencies.
