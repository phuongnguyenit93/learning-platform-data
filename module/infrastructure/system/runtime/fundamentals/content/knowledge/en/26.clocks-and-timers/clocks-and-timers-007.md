# Sleep, Timeouts, and Deadlines in Execution Flows

## Learning Objectives

Within the **Clocks and Timers** chapter of **RUNTIME_FUNDAMENTALS — Understanding Language-Agnostic Runtime Concepts**, this lesson helps you:

1. Distinguish sleep, yield, wait, timeout, and deadline.
2. Understand why sleep usually sets only the earliest eligible resumption time, without guaranteeing the thread resumes at that exact instant.
3. Distinguish monotonic clocks from wall clocks and pick the right clock for measuring time, timeouts, or calendar schedules.
4. Design relative timeouts and absolute deadlines for a single operation or an entire request.
5. Properly handle early wakeups, spurious wakeups, cancellations, and timeout-vs.-completion races.
6. Choose fixed-delay, fixed-rate, and policies for late periodic timers.
7. Avoid mistakes such as sleeping for synchronization, accumulating timing errors, unit overflows, and waiting past deadlines.
8. Measure timer latency and test timing behavior under realistic load conditions.

> **Scope:** "Runtime" in this module refers to the execution environment of **programs and software in general**, not specific to any single programming language. Sleep and timers may be provided by the runtime, standard library, operating system, or hardware. Accuracy, resolution, and behavior across machine sleep/suspend depend on the specific clock and API.

## 1. Why Do Programs Need Sleep and Timers?

A program does not always need to run continuously. It may need to:

- Wait an interval before retrying an operation.
- Wait for a device or service to respond.
- Execute periodic tasks.
- Limit how long a request or operation runs.
- Wake a worker at a scheduled time.
- Temporarily yield the CPU so other work can execute.

Runtimes and operating systems provide timing mechanisms to express these needs. However, **when a thread becomes eligible to continue** and **when the scheduler actually grants CPU to that thread** are two separate things.

A `sleep` call usually asks the system not to schedule the thread for at least the specified duration. Once that duration expires, the thread returns to a runnable state; it still has to wait for the scheduler to allocate CPU time.

~~~mermaid
flowchart LR
    A["Running thread"] --> B["Request sleep"]
    B --> C["Blocked / timer wait"]
    C --> D["Timer expires"]
    D --> E["Runnable"]
    E --> F["Scheduler grants CPU"]
    F --> G["Thread resumes"]
~~~

Therefore, sleeping for 100 ms does not mean the thread will certainly resume after exactly 100 ms. It can run later due to timer granularity, the scheduler, CPU contention, or other system activity.

## 2. Sleep, Yield, Wait, and Timeout Differ

APIs may use different names, yet their purposes must be distinguished:

| Mechanism | Meaning | What Causes Work to Resume? |
| --- | --- | --- |
| **Sleep** | Pause a thread or task for a duration | Duration expires or wakeup mechanism per API |
| **Yield** | Relinquish the current execution slot to other work | Scheduler re-selects work; resumption time is unguaranteed |
| **Wait** | Wait for a condition, event, or resource | Predicate becomes true, signal, completion, or cancellation |
| **Timed wait** | Wait for a condition with a time limit | Condition occurs or timeout expires |
| **Timeout** | Limit on waiting/executing an operation | When time runs out, API returns a timeout status per contract |
| **Deadline** | Final point in time by which work may continue or must finish | Work finishes before deadline or deadline expires |

### Sleep Is Not Waiting for a Condition

Sleep waits only for time. It has no awareness of whether a business condition has been satisfied.

For instance, if a thread sleeps 500 ms waiting for another worker to finish, the worker might finish in 10 ms while the thread keeps sleeping for most of the remaining interval. Conversely, the worker might still not be done after 500 ms.

If your goal is waiting for a result, use a future, event, condition variable, semaphore, join, or suitable primitive. A timed wait bounds the wait duration, yet you still must re-check the condition upon waking.

### Yield Is Not Sleep

Yield typically tells the scheduler the current thread is willing to give up its turn to another thread. It does not establish a minimum sleep duration. If no other eligible work exists, the thread may resume almost immediately.

Do not use `yield` as a timer or assume it waits for a specific number of milliseconds.

## 3. Sleep Does Not Guarantee Exact Resumption Time

Suppose a thread requests a 20 ms sleep. After that interval, a timer may mark the thread runnable. Yet when the thread actually runs again depends on:

- What the scheduler is currently running.
- Number of available logical CPUs.
- Thread priorities and scheduling policies.
- Other runnable threads.
- Interrupts, kernel work, and system load.
- Timer resolution and coalescing mechanisms.
- Whether the runtime adds an extra queue or dispatch step.

Thus, sleep is generally defined as **not resuming before the requested time**, not as a promise to resume at that exact instant.

### Wakeup Latency

You can distinguish:

- **Requested duration:** The duration passed to sleep.
- **Timer expiry:** When the timer expires on the underlying clock.
- **Runnable delay:** Time from timer expiry until the thread is marked runnable or enqueued.
- **Wake-to-run latency:** Time from becoming runnable until the scheduler actually grants CPU.
- **Observed sleep duration:** Actual measured time from before sleep until the thread resumes.

Observed sleep duration is usually larger than requested duration. If an application has strict latency requirements, measure the real distribution rather than trusting the number passed to `sleep`.

## 4. Timer Resolution and Timer Accuracy

Separate two concepts:

- **Timer resolution:** The finest time step the system can represent or schedule.
- **Timer accuracy/precision:** How closely the timer actually expires or its callback is processed relative to the target time.

A system may represent time in nanoseconds without `sleep(1 ns)` waking a thread in exactly one nanosecond.

Accuracy is also influenced by:

- The clock source and how the OS reads it.
- Timer queues and hardware resolution.
- Timer coalescing for energy savings.
- Scheduler latency.
- Virtualization or container host load.
- Runtime event loops and callback queues.

### Timer Coalescing

The operating system may batch nearby timers together to wake the CPU fewer times. This saves energy, though callbacks may run slightly later than requested.

For background work without strict timing needs, coalescing is usually beneficial. For real-time systems or hardware control, use APIs and timer configurations offering appropriate guarantees.

Do not request ultra-high resolution unless the workload requires it; doing so can increase wakeups and power draw without improving observable outcomes.

## 5. Wall Clock and Monotonic Clock

Programs typically need two distinct kinds of time:

### Wall Clock (Real-Time Clock)

The wall clock represents calendar date and time, usually used for:

- Displaying timestamps to users.
- Recording when events occurred.
- Scheduling by calendar date or local time.
- Handling calendar expiration dates.
- Correlating logs across systems when clocks are synchronized.

Wall clocks can be adjusted by NTP, administrators, configuration changes, or virtualization systems. Time can jump forward or backward; timezones and daylight saving time also affect local date/time interpretation.

### Monotonic Clock

A monotonic clock is designed to measure elapsed time without moving backward due to wall-clock adjustments. It fits:

- Measuring elapsed time.
- Computing timeouts.
- Computing internal deadlines.
- Measuring latency and processing durations.
- Scheduling relative intervals.

Example:

~~~text
start = monotonic_now()
perform_operation()
elapsed = monotonic_now() - start
~~~

Do not use a wall clock to measure elapsed time if the system clock can be adjusted while the operation runs.

### Selection Table

| Need | Suitable Clock Type |
| --- | --- |
| "Run at 09:00 tomorrow" | Wall clock / calendar time |
| "Wait at most 3 seconds" | Monotonic clock |
| "How long has the request been running?" | Monotonic clock |
| "At what date/time did the event occur?" | Wall clock, storing appropriate timezone/UTC |
| "How much time remains before internal deadline?" | Monotonic clock |
| "Maintenance schedule every Sunday at 02:00" | Calendar scheduler handling timezone and DST |

## 6. Monotonic Clocks May Handle Suspend Differently

Not all monotonic clocks behave identically when a machine sleeps or suspends.

Some clocks measure time only while the system is active; others keep counting while suspended. Exact API names and behavior depend on the OS.

Clarify requirements:

- If a laptop suspends for 30 minutes, should a 5-minute deadline be treated as expired?
- Does an embedded device's timer keep running in sleep states?
- Should a distributed lease count machine suspend time?
- Should a periodic task catch up after the machine wakes?

If suspend time must be included, select a clock/API with those semantics. If you only want active system/CPU time, a clock excluding suspend may fit better.

Never assume every API named "monotonic" treats suspend identically. Read the platform contract and test on target hardware.

## 7. Relative Timeouts and Absolute Deadlines

A **relative timeout** specifies the maximum duration allowed for waiting, e.g., 2 seconds.

An **absolute deadline** specifies the final point in time, e.g., instant `D`.

The two can be converted:

\[
D = T_{\text{now}} + B
\]

where `B` is the remaining timeout budget and `T` is current time on the monotonic clock.

Across multiple steps, compute the deadline once and recompute remaining time before each step:

\[
B_{\text{remaining}} = \max(0, D - T_{\text{now}})
\]

~~~text
deadline = monotonic_now() + total_timeout

step_1(timeout = remaining(deadline))
step_2(timeout = remaining(deadline))
step_3(timeout = remaining(deadline))
~~~

If each step receives the full initial timeout again, total time can exceed what the caller intended.

### Time Budget Example

A request has a 1-second deadline:

| Phase | Time Used | Remaining Budget |
| --- | ---: | ---: |
| Start | 0 ms | 1,000 ms |
| Queue wait | 120 ms | 880 ms |
| Connect | 180 ms | 700 ms |
| Send request | 20 ms | 680 ms |
| Wait for server | 450 ms | 230 ms |
| Receive and process response | 180 ms | 50 ms |

Sub-steps must consume the remaining budget rather than restarting a 1-second clock. Once the deadline expires, the system must stop starting new steps and perform cancellation/cleanup per contract.

## 8. Sleeping for a Duration vs. Sleeping Until a Deadline

There are two common ways to wait:

### Sleep for a Duration

~~~text
sleep(100 ms)
~~~

This requests a relative wait. If work occurs before and after sleeping, actual cycle time accumulates processing time and scheduler delay.

### Sleep Until a Deadline

~~~text
deadline = monotonic_now() + 100 ms

while true:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        break
    sleep(remaining)
~~~

This pattern uses a deadline to avoid drift from prior steps. In practice, sleep may wake early or late; the loop re-checks remaining time and exits once the deadline has passed.

When waiting for a condition, use a timed wait on an appropriate primitive instead of repeated sleeps. After every wakeup, check both the predicate and the deadline.

## 9. Timeouts in Condition-Wait Loops

A common bug is passing the full timeout after every wakeup:

~~~text
while not condition():
    wait(timeout = 1 second)
~~~

If `wait` wakes spuriously or on a signal that leaves the predicate false, the loop restarts a fresh 1-second wait. Total waiting time can stretch indefinitely.

The safer pattern anchors to one deadline:

~~~text
deadline = monotonic_now() + 1 second

while not condition():
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        return timeout
    wait(timeout = remaining)

return success
~~~

Condition variables typically require checking the predicate under a mutex, with `wait` atomically releasing the mutex and sleeping per primitive semantics. Upon waking, re-acquire the mutex and re-test the predicate inside the loop.

### Spurious Wakeups

A timed wait can return even when the condition is not satisfied. This may be due to a spurious wakeup, a competing signal, or another thread modifying state before the waiter runs again.

Never treat "`wait` returned" as "the condition is true." Only the predicate determines whether work can proceed.

## 10. Timeout and Cancellation

A timeout is the expiration of allowed time; cancellation is an explicit request to stop work. The two are related, not identical.

On timeout:

1. Mark the operation as expired.
2. Do not initiate new steps.
3. Propagate cancellation to tasks or I/O if supported by the API.
4. Wait for or track completion/cancellation per contract.
5. Close or release resources once no operation uses them.
6. Record the final status.

An active sleep may be interruptible or cancellable depending on the API. Some APIs return early with remaining time; others raise or return an error status. Do not assume all sleep APIs cancel identically.

### Timeout Does Not Prove External Work Stopped

The caller's deadline can expire while a server, device, or background thread is still processing. If the operation has side effects, the caller must handle ambiguous outcomes, idempotency, or status checks before retrying.

## 11. Periodic Timers: Fixed Delay and Fixed Rate

A periodic timer can be scheduled in two common ways.

### Fixed Delay

The next run is scheduled after the current run completes plus a delay interval:

~~~text
run()
wait(interval)
run()
wait(interval)
...
~~~

If each execution takes 200 ms and the interval is 1 second, the gap between consecutive starts is roughly 1.2 seconds plus scheduler delay.

Fixed delay fits when you want a rest gap after each completion and do not need to stay locked to an absolute cadence.

### Fixed Rate

Executions anchor to expected schedule points:

~~~text
next_deadline = start_time

while active:
    next_deadline = next_deadline + interval
    run()
    wait_until(next_deadline)
~~~

Fixed rate fits when preserving a steady periodic cadence. However, if one execution runs longer than `interval`, the next target may already be past due when the previous run finishes.

### Comparison

| Characteristic | Fixed Delay | Fixed Rate |
| --- | --- | --- |
| Reference for next run | From previous completion | Anchored to initial schedule/marks |
| Long processing time | Stretches the cycle | Can miss the next deadline |
| Long-term drift | Does not adhere to an absolute cadence | Reduces drift relative to intended schedule |
| Policy when late | Usually just waits `delay` after completion | Must choose skip, catch-up, overlap, or reschedule |
| Suitable for | Background polling, tasks needing a gap after each run | Sampling, heartbeats, periodic tasks needing steady cadence |

## 12. When a Periodic Timer Runs Late

Suppose the interval is 1 second, yet one execution takes 2.5 seconds. Under fixed rate, multiple deadlines have already passed before the handler finishes.

Common policies:

- **Skip missed ticks:** Discard missed ticks and wait for the next future deadline.
- **Catch up:** Run missed ticks to catch up; can trigger work bursts.
- **Overlap:** Permit concurrent executions; data and side effects must be safe.
- **Serialize:** Prevent a new run while the previous one is active; may drop ticks or queue them.
- **Reschedule from completion:** After finishing, re-anchor the schedule to completion time.

No single policy fits every workload. For example:

- Cache refreshes typically need only current state, so skip old ticks.
- Recording every measurement interval may require saving each sample, so catch up or record missing intervals per contract.
- Periodic billing requires idempotency and transaction state; it cannot blindly catch up by firing repeated calls.

Explicitly specify what happens when late: skip, catch up, queue, or allow overlap.

## 13. Drift and Avoiding Accumulated Error

**Drift** is the deviation between actual execution times and the intended schedule. Sources include:

- Execution duration of each run.
- Scheduler and timer latency.
- Repeating relative `sleep(duration)` instead of anchored deadlines.
- Unit rounding.
- Clock adjustments or using the wrong clock type.

For example, aiming to run once per second:

~~~text
while true:
    run_task()
    sleep(1 second)
~~~

If `run_task` takes 100 ms, the actual period is around 1.1 seconds plus wakeup delay. Errors accumulate continuously.

One way to reduce drift:

~~~text
next = monotonic_now()

while active:
    next = next + interval
    run_task()
    sleep_until(next)
~~~

If the task runs late, the system still needs a missed-tick policy. Sleeping until a deadline does not by itself solve work taking longer than the interval.

## 14. Timer Cancellation and Callback Races

Cancelling a timer does not always guarantee the callback has not run.

What can happen:

1. The timer expires and the runtime puts the callback in a queue.
2. Another thread calls `cancel`.
3. The callback was already dequeued or is executing.
4. `cancel` returns per API semantics, yet the callback still runs or has already started.

Distinguish among:

- **Cancel request accepted:** System accepted the cancellation request.
- **Timer removed:** An unexpired timer was removed from the wait queue.
- **Callback suppressed:** Callback is guaranteed not to start.
- **Callback completed/cancelled:** The work has actually finished.

API names may blur these states. Read the contract to see whether `cancel` waits for an in-flight callback.

### Safe Callback Design

- Callbacks should check lifecycle state or a cancellation token.
- Never free data that a callback might still access.
- Use generations/versions if a stale timer can fire after a new timer is created.
- To guarantee callbacks have stopped, use a join/wait API or completion confirmation mechanism.
- Avoid deadlocking by calling cancel-and-wait from inside the very callback being awaited.

## 15. Sleep and CPU Usage

Sleep generally puts a thread into a waiting state instead of spinning in a loop. This distinguishes it from busy waiting.

~~~text
Busy wait:
    while not_due_yet:
        read_clock()

Sleep:
    sleep(duration)
~~~

Busy waiting reacts faster in certain ultra-short cases, yet burns CPU and can starve other work. Sleep saves CPU but incurs wakeup and scheduler latency.

Never use short sleeps in a loop to synchronize with another thread. Use an event, condition variable, semaphore, future, or queue to wait for actual conditions.

### `sleep(0)` or Zero Duration

Semantics of sleeping with zero duration vary across APIs:

- May return immediately.
- May yield the scheduling slice.
- May yield only to threads of equal priority.
- May behave like an already-expired timer.

Never rely on `sleep(0)` to guarantee another thread ran or an operation completed.

## 16. Time Units, Rounding, and Overflow

Time APIs may accept nanoseconds, microseconds, milliseconds, ticks, or a dedicated duration type. When converting, watch for:

- **Rounding:** Rounding down can make timeouts shorter than intended; rounding up makes them longer.
- **Overflow:** Multiplying milliseconds by nanoseconds-per-millisecond can overflow narrower integer types.
- **Negative durations:** Some APIs treat them as errors, return immediately, or attach special meanings.
- **Zero durations:** Have API-specific semantics, not necessarily `yield`.
- **Sentinel values:** Some APIs use special values to indicate infinite timeout or no timeout.

Example conversions:

\[
1\ \text{second} = 1000\ \text{milliseconds}
\]

\[
1\ \text{millisecond} = 1{,}000{,}000\ \text{nanoseconds}
\]

Do not convert durations manually using integers without range checks. Prefer duration types or standard platform APIs when available.

## 17. Timeouts and Calendar Schedules

A schedule "run every day at 02:30" differs from "run every 24 hours."

- **Calendar schedule:** Tied to local or UTC date/time. Must handle timezones and daylight saving time.
- **Fixed interval:** Repeats after each elapsed duration, typically on a monotonic clock.

At DST transitions:

- A local hour may not exist.
- A local hour may occur twice.

Calendar schedulers must specify whether to run once, skip, or run twice in those situations. For periodic jobs needing exact elapsed intervals, use interval/monotonic timers instead of recomputing from wall clock each time.

## 18. Deadlines in Multi-Tier Systems

A request often passes through multiple components:

~~~mermaid
flowchart LR
    C["Caller<br/>deadline D"] --> A["Service A"]
    A --> B["Service B"]
    B --> Q["Queue / worker"]
    Q --> DB["Database or device"]
~~~

Each layer must:

1. Accept the deadline or timeout budget.
2. Compute remaining time using a suitable local clock.
3. Account for its own queue wait and processing time.
4. Propagate remaining budget to the next dependency.
5. Refuse to start new work once the deadline expires.
6. Propagate cancellation if in-flight work can stop safely.

Never grant a fresh full timeout at each hop, or total time accumulates beyond what the caller allowed.

### Deadlines Over the Network

Machine A's monotonic timestamp cannot by default be compared directly with machine B's monotonic timestamp. Distributed protocols typically transmit either:

- A wall-clock/UTC deadline with clock-skew rules.
- Remaining duration, so the receiver starts timing on its local monotonic clock.

Transmission must account for network transit time and clock skew. Never assume machines share perfectly synchronized wall clocks.

## 19. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `sleep` to wait for another thread | Waiting too long or waking before condition is met | Use condition/event/future with timed wait |
| Assuming `sleep` is exact | Missed deadlines and late cycles | Measure actual wakeup latency, use deadlines and proper clocks |
| Using wall clock for timeouts | Forward/backward clock adjustments break durations | Use monotonic clock |
| Re-arming full timeout after every wakeup | Total wait exceeds limit | Keep one deadline and compute remaining |
| Periodic timers using only `sleep(interval)` after work | Drift accumulates | Use fixed-rate deadlines when steady cadence is needed |
| Missing missed-tick policy | Catch-up bursts or uncontrolled dropped work | Specify skip/catch-up/serialize/overlap explicitly |
| Cancelling a timer and freeing callback state right away | Already-enqueued callback accesses freed data | Confirm cancellation/completion and manage lifetime |
| Using `sleep(0)` as synchronization | No ordering or completion guarantee | Use proper synchronization primitives |
| Unit conversions without overflow checks | Wrong timeouts or negative values | Use duration types and check bounds |

## 20. Measuring and Testing Timing

Programs must inspect not just average times, but latency distributions.

Measure:

| Metric | Meaning |
| --- | --- |
| **Requested sleep duration** | Requested wait length |
| **Observed sleep duration** | Actual time thread/task remained paused |
| **Wakeup lateness** | Delay past intended timer point |
| **Timer callback latency** | Time from expiry until callback starts |
| **Deadline miss count** | Number of completions finishing past deadline |
| **Timeout count by stage** | Timeouts broken down by DNS, queue, connect, read, or other stages |
| **Periodic drift** | Deviation between intended schedule and actual run times |
| **Cancellation latency** | Time from cancel request until work stops |
| **CPU time while waiting** | CPU consumed during wait intervals |

### How to Test

1. Use a monotonic clock to measure intervals.
2. Run under both low and high CPU load.
3. Test when workers are preempted or the system is oversubscribed.
4. Test wall-clock changes in test environments if the app uses calendar schedules.
5. Test machine suspend/resume if timeouts interact with sleep.
6. Test timer cancellation while callbacks are pending and running.
7. Test periodic timers when handlers run longer than the interval.
8. Test timeout loops against spurious wakeups or repeated signals.
9. Track p50/p95/p99 and deadline misses instead of averages alone.

Tests should not assert millisecond-exact `sleep` accuracy if the platform makes no such guarantee. Assert invariants instead: never fires before the contract allows, does not exceed bounds unreasonably, and cancellation/cleanup behave correctly.

## 21. Practical Examples

### Example A — Waiting to Retry a Request

A client needs to retry after 200 ms. Rather than sleeping 200 ms and granting a fresh full timeout, the client keeps the overall deadline, checks remaining time before sleeping, and checks again before sending the next attempt. If budget is insufficient for a new attempt, the client stops.

### Example B — Worker Waiting for Data

A worker sleeps 100 ms in a loop checking a queue. That introduces polling delay and increases latency. Using a blocking queue wait or event notification wakes the worker immediately when data arrives.

### Example C — Periodic Job

A job must run every 5 seconds on a steady cadence. Use a fixed-rate deadline on a monotonic clock; if a run takes 7 seconds, apply a skip or catch-up policy instead of silently overlapping runs.

### Example D — Daily Report Schedule

A report must go out at 08:00 local time. This is a calendar schedule tied to a timezone, not a 24-hour sleep after the previous send. Across restarts or timezone/DST changes, the scheduler recomputes the next run from calendar rules.

### Example E — Timer Cancelled Near Expiration

A request cancels a timer before its deadline, yet the callback may already sit in the event queue. The callback must inspect cancellation/lifecycle state and avoid accessing freed resources. When certainty that the callback stopped is required, await completion per API.

## 22. Practical Rules

1. **Use sleep for time, wait for conditions:** Never replace synchronization with guessed pauses.
2. **Do not expect exact wakeups:** Schedulers and timer resolution can delay execution.
3. **Use monotonic clocks for elapsed time:** Timeouts and internal deadlines must not depend on wall clocks.
4. **Use wall clocks for calendar schedules:** Handle timezones and DST explicitly.
5. **Keep one overall deadline:** Recompute remaining before every step, wakeup, and retry.
6. **Re-check predicates after wait:** Handle spurious wakeups and waiter contention.
7. **Pick fixed delay or fixed rate intentionally:** Define missed-tick behavior.
8. **Understand suspend semantics:** Choose clocks including or excluding suspend per requirements.
9. **Handle timer cancellation races:** Never free callback state before ensuring no accesses remain.
10. **Check units and overflow:** Use duration types and validate bounds.
11. **Pair timeouts with cancellation:** Expirations must lead to explicit stop and cleanup policies.
12. **Measure in real environments:** Monitor wakeup lateness, drift, deadline misses, and tail latency.

## 23. Self-Check Exercises

**Question 1.** Does `sleep(100 ms)` guarantee a thread resumes in exactly 100 ms?

**Suggested Answer:** No. When the timer expires, the thread only becomes runnable; the scheduler may allocate CPU later.

**Question 2.** Why should `sleep` not be used to wait for another thread to finish?

**Suggested Answer:** Sleep does not inspect conditions; you may wait unnecessarily long or wake before work finishes. Use `join`, futures, or events instead.

**Question 3.** Which clock is suited for a 2-second timeout?

**Suggested Answer:** Monotonic clock, as it measures elapsed time and is unaffected by forward/backward wall-clock adjustments.

**Question 4.** When should a wall clock be used?

**Suggested Answer:** When representing calendar dates/times or schedules like "08:00 tomorrow," handling timezone and DST properly.

**Question 5.** Why should timed waits use a deadline instead of resetting the full timeout after every wakeup?

**Suggested Answer:** Spurious wakeups or signals leaving the condition false can prolong total waiting indefinitely if the timeout keeps resetting.

**Question 6.** How do fixed delay and fixed rate differ?

**Suggested Answer:** Fixed delay schedules the next run from prior completion; fixed rate anchors to expected schedule points.

**Question 7.** If a periodic timer misses multiple ticks, what must the system decide?

**Suggested Answer:** Whether to skip ticks, catch up, queue them, allow overlap, or reschedule from completion.

**Question 8.** Does cancelling a timer always guarantee its callback has not run?

**Suggested Answer:** No. The callback may already be queued or running; understand cancel semantics and manage lifetimes.

**Question 9.** Why can monotonic clocks on two machines not be compared directly by default?

**Suggested Answer:** Each machine has its own clock domain; propagating deadlines over the network requires protocols using wall time with clock-skew handling or remaining duration.

## 24. Key Takeaways

Sleep pauses a thread/task by time; timeout limits a wait or operation; deadline is the final instant work may continue or must finish. Timer expiration only makes work eligible to resume—it does not guarantee the scheduler grants CPU at that exact instant. Use a **monotonic clock** for elapsed time, timeouts, and internal deadlines; use a **wall clock** for calendar schedules.

Across multiple steps, maintain one overall deadline and recompute remaining time instead of granting full timeouts again. For periodic timers, pick fixed delay or fixed rate and define missed-tick handling. Always consider cancellation, callback races, suspend semantics, and cleanup. **Sleep does not replace synchronization; waits must re-check conditions; deadlines must be preserved end-to-end across the execution flow.**
