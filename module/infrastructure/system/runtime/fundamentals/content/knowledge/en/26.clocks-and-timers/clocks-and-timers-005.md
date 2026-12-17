# One-Shot, Periodic, and Condition-Triggered Timers

Runtimes need timers to wake work at a specific point in time or after a duration, repeat at a cadence, or re-check a condition after waiting. Request timeouts, buffer flush schedules, heartbeats, error retries, idle timeouts, and watchdogs all rely on different timer patterns.

A **one-shot timer** fires once when it becomes due. A **periodic timer** fires on a recurring schedule. A **condition-triggered timer** pairs time with a condition: when the timer expires, the runtime re-evaluates a predicate or triggers an action if the condition still holds. These three forms differ not only in frequency; they also differ in clock selection, missed-tick handling, reset behavior, cancellation, and semantics when a handler runs slowly.

This lesson belongs to the **Clocks and Timers** chapter of **RUNTIME_FUNDAMENTALS**: understanding the runtime of programs and software in general, independent of any specific programming language. The focus is on understanding timers as a time-based work-scheduling mechanism without confusing expiration time with when the callback actually executes.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the role of timers in a runtime and distinguish timers from clocks, sleep, and events.
2. Distinguish one-shot timers, periodic timers, and condition-triggered timers.
3. Choose appropriate clocks for relative deadlines, calendar times, and duration measurements.
4. Explain fixed-rate, fixed-delay, drift, jitter, missed ticks, and coalescing.
5. Describe how runtimes store, select, and dispatch due timers.
6. Design debounce, throttle, idle timeout, lease expiration, and retry timers.
7. Handle resets, cancellations, stale callbacks, and races between timeout and completion.
8. Coordinate timers with event loops, asynchronous I/O, and worker pools.
9. Design overall deadline timeouts and recovery policies for late timers.
10. Test timers using fake clocks, controlled schedulers, and loaded workloads.

## 1. What a Timer Is and Is Not

A **timer** is a registration requesting that the runtime or operating system make an action ready at a point in time or after an interval. That action may be:
- Waking a waiter.
- Enqueueing a callback into an event queue.
- Marking a task as timed out.
- Emitting a notification to an event loop.
- Triggering a retry attempt.
- Requesting a condition check.
- Updating an object's state.

Timers usually do not execute business logic directly. They make work eligible for processing; the scheduler, event loop, or worker decides when to run the handler.

### 1.1. Distinguishing Clock, Timer, and Scheduler

| Component | Role | Example |
| --- | --- | --- |
| Clock | Provides time information or the current instant. | Monotonic clock, wall clock. |
| Timer | Registers a target time to wake or trigger. | 2-second timeout, per-minute tick. |
| Scheduler | Chooses which unit of work runs next. | Picks the next runnable task. |
| Dispatcher/event loop | Receives events and invokes handlers or enqueues tasks. | Dispatches a timer callback. |

The clock answers "what time is it?"; the timer answers "when should an alert fire?"; the scheduler answers "which work runs next?". A timer may expire while its callback still waits for the queue or CPU.

### 1.2. Timers Differ from Sleep

Sleep usually pauses the current execution unit for a minimum duration or until awakened per the API. A timer usually registers an event for the runtime to handle later.

| Criterion | Sleep | Timer |
| --- | --- | --- |
| Effect | Pauses the caller. | Registers a trigger point. |
| Can the caller do other work? | Typically no on the same synchronous control flow. | Can continue and handle other work. |
| Multiple simultaneous targets | Typically requires multiple sleeping threads/tasks. | The runtime can manage many timers in one queue. |
| Cancel/reset | Depends on the API and waiting mechanism. | Usually provides cancel/reset/reschedule operations. |
| Use cases | Simple waiting in a worker. | Timeouts, periodic schedules, debouncing, deadlines, and event loops. |

Sleep alone does not create an accurate periodic schedule. Repeating `sleep` and work causes each iteration's processing time to accumulate into the period.

### 1.3. Timer Expiration vs. Callback Execution

Distinguish at least three milestones:
1. **Due time:** The time at which the timer is scheduled to expire.
2. **Expiration/notification:** The runtime or OS records that the timer is due.
3. **Handler start:** The callback or task actually starts running.

The delay from due time to handler start is called timer lateness or dispatch delay depending on how it is measured. Queue backlogs, the scheduler, CPU load, and other handlers can delay callback execution.

```mermaid
sequenceDiagram
    participant C as Clock
    participant T as Timer subsystem
    participant Q as Event queue
    participant H as Handler
    C->>T: Due time reached
    T->>Q: Enqueue timer event
    Note over Q: Event may have to wait
    Q->>H: Dispatcher invokes handler
    H->>H: Perform work
```

Thus, a 1-second timer usually means "do not fire before the specified target and become eligible around that time," not a guarantee that the callback begins at exactly 1.000 second.

## 2. Clocks Used for Scheduling Timers

A timer is meaningful only when you know which clock it relies on. Choosing the wrong clock can make timeouts stretch unexpectedly, expire prematurely, or drift when the system clock changes.

### 2.1. Monotonic Clock

A monotonic clock advances along a timescale that does not move backward due to manual clock changes or wall-clock synchronization. It is suitable for:
- Measuring durations.
- Relative timeouts.
- Request deadlines.
- Backoff intervals.
- Measuring timer lateness.
- Computing idle durations.

Monotonic values generally carry no calendar date/time meaning; they are mainly used to compare instants within the same clock domain.

### 2.2. Wall Clock

The wall clock represents calendar time visible to users, such as local date/time or UTC. It is suitable for:
- Running a report at 09:00 on a schedule.
- Scheduling work for a specific calendar date.
- Date/month-based reminders.
- Recording timestamps for humans and business systems.

The wall clock can change due to NTP, administrator adjustments, timezone updates, or daylight saving time rules. If used to measure "wait 30 seconds," clock jumps can distort the measured duration.

### 2.3. Relative Timers and Absolute Timers

- **Relative timer:** Sets time relative to now, e.g., after 5 seconds.
- **Absolute timer:** Sets a specific point on a clock, e.g., `2027-01-01T00:00:00Z`.

A request deadline is often conveniently converted into an absolute deadline on a monotonic clock: take `monotonic_now` plus the allowed duration. Sub-steps compute remaining time by subtracting `monotonic_now` from that deadline.

### 2.4. Calendar Timers

Schedules in civil time are more complex than periodic timers in seconds. For example, "every day at 08:30 local time" must handle:
- Timezones.
- Days with offset changes.
- Local hours that repeat or do not exist during DST transitions.
- Timezone rule updates.
- The system waking from suspend.

Calendar schedulers usually need to compute the next run from calendar rules rather than adding a fixed 24 hours to the previous run.

### 2.5. Machine Suspend and Sleep

Some clocks continue advancing while the machine is suspended; others pause or follow platform-specific semantics. This matters for:
- Security timeouts.
- Lease expiration.
- Reminders.
- Background retries.
- Idle timeouts.
- Watchdogs.

Determine whether elapsed time should keep advancing while the device sleeps, then select the clock/API that matches your platform.

## 3. One-Shot Timers

A **one-shot timer** fires only once when it becomes due or its time condition is met. After firing, it typically transitions to an expired/completed state and does not repeat automatically.

### 3.1. Use Cases

- Connect timeouts.
- Request deadlines.
- Read/write timeouts.
- Retries after transient errors.
- Lease expirations.
- Idle timeouts.
- Delaying an action after user input.
- Initialization-phase watchdogs.

### 3.2. One-Shot Timer Lifecycle

A one-shot timer may pass through these states:
- Created: created but not yet registered.
- Armed: registered and waiting to become due.
- Expired: due time reached.
- Queued: event placed into a queue.
- Running: handler is executing.
- Cancelled: cancelled before being processed.
- Completed: handler or associated action finished.

Not every API exposes all of these states. This model helps analyze races between cancellation and expiration.

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Armed: schedule
    Armed --> Expired: due time
    Armed --> Cancelled: cancel
    Expired --> Queued: enqueue event
    Queued --> Running: dispatch
    Queued --> Cancelled: invalidate before dispatch
    Running --> Completed: handler returns
    Cancelled --> [*]
    Completed --> [*]
```

### 3.3. Reset and Reschedule

A one-shot timer can be:
- Recreated for each use.
- Reset to a new due time.
- Cancelled and re-registered.
- Replaced with a new timer generation.

Resetting does not necessarily remove an event already enqueued. If an old event has already reached the queue, its handler may still run after a reset. Use a generation/token or check operation state to discard stale callbacks.

### 3.4. Operation Timeouts

Suppose an operation waits for a response for 3 seconds. The timer must not unilaterally declare failure if completion already happened while the callback was waiting to be dispatched. A state machine is needed to decide the winner among:
- Operation completed.
- Timeout expired.
- Cancellation requested.
- Connection closed.

Transitioning to a terminal state must be atomic or protected by a synchronization protocol.

### 3.5. Overall Deadline vs. Per-Step Timeouts

A request may involve multiple steps: connecting, sending data, waiting for a response, and processing the result. If each step sets its own 5-second timeout, total time can far exceed a 5-second goal.

Establish one overall deadline:
- At the start, compute the deadline on a monotonic clock.
- Before each step, compute remaining time.
- Cap the step timeout so it never exceeds remaining time.
- When the deadline expires, cancel remaining steps per policy.

## 4. Periodic Timers

A **periodic timer** emits recurring events on a cadence. It is suited for repeating work such as health checks, metrics sampling, heartbeats, polling, periodic flushes, and housekeeping.

### 4.1. Fixed-Rate

Fixed-rate schedules ticks anchored to a fixed cadence:

- T0
- T0 + P
- T0 + 2P
- T0 + 3P

where P is the period. The schedule does not depend on when the previous handler finishes.

If a handler runs longer than P, ticks may queue up, be skipped, or coalesce depending on runtime semantics. Fixed-rate maintains the nominal cadence, but requires a missed-tick policy.

### 4.2. Fixed-Delay

Fixed-delay schedules the next execution an interval P after the current execution completes:

- Handler 1 starts and finishes.
- Wait P.
- Handler 2 starts.
- Wait until Handler 2 finishes, then add P again.

Actual period equals processing duration plus the delay. This avoids accumulating ticks if a handler runs long, though the schedule drifts relative to the initial anchor.

```mermaid
sequenceDiagram
    participant T as Timer
    participant H as Handler
    Note over T,H: Fixed-rate
    T->>H: Tick at T0
    T->>H: Tick at T0 + P
    T->>H: Tick at T0 + 2P
    Note over T,H: Fixed-delay
    T->>H: Tick
    H->>H: Process for duration D
    T->>H: Tick after D + P
```

### 4.3. Comparing Fixed-Rate and Fixed-Delay

| Criterion | Fixed-Rate | Fixed-Delay |
| --- | --- | --- |
| Next tick time | Based on original schedule and period. | Based on when previous execution finished. |
| Drift | Preserves nominal cadence, though late ticks must be handled. | Actual period adds handler duration. |
| Handler longer than period | May miss ticks, catch up, or overlap depending on API. | Next tick usually waits until handler finishes before counting delay. |
| Suitable for | Time-anchored sampling, simulation ticks, steady cadences. | Polling after work finishes, housekeeping without strict cadence. |
| Risk | Tick backlog or handler overlap. | Schedule drifts when processing takes long. |

Naming for fixed-rate/fixed-delay varies across APIs; read documentation carefully on what happens when a handler has not finished by the next tick.

### 4.4. Overlap or Serialize Handlers?

When a new tick arrives while the previous handler is still running, the runtime may:
- Allow handlers to overlap.
- Queue the tick.
- Coalesce multiple ticks into one.
- Drop the new tick.
- Wait for the previous handler to finish before starting the next.

If handlers mutate shared state, overlapping can cause data races or duplicate work. Choose an explicit policy. If only one execution may run at a time, use a guard, single-consumer queue, or fixed-delay.

### 4.5. Missed Ticks and Catch-Up

If the runtime or process pauses for a long time, multiple periodic ticks may have passed. Common policies:
- **Catch-up all:** Process every missed tick individually.
- **Skip missed:** Discard old ticks and wait for a future target.
- **Coalesce:** Collapse multiple missed ticks into a single run.
- **Run once now:** Execute once immediately to refresh state, then resume the schedule.

Choose based on business semantics. A simulation counter may require catch-up; metrics collection usually needs only the latest sample; heartbeats generally do not need to replay every missed beat.

### 4.6. Drift and Jitter

**Drift** is deviation between the intended schedule and actual timing. It can accumulate when the next run is calculated from handler completion or from an unsuitable clock.

**Jitter** is variation in trigger timing across runs or across instances. Jitter can come from the scheduler, system load, timer resolution, or be intentionally added to spread load.

A periodic job running simultaneously across thousands of instances can generate bursts against dependencies. Adding jitter to heartbeat or polling schedules prevents all instances from calling at once.

## 5. Condition-Triggered Timers

A **condition-triggered timer** triggers a check or action when a time-related condition is met. The condition may be "waited long enough," "no activity for an interval," "deadline reached," or "quiet long enough since the last change."

A timer does not replace the predicate. When the timer fires, the handler usually must re-check state to confirm the condition still holds.

### 5.1. Idle Timeout

An idle timeout expires if there is no activity within an interval. Examples:
- Closing inactive sessions.
- Reclaiming idle connections.
- Cancelling requests receiving no more data.
- Stopping idle workers in an elastic pool.

Each new activity can reset the timer or update a `last-activity` timestamp. When an older timer fires, the handler checks current `last-activity` before closing the session.

### 5.2. Debounce Timer

Debouncing waits for a quiet period after the last event before performing an action. Each new event resets a one-shot timer.

Examples:
- A user types continuously; search runs only after typing pauses for 300 ms.
- A configuration file changes multiple times; reload only after writes finish.
- Multiple resize events; recompute layout only after the resize burst settles.

```mermaid
sequenceDiagram
    participant U as Change source
    participant T as Debounce timer
    participant H as Handler
    U->>T: Event 1, arm timer
    U->>T: Event 2, reset timer
    U->>T: Event 3, reset timer
    Note over T: No new events during wait window
    T->>H: Fire once
    H->>H: Process latest state
```

Debouncing fits when only the final state after a burst of changes matters. It is unsuitable if every event represents a distinct transaction that must be processed.

### 5.3. Throttle Timer

Throttling caps the frequency of an action. For example, updating UI at most 10 times per second even if events arrive faster.

Unlike debouncing:
- Debouncing waits until the event stream goes quiet.
- Throttling allows periodic execution while events continue arriving, within a rate cap.

You can use leading-edge (run immediately on first event), trailing-edge (run with latest state at the end of the window), or both. Define whether intermediate events are dropped or coalesced.

### 5.4. Lease Expiration

A lease grants permission to use a resource for a bounded duration. When the lease expires, the owner must renew it or lose ownership.

A timer can wake a supervisor to check the lease, yet a local timer does not by itself prove lease expiration to an authoritative source. In distributed systems, clock skew and network delay require tokens/generations or fencing tokens to prevent an old owner from continuing writes after the lease has been granted to a new owner.

### 5.5. Retry Timers and Backoff

After a transient error, a task may schedule a retry after a wait interval. Wait intervals can grow via exponential backoff with added jitter.

A retry timer should be bound to:
- Retry count.
- Overall deadline.
- Cancellation state.
- Idempotency or outcome of the prior attempt.
- Retry budget limits.
- Dependency/circuit-breaker state.

The timer only decides when to retry; it does not make an operation safe to repeat.

### 5.6. Watchdog Timers

A watchdog verifies whether a component makes progress within an allowed time window. For example, a worker must heartbeat every 10 seconds. If overdue, a supervisor may collect diagnostics, mark it unhealthy, or restart it.

Watchdogs must avoid false positives during heavy load or event-loop delays. Multiple thresholds, heartbeat sequences, grace periods, and independent liveness checks can help.

## 6. Timer Management Mechanisms in Runtimes

A runtime may need to manage thousands or millions of timers. Spawning a sleeping thread per timer would incur massive thread and stack overhead. Instead, runtimes usually manage timers in a data structure backed by one or a few wakeup sources.

### 6.1. Timer Queue

A timer entry may contain:
- Due time.
- Timer ID.
- Generation/version.
- Timer kind.
- Callback or task continuation.
- Armed/cancelled state.
- Owner or cancellation token.
- Metadata for tracing.

The runtime selects the timer with the earliest due time and waits until that timer expires or another event wakes it.

### 6.2. Min-Heap

A min-heap orders timers with the earliest due time at the root. Adding a timer inserts an entry into the heap; when the root timer becomes due, the runtime pops it and enqueues the event.

Its advantage is suitable complexity for insertion/deletion/peek across many workloads. Its limitation is that cancelling arbitrary timers may require an index or lazy-cancel markers; huge timer counts with frequent updates can create overhead.

### 6.3. Timer Wheel

A timer wheel divides time into buckets or slots. Timers are placed in slots matching their tick or wheel round. As the wheel advances, the runtime checks due buckets.

Timer wheels can be very efficient for large numbers of timers with sufficiently coarse granularity. Accuracy depends on tick size, wheel hierarchy levels, and how distant deadlines are handled.

### 6.4. Polling and OS Timers

A runtime may:
- Use operating system timers.
- Wait jointly on timers and I/O in a single poller.
- Maintain an internal timer queue.
- Combine coarse timers for housekeeping with high-resolution timers for latency-sensitive deadlines.

Design choices depend on required precision, timer volume, platform, and CPU wakeup cost.

```mermaid
flowchart TD
    A["Register / reset timer"] --> Q["Timer data structure"]
    Q --> N["Find earliest due time"]
    N --> W["Arm OS wait / poll timeout"]
    W --> X{"I/O or timer ready?"}
    X -->|I/O| E["Dispatch I/O event"]
    X -->|Timer| D["Pop expired timers"]
    D --> R["Verify generation/state"]
    R --> H["Enqueue handler"]
    E --> N
    H --> N
```

## 7. Timers and the Event Loop

An event loop typically waits simultaneously on multiple sources: sockets, I/O completions, process notifications, and timers. When a timer becomes due, the loop puts its handler into the dispatch cycle.

### 7.1. Timers Should Not Block the Event Loop

A long-running periodic handler can delay:
- Other timers.
- Socket readiness events.
- I/O completions.
- Cancellations.
- Shutdown events.

Long CPU-bound work should be split into chunks or offloaded to a worker pool. Timer handlers should update state, spawn tasks, or submit work to an appropriate executor.

### 7.2. Timer Callbacks and Reentrancy

If a callback can trigger other callbacks or reset the currently running timer, determine:
- Whether callbacks run synchronously or are enqueued.
- Whether the timer is marked expired before the callback begins.
- Whether resetting inside a callback applies to the current timer or the next generation.
- Whether a callback can run concurrently with itself.
- Where exceptions thrown in callbacks are handled.

Never assume periodic callbacks cannot overlap unless guaranteed by the API.

### 7.3. Timers and Async Wait

A task can wait on a timer without tying up a worker thread. The runtime saves the continuation, registers the due time, and returns the worker to the pool. When the timer expires, the continuation is placed back on the runnable queue.

This is one way asynchronous delays are implemented. It differs from dedicating a sleeping thread to each task.

## 8. Cancellation, Reset, and Completion Races

Timers may be cancelled when a timeout is no longer needed, a request completes, a session closes, or shutdown begins. However, cancellation and expiration can occur nearly simultaneously.

### 8.1. Cancellation Can Arrive Too Late

An expired timer's event may already be enqueued before `cancel` is called. The API may:
- Report cancel success only if the timer had not yet expired.
- Allow suppressing events not yet dispatched.
- Be unable to stop a callback that has already started.
- Return a status indicating the timer already ran or finished.

Callers must rely on API return status and a state machine rather than assuming cancel always prevents the callback.

### 8.2. Generation Tokens

When resetting a timer, increment a generation counter. Each scheduled event captures the generation at creation time. The handler performs side effects only if the event's generation still matches the object's current generation.

```text
schedule_or_reset():
    generation = generation + 1
    timer = arm_timer(due_time, generation)

on_timer(event):
    if event.generation != current_generation:
        ignore_stale_event()
    else if operation_is_still_pending():
        handle_timeout()
```

Generations discard old callbacks, but do not by themselves resolve races between timeout and completion if both try to transition state. Choosing the terminal state still requires atomic compare-and-set, a mutex, or serialized state transitions.

### 8.3. Simultaneous Timeout and Completion

A request may finish right as the timeout event is dispatched. Define clear arbitration rules:
- If completion commits before the deadline, it succeeds.
- If the deadline was already committed first, it times out.
- If the outcome is uncertain, return a timeout/unknown status and query the outcome.
- Only one side may transition the request to a terminal state.

Rules must rely on timestamps/sequences or protected commit ordering, not merely which handler happens to get scheduled first on a CPU.

### 8.4. Cancelling Timers During Shutdown

During runtime shutdown:
1. Stop creating new timers.
2. Cancel timers that are no longer needed.
3. Invalidate generations of stale callbacks.
4. Drain enqueued events per policy.
5. Wait for in-flight callbacks to finish.
6. Free timer queues and contexts once no borrowers remain.

If a callback still holds a reference to freed objects, use-after-free or access to expired lifetimes can occur.

## 9. Timer Accuracy, Resolution, and Latency

Timer resolution is the level of temporal granularity the system can represent or schedule. Actual accuracy is also affected by the scheduler and load.

### 9.1. Resolution Does Not Imply Accuracy

- **Resolution:** Smallest time step the clock/timer API can represent or distinguish.
- **Accuracy:** Closeness to actual reference time.
- **Precision:** Consistency/repeatability of measurements or trigger times.
- **Lateness:** How late a callback starts compared to its due time.

A timer with 1 ms resolution does not guarantee callbacks run within 1 ms. Scheduler delays can be much larger.

### 9.2. Coarse and High-Resolution Timers

Coarse timers save power and overhead when high precision is unnecessary. High-resolution timers help with short deadlines or sensitive measurements, but can increase wakeups and CPU consumption.

Do not request higher resolution than actually required. Overly fine timers can wake the system too frequently, reduce wakeup coalescing, and increase power usage.

### 9.3. Timer Coalescing

The operating system may batch nearby timers together to wake the CPU once instead of multiple times. This reduces power usage, though some callbacks may run slightly late within an allowable window.

For maintenance tasks, coalescing is usually acceptable. For tight deadlines or real-time protocols, define maximum tolerable delay and verify whether the API provides matching guarantees.

### 9.4. Real-Time Deadlines

A timer alone does not create real-time guarantees. Meeting strict deadlines also requires:
- An appropriate scheduler and priorities.
- Worst-case execution time analysis.
- Bounded blocking and lock contention.
- Controlled interrupt and I/O latency.
- Sufficient provisioned resources.
- Testing on actual deployment configurations.

## 10. Combining Timers with Conditions and Other Events

Timers are often part of a larger state machine. A timer may trigger a condition check, yet another event may change that condition before the timer expires.

### 10.1. Waiting on a Predicate with a Timeout

For example, a consumer waits for an item in a queue for at most 2 seconds. When the queue receives an item, a condition event wakes the consumer; when the timer expires, the consumer also wakes to check the deadline.

Use a shared predicate:
- Does the queue have an item?
- Was the request cancelled?
- Has the deadline expired?
- Has shutdown started?

After waking, the consumer re-checks state under appropriate synchronization.

### 10.2. Timers Do Not Replace Event Notification

Polling every 100 ms to detect if a socket is readable is usually far less efficient than proper readiness notifications. Use timers for periodic checks or fallback timeouts; when the source offers an event-driven API, use notifications with a timer for the deadline.

### 10.3. Timer-Triggered State Transitions

A state machine may transition when:
- An event arrives.
- A timer expires.
- An operation completes.
- Cancellation is requested.
- The retry budget is exhausted.

Every transition must specify valid preconditions and target states. Stale timer events must be ignored if the entity has already moved to another state.

## 11. Common Timer Patterns

### 11.1. Request Deadline

Set an overall deadline for the request. Every sub-step receives remaining time. When the deadline expires, the request transitions to timed out and remaining operations are cancelled per policy.

### 11.2. Debounce

Reset a one-shot timer on each change; process only when no new events arrive during the quiet interval.

### 11.3. Throttle

Rate-limit action frequency; events arriving too fast are coalesced or the latest state is retained for the next allowed execution.

### 11.4. Idle Timeout

Update `last-activity` on each activity. When the timer fires, re-check `last-activity` before closing the session.

### 11.5. Retry Backoff

After a transient failure, schedule a retry with increasing delay, jitter, and a retry budget. Cancel the timer if the request is cancelled or the overall deadline expires.

### 11.6. Lease Renewal

Schedule renewal before the lease expires. Track token/generation and confirm with the authoritative source; never let a stale timer from a previous lease renew a new lease by mistake.

### 11.7. Watchdog

A timer or heartbeat monitor detects when a worker fails to report progress within the allotted period. Include a grace period and diagnostics to avoid false restarts when the scheduler is merely overloaded.

### 11.8. Periodic Maintenance

Use fixed-delay or fixed-rate depending on whether cadence alignment is needed. Maintenance should have a time bound and avoid overlap if mutating shared state.

## 12. Safe Timer Design

Before registering a timer, answer:
- Does the timer use a monotonic clock or a wall clock?
- Is it a relative, absolute, or calendar schedule?
- Is it one-shot, periodic, or condition-triggered?
- What happens when the handler runs long?
- Are missed ticks caught up, skipped, or coalesced?
- Can callbacks overlap?
- Can the timer be reset or cancelled?
- Which generation identifies stale events?
- If timeout and completion collide, which wins?
- Does the handler run on the event loop or a worker pool?
- Which buffers/contexts must stay alive until the callback?
- Does shutdown drain or cancel timers?

### 12.1. Practical Rules

- Use a monotonic clock for timeouts and relative durations.
- Use a wall clock/calendar scheduler for civil times.
- Propagate an overall deadline instead of adding independent step timeouts.
- Specify fixed-rate/fixed-delay and missed-tick policies.
- Add jitter to retry/heartbeat schedules across many instances.
- Keep callbacks short and never block the event loop.
- Use generations/tokens to drop stale events after reset/cancel.
- Serialize state transitions between timeout and completion.
- Bound timer counts and queued events under heavy workloads.
- Clean up timer registrations and callback contexts per ownership rules.

## 13. Observing and Measuring Timers

Counting registered timers alone is not enough to know whether timers meet requirements.

### 13.1. Metrics

- Active timer count.
- Timers created, cancelled, expired, and completed.
- Timer lateness: handler start minus due time.
- Handler execution duration.
- Missed tick and coalesced tick counts.
- Periodic overlap count.
- Timeout count by operation type.
- Retry count and retry delay.
- Stale callbacks dropped.
- Queue depth and timer dispatch delay.
- Count of rapidly reset timers or high churn.

### 13.2. Latency Analysis

Measure p50, p95, and p99 percentiles rather than just averages. A timer that is usually on time but occasionally lags by several seconds can break timeouts or heartbeats. Separate:
- Timer engine lateness.
- Queue wait.
- Scheduler wait.
- Handler runtime.

### 13.3. Correlation

Attach request IDs, task IDs, generations, or operation IDs to timers. When a timer event fires, you can verify whether it still belongs to the active request or was already reset/cancelled.

Avoid logging every tick at high frequency if logging adds load. Use sampling, counters, and histograms.

## 14. Testing Timers

Timer tests should not rely entirely on real sleeps, because tests become slow and flaky under machine load.

### 14.1. Fake Clock

A fake clock lets tests control time explicitly:
- Create a timer at a simulated time.
- Advance the clock to just before the due time.
- Assert the callback has not run.
- Advance to the due time.
- Dispatch events and verify outcomes.

Separate a fake monotonic clock from a fake wall clock if logic uses both.

### 14.2. Controlled Scheduler

A controlled scheduler lets tests control when callbacks are dispatched, enabling testing of cases where a timer expired before running or completion occurred before the timeout handler was dispatched.

### 14.3. Scenarios to Test

- One-shot fires exactly once.
- Cancel before expiration.
- Cancel after event is already enqueued.
- Repeated timer resets and dropping stale callbacks.
- Fixed-rate handler slower than period.
- Fixed-delay handler running long.
- Missed ticks under each policy.
- Wall clock jumping forward/backward.
- Timers across machine suspend/resume.
- Nearly simultaneous timeout and completion.
- Retry timer cancelled when overall deadline expires.
- Debounce under continuous events.
- Idle timeout reset by new activity.
- Timer queue overload.
- Shutdown while a callback is running.

### 14.4. Stress and Production Validation

After unit tests with a fake clock, still run tests on the real runtime/OS to measure scheduler lateness, clock behavior, timer coalescing, and load effects. Fake clocks verify logic; they do not fully simulate hardware or kernel timing.

## 15. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Timer expiration means the callback runs immediately." | Timers only make work eligible; queues and the scheduler still decide when handlers run. |
| "Sleeping 1 second always yields an exact 1-second period." | Work duration and scheduler delay add to the period. |
| "Wall clock fits every timeout." | Clocks can be adjusted; monotonic clocks are better for durations and relative deadlines. |
| "Fixed-rate and fixed-delay are the same." | Fixed-rate anchors to the initial schedule; fixed-delay counts the wait after handler completion. |
| "Periodic timers always run every single tick." | Ticks may be dropped, coalesced, queued, or caught up depending on the API. |
| "Resetting a timer guarantees old callbacks are gone." | Old events may already be queued; generation or state validation is needed. |
| "Cancelling a timer guarantees the callback has not run." | The callback may already have started or be queued; cancel semantics depend on the API. |
| "A 1 ms timer guarantees at most 1 ms callback delay." | Resolution differs from accuracy and scheduler lateness. |
| "Debounce and throttle are the same." | Debounce waits for quiet; throttle limits action frequency. |
| "Local timer expiration suffices for lease expiry." | Distributed systems require tokens/fencing and authoritative state/time sources. |
| "Timers replace I/O notifications." | Timer polling does not replace readiness/completion events when event-driven APIs exist. |
| "Every timer needs its own thread." | Runtimes manage many timers via a heap, wheel, or shared OS wait mechanism. |
| "Timers guarantee real-time behavior." | Strict deadlines also depend on the scheduler, execution time, blocking, and resources. |
| "Periodic handlers never overlap." | Overlap depends on timer semantics and dispatch behavior; specify it explicitly. |

## 16. Self-Check Exercises

### Exercise 1. Choosing a Clock for Timeouts

A request must finish within 4 seconds. During processing, an administrator sets the system clock back by 10 minutes.

- If wall clock is used for the timeout, what can happen?
- Which clock should be used?
- How should the deadline be propagated across sub-steps?

**Hint:** Use a monotonic clock; compute the deadline once and pass remaining time to each sub-step.

### Exercise 2. Fixed-Rate vs. Fixed-Delay

A cache sync job takes 3 seconds with a nominal period of 5 seconds.

- How does fixed-rate place subsequent runs?
- How does fixed-delay place subsequent runs?
- When the job occasionally takes 8 seconds, what policy is needed?

**Hint:** Fixed-rate follows the initial timeline; fixed-delay waits 5 seconds after the job finishes. Choose skip/coalesce/catch-up or non-overlapping per cache sync semantics.

### Exercise 3. Debounce

A configuration file is written 6 times consecutively within 500 ms.

- What goes wrong if you reload immediately on every notification?
- How does a 300 ms debounce work?
- Why must the handler still read and validate the current file?

**Hint:** Multiple reloads waste resources and risk reading a partially written file. Each notification resets the timer; reload occurs only after 300 ms of quiet. Events signal change, not file validity.

### Exercise 4. Timeout and Completion Race

Request completion occurs right around the deadline while the timeout event is already in the queue.

- Why might cancelling the timer not be enough?
- What state transitions are required?
- What part does generation solve?

**Hint:** Stale callbacks may still dispatch. Use atomic transitions between pending and completed/timed-out; generation drops events from old timers.

### Exercise 5. Periodic Timers and Event Storms

A heartbeat runs every second across 20,000 instances all started at 00:00.

- Why can this cause bursts?
- How does jitter help?
- If a process pauses for 30 seconds, should it send 30 catch-up heartbeats?

**Hint:** Synchronized instances create traffic spikes. Jitter spreads the schedule. Heartbeats usually only need current status, so skip/coalesce old ticks instead of catching up on all of them.

### Exercise 6. Idle Timeout

A connection has a 60-second idle timeout. Activity occurs at second 59 while an old timer fires at second 60.

- If the handler closes the connection immediately, what bug happens?
- What state must be checked?
- How do generation or `last-activity` timestamps help?

**Hint:** Recent activity reset the idle window. The handler checks current `last-activity` or generation and closes only if 60 seconds of inactivity truly elapsed.

### Exercise 7. Lease Expiration

A worker loses network connectivity, its lease expires and is granted to another worker, and then the old worker comes back.

- Why is a local timer not enough to stop the old worker from writing?
- How does a fencing token help?
- Where must the token be verified?

**Hint:** The old worker may not know its lease was revoked. Tokens increment on each lease grant; authoritative storage or resources reject operations carrying stale tokens.

### Exercise 8. Fake Clock Testing

Design a test for a one-shot timer that is reset three times before expiring.

- Which time points should be advanced?
- How do you prove only the newest generation callback ran?
- Should you also test the case where an old event was already enqueued?

**Hint:** Advance up to before each due time, reset generation, then advance to the final due time. Dispatch an already-enqueued stale event to verify the handler ignores stale generations.

## Takeaways

- A timer registers a trigger point; the callback runs only when the event is dispatched and the scheduler grants execution time.
- One-shot timers handle single expirations; periodic timers generate recurring cadences; condition-triggered timers use time to check or act while a predicate remains valid.
- Monotonic clocks fit timeouts and durations; wall clocks/calendars fit civil schedules.
- Fixed-rate anchors to the initial cadence; fixed-delay counts the delay after the handler finishes.
- Drift, jitter, missed ticks, and coalescing require policies matching job semantics.
- Debouncing waits for quiet; throttling caps frequency; idle timeouts check inactivity duration.
- Timer engines may use heaps, timer wheels, or shared OS mechanisms; there is no need for one thread per timer.
- Cancel/reset does not necessarily retract enqueued events; generations and state transitions drop stale callbacks.
- Timeouts and completions must compete through a consistent state transition so only one terminal outcome is accepted.
- Timer resolution does not guarantee on-time callback execution; measure lateness, queue wait, and handler duration.
- Use fake clocks and controlled schedulers to test logic, then measure in real environments to evaluate timing.
- These principles apply to **program and software runtimes in general**, independent of any specific programming language.
