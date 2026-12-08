# Scheduling

During the execution of a Domain-Specific Language (DSL), **scheduling** is the mechanism that decides which work executes, at what time, in what order, and using which resources. A DSL may describe workflows, business processes, background tasks, data pipelines, trading strategies, or rules that must run over time. The runtime needs a scheduler to turn those descriptions into orchestratable and trackable activity.

For example, an order operations DSL might declare:

~~~text
workflow xu_ly_don_hang {
    step xac_nhan
    step tru_ton_kho after xac_nhan
    step dong_goi after tru_ton_kho
    step giao_hang after dong_goi
}
~~~

The steps have dependency relationships: inventory deduction can start only after confirmation succeeds; packing waits on inventory deduction; shipping waits on packing. The scheduler determines when each step becomes eligible to run, places it into a queue, dispatches it to a worker, and updates state when the work completes.

Scheduling can also be time-based or event-based:

~~~text
schedule dong_bo_ton_kho {
    every 15 minutes
    run workflow dong_bo_ton_kho
}

schedule gui_bao_cao {
    at 08:00 every weekday in Asia/Ho_Chi_Minh
    run task tao_bao_cao_ngay
}
~~~

The syntax above only illustrates how a DSL can express schedules. An actual language must clearly specify timezones, start times, handling of missed runs, concurrency limits, retries, and behavior when a task overruns into the next period.

## 1. What is Scheduling in a DSL Runtime?

A scheduler is the runtime component responsible for selecting and coordinating units of work according to declared conditions. A unit of work may be a task, job, workflow, rule set, pipeline stage, or a runtime-managed function invocation.

Scheduling answers four fundamental questions:

- **When:** Is work triggered by time, event, manual request, or dependency completion?
- **Which work:** Among pending tasks, which task is eligible and selected first?
- **Where to run:** Which worker or resource is capable of executing the work?
- **What next:** Upon success, failure, timeout, or cancellation, how does the scheduler update state and decide the next piece of work?

The scheduler usually does not execute business logic directly. It manages lifecycles and hands work off to executors or workers. The executor runs the DSL-described logic; the scheduler observes the result and continues orchestrating.

### 1.1. Distinguishing Schedule, Trigger, Job, and Task

These concepts are related yet have distinct roles:

| Concept | Meaning |
|---|---|
| Schedule | Rule defining the time or condition under which work is activated |
| Trigger | Specific event making work eligible to run |
| Job | A single execution run with its own identity and state |
| Task | Unit of work being executed |
| Workflow | Set of tasks with ordering, conditional, or dependency relationships |
| Scheduler | Component selecting and coordinating work |
| Executor | Component performing the body of work |
| Worker | Process or thread receiving and running jobs |
| Queue | Place holding work waiting to be dispatched |

One schedule can trigger many jobs over time. Each job can consist of multiple tasks. A task can be executed by a worker in an executor pool.

### 1.2. Scheduling Is Not Synonymous with Multithreading

Scheduling decides which work is chosen and when it is dispatched. Multithreading or concurrency is how multiple pieces of work progress simultaneously. A scheduler can operate on a single thread while coordinating many workers; conversely, a multithreaded program does not necessarily have business scheduling.

### 1.3. Scheduling Is Not Synonymous with a Timer

A timer emits a signal when a point in time is reached. The scheduler uses that signal alongside dependencies, priority, quotas, state, and resource availability to decide whether to actually run work. A timer is a trigger source; a scheduler is a broader coordination mechanism.

## 2. Work Triggering Models

A DSL can support multiple trigger types. A schedule can use a single trigger or combine multiple conditions.

### 2.1. Time-Based Triggers

Time-based scheduling runs at a specific instant or periodically:

~~~text
schedule tao_bao_cao {
    at 08:00 every day
    run task tao_bao_cao
}
~~~

Common forms include:

- Once at a specified timestamp.
- Repeating after every fixed interval.
- Daily, weekly, monthly, or yearly calendars.
- Calendar expressions such as cron.
- Start and end times of an effective window.

### 2.2. Event-Based Triggers

Event-based scheduling runs when the runtime receives an event:

~~~text
schedule xu_ly_don_moi {
    on event DonHangCreated
    run workflow xu_ly_don_hang
}
~~~

Events can come from message brokers, APIs, user actions, data changes, or outcomes of other tasks. The scheduler must specify how duplicate events, event ordering, and late-arriving events are handled.

### 2.3. Dependency-Based Triggers

A task can become eligible to run when its dependent tasks complete:

~~~text
task tao_hoa_don after xac_nhan_thanh_toan
~~~

The scheduler tracks dependency states. A task is enqueued only when its dependency conditions are met, such as all parent tasks succeeding or at least one branch satisfying a condition.

### 2.4. Manual Triggers

Users or external systems can request running a job:

~~~text
command chay_lai_bao_cao {
    invoke task tao_bao_cao
}
~~~

Manual triggers usually require checks on permissions, parameters, rate limits, and concurrent execution policy alongside automated schedules.

### 2.5. Conditional Triggers

A schedule can evaluate a condition before creating a job:

~~~text
schedule dong_bo_khi_co_du_lieu {
    every 5 minutes
    when queue.pending_count > 0
    run task dong_bo_du_lieu
}
~~~

Conditions should be evaluated with explicit semantics: at trigger time, before enqueuing, or right before the worker starts. If the condition changes between steps, results can differ.

### 2.6. Combining Triggers

A schedule can run on both time and events, but how they combine—OR vs. AND—must be specified. For example, "every hour or when an event arrives" differs from "only during business hours when an event arrives". DSL syntax must make the combination operator explicit to avoid unintended activations.

## 3. Time Models and Schedule Expressions

Time is a major source of scheduling bugs. The DSL must specify units, timezones, calendars, absolute instants, and durations.

### 3.1. Instant and Duration

An **instant** represents a point on the timeline; a **duration** represents the time span between two points. The two concepts are not interchangeable.

Example:

~~~text
start_at = 2026-11-16T08:00:00+07:00
timeout = 30 minutes
~~~

The first value is a timestamp with an offset; the second is a time interval.

### 3.2. Timezones

A schedule "08:00 every day" needs a timezone to determine the actual instant. If undeclared, the runtime might use the server timezone and behave differently between development and production.

IANA Zone IDs with historical rules, such as `Asia/Ho_Chi_Minh`, should be used rather than fixed offsets when schedules must follow local wall-clock time.

### 3.3. Daylight Saving Time and Nonexistent Instants

In some timezones, clocks shift for daylight saving time. During transitions, a local wall-clock time may be skipped or occur twice. The scheduler must specify:

- For nonexistent times: skip the run, shift to the next valid time, or report an error.
- For ambiguous times occurring twice: run once or twice.
- When the timezone database updates: by what rule future schedules are recalculated.

One must never assume every timezone has days lasting exactly 24 hours.

### 3.4. Fixed Intervals vs. Wall-Clock Schedules

"Every 24 hours" can mean running 24 hours after the previous run, whereas "every day at 08:00" follows local wall-clock time. The two schedules can drift apart across timezone changes or daylight saving transitions.

~~~text
every 24 hours
~~~

typically represents a duration period; whereas:

~~~text
at 08:00 every day in Asia/Ho_Chi_Minh
~~~

represents a local wall-clock schedule.

### 3.5. Cron Expressions

Cron is a way to express recurring schedules via time fields. Cron syntax is not completely uniform across systems: field counts, second support, weekday numbering, and end-of-month handling can differ.

Illustrative five-field example:

~~~text
0 8 * * 1-5
~~~

This can be interpreted as 08:00 Monday through Friday in the corresponding dialect. The DSL should publish its dialect and provide a way to preview upcoming fire times so users can verify them.

### 3.6. End-of-Month and Special Calendars

A schedule for "day 31 of every month" is undefined in shorter months. The runtime must define whether to skip that month, run on the last day of the month, or apply another rule. Similarly, holidays, business days, and fiscal calendars require explicitly configured calendars.

## 4. Jobs and Execution Lifecycle

A schedule produces runs. Each run should have a unique job ID for tracking, retrying, cancelling, and tracing.

### 4.1. Job Instance

A job instance contains information about a single run:

- Unique ID.
- Source schedule or workflow.
- Scheduled and actual trigger timestamps.
- Input parameters or event payload.
- DSL/model version used.
- Current status.
- Attempt number and retry history.
- Worker that claimed the job.
- Start time, end time, and result.

### 4.2. Common States

A state machine may include:

~~~text
SCHEDULED -> QUEUED -> RUNNING -> SUCCEEDED
                            |-> FAILED
                            |-> TIMED_OUT
                            |-> CANCELLED

FAILED -> RETRY_WAIT -> QUEUED
~~~

This is a conceptual model. A system may also have states like `PAUSED`, `SKIPPED`, `BLOCKED`, `EXPIRED`, or `UNKNOWN`.

### 4.3. SCHEDULED and QUEUED

`SCHEDULED` means the run time has been determined but has not arrived or triggered yet. `QUEUED` means the job is eligible and waiting for a worker.

### 4.4. RUNNING and Terminal States

`RUNNING` indicates a worker has claimed the job and started processing. `SUCCEEDED`, `FAILED`, `TIMED_OUT`, and `CANCELLED` are typically terminal states. A terminal job should not revert to `RUNNING` on its own; retries create a new attempt or transition through a retry-wait state per the published model.

### 4.5. Jobs and Attempts

A job represents a business request; an attempt represents one execution try. Retries should retain the job identity so users can track one piece of work end-to-end, while assigning a separate attempt ID to distinguish logs, errors, and runtimes per try.

## 5. Scheduling Workflows via Dependency Graphs

Workflows are often represented as directed graphs. An edge `A -> B` means `B` depends on `A`.

~~~text
workflow don_hang {
    task xac_nhan
    task kiem_tra_ton_kho
    task tru_ton_kho after kiem_tra_ton_kho
    task tao_hoa_don after xac_nhan, tru_ton_kho
    task giao_hang after tao_hoa_don
}
~~~

### 5.1. DAG

If dependencies have no cycles, the graph is a Directed Acyclic Graph (DAG). The scheduler can run independent nodes in parallel and wait only on dependent nodes.

~~~mermaid
flowchart TD
    A[Confirm] --> D[Create invoice]
    B[Check inventory] --> C[Deduct inventory]
    C --> D
    D --> E[Ship]
~~~

### 5.2. Ready to Run

A task is considered ready when:

- All required dependencies have completed per their conditions.
- The task's activation condition is true.
- The job has not been cancelled or expired.
- Appropriate quotas and resources are available.

Ready does not mean the task will run immediately. It still must wait for the scheduler to pick it and a capable worker to accept it.

### 5.3. Topological Order

Topological ordering is a linear order satisfying all dependency relationships of a DAG. The scheduler can use Kahn's algorithm or DFS to determine a valid order. If the graph has a cycle, no topological order exists and the workflow must be rejected or handled via separately defined loop semantics.

### 5.4. Parallelization

Two tasks with no dependency relationship can run in parallel if they do not contend for shared resources or state. Graph independence alone is insufficient to guarantee safety; side effects and data dependencies must be considered.

### 5.5. Join and Completion Conditions

A task can wait for all parent branches (`all`) or just one successful branch (`any`). For failed branches, the workflow must specify whether to continue, skip, run compensation, or fail completely.

~~~text
task gui_thong_bao after all(thanh_toan, cap_nhat_kho)
~~~

### 5.6. Cycles and Loops

Workflow DAGs forbid dependency cycles. If the domain requires repetition, it should be expressed using explicit loops, retries, or state machines rather than creating infinite dependency cycles.

## 6. Queues and Work Distribution

Queues decouple deciding that a job is eligible from a worker actually claiming the job.

### 6.1. Ready Queue

When a trigger fires or dependencies complete, the job is placed in the ready queue. The scheduler pulls jobs from the queue according to a selection policy.

### 6.2. Queues by Workload Kind

Queues can be separated by task type, tenant, priority level, or required resources. This helps bound load and keeps one group of jobs from monopolizing all workers.

### 6.3. Bounded Queues

If a queue is unbounded, an event source faster than processing speed can cause memory to grow endlessly. Bounded queues need an overflow policy: backpressure, rejection, durable spilling, coalescing events, or dropping events according to rules.

### 6.4. Backpressure

Backpressure signals upstream producers to slow down when consumers fall behind. The DSL or runtime can limit trigger rates, pending job counts, or accepted event counts.

### 6.5. Persistent Queues

A persistent queue retains jobs across runtime restarts. It requires state recording, leases, retries, and recovery for in-flight jobs. An in-memory queue is simpler but can lose work when the process stops.

## 7. Priority and Work Selection Policies

When multiple jobs are ready simultaneously, the scheduler needs a policy to choose the next job.

### 7.1. FIFO

First In, First Out picks the job that arrived earliest. It is intuitive and fits workloads where jobs have comparable importance. FIFO does not account for deadlines or execution costs.

### 7.2. Priority Scheduling

Each job has a priority. The scheduler picks higher-priority jobs first:

~~~text
task cap_nhat_so_du {
    priority = 100
}

task tao_bao_cao {
    priority = 20
}
~~~

The DSL must define value direction: whether larger numbers mean higher priority or vice versa; default values; priority ranges; and how jobs at the same level are ordered.

### 7.3. Starvation

If low-priority jobs are continually overtaken by high-priority jobs, they may never run. This is starvation. The scheduler can use aging, boosting priority over wait time, or reserving minimum quotas for each group.

### 7.4. Round Robin

Round robin distributes opportunities cyclically across queues or job groups. It is useful for fairness across tenants or task types, though it does not necessarily optimize deadlines.

### 7.5. Weighted Fair Scheduling

Weighted fair scheduling allocates capacity by weight. Tenants with higher weights receive a larger share of worker time, while other tenants still receive a portion of resources.

### 7.6. Earliest Deadline First

Earliest Deadline First (EDF) prioritizes the job with the nearest deadline. It suits deadline-driven workloads, though it requires runtime estimates and a policy when not all deadlines can be met.

### 7.7. Aging and Fairness

Aging increases a job's priority based on wait duration to reduce starvation. Fairness must be measured against concrete goals: job count, CPU time, worker time, or specialized resources.

### 7.8. Tie-Breaking

When multiple jobs share the same priority or deadline, a stable secondary rule is needed, such as enqueue timestamp followed by job ID. Deterministic ordering simplifies debugging and testing.

## 8. Concurrency and Simultaneous Execution Limits

Concurrency defines how many jobs or tasks are allowed to run simultaneously.

### 8.1. Global Concurrency Limit

The runtime can cap total running jobs to protect CPU, memory, or dependent services.

~~~text
scheduler {
    max_running_jobs = 32
}
~~~

### 8.2. Per-Schedule Limit

A schedule can limit simultaneous runs:

~~~text
schedule dong_bo_kho {
    every 5 minutes
    max_concurrent = 1
    run task dong_bo_kho
}
~~~

If the previous run has not finished when a new trigger arrives, the runtime must define whether to skip, queue, replace, or run concurrently.

### 8.3. Per-Key Concurrency

Parallel execution can be allowed across different orders while preventing two jobs for the same order from running concurrently:

~~~text
task cap_nhat_don_hang {
    concurrency_key = don_hang.id
    max_concurrent_per_key = 1
}
~~~

The concurrency key must be computed deterministically and have a clear scope. If the key is null or undefined, the runtime needs a default policy.

### 8.4. Per-Tenant Limits

In multi-tenant systems, per-tenant quotas keep a heavy-load tenant from consuming all workers. Quotas can be measured by job count, CPU time, request rate, or resource units.

### 8.5. Resource Semaphores

A task may require an exclusive or bounded resource, such as a device connection or at most three processing sessions. Semaphores limit how many tasks concurrently use the resource.

### 8.6. Concurrency Does Not Guarantee Completion Order

Two tasks launched in order `A` then `B` may complete in order `B` then `A`. If completion order matters to business logic, explicit dependencies, locks, or serialization mechanisms are needed.

## 9. Resources and Worker Capabilities

The scheduler must know what work requires and which workers can fulfill it.

### 9.1. Resource Requirements

Tasks can declare resource requirements:

~~~text
task xu_ly_anh {
    requires cpu = 2
    requires memory = 1 GiB
    requires capability = image-processing
}
~~~

The scheduler should assign jobs only to workers meeting the requirements and quotas.

### 9.2. Worker Capabilities

Workers can register capabilities such as `database`, `gpu`, `java-compiler`, or `region-vn`. Capabilities prevent the scheduler from sending jobs to workers lacking required libraries, hardware, or permissions.

### 9.3. Affinity and Anti-Affinity

Affinity prefers running related tasks on the same worker or data locality to reduce data transfer. Anti-affinity requires replicas to run separately to reduce correlated failure risk.

### 9.4. Resource Reservation

The scheduler can reserve resources before dispatching a job. Reservations must be released when the job finishes, times out, or is cancelled. If a worker dies, leases or timeouts help reclaim abandoned reservations.

### 9.5. Estimates vs. Hard Limits

Resource declarations are either contracts or estimates. The runtime must decide what happens when a task exceeds limits: throttling, killing the job, raising the limit, or logging a violation.

## 10. Deadlines, Timeouts, and Wait Times

Deadlines and timeouts both relate to time, yet express different conditions.

### 10.1. Deadlines

A deadline is the latest point in time by which work must finish:

~~~text
task gui_xac_nhan {
    deadline = triggered_at + 2 minutes
}
~~~

A job can be rejected if it cannot start in time, or marked late if it finishes past its deadline. It must be specified whether the scheduler checks deadlines at enqueue, dispatch, or completion.

### 10.2. Execution Timeouts

An execution timeout limits how long a task may run after starting:

~~~text
task dong_bo {
    timeout = 10 minutes
}
~~~

When the timeout expires, the runtime can send a cancellation signal, interrupt the process, or mark it timed out. Not every task can stop instantaneously; handling of in-progress side effects must be specified.

### 10.3. Queue Timeouts

A queue timeout limits how long a job may wait before a worker claims it. It differs from an execution timeout: a job might expire before ever starting.

### 10.4. Start Deadlines vs. Completion Deadlines

A start deadline requires a job to start before a timestamp; a completion deadline requires finishing before that timestamp. The DSL should use explicit field names rather than an ambiguous single `deadline` field if both are supported.

### 10.5. Deadline Propagation

A workflow can pass remaining deadline budget down to child tasks. If the parent task has only 20 seconds remaining, a child task should not independently get a 5-minute timeout unless the specification allows exceeding the total deadline.

## 11. Retries and Backoff

Retry is the policy of re-attempting work after a transient failure. The scheduler must decide when to create a new attempt and how to avoid infinite retries.

### 11.1. Retry Count

~~~text
task goi_dich_vu {
    retries = 3
}
~~~

It must be clarified whether `retries = 3` means three attempts total or one initial attempt plus three retries.

### 11.2. Fixed Delay

After each failure, wait a fixed interval:

~~~text
retry {
    max_attempts = 4
    delay = 10 seconds
}
~~~

### 11.3. Exponential Backoff

Exponential backoff increases wait duration after each failure, typically by the formula:

~~~text
delay(n) = min(max_delay, base_delay * 2^(n - 1))
~~~

Random jitter can be added so multiple clients do not retry simultaneously after an outage.

### 11.4. Retrying by Error Kind

Transient network errors can be retried; data-type or permission errors typically cannot be fixed by retrying immediately. The DSL can classify retryable and non-retryable errors or allow predicates to decide.

### 11.5. Idempotency

Retries can cause the same operation to run multiple times. Tasks with side effects should support idempotency keys, check state before writing, or use appropriate transactions. A failed run must never be assumed to have produced zero side effects.

### 11.6. Retry Budgets

A retry budget caps total attempts or total time spent retrying within a window. It prevents outages in dependent services from generating amplified load while the system is degraded.

### 11.7. Dead-Letter Queues

Jobs exceeding retry policies can be routed to a dead-letter queue for investigation or manual handling. Inputs, last error, attempt history, and trigger source should be stored according to data security policies.

## 12. Misfires and Missed Runs

A misfire occurs when a scheduled run comes due yet the scheduler cannot execute it on time—for example because the runtime stopped, the queue was full, or no workers were available.

### 12.1. Common Policies

Upon recovery or restart, the scheduler can:

- **Skip:** ignore missed runs.
- **Fire once now:** run once immediately to make up for missed runs.
- **Catch up all:** sequentially run every missed period.
- **Coalesce:** merge multiple missed runs into a single job.
- **Expire:** drop the job if past its allowable grace period.

### 12.2. Choosing Policies by Business Need

Synchronizing current state might only need running once after restart; calculating periodic interest might require catching up every period; sending periodic alerts might skip overdue runs. Policies should not be applied uniformly without thought.

### 12.3. Catch-Up and Load Spikes

If a scheduler stops for hours and generates thousands of catch-up jobs upon startup, the queue can be overwhelmed. Catch-up bounds, emission rate limits, and priority relative to fresh work are needed.

### 12.4. Persisting the Last Scheduled Run

A durable scheduler should store schedule state or a time cursor to know which occurrences were already processed. Otherwise, restarts can create duplicate or skipped runs.

## 13. Cancellation, Pause, and Rescheduling

Schedules and jobs can be controlled after creation.

### 13.1. Pausing a Schedule

Pausing stops a schedule from creating new jobs without necessarily stopping running jobs. The DSL or administrative API should distinguish pausing triggers from cancelling active jobs.

### 13.2. Resuming a Schedule

When resuming, the runtime must define whether missed runs are caught up or follow a misfire policy. This behavior should be published clearly.

### 13.3. Cancelling a Job

Cancellation requests a job to stop. For running tasks, cancellation is typically cooperative: the executor receives a signal and gets a chance to clean up. If a task does not support cancellation, the runtime needs timeouts or process isolation.

### 13.4. Rescheduling

Rescheduling changes future execution times or rules. It must be defined whether this affects already-enqueued jobs or only subsequent triggers.

### 13.5. Graceful Shutdown

When the runtime stops, the scheduler can stop accepting new triggers, wait for running jobs during a grace period, persist state, and transition unfinished jobs into a recoverable state.

## 14. Distributed Scheduling

In systems with multiple runtime instances, multiple nodes can observe the same schedule. Without coordination, a single trigger can spawn duplicate jobs.

### 14.1. Single Leader

One node is elected leader to evaluate triggers and enqueue jobs. Other nodes act as workers. Leader election and handling of leader disconnects are required.

### 14.2. Distributed Locks

Distributed locks can prevent multiple nodes from processing the same schedule simultaneously. Locks require leases or expirations so they are not held forever if a node dies.

### 14.3. Leases

A lease is time-bounded ownership. A worker receives a job alongside a lease; if it fails to renew or finish before expiry, the job can be reassigned. This improves recoverability while introducing the possibility that an old worker is still running after its lease expired.

### 14.4. Fencing Tokens

A fencing token is a monotonically increasing generation number attached to a lease. Target resources can reject operations from workers presenting stale tokens, preventing an owner that lost its lease from continuing to write data.

### 14.5. At-Least-Once vs. At-Most-Once

At-least-once delivery may redeliver a job when uncertain whether a worker completed it; a job may be processed multiple times. At-most-once avoids duplicate delivery but can drop jobs if failures occur at an unfortunate moment.

Exactly-once execution is generally hard to guarantee for arbitrary side effects. In practice, systems combine at-least-once delivery with idempotency, transactions, and deduplication to achieve equivalent single-execution business effects.

### 14.6. Clocks and Distributed Time

Nodes can experience clock skew. Time-based schedules require reliable clock sources, time synchronization, and timestamp handling rules. A worker's local clock should not be the sole source of truth for global ordering.

### 14.7. Scheduler High Availability

High availability requires durable storage of schedule/job state, node failure detection, lease recovery, and preventing duplicate triggers. Leader failover must have explicit rules so runs are neither dropped nor duplicated.

## 15. Concurrency, Ordering, and Determinism

When multiple tasks run concurrently, completion order can vary across executions. This affects workflow determinism.

### 15.1. Deterministic Scheduling

A deterministic scheduler picks the same next piece of work given identical state and inputs according to rules. Determinism aids testing and bug reproduction, though it can be disrupted by wall-clock time, event arrival, or worker state.

### 15.2. Deterministic Execution

Even with stable job selection order, tasks can still produce differing results due to external data, randomness, clocks, or side effects. Deterministic scheduling does not by itself guarantee deterministic execution.

### 15.3. Ordering Guarantees

The DSL must state the scope of ordering guarantees: per schedule, per key, per workflow, per tenant, or system-wide. Users should not infer global ordering from declaration order if the scheduler runs tasks in parallel.

### 15.4. Serial Execution

If tasks mutate the same state, sequential execution by key or within a critical section may be required. Serial execution reduces race conditions at the expense of throughput.

### 15.5. Event Ordering

Event brokers may guarantee ordering within a partition or key, though not necessarily system-wide. The scheduler must preserve ordering contracts matching the DSL's event model.

### 15.6. Reproducibility

To reproduce a run, the runtime must record schedule version, inputs, event IDs, task order, trigger timestamps, policies, and runtime version. A log line saying only "job failed" is insufficient to reconstruct the scenario.

## 16. Conditions, Dependencies, and Failure Outcomes

A real-world workflow must specify how the next task depends on prior outcomes.

### 16.1. Run After Success

This is the most common dependency relation. A child task runs only if all parent tasks succeed.

### 16.2. Run After Completion Regardless of Outcome

A cleanup task may need to run after a parent task ends whether it succeeded or failed:

~~~text
task don_dep after completion(task_xu_ly)
~~~

### 16.3. Outcome-Based Branching

A workflow can branch based on outcome:

~~~text
if payment.succeeded:
    run task xuat_kho
else:
    run task huy_don
~~~

### 16.4. Compensation

If a multi-step workflow produces side effects and fails at a later step, compensation can execute reverse actions such as refunding money or restoring inventory. Compensation is not automatic database rollback; it is explicitly specified business logic.

### 16.5. Sagas

A saga structures a distributed process into multiple steps with corresponding compensating actions. The scheduler orchestrates subsequent steps and compensation on failure. Each step requires idempotency and durable state.

### 16.6. Fail-Fast vs. Continue-on-Error

A workflow may halt immediately when a task fails or let independent branches continue. The DSL must define the scope explicitly: does one failed task cancel the entire workflow or only block its downstream dependents?

## 17. Event-Based Scheduling and Event-Driven Workflows

Event-driven DSLs react to events rather than running solely on clocks.

### 17.1. Event Subscriptions

A schedule can subscribe to an event type with a filter predicate:

~~~text
schedule don_hang_gia_tri_cao {
    on event DonHangCreated
    where event.total >= 10000000 VND
    run workflow xu_ly_uu_tien
}
~~~

### 17.2. Event Time vs. Processing Time

Event time is when the event actually occurred according to the data source; processing time is when the runtime received and processed it. Events can arrive late or out of order, so the DSL must select which time basis governs windows and deadlines.

### 17.3. Debounce

Debounce merges events arriving closely together and runs only after a quiet period ends. It is useful for tasks updating state after bursts of consecutive changes.

### 17.4. Throttle

Throttle caps trigger frequency within an interval. For example, allowing at most 10 notifications per minute.

### 17.5. Coalescing

Coalescing merges multiple triggers into a single run, optionally carrying the event list or latest state. It must be specified which data is kept and whether event details may be dropped.

### 17.6. Deduplication

Event IDs or idempotency keys help identify already-processed events. Deduplication needs explicit retention periods and uniqueness scopes.

### 17.7. Windowing

Some stream-processing DSLs require time windows: tumbling, sliding, or session windows. The scheduler or stream processor determines when windows close and when results emit.

## 18. Periodic Scheduling and Handling Overlapping Runs

Periodic schedules can emit a new trigger while the previous run is still active.

### 18.1. Skip

If the prior job has not finished, drop the new trigger. Suitable when only the latest result is needed and catching up every period is unnecessary.

### 18.2. Queue

Hold the new trigger in a queue to run later. Requires backlog limits and ordering rules.

### 18.3. Replace or Coalesce

Cancel or replace the old job with the new one, or merge multiple waiting triggers into one job. This fits snapshot recomputation tasks, though it may not suit per-event transaction processing.

### 18.4. Allow Overlap

Permit multiple runs of the same schedule simultaneously. Requires ensuring tasks are safe with shared data or use partition keys.

### 18.5. Illustrative Policy

~~~text
schedule tao_snapshot {
    every 10 minutes
    overlap = coalesce
    max_concurrent = 1
    run task tao_snapshot
}
~~~

Policy names and syntax are illustrative; exact semantics must be specified, especially whether an active running job gets cancelled or only queued triggers are coalesced.

## 19. Pausing, Working Hours, and Calendars

Some jobs may run only within specific time windows or business days.

### 19.1. Working Calendars

A DSL can reference a calendar containing business days, holidays, and operating hours:

~~~text
schedule xu_ly_yeu_cau {
    every 5 minutes
    only during calendar gio_lam_viec
    run task xu_ly_yeu_cau
}
~~~

### 19.2. Holiday Calendars

Holiday calendars vary by country, region, or organization. Calendars should be versioned so historical and future runs can be explained.

### 19.3. Blackout Windows

A blackout window is a period during which certain tasks must not run, such as during system maintenance or accounting close.

### 19.4. Calendar Updates

When a calendar changes, the scheduler must decide whether to recompute already-generated triggers or apply changes only to future schedules. Calendar changes can shift deadlines or already-enqueued runs.

## 20. Scheduler Durability and State Recovery

Production schedulers typically must preserve state across restarts or node failures.

### 20.1. Persisting Schedule Definitions

Persist schedule expressions, timezones, parameters, DSL versions, and paused/active states. Validated definitions should be stored to avoid reading half-written configurations.

### 20.2. Persisting Next Fire Time

The scheduler can persist the next trigger timestamp. On startup, it compares current time against `next fire time` and applies the misfire policy.

### 20.3. Persisting Job State

Job state must be updated durably at key state transitions. Avoid inconsistencies where the queue says a job is waiting while a worker is already running it, or vice versa.

### 20.4. Worker Crashes

If a worker dies mid-execution, a job could remain in `RUNNING` forever. Lease timeouts or heartbeats let the scheduler detect unresponsive workers and decide whether to retry or move the job to an inspection state.

### 20.5. Recovery After Restart

When the runtime restarts, the scheduler reads schedules and job states, restores queues, checks expired leases, processes misfires, and resumes dispatching. Steps must be ordered carefully to avoid generating duplicate jobs.

### 20.6. Atomic State Transitions

Claiming a job and transitioning `QUEUED` to `RUNNING` must be atomic or use compare-and-set. If two workers claim the same job, side effects can run twice.

## 21. Scheduler and Executor Architecture

An architecture typically separates parser/validator, schedule registry, trigger engine, queue, dispatcher, and worker pool.

~~~mermaid
flowchart TD
    A[DSL definitions] --> B[Parser and Validator]
    B --> C[Schedule Registry]
    C --> D[Trigger Engine]
    D --> E[Ready Queue]
    E --> F[Dispatcher]
    F --> G[Worker Pool]
    G --> H[Task Executor]
    H --> I[Result and Events]
    I --> J[Job State Store]
    J --> D
~~~

### 21.1. Schedule Registry

The registry holds registered schedules, versions, states, and metadata. It can support activating, pausing, updating, or removing schedules.

### 21.2. Trigger Engine

The trigger engine computes upcoming fire times, receives events, and evaluates activation conditions. It creates jobs on valid triggers.

### 21.3. Queue and Dispatcher

The queue holds ready jobs. The dispatcher applies priority, fairness, quotas, and worker capabilities to pick jobs for dispatch.

### 21.4. Worker Pool

The worker pool manages worker counts, capabilities, heartbeats, and load status. It can use an in-process thread pool or distributed workers via a message broker.

### 21.5. Task Executor

The executor runs DSL execution logic, providing context, cancellation tokens, deadlines, and transaction scopes as needed.

### 21.6. State Store

The state store persists jobs, attempts, leases, next fire times, and execution results. For recoverable systems, this data must be durable and have consistency rules.

### 21.7. Control Plane and Data Plane

The control plane manages schedule definitions, configuration, and policies. The data plane receives triggers, dispatches, and executes jobs. Separating the two planes allows updating configuration without disrupting all workers.

## 22. API and Configuration Model for DSLs

The DSL needs readable syntax that still expresses sufficient semantics so the runtime never has to guess.

### 22.1. Schedule Declarations

A declaration may include:

~~~text
schedule dong_bo_hang_ngay {
    at 02:00 every day in Asia/Ho_Chi_Minh
    run workflow dong_bo_du_lieu
    max_concurrent = 1
    misfire = coalesce
}
~~~

### 22.2. Task Declarations

Tasks can declare priority, resources, timeouts, and retries:

~~~text
task tinh_tong_ket {
    priority = high
    timeout = 5 minutes
    retries = 2
    requires capability = finance
}
~~~

### 22.3. Dependency Declarations

Dependencies should distinguish success, completion, and specific outcomes:

~~~text
task gui_bien_nhan after success(tao_hoa_don)
task don_dep after completion(xu_ly_don)
~~~

### 22.4. Defaults and Inheritance

A schedule may inherit policies from a group or project. It must be specified whether local values override parent values, whether lists merge, and how conflicts are resolved.

### 22.5. Validation Before Registration

The runtime should validate schedule expressions, timezones, dependencies, priority ranges, resource requests, and permissions before activating a schedule. Misconfigured schedules should not silently register with unclear default behavior.

## 23. Observing and Operating the Scheduler

The scheduler must expose enough information for operators to see where jobs are, why they have not run, and whether resources are overloaded.

### 23.1. Metrics

Useful metrics include:

- Job counts by status.
- Ready queue depth.
- Average and percentile wait times.
- Execution duration by task.
- Retry counts and failure rates.
- Misfire or late schedule counts.
- Worker utilization and available worker count.
- Jobs rejected due to quotas or missing capabilities.

### 23.2. Logs

Logs should include job ID, attempt ID, schedule ID, workflow ID, task name, worker ID, and correlation ID. Sensitive data in payloads or error messages should not be logged.

### 23.3. Distributed Tracing

Traces can link triggers, enqueueing, dispatching, task execution, and external service calls. This separates queue wait time from actual execution time.

### 23.4. Auditing

Schedule changes, pause/resume, cancellations, manual retries, and policy edits should be audited if they have business or operational impact.

### 23.5. Explaining Why a Job Has Not Run

An easily operable system should explain whether a job is `BLOCKED` by dependencies, waiting for resources, paused, outside working calendars, out of quota, or waiting on priority. A generic `PENDING` state is rarely enough for investigation.

### 23.6. Run History

Users need to see scheduled trigger time, actual time, latency, attempts, workers, outcomes, and errors. History helps evaluate whether schedules meet SLAs.

## 24. Security and Access Control

Scheduling can generate automated, recurring work, so a faulty or malicious declaration can cause heavy load or perform unintended actions.

### 24.1. Authorization

Only authorized principals can create, edit, pause, resume, or cancel schedules. Task execution permissions must also be checked at runtime, not only at registration time.

### 24.2. Resource Quotas

Limiting schedule counts, trigger rates, job concurrency, runtime duration, and resources prevents one project from monopolizing the entire system.

### 24.3. Restricting Schedule Expressions

A cron expression can trigger overly frequently. The validator can reject frequencies exceeding limits or require elevated permissions.

### 24.4. Tenant Isolation

Queues, states, and quotas across tenants must be properly isolated. One tenant should not be able to read payloads or cancel jobs of another tenant.

### 24.5. Secrets and Payloads

Job parameters may contain tokens or personal data. Read permissions should be restricted, data encrypted at rest, and full payloads omitted from logs.

### 24.6. Retry Limits

Unbounded retries can cause denial of service against dependent services. Max attempts, backoff, retry budgets, and dead-letter mechanisms are needed.

## 25. Testing Scheduling

Testing a scheduler must cover time rules, state, concurrency, and distributed failures.

### 25.1. Using Mock Clocks

Unit tests should not rely on wall-clock time. Inject a clock or virtual time to fast-forward to trigger timestamps and test deadlines and misfires deterministically.

### 25.2. Testing Schedule Expressions

Test next fire times, end-of-month dates, leap years, timezones, daylight saving transitions, and invalid intervals. For cron, test against the specific dialect.

### 25.3. Testing Dependency Graphs

Test valid DAGs, cycles, ready tasks, `all`/`any` joins, failure branches, and cleanup tasks.

### 25.4. Testing Priority and Fairness

Create multiple queues with different priorities and weights. Verify high-priority jobs are picked appropriately while low-priority jobs do not starve outside policy bounds.

### 25.5. Testing Concurrency

Verify global limits, per-schedule limits, per-key locks, and resource semaphores. Use barriers or fake workers to reproduce race conditions.

### 25.6. Testing Retries and Idempotency

Simulate transient errors, permanent errors, worker crashes, and ambiguous outcomes after side effects. Verify attempt counts, backoff, deduplication, and final states.

### 25.7. Testing Misfires

Advance the clock across multiple periods while the scheduler is paused, then restart it. Verify `skip`, `catch-up`, `coalesce`, or `expire` per policy.

### 25.8. Distributed Testing

Simulate two schedulers claiming the same schedule, lease expirations, leader failovers, and node disconnects. Verify no illegal state transitions occur and side effects are protected by idempotency/fencing as needed.

### 25.9. Recovery Testing

Restart the runtime at different points: after enqueue, after claim, mid-task execution, and after side effect yet before recording success. Verify jobs recover according to published semantics.

### 25.10. Load Testing

Generate trigger bursts and queue backlogs to measure throughput, queue latency, fairness, memory, and backpressure capability.

## 26. Comprehensive Example: Scheduling an Order Processing Workflow

Suppose a DSL describes the process:

~~~text
workflow xu_ly_don_hang {
    task xac_nhan {
        timeout = 30 seconds
        retries = 2
    }

    task kiem_tra_ton_kho after success(xac_nhan) {
        requires capability = inventory
        timeout = 1 minute
    }

    task tru_ton_kho after success(kiem_tra_ton_kho) {
        concurrency_key = don_hang.id
        max_concurrent_per_key = 1
    }

    task tao_hoa_don after success(tru_ton_kho)

    task gui_thong_bao after completion(tao_hoa_don)
}

schedule xu_ly_don_moi {
    on event DonHangCreated
    max_concurrent = 20
    misfire = skip
    run workflow xu_ly_don_hang
}
~~~

### 26.1. When an Event Arrives

The trigger engine receives `DonHangCreated`, validates the payload schema, and creates a job. The job is recorded with event ID, schedule ID, and input parameters.

### 26.2. First Task

Task `xac_nhan` is eligible because it has no dependencies. The scheduler places it into the ready queue and the dispatcher picks an appropriate worker.

### 26.3. Unlocking Dependencies

When `xac_nhan` succeeds, `kiem_tra_ton_kho` becomes ready. If no `inventory` worker is available, the task stays waiting and the explanation status should reflect missing capability.

### 26.4. Per-Order Concurrency Limit

`tru_ton_kho` uses the order ID as its concurrency key. Two jobs for the same order cannot deduct inventory simultaneously, while other orders can still process in parallel.

### 26.5. Invoice Generation and Notification

The invoice is created only after inventory deduction succeeds. Notification runs after invoice creation finishes per `completion` semantics; if it should run only when invoice generation succeeds, the dependency must use `success`.

### 26.6. Errors and Retries

If confirmation fails due to a transient network error, the scheduler waits per retry policy. If inventory check reports out of stock, that may be a business outcome rather than a retryable error; the workflow transitions to the appropriate handling branch.

### 26.7. Observability

Each step carries job/attempt IDs, wait times, workers, and outcomes. Operators can see whether an order is waiting on inventory, retrying, or completed.

## 27. Common Mistakes

### 27.1. Confusing Triggers with Execution

Reaching trigger time does not guarantee the task starts immediately. A job may still wait on queues, quotas, dependencies, or workers.

### 27.2. Omitting Timezones

Schedules meant for local time that rely on server timezones can run at the wrong time when deployed in other regions. Declare timezones or define explicit defaults.

### 27.3. Leaving Misfires Undefined

After a runtime outage, the scheduler might drop runs or flood the system with catch-up runs. Each schedule type needs an appropriate policy.

### 27.4. Retrying Every Error

Retrying data or permission errors does not fix root causes and increases load. Classify retryable vs. non-retryable errors.

### 27.5. Assuming Tasks Run Only Once

In distributed systems, jobs can be reassigned after timeouts or worker crashes. Tasks with side effects need idempotency or deduplication mechanisms.

### 27.6. Leaving Concurrency Unbounded

Burst triggers can spawn too many simultaneous jobs, exhausting connection pools or overloading dependent services.

### 27.7. Not Checking for Dependency Cycles

Workflows containing cycles may never have any ready tasks. The validator should detect cycles before activation.

### 27.8. Failing to Prevent Starvation

Sustained high-priority jobs can starve low-priority ones. Use aging, fairness, or per-group quotas if business rules require it.

### 27.9. Assuming Declaration Order Is Completion Order

Declaring tasks sequentially does not automatically guarantee sequential completion. Explicit dependencies or serial policies are needed.

### 27.10. Not Persisting State Durably

Schedulers holding state only in memory can lose jobs on restart. Systems requiring recoverability must persist schedule, job, and attempt state.

### 27.11. Not Explaining Blocked Jobs

A job staying pending too long needs a concrete reason such as dependency, quota, calendar, pause, or missing worker capability.

### 27.12. Treating Exactly-Once as a Default Guarantee

Delivering a job once does not mean its side effect occurred only once. Design transactions, idempotency, deduplication, and fencing per target system.

## 28. Design Principles for DSL Scheduling

A DSL with an understandable scheduler must publish clear semantics and let users observe state.

### 28.1. Schedule Syntax Must Be Unambiguous

Distinguish instants from durations, wall-clock schedules from fixed intervals, timezones, holidays, and cron dialects.

### 28.2. Decouple Triggering from Dispatching

Triggers determine when work is eligible; dispatchers select workers based on priority, quotas, capabilities, and resources.

### 28.3. Define the State Machine

Every state transition needs conditions, actors, and durable persistence rules. Avoid vague pending states that cannot be explained.

### 28.4. Validate Dependencies

Validate cycles, join conditions, failure branches, and cleanup tasks before activating workflows.

### 28.5. Bound Concurrency and Resources

Support limits globally, per schedule, per tenant, per key, and per resource kind. Defaults should be safe and documented.

### 28.6. Bound Retries

Define attempt counts, backoff, jitter, retryable errors, budgets, and dead-letter behavior.

### 28.7. Define Misfire Policies

Every schedule needs rules when the runtime stops or overloads: `skip`, `catch-up`, `coalesce`, or `expire`.

### 28.8. Design for Distribution

If running multiple nodes, use leases, state stores, atomic claims, deduplication, and idempotency. Do not rely on an in-memory timer for system-wide scheduling.

### 28.9. Keep Everything Observable

Expose next fire time, job state, queue delay, attempts, workers, dependency blocks, and reasons for not dispatching.

### 28.10. Enable Deterministic Testing

Allow injecting clocks, fake workers, and scheduler simulators to test without waiting in real time.

## 29. Key Terminology

| Term | Meaning |
|---|---|
| Scheduling | Deciding when, in what order, and how work is distributed |
| Scheduler | Component coordinating triggers, queues, and workers |
| Trigger | Condition or event making a job eligible to be created |
| Schedule | Rule activating jobs by time or event |
| Job | Single run with identity and state |
| Task | Unit of work executed |
| Workflow | Collection of tasks with dependencies or conditions |
| Ready Queue | Queue holding jobs eligible for dispatch |
| Priority Scheduling | Selecting jobs based on priority level |
| Starvation | Work delayed indefinitely due to continually being overtaken |
| Aging | Increasing priority with wait time to reduce starvation |
| Round Robin | Distributing turns cyclically across groups |
| Earliest Deadline First | Prioritizing jobs with nearest deadlines |
| Concurrency Limit | Cap on simultaneously running work |
| Resource Semaphore | Mechanism limiting tasks using a resource simultaneously |
| Deadline | Latest time by which a completion condition must be met |
| Timeout | Maximum duration for a phase or run |
| Retry | Re-attempting work after failure |
| Backoff | Increasing wait interval between retry attempts |
| Misfire | Scheduled run missing its planned timestamp |
| Coalescing | Merging multiple triggers or missed runs into one |
| Idempotency | Repeated execution produces no extra effects beyond the stable result |
| Lease | Time-bounded ownership of a job or resource |
| Fencing Token | Generation number rejecting operations from stale owners |
| At-least-once | Delivering at least once, possibly with duplicates |
| At-most-once | Delivering at most once, risking lost jobs |
| DAG | Directed acyclic graph representing dependencies |
| Backpressure | Mechanism slowing producers when consumers overload |
| Dead-letter Queue | Place holding jobs unprocessable after retry policies |
| Saga | Distributed process of steps and compensating actions |

Scheduling is the time- and resource-coordination layer of a DSL runtime. A scheduler must combine triggers, dependencies, queues, priorities, worker capabilities, concurrency, deadlines, and job states to decide what runs next. For recurring schedules, the system must also handle timezones, misfires, and overlapping runs; for distributed environments, leases, durable state persistence, deduplication, and idempotency are required. When these rules are clearly expressed in the DSL and remain observable and testable, users can predict how workflows behave and runtime developers have a solid basis to execute them consistently.
