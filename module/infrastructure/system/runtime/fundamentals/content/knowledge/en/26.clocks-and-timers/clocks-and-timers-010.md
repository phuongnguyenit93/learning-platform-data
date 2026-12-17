# Accumulated Drift, Scheduling Delay, and Choosing a Clock for Performance Measurement

## 1. Why Does Actual Timing Differ from Expected Timing?

A program might request a timer to fire after 10 milliseconds, schedule a task every second, or measure how long a function takes. Yet the request time, the timer expiration time, and when the CPU actually executes the code are three distinct milestones. Meanwhile, a machine's clock can run faster or slower than reference time; tiny per-second deviations can accumulate into substantial errors over hours or days.

To build reliable time-sensitive systems, distinguish three issues:

- **Clock drift:** The clock's rate differs from reference time, causing discrepancy to grow over time.
- **Scheduling delay:** A timer has expired, yet the thread/task is not immediately run by the scheduler or event loop.
- **Measurement choice:** Whether the chosen clock matches the goal of measuring duration, CPU usage, timestamps, or latency.

A high-resolution timer does not guarantee callbacks run right on deadline. A clock reporting nanosecond values is not necessarily nanosecond-accurate. A benchmark using the wall clock can yield wrong durations if the clock is adjusted mid-measurement.

This lesson belongs to the **Clocks and Timers** chapter of **RUNTIME_FUNDAMENTALS**, exploring the runtime of programs and software in general, independent of programming language. It focuses on accumulated drift, periodic schedules, scheduler latency, and selecting suitable clocks for performance measurement.

| Term | Meaning |
|---|---|
| **Clock drift** | Rate discrepancy of a clock relative to reference time |
| **Clock offset** | Clock value deviation at a given point in time |
| **Parts per million (ppm)** | Unit expressing relative deviation in parts per million |
| **Scheduling delay** | Interval from when work becomes eligible to run until it actually runs |
| **Timer expiration** | Point at which a timer/deadline condition becomes due |
| **Dispatch latency** | Interval from timer/event readiness until the handler starts |
| **Fixed-rate scheduling** | Scheduling anchored to evenly spaced expected points |
| **Fixed-delay scheduling** | Scheduling the next run after previous completion plus a delay |
| **Absolute deadline** | Specific point in time by which work should run or finish |
| **Jitter** | Variability in timing or intervals between executions |

## 2. Clock Offset and Clock Drift

### 2.1. Offset Is Deviation at an Instant

Let reference time be \(t_r\) and the machine's clock value be \(t_c\). Offset can be expressed as:

\[
offset(t) = t_c(t) - t_r(t)
\]

If the machine's clock lags the reference by 200 milliseconds at the time of measurement, offset is approximately \(-200\) ms. Offset can be corrected when the system synchronizes time.

### 2.2. Drift Is Rate Deviation

Clock drift describes a clock running faster or slower than reference speed. If a clock runs 10 ppm fast, each second it accumulates roughly 10 microseconds of error:

\[
10\ ppm = 10 \times 10^{-6}
\]

Approximate accumulated error:

\[
drift\_error = elapsed\_time \times drift\_rate
\]

At 10 ppm:

- After 1 second: ~10 microseconds.
- After 1 hour: ~36 milliseconds.
- After 24 hours: ~864 milliseconds.

This assumes a constant drift rate. In practice, temperature, power supply, oscillator characteristics, power states, and OS adjustments alter drift rate over time.

### 2.3. Offset and Drift Are Distinct

A single synchronization shrinks offset without making the oscillator perfect. If the clock keeps running faster than reference, offset grows again over time. Conversely, a clock with low drift yet a large initial offset remains significantly off in the short term.

| Property | Question |
|---|---|
| Offset | How far off is the clock right now? |
| Drift | How rapidly is the discrepancy growing or shrinking? |
| Jitter | How much does error or interval vary in the short term? |
| Stability | How steadily does the clock hold its frequency/characteristics over time? |

## 3. Calculating Accumulated Drift in ppm

### 3.1. Conversion Formula

One ppm equals one part per million:

\[
1\ ppm = 10^{-6}
\]

If drift rate has magnitude \(d\) ppm over \(T\) seconds, approximate accumulated error magnitude is:

\[
E = T \times d \times 10^{-6}
\]

Example with 25 ppm clock drift over 8 hours:

\[
T = 8 \times 3600 = 28,800\ seconds
\]
\[
E = 28,800 \times 25 \times 10^{-6} = 0.72\ seconds
\]

The clock can diverge by roughly 720 ms after 8 hours if drift stays constant without correction.

### 3.2. Relative Drift Between Two Clocks

If two clocks have drift rates \(d_1\) and \(d_2\), relative divergence can grow with the difference in their rates. If one runs 8 ppm fast and the other runs 12 ppm slow, relative divergence can approach 20 ppm.

This matters when two devices synchronize timestamps, sample sensors, or play audio/video along a shared timeline.

### 3.3. Drift Is Not Necessarily Linear Forever

The ppm formula approximates behavior over a limited interval. Oscillators vary with temperature, aging, voltage, and corrections. A synchronized system continuously disciplines frequency, so real error does not grow linearly like a free-running clock.

## 4. Sources of Clock Drift

Hardware clocks usually rely on oscillators or cycle counters. Actual frequency can differ from nominal frequency due to:

- Manufacturing component tolerances.
- Ambient and chip temperature.
- Oscillator aging.
- Power supply and electrical noise.
- Power-saving modes.
- Virtualization and how the hypervisor exposes clocks.
- Calibration errors or system configuration.

OSes and runtimes mask some differences with calibrated clock sources, yet each clock still has distinct characteristics and failure modes.

### 4.1. Drift in Embedded Devices

Embedded devices may run for long periods without external time sources. If an RTC drifts by tens of ppm, timestamps or wake schedules gradually skew over days. Systems must define recalibration intervals, acceptable error bounds, and power-loss behavior.

### 4.2. Drift in Virtual Machines

VMs can be paused by the host, migrated, or given uneven CPU slices. Hypervisors provide virtualized clocks that mitigate some issues, yet suspend/resume, snapshot/restore, and live migration still affect clock domains. Never assume a guest clock behaves like uninterrupted physical hardware.

## 5. Clock Synchronization and the Limits of NTP

### 5.1. Synchronization Does Not Mean Identical Absolute Time

NTP or time services estimate offset and adjust clocks. Residual error depends on:

- Network latency and path asymmetry.
- Time source quality.
- Number of relay/stratum hops.
- System load and scheduling delay.
- Step/slew policy.
- Oscillator stability between updates.

Hence two synchronized machines still exhibit clock skew. In distributed systems, wall-clock timestamps aid debugging, but never serve as absolute proof of causal order.

### 5.2. Slew and Step

When a clock drifts off target, the system can:

- **Step:** Jump the clock value directly to a new instant.
- **Slew:** Temporarily speed up or slow down the clock to erase offset gradually.

Stepping can jump wall clocks forward or backward. Slewing avoids abrupt jumps, but makes the clock temporarily run at a rate differing from nominal.

### 5.3. Monotonic Clocks and Synchronization

Monotonic clocks are designed not to move backward within their clock domain. Wall-clock synchronization does not necessarily step monotonic clocks in the same way. Some systems frequency-discipline monotonic clocks; exact semantics depend on the OS.

When measuring durations or deadlines, use an appropriate monotonic clock rather than a wall clock that can step. When recording timestamps exchanged across machines, use a synchronized wall clock while accounting for clock skew.

## 6. Accumulated Drift in Periodic Schedules

Clock drift is error in the time source itself. A separate problem is **scheduling drift**: the task schedule drifting because of how the next execution time is calculated.

### 6.1. Relative Sleep After Each Completion

A naive loop:

~~~text
while running:
    do_work()
    sleep(period)
~~~

If `do_work()` takes 30 ms and `period` is 100 ms, consecutive starts are spaced roughly 130 ms apart, not even counting scheduler delay. Deviation from a 100 ms schedule accumulates every cycle.

If each iteration takes work time \(W_i\), actual cycle time is roughly:

\[
P_i = W_i + D + S_i
\]

where \(D\) is requested sleep duration and \(S_i\) is scheduling delay.

### 6.2. Scheduling Relative to the Previous Target

A better approach computes the next deadline from the prior target:

~~~text
next_deadline = monotonic_now()

while running:
    next_deadline += period
    do_work()
    sleep_until(next_deadline)
~~~

Work duration no longer accumulates into intended intervals. Still, if work overruns past the deadline, the loop either starts the next iteration immediately or applies a catch-up/skip policy.

### 6.3. Absolute Deadlines Reduce Schedule Drift

With absolute scheduling, each wait targets a deadline computed on a shared monotonic timeline. Delay in one execution does not automatically shift all future targets. This suits workloads needing long-term cadence stability.

## 7. Fixed-Rate and Fixed-Delay

Two common periodic policies:

### 7.1. Fixed-Rate

The schedule anchors to planned targets:

\[
t_n = t_0 + nP
\]

where \(P\) is the period. Actual starts may lag behind \(t_n\), yet target instants remain anchored to the original timeline.

Suitable for:

- Periodic sampling.
- Synchronous heartbeats/ticks.
- Fixed-schedule updates.
- Work requiring long-term phase preservation.

### 7.2. Fixed-Delay

The next run is calculated after the current run completes:

\[
t_{n+1} = completion_n + D
\]

If work duration varies, start times shift accordingly. Fixed-delay avoids piling up runs when work slows down, but does not preserve a fixed-frequency timeline.

Suitable for:

- Polling where exact frequency is unnecessary.
- Periodic cleanup after each completion.
- Tasks that must never overlap.
- Work where a post-completion rest gap matters more than schedule phase.

### 7.3. Comparison

| Property | Fixed-Rate | Fixed-Delay |
|---|---|---|
| Next run anchor | From initial timeline / next slot | From previous completion |
| Preserves long-term cadence | Intentionally yes | No; work duration adds to period |
| When a task runs long | Can lag, catch up, or skip | Next run starts later |
| Overlap risk | Yes, if scheduler permits parallel runs | Usually avoids overlap by waiting for completion |
| Suitable for | Sampling / steady-cadence schedules | Polling / cleanup after each run |

## 8. Catch-Up, Skip, and Coalesce When Late

Under fixed-rate, work can miss multiple slots if a handler runs too long or the process pauses. Schedulers need a policy:

- **Catch-up:** Execute missed slots to catch up.
- **Skip:** Discard old slots and wait for a future slot.
- **Coalesce:** Collapse multiple missed slots into one run using latest state.
- **Overlap:** Permit concurrent runs if workload and state are safe.

### 8.1. Catch-Up Can Cause Overload

If a process pauses for 10 seconds with a 1-second timer, catch-up can trigger 10 back-to-back runs upon resume. If each run takes substantial time, the backlog grows further.

### 8.2. Skip Fits Current-State Tasks

For dashboard updates or cache refreshes, processing the latest state matters more than replaying every missed tick. Skipping avoids wasted work on stale intervals.

### 8.3. Coalesce Equivalent Events

Multiple "refresh needed" notifications can merge into a single event. However, transactions or mandatory measurement samples cannot be arbitrarily coalesced.

### 8.4. Overlap Requires Concurrency Bounds

If each timer firing spawns a new task before the prior one finishes, active task counts can grow unboundedly. Cap concurrency, drop new slots when busy, or use bounded queues.

## 9. Timer Expiration vs. Handler Start Time

A timer typically involves at least three milestones:

1. **Requested deadline:** Time requested by the application.
2. **Expiration/ready time:** Time the timer subsystem determines it is due.
3. **Handler start time:** Time the thread/event loop actually begins the callback.

Scheduling delay can be written as:

\[
dispatch\_delay = handler\_start - expiration
\]

If a timer targets `10:00:00.100` while the event loop runs a long callback until `10:00:00.140`, the handler cannot start until afterward. The timer subsystem may be accurate while the application still reacts late.

### 9.1. Components of Scheduling Delay

- Timer interrupt or timer-queue processing.
- Waking a sleeping thread.
- Scheduler picking the thread.
- Thread waiting for CPU or being preempted.
- Event loop finishing an earlier handler.
- Lock contention or resource waits along the dispatch path.

### 9.2. Latency Is More Than Timer Resolution

Timer granularity bounds how deadlines are represented and woken. Scheduling delay depends on execution availability at that moment. Measure both separately.

## 10. Timer Queues, Timer Wheels, and Tickless Scheduling

Runtimes and OSes manage many timers using different structures:

- **Sorted timer queue/heap:** Stores deadlines and extracts the earliest timer.
- **Timer wheel:** Buckets timers across time slots, suited for large timer counts at tick/granularity precision.
- **Hierarchical timer wheel:** Multiple bucket tiers spanning wide deadline ranges.
- **High-resolution timers:** Uses finer clock/event sources when supported by the platform.

Some kernels use **tickless operation** to avoid periodic ticks when idle, reducing wakeups and saving power. When an upcoming timer exists, hardware timers are programmed specifically for the next needed wake point per platform capabilities.

These mechanisms are implementation details; application APIs usually expose deadlines or durations. Regardless of queue structure, the scheduler can still run callbacks late.

## 11. Timer Coalescing and Power Savings

Operating systems may group nearby timers to wake the CPU once instead of multiple times. This reduces power draw, especially on mobile devices and idle servers.

Timer coalescing can run callbacks within an allowed window instead of at a single instant. Some APIs expose tolerance/slack parameters so the runtime/OS can batch timers flexibly.

For strict deadlines, choose appropriate APIs and policies, recognizing that general-purpose user-space scheduling still provides no hard real-time guarantees.

## 12. Choosing a Clock for Performance Measurement

No single clock fits every measurement:

| Goal | Clock to Consider | Why |
|---|---|---|
| Measure wall duration of a function/request | Monotonic or performance counter | Immune to wall-clock steps producing negative/wrong durations |
| Record log timestamps | Wall/realtime clock | Meaningful calendar correlation across systems |
| Measure process CPU consumption | Process CPU-time clock | Excludes I/O and scheduler wait from CPU work |
| Measure a thread's CPU consumption | Thread CPU-time clock | Isolates CPU usage per thread |
| Microbenchmark very short operations | High-resolution monotonic/performance counter | Lower read cost and better resolution than calendar clocks |
| Measure timing across two machines | Synchronized wall clock with skew awareness | Common reference, though without strict causal ordering |
| Measure timer wait delay | Monotonic deadline and dispatch timestamp | Separates expiration from handler start |

### 12.1. Monotonic Clocks for Elapsed Time

Duration measurements should take two readings from the same monotonic clock domain:

~~~text
start = monotonic_now()
perform_work()
end = monotonic_now()

elapsed = end - start
~~~

Never read `start` from the wall clock and `end` from a monotonic clock; they belong to different domains and epochs.

### 12.2. CPU Time for CPU Consumption

Wall duration answers "how long did the user wait?". CPU time answers "how much CPU did the process/thread consume?". A request taking 2 seconds of wall time with 50 ms of CPU time spent most of its time waiting on I/O, locks, or the scheduler.

With multiple threads running in parallel, total process CPU time can exceed wall duration. This is not a bug; it reflects concurrent execution across multiple cores.

### 12.3. Performance Counters and Cycle Counters

High-resolution performance counters may rely on hardware counters calibrated by the OS/runtime. Raw CPU cycle counters can depend on architecture, frequency scaling, core migration, and virtualization. Use raw counters only when invariance, synchronization, and conversion semantics are fully understood.

## 13. Measuring Scheduling Delay and Timer Jitter

To evaluate timers, record both intended deadline and callback start time:

~~~text
deadline = monotonic_now() + period
schedule_at(deadline)

on_timer():
    actual = monotonic_now()
    lateness = actual - deadline
    record(lateness)
~~~

If the timer API invokes callbacks without providing the expiration timestamp, store the original deadline yourself. Lateness reflects not just the timer subsystem, but also scheduling and dispatch delays.

### 13.1. Lateness Distribution

Measure repeatedly and inspect:

- Median lateness.
- p95/p99 lateness.
- Maximum lateness.
- Fraction of callbacks running before/near/after contract deadlines.
- Jitter across consecutive periods.

A low mean can conceal occasional severe delays.

### 13.2. Latency Breakdown

With sufficiently detailed tracing, separate:

~~~text
requested deadline
       |
       v
timer expiration
       |
       v
thread becomes runnable
       |
       v
thread scheduled on CPU
       |
       v
handler begins
       |
       v
handler completes
~~~

Breaking down stages reveals whether delays sit in the timer subsystem, scheduler, event loop, or handler itself.

## 14. Benchmarks: Avoid Confusing Scheduling Delay with Work Time

A simple benchmark:

~~~text
start = monotonic_now()
result = operation()
end = monotonic_now()
elapsed = end - start
~~~

`elapsed` captures everything occurring between the two reads, including preemption, page faults, lock waits, and I/O. That represents wall latency experienced by callers, not pure CPU execution time.

### 14.1. Match Metrics to Questions

- To know how long users wait: measure wall duration.
- To know how much CPU code consumes: measure CPU time or use a profiler.
- To know if timers fire late: measure deadline-to-handler-start.
- To locate network bottlenecks: measure each phase and timestamp at boundaries.

### 14.2. Warm-Up and Steady State

Runtimes with JIT compilation, lazy initialization, caches, or allocators exhibit startup behavior distinct from steady state. Benchmarks must specify whether they measure startup or steady state; do not warm up if startup is what you intend to measure.

### 14.3. Batch Loops

For ultra-short operations, run multiple iterations between two monotonic clock reads and divide by iteration count. Ensure the compiler cannot optimize away the work and that repeating preserves realistic workload behavior.

### 14.4. Do Not Arbitrarily Subtract Scheduling Noise

Never measure once and subtract a fixed "scheduler overhead." Scheduling delay varies with load, priority, CPU quota, and system state. Report full distributions and measure in the actual deployment environment.

## 15. Clock Domains and Cross-Machine Timing

A monotonic timestamp from process A cannot be subtracted directly from a monotonic timestamp of process B unless they share a clock domain/epoch by contract. Even on the same machine, APIs may define separate domains; across two machines, never assume compatibility.

For distributed timing:

- Synchronize wall clocks with suitable time sources.
- Record clock sources and uncertainty when high precision is needed.
- Use request IDs/trace IDs to correlate events.
- Use sequence numbers or logical clocks for causal ordering.
- Measure per-process durations locally with monotonic clocks.
- Avoid inferring causal order solely from wall-clock timestamps.

NTP suffices for most general workloads. Systems needing tighter alignment can use PTP or dedicated timing hardware, though real accuracy still depends on NIC timestamping, switches, topology, and configuration.

## 16. Deadlines and Timeouts: Use Absolute Time

If each step in a request gets a fresh relative timeout, total duration can exceed the end-to-end deadline. For instance, three stages each with a 2-second timeout can consume nearly 6 seconds even when the caller allowed only 3 seconds.

Instead, compute one deadline on a monotonic clock:

~~~text
deadline = monotonic_now() + total_budget

for each stage:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        return TIMEOUT
    call_stage(timeout = remaining)
~~~

Each stage consumes only the remaining budget, preventing unexpected cumulative timeouts.

### 16.1. Deadlines Do Not Guarantee Timely Callbacks

A deadline is an application-side time limit. If the scheduler withholds CPU or a dependency stalls, the program may detect deadline expiration slightly later. Timeouts enforce logic bounds; they do not turn general-purpose OSes into hard real-time systems.

### 16.2. Suspend Semantics

If a device sleeps, the chosen monotonic clock may or may not count suspend duration. Whether deadlines include machine sleep time is a business decision; pick the clock matching those semantics.

## 17. Periodic Tasks: Example of Avoiding Drift Accumulation

Suppose you need to sample every 100 ms. Use a fixed-rate absolute deadline:

~~~text
period = 100 ms
next = monotonic_now()

while running:
    next += period
    sample_sensor()
    sleep_until(next)
~~~

If `sample_sensor()` takes 20 ms, the next iteration still targets 100 ms from the original schedule rather than 120 ms. If the operation takes 130 ms, the deadline has passed; apply a skip, catch-up, or coalesce policy.

### 17.1. Avoid Unbounded Catch-Up

For current-state sampling tasks, skip missed slots and jump to the next future deadline:

~~~text
while next <= monotonic_now():
    next += period
~~~

For tasks that must process every tick, do not skip; use bounded queues/buffers and sufficient processing capacity. If long-term tick generation rate exceeds consumer capacity, backlogs will grow.

## 18. Measuring Clock Drift Over Long Intervals

To estimate a clock's drift against a reference:

1. Pick a reliable reference with known uncertainty.
2. Capture paired timestamps from the measured clock and reference at multiple points.
3. Compute offset at each sample.
4. Observe the slope of offset over time.
5. Separate step/slew or sync events from natural drift.
6. Report drift rate and uncertainty bounds.

If offset shifts from `+20 ms` to `+56 ms` over 1 hour with no steps, drift is roughly:

\[
\frac{36\ ms}{3600\ s} = 10\ ppm
\]

This calculation is meaningful only if reference error and sampling latency are small relative to the observed change.

## 19. Diagnosing Accumulated Drift and Scheduling Delay

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Timestamps drift steadily over days | Clock drift or unstable synchronization | Track offset over time, inspect NTP/PTP sources |
| Timestamps jump abruptly | Wall-clock step or VM restore | Correlate sync logs with monotonic timeline |
| Periodic task slips progressively later | Using sleep after work finishes | Compare fixed-delay schedule against absolute fixed-rate |
| Timer hits deadline yet callback is late | Busy scheduler/event loop | Measure expiration-to-handler-start |
| High p99 timer lateness | CPU contention, priority, long handlers, virtualization | Trace runnable/scheduled intervals and handler duration |
| Highly noisy benchmarks | Preemption, CPU scaling, warm-up, clock read cost | Run multiple batches, pin affinity if suitable, use profiler |
| Negative duration | Wall clock stepped | Use monotonic clock |
| Two hosts log events out of order | Clock skew or timestamp uncertainty | Use correlation IDs, sequence numbers, check clock sync |
| CPU time exceeds wall time | Multiple threads executing in parallel | Confirm process CPU-time semantics |

## 20. Checklist for Choosing Clocks and Schedules

Before implementing:

1. Do you need a calendar timestamp, duration, CPU time, or deadline?
2. Is the clock monotonic?
3. Is the clock domain comparable across threads/processes/hosts?
4. Are resolution and granularity sufficient for the workload?
5. How are accuracy/offset/drift controlled?
6. Can the clock step/slew or pause during suspend?
7. Is clock read cost significant relative to the measured operation?
8. Does timer expiration differ from handler dispatch time?
9. Does the periodic schedule require fixed-rate or fixed-delay?
10. When multiple slots are missed, should the system catch up, skip, or coalesce?
11. Can tasks overlap, and is concurrency bounded?
12. Do per-stage timeouts share a single absolute deadline?
13. Does the benchmark include scheduling/I/O waits or only CPU execution?
14. Are jitter, p95/p99, and maximum lateness reported?

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Clock drift and clock offset are the same." | Offset is current deviation; drift is rate discrepancy causing offset to change. |
| "Small ppm errors are negligible." | Even small ppm values accumulate into large errors over long periods. |
| "NTP sync means every host shares exact absolute time." | Synchronization retains error, jitter, and network asymmetry. |
| "Monotonic clocks can never be disciplined in any way." | Monotonic clocks do not go backward by contract; rate discipline and suspend semantics vary by OS. |
| "Sleeping 100 ms creates an exact 100 ms period." | Work duration and scheduler delay add to the period. |
| "Fixed-rate and fixed-delay are identical." | Fixed-rate anchors to the initial cadence; fixed-delay counts from previous completion. |
| "Timer expiration means the handler runs immediately." | The scheduler/event loop may dispatch late. |
| "Timer resolution equals scheduling accuracy." | Timer resolution and dispatch latency are separate properties. |
| "Catch-up is always better so no tick is missed." | Catch-up can create bursts and overload after pauses. |
| "A wall-time benchmark measures pure CPU cost." | Wall time includes waiting, preemption, and I/O; CPU time measures CPU consumption. |
| "Raw cycle counters are always best." | Counters may depend on cores, frequency, virtualization, and conversion. |
| "A fixed scheduler overhead can always be subtracted." | Scheduling delay fluctuates; measure full distributions in real environments. |
| "Monotonic timestamps can be compared across all machines." | Clock domains/epochs are usually incompatible across hosts. |
| "Fresh timeouts per stage still preserve the overall deadline." | Relative timeouts add up; use absolute deadlines and remaining budget. |

## 22. Mental Model for Drift, Scheduling Delay, and Performance Clocks

~~~text
             TIME SOURCE
                  |
          +-------+--------+
          |                |
      CLOCK DRIFT       TIMER REQUEST
          |                |
     OFFSET CHANGES    TIMER EXPIRES
                           |
                    SCHEDULER / EVENT LOOP
                           |
                    HANDLER STARTS LATER
                           |
                      DISPATCH DELAY

PERFORMANCE MEASUREMENT:
    choose clock domain
        |
    read start / perform work / read end
        |
    separate wall duration, CPU time, and scheduling delay
        |
    report distribution, jitter, and uncertainty
~~~

Clock drift causes accumulated timing offset; scheduling delay causes work to start past its deadline; clock selection determines whether measurements capture calendar time, elapsed time, or actual CPU consumed. These are three related yet non-interchangeable concerns.

When designing timers and benchmarks, establish **clock domain, tolerable offset/drift, fixed-rate vs. fixed-delay scheduling, missed-deadline policy, expiration vs. handler-start timing, and whether measurements target wall duration or CPU time**. Using monotonic absolute deadlines for durations/timeouts, measuring lateness separately from timer resolution, and evaluating distributions in real deployment environments enable software runtimes to manage schedules and measure performance reliably, independent of any specific programming language.
