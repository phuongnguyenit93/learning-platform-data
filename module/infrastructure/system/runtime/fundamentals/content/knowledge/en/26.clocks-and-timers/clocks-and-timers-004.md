# Effects of Clock Adjustments on Time Measurement

## 1. Why Can Clock Adjustments Corrupt Measurements?

A program often needs to answer two different questions:

- **When did an event occur?** For example: when was an order created, when was a log recorded, or on what date does a certificate expire?
- **How much time has elapsed?** For example: how many milliseconds did a request take, how long has a task been running, or how much time remains before a deadline?

These two questions require two different views of time. The real-time clock (wall clock/realtime clock) represents civil calendar instants and can be adjusted to stay aligned with UTC. The monotonic clock is designed for measuring intervals and does not move backward during normal operation.

If a program measures duration using a wall clock, an NTP synchronization or an operator adjusting the clock can cause timestamp subtraction to yield a negative, inflated, or underestimated result. Conversely, if a program uses a monotonic timestamp to record event occurrence times for comparison across machines, that value carries no civil calendar meaning and generally cannot be compared across hosts.

This lesson belongs to the **Clocks and Timers** chapter of **RUNTIME_FUNDAMENTALS** — understanding language-agnostic runtime concepts. "Runtime" in this lesson refers to the runtime of **programs and software in general**, not specific to any single programming language. The principles apply to operating systems, native runtimes, virtual machines, schedulers, servers, databases, logging, and distributed systems.

**Key idea:** Use the realtime clock to record calendar points in time; use the monotonic clock to measure durations and deadlines. Civil clock adjustments should never invert a process's duration measurements.

## 2. Wall Clock vs. Monotonic Clock

| Property | Realtime / Wall Clock | Monotonic Clock |
| --- | --- | --- |
| **Purpose** | Represent points in calendar/UTC time | Measure elapsed time |
| **Can be adjusted by time synchronization?** | Yes; may step or slew | Typically not stepped backward/forward like a wall clock |
| **Can move backward?** | Yes, if stepped backward | Not permitted to move backward under typical monotonic contracts |
| **Comparable across machines?** | Comparable if clocks are synchronized, though still subject to error | Typically meaningful only within the same clock domain/machine |
| **Used for** | Log timestamps, expiration dates, business event times | Durations, timeouts, deadlines, latency |

API names and monotonic clock details differ across operating systems. Some monotonic APIs include machine suspend time while others exclude it; choose the type matching your requirement.

### Examples of the Two Goals

- Recording that a transaction was confirmed at `2026-12-03T10:30:00Z`: requires a realtime instant.
- Measuring that a database operation took 45 ms: requires a monotonic clock.
- Setting a 2-second request deadline: requires a deadline based on a monotonic clock.
- Scheduling a meeting at 09:00 tomorrow in local timezone: requires civil calendar, timezone, and calendar rules.

## 3. Why Can the Wall Clock Change?

A machine's civil clock can diverge from standard time because:

- The hardware clock runs faster or slower than standard time.
- The machine was powered off or lost power for a long period.
- The RTC was misconfigured or its battery is weak.
- The machine booted with an inaccurate initial time.
- NTP or a time sync service adjusts clock offset and frequency.
- An operator or software changes the system time.
- A virtual machine has a snapshot restored, is migrated, or resumes.

The operating system maintains the system clock and periodically corrects it. The goal is to keep the wall clock close to a reference time source, but corrections change how timestamps progress.

## 4. Clock Offset, Drift, and Skew

Three terms are commonly used when discussing clock discrepancies:

- **Offset:** The time difference between a machine's clock and a reference source at a given instant.
- **Drift:** The rate at which a clock gradually diverges over time because its oscillator frequency differs from standard.
- **Skew:** The difference between two clocks or two time domains; in some literature, the term is used nearly synonymously with offset or to describe rate differences.

For example, if a machine's clock runs 20 parts per million (20 ppm) faster than standard time, the divergence can grow by approximately 1.728 seconds per day if uncorrected:

~~~text
20 ppm = 20 / 1,000,000
1 day = 86,400 seconds
drift per day ≈ 86,400 × 20 / 1,000,000
              ≈ 1.728 seconds
~~~

Drift is a problem of clock rate; offset is the current discrepancy. A single synchronization reduces offset, yet if the oscillator still drifts, the discrepancy will continue growing again.

## 5. How Does NTP Adjust Clocks?

NTP (Network Time Protocol) lets machines synchronize time with reference sources over a network. The client estimates offset and delay from exchanges, and the OS or time service adjusts the clock.

Two adjustment methods are commonly distinguished:

- **Step:** Immediately changes the clock value by a significant amount, forward or backward.
- **Slew:** Adjusts the clock's rate over a period of time to gradually close the offset without creating a sudden jump in the wall clock.

Actual behavior depends on the OS, daemon, magnitude of the discrepancy, and configuration. Some implementations step on large offsets and slew on small offsets; there is no single threshold shared across all systems.

## 6. Step Adjustment: Jumping Forward or Backward

When the wall clock is stepped:

- **Step forward:** Time jumps ahead. Some wall-clock-based timestamps or deadlines may appear to have passed immediately.
- **Step backward:** Time jumps back. New timestamps can be smaller than timestamps recorded moments earlier.

Example:

~~~text
Wall clock before step: 10:00:10
Wall clock after step:  10:00:03

start = 10:00:08
end   = 10:00:05
end - start = -3 seconds
~~~

A negative measurement does not mean the task ran backward in time. It shows the program measured duration using a clock that can be stepped backward.

### Possible Consequences

- Negative or anomalous durations.
- Premature timeouts after a forward step.
- Prolonged timeouts after a backward step.
- Non-monotonic log timestamps.
- Unexpected behavior in caches or token expirations based on wall clock.
- Schedulers handling absolute timers according to OS-specific policies.

## 7. Slew Adjustment: Changing Rate Instead of Jumping Time

With slewing, the system adjusts the rate at which the clock advances over an interval. If the clock is behind, it may run faster than normal; if the clock is ahead, it may run slower so the offset gradually shrinks.

Conceptual illustration:

~~~text
Normal clock:  1 real second → 1 clock second
Faster slew:   1 real second → 1.0001 clock seconds
Slower slew:   1 real second → 0.9999 clock seconds
~~~

These numbers are illustrative only. Actual correction rates depend on the implementation and adjustment bounds.

Slewing avoids civil time jumps, but it does not turn the wall clock into a monotonic clock for duration measurement purposes. The clock's rate still differs from nominal time during the adjustment window.

## 8. Leap Seconds and Leap Smearing

UTC defines leap second rules to maintain alignment between atomic time and Earth's rotation. Systems may represent or handle leap seconds by repeating, inserting, or adjusting time mappings.

Some providers use **leap smearing**: spreading the effect of a leap second across a longer window to avoid a distinct jump or repeated second.

Points to remember:

- Not all machines/providers use the same strategy.
- Two systems using different time sources can diverge during a smear window.
- Applications should not assume every UTC timestamp represents leap seconds identically.
- Using a monotonic clock for durations avoids depending on how the wall clock represents leap seconds.

If an application requires high temporal precision, you must know the time source and leap-second semantics of your deployment environment.

## 9. Timezone and DST Changes Differ from Clock Adjustments

Changing a timezone or daylight saving time (DST) rules typically changes how an instant is displayed as local time, without necessarily changing the underlying UTC instant.

For example, the same instant can be displayed as:

- `08:00 UTC`.
- `15:00` in a `UTC+7` timezone.

If the timezone database updates local rules, a timestamp may display differently in the future while the UTC instant remains unchanged.

### DST Creates Ambiguous or Nonexistent Local Times

In regions with DST:

- When clocks spring forward, certain local times do not exist.
- When clocks fall back, a local time interval occurs twice.

Therefore, schedules tied to local time must store the timezone/zone identifier and ambiguity-handling rules, rather than just a bare string like `"01:30"`.

Timezone changes should not alter durations measured with a monotonic clock.

## 10. What Does a Monotonic Clock Guarantee?

A monotonic clock provides a non-decreasing time counter within its clock domain. Its value may be ticks, nanoseconds, or another unit measured from an origin that does not necessarily carry civil calendar meaning.

Characteristics:

- Used to take two readings and compute elapsed time.
- Not used to display calendar date/time to users.
- Should not be stored as a global timestamp for comparison across machines.
- May have varying resolution and accuracy.
- Must verify whether the API counts suspend/resume time.

Monotonic does not mean perfectly accurate. The clock can still have frequency error, limited resolution, or quantization steps; its primary contract guarantees it does not go backward.

## 11. Resolution, Accuracy, and Stability

These concepts differ:

| Property | Meaning |
| --- | --- |
| **Resolution** | Smallest step the API can represent or return |
| **Accuracy** | Closeness to true reference time |
| **Precision** | Consistency across repeated measurements |
| **Stability** | Degree to which frequency/offset vary over time |
| **Monotonicity** | Property that values do not decrease over time |

An API returning nanosecond timestamps does not mean the clock is accurate to a nanosecond. Representation resolution does not imply accuracy or precision.

## 12. Measuring Duration Properly

To measure the duration of an operation, take two readings from the same monotonic clock:

~~~text
start = monotonic_now()
perform_operation()
end = monotonic_now()

elapsed = end - start
~~~

Do not use realtime timestamps for duration measurement if the clock can be adjusted.

### Practical Notes

- Take `start` and `end` from the same clock domain.
- Never mix monotonic and realtime values.
- Use explicit units: `ns`, `µs`, `ms`, or `s`.
- Avoid converting too early to low-precision floating-point numbers.
- When benchmarking, run multiple iterations and inspect distributions, not just a single sample.
- Separate CPU execution time from wall elapsed time when deeper analysis is needed.

## 13. Wall Elapsed Time vs. CPU Time

**Wall elapsed time** is the real-world time elapsed from start to finish, including I/O waits, scheduler waits, and external factors.

**CPU time** is the CPU time actually accounted to the process/thread under OS semantics. It typically excludes most I/O wait time or descheduled intervals.

Example:

| Phase | Duration |
| --- | ---: |
| CPU processing | 20 ms |
| Waiting for database | 80 ms |
| Waiting for scheduler/queue | 10 ms |
| Approximate wall elapsed time | 110 ms |

If you measure only CPU time, the program appears to run in 20 ms; if you measure request latency, the user waits about 110 ms. The two measurements answer different questions.

## 14. Relative Timers and Absolute Timers

Timers can be defined in two ways:

- **Relative timer:** Fires after a duration measured from when the timer is set, e.g., after 5 seconds.
- **Absolute timer:** Fires when a clock reaches a specific instant, e.g., at 10:00 UTC.

| Timer Type | Suitable For | Sensitive to Wall-Clock Adjustments? |
| --- | --- | --- |
| Relative duration timer | Retry delays, 2-second sleep, timeouts | Should rely on a monotonic clock; check API semantics |
| Absolute realtime timer | Alarms, 09:00 scheduled jobs, UTC-instant expirations | Can be affected by step/slew/timezone depending on representation |
| Monotonic deadline | Request deadlines, execution time limits | Unaffected by wall-clock steps reversing elapsed time |

Not every sleep/timer API uses the same clock source. Read the contract instead of guessing from function names.

## 15. Why Can Timers Run Late?

Timer expiration usually only marks work as **ready to run**; the scheduler still must allocate CPU time to the callback/thread.

Timers can run late due to:

- The event loop executing a long callback.
- The thread being blocked or not yet scheduled on a CPU.
- Heavy system load.
- Timer coalescing or power management.
- Limited timer resolution.
- Virtual machines being descheduled.

For example, a timer is set for 100 ms, yet the callback starts after 145 ms. The deadline arrived at 100 ms, but the callback waited 45 ms before executing.

### Timers Are Not Real-Time Guarantees

On general-purpose systems, timers are best-effort or bounded-latency rather than guarantees that a callback runs at the exact requested nanosecond/millisecond. Applications should measure timer lateness when latency matters.

## 16. How Do Wall-Clock Adjustments Affect Timers?

The impact depends on which clock the timer uses:

- **Absolute realtime timer:** When scheduled by civil time, steps or slews can shift the observable trigger time.
- **Relative monotonic timer:** Typically keeps relative intervals stable against wall-clock adjustments.
- **Timer on a clock counting suspend time:** Can expire while the machine sleeps and become ready immediately upon resume.
- **Timer excluding suspend time:** Sleep intervals may not count toward the duration.

APIs and OSes apply different policies. An application must know whether a timer uses realtime, monotonic, monotonic-with-suspend, or another clock.

## 17. Machine Suspend and Resume

When a laptop or virtual machine suspends, CPUs do not execute application code normally. Upon resume, the question is whether deadlines count the time spent asleep.

For instance, an application sets a 10-minute timeout and the machine sleeps for 30 minutes:

- With a clock that excludes suspend time, elapsed time may only advance while the machine/clock is active.
- With a clock that includes suspend time, the 10-minute deadline has already passed upon resume.

On Linux, clocks such as `CLOCK_MONOTONIC` and `CLOCK_BOOTTIME` have different semantics regarding suspend time. Other platforms have their own APIs and rules.

### Choosing by Requirement

- Timeouts that must expire even while the machine sleeps: choose a clock/timer that counts suspend time.
- Measuring active process execution excluding suspend time: choose a clock matching that definition.
- Civil schedules such as "at 8:00 AM": use realtime/calendar semantics, not monotonic timestamps.

## 18. Deadlines Should Use a Monotonic Clock

Instead of computing timeouts by storing a wall-clock start and adding a duration, compute a monotonic deadline:

~~~text
deadline = monotonic_now() + timeout_duration

while work_not_complete:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        timeout()
        break
    wait_for_event_at_most(remaining)
~~~

If the wall clock is stepped backward or forward, the `remaining` calculation stays anchored to the monotonic clock and cannot invert.

### Propagating Deadlines Across Layers

When a request traverses multiple dependencies, propagate the same deadline or remaining time budget. If every layer sets a fresh full timeout, total duration can exceed the original target.

Do not transmit a raw monotonic timestamp to another machine as a global deadline. Monotonic epochs/domains are usually meaningful only on the machine that generated them. For RPCs, transmit the remaining relative duration or a protocol deadline with explicit synchronization/skew rules.

## 19. Log Timestamps May Not Be Monotonically Increasing

Logs usually record wall-clock timestamps so operators can correlate with external events. If the clock steps backward, newer log entries can bear smaller timestamps than older ones.

Example:

~~~text
10:00:10.100 request_started
10:00:03.200 clock_adjusted
10:00:03.250 request_completed
~~~

Sorting logs solely by wall-clock timestamp may yield an order that does not reflect actual execution order.

### Improving Correlation

- Record both wall-clock timestamps and monotonic elapsed/delta values when appropriate.
- Use sequence numbers or event IDs within a process.
- Use request/trace IDs to link related events.
- Record clock sources or clock adjustment events if supported by the system.
- In distributed systems, do not assume physical timestamps suffice to establish causal order.

## 20. Clocks Across Machines Are Never Perfectly Identical

Two machines both using UTC can still have different offsets and drifts. Causes include:

- Different NTP sources.
- Asymmetric network latency.
- Different oscillators and hardware.
- Machine suspend or migration.
- One machine stepping/slewing while another has not yet adjusted.
- Different leap-smear policies.

Consequently, timestamps from two machines can differ by milliseconds, hundreds of milliseconds, or more depending on the environment. Accuracy depends on configuration and synchronization quality.

### Timestamps Do Not Prove Causal Order Alone

If service A logs an event at `10:00:00.010` and service B logs at `10:00:00.008`, you cannot conclude B happened before A when the two clocks have error bounds. Use trace context, sequences, causal metadata, or logical clocks when causal order matters.

## 21. Physical Clocks and Logical Clocks

A **physical clock** attempts to represent real time in UTC or a physical timescale. A **logical clock** represents ordering relationships between events, not necessarily tied to civil seconds or minutes.

Examples:

- Incrementing sequence numbers within a process.
- Lamport clocks.
- Vector clocks.
- Object version numbers.

Logical clocks answer which event happened before another by causal or system order, while physical timestamps tie events to real-world time. They complement each other rather than replacing one another completely.

## 22. Clock Sources and Hardware

Operating systems can obtain time from several clock sources:

- On-board RTC (real-time clock).
- Hardware timers/counters.
- TSC or CPU counters on certain architectures.
- Platform timers or hypervisor time sources.
- Virtual clock sources provided by a VM environment.

OSes usually expose unified APIs so applications do not read hardware counters directly. Clock sources differ in resolution, read cost, stability, and behavior across CPU frequency or VM state changes.

Do not treat a raw CPU counter as a stable time clock without understanding invariance, synchronization, and scaling for that architecture.

## 23. Virtual Machines and Containers

In virtualized environments:

- The hypervisor may adjust or virtualize clock sources.
- VMs may be paused, snapshotted, restored, or migrated.
- Guest clocks may need resynchronization after resume/migration.
- Containers typically share the host kernel clock, though runtime/container environments may restrict or virtualize certain time sources depending on the platform.

Applications should use OS/runtime-provided clock APIs and never assume a VM clock advances smoothly like dedicated physical hardware.

### Snapshot/Restore

If a VM is restored to an older snapshot, state in RAM may contain previously saved monotonic timestamps. Continuing to use those timestamps as if the clock domain had not changed can break depending on the hypervisor and API. Do not persist monotonic timestamps across reboots/restores unless guaranteed by contract.

## 24. Persisting Timestamps and Monotonic Values

| Value | Should It Be Persisted Long-Term? | Should It Be Exchanged Across Machines? |
| --- | --- | --- |
| UTC realtime timestamp | Yes, when recording event occurrence time | Yes, keeping clock error in mind |
| Local date/time without timezone | Only when semantics are truly unzoned local time | Do not use as a global instant |
| Monotonic timestamp | Typically not as a durable timestamp across reboots | Typically no; meaningful only within its clock domain |
| Computed duration | Can be stored with clear definition and unit | Exchangeable as a measurement, with context if needed |
| Logical sequence/version | Yes, within its scope and generation rules | Exchangeable per protocol |

Do not serialize raw monotonic values to a database and compare them after a process or machine restarts. Store durations or realtime timestamps according to your goal.

## 25. Cache Expiry and Token Expiration

Expiration can carry two meanings:

- "Expires at a UTC instant": use a realtime timestamp with explicit timezone and clock-skew policies.
- "Expires after N seconds since creation in-process": use a monotonic deadline.

For tokens or credentials verified across multiple machines, expiration timestamps are usually wall-clock instants. Systems need reasonable clock-skew tolerance without making tolerance so large that it weakens security policy.

For in-process caches, relative TTLs can be managed using a monotonic clock so wall-clock adjustments do not expire entries unexpectedly early or late.

### Do Not Mix the Two Semantics

If a cache entry is created at 10:00 UTC with a 60-second TTL, you may store an expiry instant or an in-process monotonic deadline. However, define what happens when the process restarts, the machine suspends, or the cache is shared across machines.

## 26. Civil Schedules and Calendar Timers

A job like "run at 09:00 every day in local time" is a civil schedule, not a fixed 24-hour delay.

In regions with DST, a calendar day can be 23 or 25 hours long. Simply sleeping 24 hours after the previous run causes local run times to drift away from 09:00.

Calendar scheduler design requires:

- Storing the timezone/zone identifier.
- Defining policies when a local time does not exist or occurs twice.
- Computing the next run from calendar rules.
- Using a realtime timer or corresponding scheduler mechanism to wait for the target.
- Checking the time and catch-up policy again after waking.

For retries like "after 5 minutes," relative monotonic timers are usually better suited than civil calendar scheduling.

## 27. Benchmarking When Clocks Can Be Adjusted

Benchmarks must avoid corruption from wall-clock steps or slews:

1. Use a monotonic/high-resolution elapsed clock.
2. Warm up the runtime, caches, and code paths where appropriate.
3. Collect enough samples.
4. Report p50, p95, p99, and distributions instead of only averages.
5. Separate CPU time, wall elapsed time, and I/O wait if needed.
6. Record CPU frequency, system load, VM scheduling, and clock source when benchmarks are precision-sensitive.
7. Do not compare raw monotonic timestamps across machines or across boots.

### Measurement Noise

- Clock resolution limits short measurements.
- Clock API call cost can be significant in microbenchmarks.
- Scheduler preemption and interrupts add sample noise.
- JIT/compiler warmup and garbage collection can create outliers.
- NTP slews can alter wall-clock rate during measurement.

For very short benchmarks, use dedicated tools and proper statistical methods.

## 28. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using wall clock to measure duration | Negative or anomalous durations after a clock step | Use a monotonic clock |
| Using monotonic timestamps as log times | Cannot correlate with civil calendar or other machines | Record realtime timestamps separately |
| Relative timeouts built on realtime clock | Early/late timeouts when the clock is adjusted | Use monotonic deadlines |
| Persisting monotonic timestamps across reboots | Values no longer share the same clock domain | Store UTC instants or durations |
| Treating nanosecond resolution as nanosecond accuracy | Misjudging measurement quality | Distinguish resolution, accuracy, and precision |
| Assuming `sleep(24h)` means same time tomorrow | Wrong hour during DST or calendar shifts | Use a timezone-aware calendar scheduler |
| Assuming timer callbacks run right on time | Ignoring scheduler delay/event-loop lag | Measure timer lateness and design tolerance |
| Mixing clocks from two APIs | Subtraction lacks clear semantics | Stay within the same clock domain |
| Comparing timestamps across machines for causal order | Wrong conclusions due to clock skew | Use trace/sequence/logical clocks |
| Ignoring suspend/resume semantics | Timeouts unexpectedly exclude or include sleep time | Pick a clock with matching suspend behavior |

## 29. Process for Choosing Clocks and Timers

1. **Identify the question:** Do you need a civil instant, duration, deadline, or periodic schedule?
2. **Choose the clock:** Realtime for instants; monotonic for elapsed time/deadlines; calendar/timezone for local schedules.
3. **Verify semantics:** Can the clock step/slew, does it count suspend time, and what are its epoch and units?
4. **Never mix clock domains:** Start/end and deadlines must use the same appropriate clock type.
5. **Define failure behavior:** How do clock adjustments, reboots, VM restores, and network partitions affect behavior?
6. **Choose timer type:** Relative or absolute as required.
7. **Account for scheduler delay:** Callbacks can run late; measure lateness if needed.
8. **Handle clock skew:** Especially when timestamps/expirations are checked across multiple machines.
9. **Persist the right type:** Store UTC instants, durations, or logical sequences according to purpose.
10. **Test clock adjustments:** Step forward/backward, slew, suspend/resume, and DST if local schedules apply.

## 30. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "System clocks always advance smoothly." | Wall clocks can step forward/backward or slew. |
| "Subtracting two wall-clock timestamps always gives the true duration." | Clock adjustments can distort or invert the result. |
| "Monotonic clock is accurate UTC." | Monotonic measures elapsed time, not civil time. |
| "Monotonic timestamps can be compared across two machines." | They are usually meaningful only within one clock domain/machine. |
| "A nanosecond API means nanosecond accuracy." | Resolution does not imply accuracy or precision. |
| "Slewing does not affect measurements." | Slewing alters wall-clock rate; monotonic remains better for durations. |
| "Changing timezones makes real time run faster/slower." | It usually changes only how an instant is displayed as local time. |
| "Sleeping 24 hours equals the same time tomorrow." | DST and calendar rules can shift local time. |
| "Timer expiration means the callback runs immediately." | Timers only mark work ready; the scheduler may run it late. |
| "A timeout means the remote operation failed." | A timeout only means the caller did not receive a result within the deadline. |
| "NTP guarantees every machine has identical timestamps." | NTP reduces offset, yet error and drift remain. |
| "Physical timestamps alone suffice to order all distributed events." | Clock skew can invert order; causal/logical metadata is required. |

## 31. Self-Check

**Question 1.** Why should a monotonic clock be used to measure request processing duration?

**Question 2.** If the wall clock steps backward by 5 seconds between `start` and `end`, what can happen to the duration measurement?

**Question 3.** How does NTP slew differ from NTP step?

**Question 4.** Does changing a timezone necessarily alter the UTC instant?

**Question 5.** Why does an API returning nanosecond timestamps not prove the clock is accurate to the nanosecond?

**Question 6.** Can a 10-minute relative timer expire while the machine is suspended? What determines this?

**Question 7.** Why should request deadlines rely on a monotonic clock?

**Question 8.** Why should raw monotonic timestamps not be sent from machine A to machine B?

**Question 9.** A timer expired, yet the callback ran 40 ms late. Is the timer necessarily broken?

**Question 10.** A job must run at 09:00 every day in a local timezone. Why should you not just sleep 24 hours after the previous run?

### Suggested Answers

1. A monotonic clock does not move backward due to wall-clock adjustments under its contract, so `end - start` accurately reflects elapsed duration.
2. The duration may be underestimated or even negative if the backward step is large enough.
3. Step changes the clock immediately; slew adjusts the clock's rate over an interval so the offset shrinks gradually.
4. **No.** Changing a timezone usually changes only local display formatting; the UTC instant stays unchanged.
5. Representation resolution is not accuracy against reference time; the clock may have far larger offset and jitter.
6. It depends on whether the clock/timer API counts suspend time; choose semantics matching your requirement.
7. Wall clocks can step or slew; monotonic deadlines keep remaining-time calculations stable across wall-clock adjustments.
8. Monotonic epochs/domains are usually specific to a machine or boot; values on machine B have a different origin and cannot be compared meaningfully.
9. **No.** The timer may have marked the task ready on time while the scheduler or event loop dispatched the callback later.
10. A calendar day can be 23 or 25 hours due to DST; use calendar scheduling with timezone and local rules.

## 32. Key Takeaways

When measuring time or setting timers, ask:

1. **Do I need "when" or "how long"?** Civil instants and elapsed durations are distinct goals.
2. **Can the clock be adjusted?** Realtime clocks can step/slew; monotonic clocks suit durations.
3. **Does the clock count suspend time?** This affects timeouts after machine resume.
4. **Is the timer relative or absolute?** Timeouts and retries differ from local calendar schedules.
5. **Can the callback run late?** Deadlines and execution times are separate milestones.
6. **Is cross-machine comparison needed?** Wall-clock timestamps carry error bounds; monotonic timestamps generally cannot be exchanged as global instants.

The realtime clock answers "at what time did the event occur" and may be synchronized via step or slew; the monotonic clock answers "how much time has elapsed" and fits durations, timeouts, and deadlines. Timezones and DST change local calendar interpretation; suspend/resume, VM migration, and clock skew affect timer and timestamp semantics. High resolution does not guarantee high accuracy, and timer expiration does not mean immediate callback execution.

For **program and software runtimes in general**, choosing the right clock source enables reliable latency measurement, stable deadlines, correlatable logs, accurate calendar scheduling, and bug-free behavior during system time synchronization and adjustments.
