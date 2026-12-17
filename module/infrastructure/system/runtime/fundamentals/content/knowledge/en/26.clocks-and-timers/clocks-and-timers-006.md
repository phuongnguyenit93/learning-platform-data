# Distinguishing Expiration Time from Task Execution Time

## 1. An Expired Timer Does Not Mean Immediate Execution

A program may set a timer to perform work after an interval: send a heartbeat, close an idle connection, retry an operation, update UI, or terminate a request that waited too long. When a timer becomes due, it is easy to picture the callback running at that exact instant. In reality, expiration time and actual task start time are two distinct milestones.

A timer typically makes a piece of work **eligible for processing**. The OS or runtime detects that the timer is due, emits a signal, or places an event into a queue. Afterward, the event loop, scheduler, or worker must pick up and dispatch the work. If the thread is busy, CPUs are under load, or the queue has backlogged items, the callback can start later.

Therefore, distinguish at least four milestones:

1. **Timer armed time:** The program asks the system to track an interval or deadline.
2. **Due/expiration time:** The point at which the time condition becomes true.
3. **Task start time:** When the callback or worker actually begins executing.
4. **Task completion time:** When the work finishes and publishes its result.

The interval between milestones 2 and 3 is dispatch delay or scheduling latency. The interval between milestones 3 and 4 is execution duration. A timer may be recorded on time by the system while the callback still runs late because the runtime has not yet had a chance to execute it.

In the **RUNTIME_FUNDAMENTALS** module, "runtime" refers to the mechanisms and services supporting the execution of **programs and software in general**, independent of any single programming language. This lesson explains clocks, timers, deadlines, and execution scheduling at the OS/runtime level, applicable to services, desktop apps, background daemons, and software with timed work.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish timer arming time, due time, start time, and completion time.
2. Explain why callbacks can run late even after a timer expires.
3. Distinguish wall clock, monotonic clock, high-resolution clock, and CPU time.
4. Select appropriate clock types for timestamps, timeouts, and deadlines.
5. Distinguish one-shot timers, periodic timers, fixed-delay, and fixed-rate.
6. Handle timers that are late, coalesced, missed, or cancelled concurrently with callbacks.
7. Measure scheduling latency, timer lateness, and execution duration.
8. Test temporal logic without relying solely on real-time waiting.

## 2. Milestones to Distinguish

A timer typically involves several milestones:

| Milestone | Meaning |
| --- | --- |
| **Created/armed** | Timer is created or successfully registered |
| **Due time** | Intended instant when the timer condition becomes true |
| **Expiration** | System observes that the timer has reached due time |
| **Notification** | System emits a notification or enqueues a timer event |
| **Dispatch** | Runtime picks the callback/task for processing |
| **Execution start** | First instruction of the task actually executes |
| **Completion** | Task finishes or publishes its result |

APIs may merge certain steps or use different names. The key point is that **due time does not equal execution start**.

### 2.1. Illustrative Timeline

~~~text
Arm timer       Due time      Notification      Start running     Complete
   |               |                |                 |                |
   v               v                v                 v                v
---+---------------+----------------+-----------------+----------------+
   t0              t1               t2                t3               t4

   <--- wait duration --->          <--- dispatch ---> <--- execution --->
~~~

For example, the program sets a 2-second timer at `t0`. At `t1`, after 2 seconds, the timer expires. The runtime enqueues the callback at `t2`. Because the event loop is busy running a long callback, the timer callback does not start until `t3` and finishes at `t4`.

Measuring only from arming time to callback start may produce a duration greater than 2 seconds. That alone does not prove the timer counter is inaccurate; the delay may sit in the dispatch phase.

### 2.2. Timer Lateness

**Timer lateness** is the delay of execution start relative to due time. Depending on measurement conventions, it can be defined as:

\[
L = t_{start} - t_{due}
\]

When L is positive, the task started late. Some systems also record notification or dispatch timestamps separately to isolate whether delay arose in the timer service or in the event loop.

### 2.3. Execution Duration

Task execution duration:

\[
D = t_{finish} - t_{start}
\]

Lateness and execution duration reveal different issues. High lateness usually points to the scheduler, event loop, or queues; high execution duration points to work inside the callback or worker.

## 3. Clocks Are the Foundation of Timers

A timer needs a clock to determine elapsed time or a target instant. Not all clocks share the same semantics.

Common types:

- **Wall clock (calendar clock):** Represents calendar date and time, such as the current date and hour.
- **Monotonic clock:** Provides values that do not go backward during timing measurements; suitable for intervals and deadlines.
- **High-resolution clock/counter:** Offers finer measurement resolution or accuracy for short intervals; check whether it is monotonic and what semantics apply.
- **CPU time:** Measures actual CPU time consumed by a process or thread, not wall-clock time waited by the user.

### 3.1. Wall Clock

The wall clock is used for calendar-meaningful timestamps, displaying date/time, and correlating with external schedules. This clock can be adjusted by administrators, time sync services, or virtualization systems.

If the wall clock jumps forward or backward, interval calculations based on two readings can become distorted. For example, an operation lasting 5 seconds while the calendar clock is stepped back 10 seconds can yield a negative difference if you simply subtract start from end.

### 3.2. Monotonic Clock

A monotonic clock is designed to measure elapsed time. Its value does not step backward under normal operation, making it suitable for:

- Operation timeouts.
- Request deadlines.
- Lock or resource wait durations.
- Measuring latency and duration.
- Relative timer schedules.

Monotonic does not mean absolutely accurate or immune to frequency discipline. Exact semantics and behavior during machine suspend depend on the platform.

### 3.3. High-Resolution Clocks

High resolution lets you observe shorter intervals. However, clock resolution does not guarantee the scheduler will run callbacks with matching precision. A counter may resolve microseconds or nanoseconds while tasks still experience milliseconds of scheduling delay.

### 3.4. CPU Time

CPU time advances when a process or thread is actually executing on a CPU. If a thread waits on I/O or sleeps on a timer, wall duration keeps increasing while CPU time barely advances.

Example:

| Quantity | Illustrative Result |
| --- | ---: |
| Wall duration | 2.5 seconds |
| CPU time | 0.08 seconds |
| Time waiting on I/O and timers | Most of the remaining time |

Measuring CPU time helps distinguish compute-heavy workloads from workloads mostly waiting on resources.

## 4. Choosing a Clock for the Purpose

A common design bug is using one clock type for every need. Choose according to data semantics:

| Need | Common Suitable Clock |
| --- | --- |
| Display date/time to users | Wall clock |
| Record historical timestamps | Wall clock, with source/timezone info if needed |
| Measure processing duration | Monotonic or performance counter with suitable semantics |
| Timeout after N seconds | Monotonic |
| Compute in-process deadlines | Monotonic |
| Measure CPU consumed | Process/thread CPU time |
| Correlate events across machines | Wall timestamps combined with time sync and causal order |

### 4.1. Do Not Use Wall Clock for Ordinary Timeouts

Suppose a program records a wall-clock start time and repeatedly checks:

~~~text
if wallClockNow() - startedAt >= timeout:
    expireRequest()
~~~

If the calendar clock is adjusted, requests can time out unexpectedly early or late. For duration-based timeouts, use a monotonic clock:

~~~text
deadline = monotonicNow() + timeout

if monotonicNow() >= deadline:
    expireRequest()
~~~

### 4.2. Converting Between Clock Domains

Wall-clock and monotonic-clock timestamps belong to different domains. Do not compare their values directly or subtract one from the other without a well-defined mapping.

If you need to display a monotonic deadline as a calendar date/time, sample a closely paired wall time and monotonic time and project relatively. However, that mapping becomes invalid if the wall clock is subsequently adjusted.

### 4.3. Clock Resolution and Clock Accuracy

- **Resolution:** Smallest step or fineness the API can represent or observe.
- **Accuracy:** Closeness to real time or a standard reference.
- **Precision:** Consistency/repeatability of measurements.
- **Latency:** Time from when a condition becomes true until the application observes or handles it.

A high-resolution clock does not imply high accuracy, and neither guarantees low latency.

## 5. Relative Timers and Absolute Timers

Timers can be armed in two ways:

- **Relative timer:** Requests execution after an interval measured from now.
- **Absolute timer:** Requests execution when a clock reaches a specific instant.

Relative timer example:

~~~text
scheduleAfter(5 seconds, callback)
~~~

Absolute timer example:

~~~text
scheduleAt(monotonicDeadline, callback)
~~~

### 5.1. Relative Timers

Relative timers fit "wait 5 more seconds," "retry after 500 ms," or "timeout after 30 seconds." Runtimes usually convert the duration into a due time on the API's underlying clock.

If each retry starts a fresh timeout, total time can exceed the overall request deadline. Thus, distinguish per-attempt timeouts from the whole-operation deadline.

### 5.2. Absolute Timers

Absolute timers fit when targeting a specific point in time, such as running a task at a calendar instant or waking when the monotonic clock reaches a precomputed deadline.

If an absolute timer uses the wall clock, clock adjustments can shift when it becomes due according to API rules. To keep deadlines immune to calendar clock changes, use a monotonic clock if supported by the platform.

### 5.3. Recomputing Remaining Time

When an operation waits across multiple stages, do not grant the full timeout again at each stage. Compute remaining time from the deadline:

~~~text
remaining = deadline - monotonicNow()

if remaining <= 0:
    timeout()
else:
    waitForNextStep(remaining)
~~~

This keeps total elapsed time within the allocated budget.

## 6. Timer Expiration and Scheduler Dispatch

When the clock reaches the due time, the timer service marks the timer expired or enqueues a notification. For the callback to execute, a thread must be awakened or a worker scheduled on a CPU.

Factors that can make a callback start late:

- The event loop is running another callback.
- The thread pool has no idle workers.
- The callback or completion queue is long.
- The scheduler has not yet granted CPU to the runnable thread.
- The thread is blocked by a lock or resource.
- The machine is under heavy CPU or I/O load.
- The system coalesces timers to reduce wakeups.
- The process is suspended or throttled by CPU quota.

### 6.1. Timer Service and Scheduler Have Different Responsibilities

The timer service determines that a timer is due and marks work ready. The scheduler chooses which thread runs. The runtime/event loop chooses which callback to dispatch on that thread.

Therefore, timer lateness can originate at multiple layers. Diagnosing it requires measuring due, notification, enqueue, dispatch, and start timestamps where supported by the platform.

### 6.2. A Runnable Thread May Still Not Run Immediately

Once a callback is enqueued and its thread becomes runnable, it still awaits CPU allocation from the scheduler. On heavily loaded systems, a delay can occur between becoming runnable and actually executing.

### 6.3. Long Callbacks Delay Other Timers

In a single-threaded event loop, the currently executing callback holds the loop until it yields control. One long callback can leave several due timers waiting in the queue undispatched.

Typical remedies are keeping callbacks short, chunking work, or offloading blocking/CPU-bound tasks to appropriate workers.

## 7. Timer Resolution Does Not Guarantee Execution Time

Timer resolution describes the fineness of setting or observing time. It is not a pledge that callbacks execute right at each tick.

For instance, an API may accept timers at 1 ms resolution. That does not guarantee the callback starts within 1 ms of due time. The scheduler, queues, system load, and timer policies can introduce larger delays.

### 7.1. Tick-Based vs. Tickless Timing

Traditional systems often relied on periodic timer ticks; modern systems may use tickless operation or program hardware timers specifically for the next target. Implementation affects resolution and wakeup cost, yet applications must still account for scheduling latency.

### 7.2. Timer Coalescing and Timer Slack

To conserve power and reduce CPU wakeups, the operating system may group nearby timers into a single wakeup within policy and delay tolerances. Some APIs let callers specify tolerance or slack.

Coalescing can deliver notifications later than due time within allowed bounds. This trades timing precision for energy efficiency.

### 7.3. Do Not Request High Precision Unless Needed

If a task only needs to run roughly every minute, requesting microsecond precision adds overhead without value. Choose precision matching the real contract.

## 8. One-Shot Timers

A one-shot timer expires once and then completes or transitions to inactive per API semantics.

Examples:

- Request timeouts.
- Closing idle connections.
- Waking a process to flush a batch.
- Displaying a reminder after a delay.

### 8.1. Lifecycle

~~~text
CREATED -> ARMED -> EXPIRED -> NOTIFIED -> HANDLED
                 \-> CANCELLED
~~~

This is a conceptual state machine. An expired timer may already have placed its callback into a queue; cancelling after that point does not necessarily remove a callback that is already dispatched or ready.

### 8.2. Cancelling a Timer

Cancelling a timer before due time usually prevents future notifications under API contracts. However, if the timer already expired or the callback is queued, the application must check state when the callback runs.

### 8.3. Generation Tokens

If a request object reuses the same slot for multiple timers, an old callback can arrive later and mistakenly act on a newer registration. Attaching a generation or unique timer ID lets the callback verify it still belongs to the current registration.

## 9. Periodic Timers

A periodic timer generates repeated expirations at a cadence. Examples:

- Sending heartbeats.
- Collecting metrics.
- Refreshing caches.
- Running health checks.
- Performing maintenance tasks.

It is essential to define which milestone the period is measured from and how late runs are handled.

### 9.1. Fixed-Delay

With fixed-delay, the next run is scheduled after the current one completes:

\[
t_{next} = t_{finish} + P
\]

where P is the pause interval after each execution. If execution time varies, run times shift along real time.

### 9.2. Fixed-Rate

With fixed-rate, due times are anchored to a periodic schedule:

\[
t_n = t_0 + nP
\]

where `t0` is the anchor time and P is the period. A late callback does not automatically push the entire future schedule forward; the system needs a policy for missed periods.

### 9.3. Comparison

| Characteristic | Fixed-Delay | Fixed-Rate |
| --- | --- | --- |
| Reference for next run | After previous run finishes | Anchored to initial schedule |
| Effect of execution time | Shifts subsequent runs | Does not necessarily shift future due times |
| Risk | Drift relative to wall schedule | Catching up many periods or building work backlog |
| Suitable for | Work needing a rest gap after each run | Work needing a steady cadence |

Neither is universally superior. Choose based on whether you need fixed spacing between starts, a fixed gap after completion, or schedule alignment to fixed anchors.

## 10. Drift and Execution Longer Than the Period

**Drift** is cumulative deviation between the desired schedule and actual run times. With fixed-delay, long callbacks or late dispatches push subsequent runs progressively further from the initial cadence.

With fixed-rate, if execution exceeds the period, the system must decide what happens to periods that became due while the previous callback was still running.

### 10.1. Policies for Missed Periods

- **Queue all:** Queue each missed period; can build a large backlog.
- **Coalesce:** Combine multiple missed periods into one execution.
- **Skip missed ticks:** Discard missed periods and wait for a future period.
- **Catch up:** Run a number of missed periods to catch up to schedule, usually bounded.
- **Allow overlap:** Permit concurrent executions if the work is safe.

### 10.2. Prevent Catch-Up Overload Loops

If a callback takes 10 seconds while the period is 1 second, 10 or more periods accumulate. Unbounded catch-up can slow the system down even further. Bound catch-ups, coalesce, or skip per business semantics.

### 10.3. Avoid Unintended Overlap

If a previous execution has not finished when the timer fires again, two executions may mutate the same resource or send duplicate heartbeats. If the work is neither reentrant nor idempotent, use a lock, an in-flight flag, or a skip/coalesce policy.

## 11. Timeouts and Deadlines

A timeout is usually the maximum duration an operation waits for a condition. A deadline is the final instant by which work or a request must finish.

### 11.1. Per-Step Timeouts

A request may perform several operations: acquiring a connection, querying, calling a downstream service, and writing results. If each step gets its own full timeout, total duration can exceed the intended limit.

### 11.2. Request-Wide Deadlines

Compute the deadline once from a monotonic clock and pass it down through layers:

~~~text
deadline = monotonicNow() + totalBudget

callA(deadline)
callB(deadline)
callC(deadline)
~~~

Each layer computes remaining time before waiting or calling dependencies. This prevents a step from consuming time after the total budget is exhausted.

### 11.3. Timeouts Are Competing Events

An operation may complete right as the timeout timer expires. The runtime may receive both completion and timeout notifications. Applications need a state machine so only one final outcome is accepted:

~~~text
PENDING -> COMPLETED
PENDING -> TIMED_OUT
PENDING -> CANCELLED
PENDING -> FAILED
~~~

Late-arriving events must be recognized as stale or duplicate. Never return two results or free a buffer while an operation is still using it.

### 11.4. Timeout Does Not Prove the Operation Never Happened

A client timeout can happen after the server already committed or a device executed the command. When outcomes are ambiguous, use operation IDs, idempotency keys, or status-query APIs rather than blind retries.

## 12. Sleep vs. Timer Callbacks

Sleep usually pauses the current thread for at least a duration per API contract. Once the wait expires, the thread becomes eligible to run again; it still waits for the scheduler to assign CPU time.

Timer callbacks may be dispatched on an event loop or a separate worker. Thus:

- Sleep keeps the calling thread waiting.
- Timer callbacks let the coordinating thread continue doing other work.
- Both can start later than the requested interval.
- Sleep does not create a business event or carry payload on its own.

### 12.1. Sleep Is Not Synchronization

Using `sleep` to guess that another thread has finished is unsafe. System load, scheduler decisions, and execution time vary. To wait for a condition, use an event, condition variable, future, semaphore, or proper synchronization primitive.

### 12.2. Sleep Is Usually a Minimum Wait Time

A request to sleep 10 ms usually does not guarantee the thread resumes at exactly 10 ms. It becomes runnable after that duration and runs later when scheduled.

### 12.3. Avoid Busy-Waiting for Ordinary Timers

Looping continuously reading the clock until a deadline consumes CPU and raises load. Busy-waiting fits only very specialized ultra-low-latency cases where cost is measured and controlled; most applications should use timers or wait primitives.

## 13. Timers in an Event Loop

An event loop typically manages timers alongside I/O, completions, and internal callbacks. Each timer has a due time; the loop waits in a poller until the earliest deadline or until awakened.

Conceptual loop:

~~~text
while running:
    runReadyCallbacksWithinBudget()
    processCompletionsWithinBudget()
    processDueTimers()

    nextDue = earliestTimerDeadline()
    timeout = remainingUntil(nextDue)
    poller.wait(timeout)
~~~

### 13.1. Timer Queues

Runtimes may use min-heaps, timer wheels, hierarchical structures, or OS mechanisms to manage large numbers of timers. The data structure affects costs for registering, cancelling, and finding the earliest due timer.

Applications usually do not need to know internal structures, but must understand constraints: resolution, dispatch latency, timer volume, and coalescing policies.

### 13.2. Timers Should Not Block the Event Loop

When a timer expires, its callback should be short. Blocking I/O or heavy computation inside the callback prevents the loop from processing other timers and I/O. Split work into smaller slices or offload to a worker pool.

### 13.3. Callback Queues Can Add Delay

Even when the poller wakes the loop on time, a timer callback may sit behind many other callbacks. Fairness policies and per-tick budgets prevent one work source from starving timers.

### 13.4. Timer Callbacks May Need to Check State

A request may finish before its timeout callback is dispatched. When the callback runs, it must verify whether the request is still `PENDING` or already `COMPLETED`, rather than assuming the timer firing means the request is still active.

## 14. Timer Coalescing and Missed Ticks

Timer coalescing occurs when the system groups nearby timers to reduce CPU wakeups. A missed tick is a periodic occurrence that became due before the application processed it ahead of the next period.

### 14.1. When Coalescing Fits

For statistics or refreshes that do not need exact per-period execution, batching runs saves power and avoids backlogs. For instance, if a cache needs refreshing "at least once a minute," a single refresh after a busy burst may suffice.

### 14.2. When Coalescing Does Not Fit

If each period represents a billing cycle, simulation step, or mandatory sample, coalescing can destroy semantics. Store period counts, sequences, or explicit event histories instead.

### 14.3. Distinguish Timer Ticks from Business Work

A timer tick only signals that it is time to check or run. It is not equivalent to a durably recorded unit of work. If periods must not be lost, persist schedules and job state outside the timer mechanism.

## 15. Suspend, Resume, and System Idle Time

When a computer or device suspends, processes cannot run normally. After resume, due timers may run late or follow specific clock semantics.

### 15.1. Clocks Can Handle Suspend Differently

Some monotonic clocks measure time only while the system is active, excluding suspend intervals; others count sleep time too. On Linux, for example, `CLOCK_MONOTONIC` and `CLOCK_BOOTTIME` differ across suspend intervals. Other operating systems have their own APIs and semantics.

### 15.2. Choose by Business Meaning

- If you need "after 30 seconds of active CPU/system time," choose a clock excluding suspend if supported by the platform.
- If you need "no later than 30 elapsed seconds even if the machine sleeps," choose a clock/timer counting suspend time.
- If you need to run on a calendar schedule, use wall-clock scheduling and handle clock adjustments.

### 15.3. Resume Can Trigger Many Overdue Tasks

Upon resume, many timers may have expired. The runtime or application needs a policy to catch up, skip, coalesce, or run once to update state. Avoid blindly firing a huge burst of overdue callbacks without bounds.

## 16. Clock Adjustments and Time Synchronization

Wall clocks may be adjusted to stay synchronized with external time sources. Adjustments can be:

- **Step:** Jumping directly to a new value.
- **Slew:** Adjusting clock rate over time to gradually reduce discrepancy.

### 16.1. Steps Can Corrupt Wall-Duration Measurements

If the clock jumps backward, timestamp differences can be negative; if forward, durations can appear longer than reality. Use a monotonic clock for measuring durations within a process.

### 16.2. Slews Can Also Alter Clock Rate

A clock may not jump backward while its advancement rate is gently modified. For ordinary deadlines, monotonic clocks remain preferable to wall clocks; for high-precision measurements, understand the platform's clock behavior.

### 16.3. Wall-Clock Schedules Need Policies for Time Changes

A job running daily at 02:30 may hit a nonexistent or repeated hour during timezone/DST transitions in DST regions. Define whether to run once, skip, or pick a specific occurrence per business rules.

## 17. Timers and Time in Distributed Systems

A monotonic clock is meaningful only within its machine or process clock domain. You cannot take a monotonic value from machine A and compare it directly against machine B's monotonic clock.

### 17.1. Wall Clocks Can Diverge Across Machines

Even synchronized clocks across machines retain error bounds. A larger timestamp does not automatically prove an event occurred causally later.

### 17.2. Propagating Deadlines Over a Network

When sending a deadline to another service, choose a clear representation:

- Transmit remaining time, decrementing for time spent at each hop.
- Transmit a wall-clock deadline with explicit clock-skew assumptions.
- Use per-hop timeouts bounded by an overall budget.

Systems with tight deadlines must account for network latency, clock skew, and processing time. Never assume machines share a global monotonic clock.

### 17.3. Logical Clocks and Causality

Logical clocks or sequence numbers represent causal ordering among events without relying entirely on wall clocks. They do not measure physical elapsed time, yet are indispensable when analyzing distributed message and event ordering.

### 17.4. Network Timeouts Do Not Prove the Server Stopped

A client timing out only knows it did not receive a result in time. The server may still be processing or may already have committed. Use cancellation protocols, operation IDs, idempotency, and status queries to handle ambiguous outcomes.

## 18. Deadline Propagation Across Layers

A request often crosses multiple components. If each component arms an independent timer without sharing a budget, total time can exceed the target.

Example:

~~~text
Request budget: 5 seconds
    |
    +-- acquire connection: 1 second
    |
    +-- query database: 3 seconds
    |
    +-- call dependency: remaining budget
    |
    +-- serialize and respond: remaining budget
~~~

### 18.1. Propagate Deadlines Instead of Re-Arming Timeouts

Each layer receives the deadline or remaining budget and recalculates before waiting. This prevents each layer from spending a full timeout and blowing the end-to-end latency budget.

### 18.2. Reserve Time for Cleanup and Response

If the deadline governs when the user receives a response, reserve part of the budget for serialization, essential logging, and sending the reply. If the last dependency consumes all remaining time, the request may succeed internally yet fail to reply on time.

### 18.3. Request Deadlines vs. Background Work Deadlines

When a client times out, background work may continue if business logic permits. In that case, transition to an explicit job model with its own ID and status rather than silently keeping an expired synchronous request alive.

## 19. Cancellation and Timer-vs.-Completion Races

Timeouts are often implemented with timer callbacks. Yet the primary operation can finish at nearly the same time as the timer.

Example:

1. The request is `PENDING`.
2. I/O completion is enqueued.
3. The timeout timer also expires and is enqueued.
4. The event loop dispatches one of them first.
5. The other event is dispatched afterward.

### 19.1. State Machine

~~~text
             +--> COMPLETED
PENDING -----+--> TIMED_OUT
             +--> CANCELLED
             +--> FAILED
~~~

Only one terminal transition from `PENDING` is allowed. Enforce this with compare-and-set, a lock, or single-threaded event-loop ownership.

### 19.2. Cancelling the Timer After Completion

When a request finishes, cancel its timer if possible to avoid unnecessary callbacks. Even then, the callback may already be queued. The callback must check request state before acting.

### 19.3. Completion After Timeout

If timeout wins, a late completion must not revert the request back to `COMPLETED`. Still, the completion may deliver resources needing release or results to save for a background job. Handle it according to ownership contracts.

### 19.4. Timer IDs and Generations

Timer IDs/generations distinguish a callback from an earlier registration from a new timer placed on the same object. This is especially critical when request objects or slots are reused.

## 20. Measuring and Diagnosing Timer Latency

To understand why a callback ran late, measure multiple milestones within the same appropriate clock domain:

| Metric | Meaning |
| --- | --- |
| **Due time** | Scheduled expiration point of the timer |
| **Expiration latency** | Delay from due time until timer service detects expiration |
| **Notification latency** | Delay until notification is emitted or enqueued |
| **Queue delay** | Time the event spends waiting in a queue |
| **Scheduling latency** | Time from runnable task/thread until actual CPU execution |
| **Timer lateness** | Time from due time to execution start |
| **Callback duration** | Execution duration of the callback |
| **Completion delay** | Time from callback finish until result is dispatched/observed downstream |

### 20.1. Use Percentiles, Not Just Averages

A timer can fire on time most of the time yet occasionally lag heavily. Track p50, p95, p99, and maximum lateness alongside sample counts. Low averages can hide tail spikes causing timeouts or missed deadlines.

### 20.2. Correlation IDs

Attach timer IDs, request IDs, task IDs, and generations to connect due events to actual callbacks. Do not log bare "timer fired" messages lacking entity context.

### 20.3. Measure Within the Same Clock Domain

Compare due time and execution start using the same clock type or a sound mapping. Never subtract a monotonic timestamp from a wall timestamp.

### 20.4. Tracking Sources of Queue Delay

If the timer service emits notifications on time yet callbacks start late, measure queue depth, callback duration, event-loop lag, worker utilization, and CPU contention to locate the bottleneck.

## 21. Designing Reliable Timers

A reliable timer defines a clear contract:

- Which clock domain is used?
- Is the timer relative or absolute?
- Does the due time have a tolerance?
- Is the callback dispatched on the loop or a worker?
- If the callback runs late, is it still useful?
- If multiple periods are missed, do we queue, coalesce, skip, or catch up?
- Does cancelling the timer guarantee the callback has not been dispatched?
- Can a callback run concurrently with the previous execution?
- How does shutdown handle pending timers?

### 21.1. Keep Callbacks Short

Callbacks should perform only the minimum work required to update state or schedule the next step. Heavy compute and blocking I/O should be split or offloaded.

### 21.2. Set Bounds on Periodic Work

Periodic tasks need overlap, catch-up, and backlog policies. Without them, one slow execution can trigger cascading overlaps.

### 21.3. Use Absolute Deadlines for Steady Cadences

When a steady rhythm is needed, compute due times from an origin anchor rather than adding the period to actual callback completion times. Then decide how to handle missed periods.

### 21.4. Timer Cleanup

When a request or component terminates, cancel timers and drop callback references if no longer needed. If already queued, callbacks must still verify state before accessing objects.

## 22. Testing Temporal Logic

Tests relying on real sleeps tend to be slow and flaky as schedulers, CI load, and timer resolutions vary.

### 22.1. Fake Clocks

A fake clock tests logic by explicitly advancing simulated time:

~~~text
clock = FakeMonotonicClock(start = 0)
timer = scheduleAt(clock.now() + 10, callback)

clock.advance(9)
assert(callbackNotRun)

clock.advance(1)
runReadyTasks()
assert(callbackRan)
~~~

Fake clocks verify due-time conditions, timeouts, and state transitions without waiting 10 real seconds.

### 22.2. Deterministic Schedulers

A test scheduler controls dispatch ordering among timers, completions, and cancellations. This helps test races: timeout arriving before completion, completion arriving before timeout, or both queued together.

### 22.3. Integration Tests with Real Timers

Fake clocks do not test OS or real scheduler delays. Keep integration tests to measure lateness under load, busy event loops, and suspend/resume scenarios if supported by the product.

### 22.4. Do Not Assert Exact Execution at Due Time

Tests should verify the real contract: callbacks never fire early and eventually execute within a reasonable tolerance, or timeouts trigger within bounds. Avoid asserting exact precision the API never promises.

## 23. End-to-End Example: Network Request Timeout

A request calls a dependency with a 3-second overall deadline:

~~~text
start = monotonicNow()
deadline = start + 3 seconds
state = PENDING

timer = scheduleAt(deadline, onTimeout)
submitNetworkOperation(request, onCompletion)

onTimeout():
    if transition(PENDING, TIMED_OUT):
        requestCancellation()
        notifyCallerTimeout()

onCompletion(result):
    if transition(PENDING, COMPLETED):
        cancelTimer(timer)
        returnResult(result)
    else:
        releaseLateResult(result)
~~~

### 23.1. What Happens When the Timeout Callback Runs Late?

Suppose the due time is 3 seconds, yet the event loop is busy until 3.4 seconds before dispatching the timeout. The request may stay `PENDING` during that gap. When the callback runs, the system transitions to `TIMED_OUT` and requests cancellation.

If the deadline is a strict contract, the calling layer may need to check `monotonicNow()` before accepting completion so results past the deadline are not returned. Clarify whether the deadline applies to internal completion or when the caller receives the reply.

### 23.2. What Happens When Completion Arrived First but Dispatched Late?

Completion may have occurred before the deadline while sitting in the queue past the deadline. If the contract depends on when the operation finished, use reliable completion timestamps or source status. If it depends on when the application processed the result, late dispatch may cause the request to time out.

These two definitions differ; APIs and business requirements must pick one clearly.

## 24. End-to-End Example: Periodic Job

A service collects metrics every 10 seconds. Sometimes execution takes 2 seconds; sometimes it takes 14 seconds.

### 24.1. Using Fixed-Delay

The next run is scheduled 10 seconds after the callback completes. When work takes 2 seconds, starts are roughly 12 seconds apart. When work takes 14 seconds, starts are roughly 24 seconds apart.

### 24.2. Using Fixed-Rate

Due times anchor every 10 seconds from the origin. When work takes 14 seconds, the next period becomes due before the current one finishes. You must skip, coalesce, catch up, or allow overlap.

### 24.3. Appropriate Policy

If metrics only require a recent sample, coalescing or skipping missed periods makes more sense than running a catch-up burst. If every period is a mandatory simulation step, track period numbers and apply bounded catch-up.

## 25. Common Misconceptions

**Misconception 1 — "Once a timer expires, the callback runs immediately."**  
Timers only mark work eligible; the event loop and scheduler still have to dispatch it.

**Misconception 2 — "1 ms timer resolution means callbacks run within 1 ms."**  
Resolution is not a scheduling latency guarantee.

**Misconception 3 — "Wall clock is always fine for timeouts."**  
Wall clocks can be adjusted; monotonic clocks are better suited for durations and deadlines.

**Misconception 4 — "Monotonic clocks are perfectly accurate."**  
They provide more stable elapsed-time semantics than wall clocks, yet still have accuracy, resolution, and error bounds.

**Misconception 5 — "`sleep(100 ms)` guarantees the thread resumes in exactly 100 ms."**  
The thread typically only becomes eligible after the wait and still awaits the scheduler.

**Misconception 6 — "Fixed-rate and fixed-delay are identical."**  
Fixed-delay measures the next run from prior completion; fixed-rate anchors to a periodic timeline.

**Misconception 7 — "Periodic timers automatically handle all missed periods properly."**  
Runtimes may coalesce, queue, drop, or behave per API policy. Applications must define the contract.

**Misconception 8 — "Cancelling a timer always removes its callback."**  
The callback may already be expired or queued; state must be verified when the callback executes.

**Misconception 9 — "Timeout means the operation never happened."**  
The operation may have completed with its reply arriving late or undispatched.

**Misconception 10 — "Two machines can compare monotonic timestamps directly."**  
Monotonic clocks belong to separate clock domains; distributed correlation requires wall time with error awareness or causal order.

**Misconception 11 — "Timer callbacks can perform arbitrary work."**  
Long callbacks delay other timers and I/O sharing the same event loop.

**Misconception 12 — "Testing timers requires sleeping the full duration."**  
Fake clocks and controlled schedulers test logic quickly and reliably; real timers still need separate integration testing.

## 26. Knowledge Self-Check

### Scenario A: Late Callback Execution

A timer is set for 5 seconds, yet the callback starts after 5.8 seconds. Does that necessarily mean the clock is wrong?

**Hint:** No. The timer may have expired on time while the event loop or scheduler dispatched it late. Measure due time, notification, and execution start to separate them.

### Scenario B: Clock Adjustment

A request timeout is computed using the wall clock. The system clock is stepped backward. What can happen?

**Hint:** The timeout may be stretched or duration calculations corrupted. Use a monotonic clock for relative deadlines.

### Scenario C: Fixed-Delay

A job runs for 3 seconds with a 10-second fixed-delay. From what point is the next run calculated?

**Hint:** From when the current execution completes, plus 10 seconds.

### Scenario D: Late Fixed-Rate

A task runs every second, yet one run takes 5 seconds. Why is a missed-tick policy needed?

**Hint:** Multiple due times elapsed while the callback was running. Decide whether to queue, coalesce, skip, catch up, or overlap per business needs.

### Scenario E: Timeout and Completion Together

A timeout timer and an I/O completion are both in the event queue. How do you avoid returning two results?

**Hint:** A state machine allows only one terminal transition from `PENDING`; the second callback checks state and handles itself as a stale event.

### Scenario F: Machine Suspend

A 60-second deadline is set and the laptop sleeps for 10 minutes. Upon resume, should the timer be treated as overdue?

**Hint:** Depends on whether the clock/timer API counts suspend time and the business contract. Pick the clock matching the intended meaning of elapsed time.

### Scenario G: Measuring CPU vs. Wall Duration

A task takes 10 seconds of wall time while using only 0.2 seconds of CPU time. What can be inferred?

**Hint:** Most of the time was spent waiting on I/O, timers, locks, or other resources; a wait breakdown is needed.

### Scenario H: Testing Timers

A unit test must verify a callback runs only after 30 minutes. Is it necessary to wait 30 real minutes?

**Hint:** No. Use a fake clock to advance time and a test scheduler; add separate integration tests for real system timers.

## 27. Core Takeaways

**Expiration time determines only when work becomes eligible for processing; execution time depends on notification, queues, the event loop, and the scheduler.**

- Distinguish arming time, due/expiration, notification, dispatch, execution start, and completion.
- Timer lateness differs from execution duration; measure them separately to find the true bottleneck.
- Wall clocks are for calendar times; monotonic clocks fit timeouts, deadlines, and durations.
- Clock resolution does not guarantee corresponding callback dispatch latency.
- Relative timers measure waiting intervals; absolute timers target specific instants.
- Fixed-delay schedules the next period from completion; fixed-rate anchors periods to the original timeline.
- Missed ticks require explicit queue, coalesce, skip, catch-up, or overlap policies.
- Sleep does not replace synchronization; threads still wait on the scheduler after sleeping.
- Suspend/resume, clock adjustments, and cross-machine skew can change temporal semantics.
- Timeouts racing with completions require state machines, operation IDs, and late-event handling.
- Fake clocks and deterministic schedulers test timing logic; real timers require integration testing for lateness.

Good temporal design explicitly establishes clock domains, deadlines, and late-task policies. This lets programs meet timing contracts without falsely assuming timers make callbacks run instantaneously. This is foundational knowledge for **program and software runtimes in general**, independent of programming language.
