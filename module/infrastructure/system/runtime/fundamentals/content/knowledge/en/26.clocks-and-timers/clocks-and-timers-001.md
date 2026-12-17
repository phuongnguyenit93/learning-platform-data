# Wall-Clock Time, Monotonic Time, and CPU Time

## 1. Why Do Programs Need Multiple Types of Clocks?

Programs often have to answer questions that look similar on the surface but are fundamentally different:

- What time is it right now for writing into logs or displaying to users?
- How much time has elapsed since an operation started?
- How much time does a request have left before its deadline?
- How long has a process actually been using the CPU?
- Has a timer expired yet, and when will its callback actually run?

No single clock type fits all of these questions. **Wall-clock (realtime) time** represents a point in time on a calendar. **Monotonic time** is suitable for measuring time intervals and computing deadlines because it does not step backward when the calendar clock is adjusted. **CPU time** measures how much processor time has been executed for a process or thread, not the real-world elapsed time a user has to wait.

If the wrong clock type is used, a program may miscalculate timeouts when the system clock is adjusted, report negative execution durations, suffer drift in periodic schedules, or wrongly conclude that a process is CPU-bound when it is actually just waiting on I/O.

This lesson belongs to the **Clocks and Timers** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Language-Agnostic Runtime Concepts** module. "Runtime" here refers to the runtime of programs and software in general, not specific to any single programming language. The concepts apply to processes, threads, runtimes, operating systems, virtual machines, containers, devices, and distributed systems; specific API names and semantics depend on the platform.

After this lesson, learners will be able to:

- Distinguish wall-clock time, monotonic clock time, and CPU time.
- Distinguish a calendar point in time from an elapsed time duration.
- Understand resolution, precision, accuracy, stability, drift, and jitter.
- Choose the appropriate clock for timestamps, timeouts, deadlines, and profiling.
- Understand that timer expiration differs from when the callback actually executes.
- Design periodic schedules that limit accumulated error.
- Identify the effects of NTP, suspend/resume, and virtualization.
- Understand clock skew and the limits of time synchronization across machines.

## 2. Three Concepts: Timestamp, Duration, and CPU Time

| Concept | Question | Usage Examples |
| --- | --- | --- |
| **Wall-clock time** | What is the current calendar point in time? | Log timestamps, record creation times, calendar display. |
| **Monotonic time** | How much time has elapsed on the same clock? | Timeouts, deadlines, latency measurement, retry budgets. |
| **CPU time** | How long has the CPU executed for the process/thread? | Profiling, measuring compute cost, CPU usage statistics. |

An operation might take 5 seconds of wall-clock time while consuming only 0.2 seconds of CPU time because most of the time is spent waiting on the network. Conversely, a multi-threaded process can accumulate 8 seconds of CPU time in 3 seconds of wall-clock time if multiple cores execute concurrently.

~~~mermaid
flowchart TD
    A["Need to measure time"]
    B{"What kind of information is needed?"}
    C["Calendar point in time"]
    D["Time interval / deadline"]
    E["CPU actually executed"]
    F["Wall-clock"]
    G["Monotonic clock"]
    H["Process / thread CPU clock"]
    A --> B
    B --> C --> F
    B --> D --> G
    B --> E --> H
~~~

Before choosing an API, identify the question that needs to be answered. "How long did it take?" usually requires monotonic time; "when did it happen?" requires a wall-clock timestamp; "how much CPU did it consume?" requires CPU time.

## 3. Wall-Clock Time and Civil Time

The wall-clock is the system clock representing a point in time on a calendar timescale, usually based on Unix time or an equivalent representation. It is used to attach timestamps to events and convert them into human-readable dates and times.

Civil time is the representation of dates and times according to a timezone and calendar rules at a specific location. The same absolute instant can be displayed as different local times in different regions.

For example, a UTC timestamp can be displayed in Vietnam as UTC+7. Changing the timezone only alters the presentation; it does not change the absolute instant that the timestamp represents.

### 3.1. UTC, Local Time, and Timezone

- **UTC:** The standard timescale used as a common reference for exchanging timestamps.
- **Local time:** Civil time displayed according to a selected timezone.
- **Timezone:** A set of rules mapping instants to local time, which may include historical changes and daylight saving time.

You should not store the time of an important event solely as a local time string without an offset or timezone. For example, 01:30 can occur twice on the day daylight saving ends in some regions, or not exist at all on the day daylight saving begins.

### 3.2. DST and Timezone Changes

Daylight saving time changes how local time is displayed. It is not a reason to use the wall-clock as a duration-measuring clock. An operation that runs across a DST transition still has its duration measured using a monotonic clock.

For appointments or schedules running at local times, store the appropriate timezone and calendar rules rather than adding a fixed number of seconds and assuming local time always keeps the same offset.

## 4. Wall-Clock Time Can Jump Forward or Backward

The system calendar clock can be adjusted by:

- Network time synchronization such as NTP.
- Administrators or users changing the system time.
- Booting up and restoring state from the hardware clock.
- A hypervisor adjusting a virtual machine's clock.
- Mechanisms for handling leap seconds or time smearing.

Some adjustments are performed by instantaneously changing the clock value (step); others adjust the clock's rate over a period of time (slew). Consequently, the wall-clock can jump forward, jump backward, or temporarily run faster/slower than physical time.

~~~mermaid
flowchart TD
    A["System calendar clock"]
    B["NTP / time service"]
    C["Administrator"]
    D["RTC / hypervisor"]
    E["Clock adjustment"]
    F["New timestamp"]
    A --> E
    B --> E
    C --> E
    D --> E
    E --> F
~~~

If a program computes duration by subtracting two wall-clock timestamps, a backward step can produce a negative duration; a forward step can produce an abnormally large duration. This is why you should not use the wall-clock to measure timeouts or latency.

## 5. Monotonic Clock

A monotonic clock provides a timescale that increases monotonically according to the platform's semantics: observed values do not go backward. Its origin epoch usually has no calendar meaning to the application; what matters is the difference between two readings on the same clock.

~~~text
start = monotonic_now()
perform_operation()
end = monotonic_now()

elapsed = end - start
~~~

This is how durations are measured. There is no need to know what calendar date/time `start` corresponds to; it only matters that the clock has appropriate semantics and both readings use the same clock domain.

### 5.1. Monotonic Does Not Mean Completely Constant Rate

A monotonic clock does not go backward, but its rate may be adjusted to compensate for drift under certain system mechanisms. Nor does it necessarily reflect suspend/sleep time on every platform. Therefore, you need to read the specific semantics of the chosen clock.

### 5.2. Do Not Compare Monotonic Values Directly Across Machines

Monotonic values are usually meaningful only within the clock domain of a single system/boot/runtime. You should not send a monotonic timestamp from machine A to machine B and subtract it directly from machine B's monotonic timestamp. The two clocks have different origins and rates.

## 6. Does the Clock Include or Exclude Suspend Time?

When a computer sleeps or is suspended, some clocks continue counting time while others pause. This distinction matters for deadlines:

- A timeout that must expire after 30 real-world seconds even if a laptop sleeps may require a clock that includes suspend time.
- A measurement of active system uptime may want to exclude suspend time.
- A runtime timer may be paused, catch up, or expire immediately upon wake depending on the platform and API.

On Linux, `CLOCK_MONOTONIC` does not count suspend duration, whereas `CLOCK_BOOTTIME` does. This is a Linux-specific example, not a portable clock name across all operating systems.

On other platforms, check which clock/API includes sleep, how timers are handled on resume, and whether elapsed deadlines are reported immediately.

## 7. CPU Time: Process and Thread Execution Time

CPU time measures the amount of CPU execution time allocated to a process or thread. It typically does not advance while the task is sleeping, waiting for I/O, or blocked waiting on a resource.

Two common types are:

- **Process CPU time:** Total CPU time accounted to the process, which may span multiple threads depending on system semantics.
- **Thread CPU time:** CPU time of a specific thread.

CPU time is useful for distinguishing compute-bound work from wait time. If wall-clock time is 10 seconds but process CPU time is only 0.1 seconds, the application may be spending most of its time waiting on I/O, locks, or the scheduler.

### 7.1. CPU Time Can Exceed Wall-Clock Time

Suppose four threads run concurrently on four cores for about 2 seconds. The total CPU time of the process can be close to 8 seconds while wall-clock time is only about 2 seconds. This is not a measurement error; the process received parallel CPU time across cores.

### 7.2. CPU Time Does Not Measure User Response Time

CPU time excludes most waiting time for network, disk, timers, or queues. A request may use very little CPU yet still take several seconds to respond. When evaluating performance, measure wall-clock latency, CPU time, queue wait, and I/O time together.

## 8. Comparing Wall-Clock, Monotonic, and CPU Time

| Property | Wall-clock | Monotonic | CPU time |
| --- | --- | --- | --- |
| Represents calendar point in time | Yes | No | No |
| Suitable for measuring duration | Not recommended | Suitable | Measures CPU execution only |
| Can jump backward | Possible | No by contract | Typically non-decreasing, accumulates CPU only |
| Advances while process waits on I/O | Yes, with real time | Yes, per clock semantics | Typically no |
| Multiple threads running in parallel | Does not accumulate across threads | Does not accumulate across threads | Process CPU time can accumulate |
| Suitable for deadlines | Unsuitable if clock adjustments must be tolerated | Suitable | Unsuitable |
| Suitable for log timestamps | Suitable | Has no calendar epoch | Unsuitable |

Do not choose a clock merely because an API returns numbers in nanoseconds. The representation unit does not determine the semantics, actual accuracy, or actual resolution.

## 9. Resolution, Precision, Accuracy, and Stability

These concepts are often confused:

- **Resolution:** The smallest step that the API/clock can represent or report by contract.
- **Precision:** The repeatability/consistency of repeated measurements.
- **Accuracy:** How close the reading is to the true reference time.
- **Stability:** How consistently the clock maintains its rate characteristics over time.
- **Granularity:** The time subdivision or unit that a timer mechanism can actually handle.

A clock returning timestamps in nanoseconds does not mean the hardware truly measures accurately to one nanosecond. API resolution, accuracy, and stability are distinct properties.

### 9.1. Example of Resolution vs. Accuracy

An API might return a value of 1.234567890 seconds, while the underlying clock source only updates every few microseconds. Extra decimal digits do not create additional measurable information.

A clock with high resolution that is offset by 500 ms from UTC still has low accuracy for global timestamps. Conversely, a monotonic clock unaware of UTC can still be very well suited for measuring local durations.

## 10. Drift, Skew, and Jitter

- **Drift:** The rate at which a clock gradually diverges from a reference clock.
- **Skew:** The difference in value between two clocks at a given point in time.
- **Jitter:** Variation in observed time or response timing across measurements or triggers.

For example, machine A's clock runs 20 parts per million faster than the reference. Over a long period, A's timestamps will gradually diverge. If machine B runs slower, the gap between the two clocks widens even faster.

Timer jitter can come from the scheduler, CPU load, interrupts, the event-loop queue, or device latency. A timer set for 100 ms does not guarantee that the callback runs at the exact 100 ms mark.

## 11. Time Sources in a System

A system can combine multiple time sources:

- **RTC (real-time clock):** Hardware clock that gives the system an approximate initial time on boot.
- **Kernel clock source:** Hardware counter or time source used by the kernel to construct clocks.
- **Time synchronization service:** Adjusts the system clock against a reference source such as NTP or PTP.
- **Virtual clock:** A clock provided or adjusted by a hypervisor or virtualization environment for a guest.
- **Application clock abstraction:** Runtime-provided APIs for wall-clock, monotonic clocks, and timers.

~~~mermaid
flowchart TD
    A["RTC / clock hardware"]
    B["Kernel clock source"]
    C["NTP / PTP / time service"]
    D["System clock APIs"]
    E["Runtime clock abstraction"]
    F["Application"]
    G["Timer / scheduler"]
    A --> B
    C --> B
    B --> D --> E
    E --> F
    E --> G
~~~

Applications usually do not need direct access to hardware clocks. They should use OS/runtime APIs with clearly documented semantics.

## 12. Time Synchronization: NTP and PTP

Computers need to synchronize their wall-clock with reference sources so that timestamps across systems can be approximately compared.

- **NTP (Network Time Protocol):** Synchronizes time over a network, commonly used in general-purpose servers and devices.
- **PTP (Precision Time Protocol):** Provides higher-precision synchronization in environments with suitable support, common in industrial, telecom, and measurement systems.

Synchronization does not mean all machines share identical absolute time. Network delay, path asymmetry, system load, clock source quality, and adjustment algorithms all introduce error.

### 12.1. Step and Slew

A time service can:

- **Step:** Immediately change the wall-clock value to correct a large offset.
- **Slew:** Adjust the clock's rate over an interval to gradually compensate for an offset.

A step can make timestamps jump forward or backward. Slew avoids jumps but causes the clock to run slightly faster or slower during the correction window. Monotonic clocks are designed not to go backward, though their rate may be adjusted depending on platform semantics.

## 13. Leap Seconds and Time Smearing

UTC has an adjustment mechanism involving leap seconds to stay aligned with Earth's rotation. Computer systems can handle this in different ways:

- Represent the leap second in the manner supported by the system.
- Repeat or adjust a time interval.
- Use time smearing, spreading the correction over a longer interval.
- Rely on the provider's time service and clock model.

Because handling varies, do not assume every machine represents a leap second identically at the same instant. Distributed systems must know the synchronization policy of their nodes if timestamps require high accuracy.

For duration measurements within a single process, monotonic clocks generally avoid issues caused by wall-clock leap adjustments.

## 14. Timeouts and Deadlines Should Use a Monotonic Clock

A timeout is the allowable waiting duration. A safe approach is usually to compute a deadline on a monotonic clock and calculate the remaining time on each check:

\[
remaining = deadline - monotonic\_now()
\]

~~~text
deadline = monotonic_now() + timeout

while not_complete:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        handle_timeout()
        break

    wait_for_event(max_wait = remaining)
~~~

If a wall-clock is used and the clock is stepped backward, the timeout can extend unexpectedly; if stepped forward, the timeout can expire prematurely.

### 14.1. Propagate Deadlines Instead of Resetting Timeouts

In a multi-step workflow, propagate a shared deadline. Each step computes its remaining time from the same monotonic target. If each step creates a fresh timeout, total time can exceed the end-to-end budget.

### 14.2. Timeouts Need a Clear Clock Domain

Do not transmit a monotonic timestamp across the network as if another node could use it directly. For distributed requests, propagate a deadline according to a defined protocol or transmit a budget/remaining duration adjusted for transit delay; the receiving node should establish a local deadline and account for transmission error.

## 15. Timers: Requesting a Future Event

A timer lets the runtime or operating system notify the program when a deadline arrives. Timers can be used for:

- Operation timeouts.
- Retries after backoff.
- Running periodic tasks.
- Debouncing/throttling.
- Waking up workers.
- Scheduling when an event is emitted.

A timer usually specifies only the earliest time or deadline at which an event becomes eligible to occur. The callback may execute later due to the scheduler, event loop, CPU load, or preceding callbacks.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant T as Timer subsystem
    participant S as Scheduler / event loop
    A->>T: Register timer at deadline
    Note over T: Deadline arrives
    T->>S: Enqueue callback
    Note over S: May be busy with other work
    S-->>A: Run callback when scheduled
~~~

Therefore, you must distinguish **timer expiration** from **callback dispatch time**. An expired timer does not mean application code runs at that exact instant.

## 16. Timer Resolution and Timer Accuracy

A timer may accept very small durations, yet the platform does not necessarily wake the application with corresponding accuracy. Contributing factors include:

- Resolution/granularity of the timer subsystem.
- Clock source and how the kernel updates time.
- Tickless or tick-based scheduling.
- Scheduler latency and thread priority.
- The event loop currently processing another callback.
- CPU power states, virtualization, and system load.
- Timer coalescing for power savings.

If strict real-time behavior is required, an appropriate real-time platform and configuration are needed; general-purpose timer APIs do not automatically guarantee hard real-time deadlines.

### 16.1. Timer Coalescing

The operating system may group nearby timers together to wake the CPU fewer times and reduce power consumption. This helps workloads that do not require high accuracy, but it can delay callbacks within an allowed slack window.

If an application needs low latency, you must understand timer slack/tolerance, configure it appropriately, and measure actual behavior under load.

## 17. Relative Timers and Absolute Timers

- **Relative timer:** Specifies a duration from the present moment, e.g., "after 500 ms".
- **Absolute timer:** Specifies a particular point on the chosen clock, e.g., "when the monotonic clock reaches T".

Relative timers are convenient for a single wait. Absolute timers are useful for periodic schedules because each run can be anchored to the intended target rather than depending on when the previous callback actually ran.

### 17.1. Accumulated Error from Repeated Relative Sleeps

Pattern:

~~~text
while running:
    do_work()
    sleep(period)
~~~

If `do_work` takes 20 ms and `sleep` is 100 ms, the actual period is close to 120 ms plus scheduler delay. Error accumulates on every iteration.

Pattern based on an absolute deadline:

~~~text
next_deadline = monotonic_now()

while running:
    next_deadline += period
    do_work()
    sleep_until(next_deadline)
~~~

The next target is not shifted by late callback execution. However, if the work overruns multiple periods, the program needs a catch-up or skip policy.

## 18. Handling Late Timers: Catch-Up, Skip, or Rebase

When a callback runs late or the work takes longer than the period, three policies are commonly used:

| Policy | Behavior | Impact |
| --- | --- | --- |
| **Catch-up** | Run missed occurrences to make up for lost ticks. | Can cause a burst of work and push the system further behind. |
| **Skip** | Discard missed ticks and only run the next applicable tick. | Avoids backlog, but drops some updates. |
| **Rebase** | Schedule the next run relative to the current time. | Avoids catch-up bursts, but allows the schedule phase to drift. |

For example, a task updating a dashboard every second might choose skip; a task that must process every data interval might need catch-up or backlog tracking; a periodic task that does not need to preserve phase can rebase.

The policy must match the business semantics. No single choice fits every timer.

## 19. Sleep and the Scheduler

Sleep typically requests that a thread not be run before a minimum duration or until a deadline, according to API semantics. When the wait expires, the thread becomes runnable; the scheduler still decides when the thread actually runs.

Therefore:

- Sleeping 100 ms does not guarantee the thread resumes at the exact 100 ms mark.
- The thread can wake up late due to a busy CPU or low priority.
- Sleep may be interrupted or cancelled depending on the API.
- Some APIs return the remaining time or an interrupted status.
- Busy-waiting can reduce latency in special cases, but consumes CPU and degrades other tasks.

If waiting for an event, use an appropriate waiting primitive rather than continuous sleep polling. If a deadline is required, recompute remaining time on a monotonic clock after every wakeup.

## 20. CPU Profiling: Wall Time vs. CPU Time

To understand performance, you often need to measure both elapsed time and CPU time:

\[
CPU\ utilization \approx \frac{process\ CPU\ time}{wall\ elapsed\ time}
\]

For a single-threaded process on one core, the ratio can approach 100% when CPU-bound. For multiple threads running in parallel across multiple cores, the ratio can exceed 100% when expressed on a "one core = 100%" basis.

Example:

| Measurement | Value |
| --- | ---: |
| Wall-clock elapsed | 4 seconds |
| Process CPU time | 6 seconds |
| CPU utilization (1 core = 100%) | 150% |

This can occur when an average of about 1.5 cores are utilized over 4 seconds.

### 20.1. Interpreting Discrepancies

- High wall time, low CPU time: likely waiting on I/O, locks, queues, or timers.
- High wall time, high CPU time: likely compute-bound or performing heavy CPU work.
- CPU time rises while throughput stays flat: possible contention, retries, busy-waiting, or redundant work.
- High CPU time on a single thread: possible sequential bottleneck even when overall CPU capacity remains idle.

Measuring CPU time does not replace profiling call stacks, lock waits, I/O waits, or scheduler traces.

## 21. Time in Virtual Machines and Containers

A virtual machine may receive its clock from the hypervisor; the guest clock can be affected by pause/resume, migration, CPU scheduling, and time synchronization settings. Periods when a guest is not scheduled can cause observable wall-clock, monotonic, and timer behaviors to differ depending on the virtualization mechanism.

Containers typically share the host's kernel and clock domain, though they may have separate namespaces or resource policies. CPU quotas can leave a thread runnable without continuous CPU allocation; timers still expire, but callbacks are delayed by scheduler quotas.

Do not assume CPU time, wall-clock, and timer behavior in containers match an unrestricted physical machine identically. When measuring performance, record CPU quotas, cgroup limits, VM configuration, and host state.

## 22. Time in Distributed Systems

Each machine has its own clock. Even when machines are synchronized via NTP/PTP, skew and error remain. Timestamps from two nodes do not always establish exact event ordering if the time gap is smaller than synchronization error.

Example:

- Node A records an event at 10:00:00.100.
- Node B records an event at 10:00:00.090.

You cannot rely solely on those two timestamps to conclude that B occurred before A if B's clock can skew by 30 ms.

### 22.1. Wall-Clock Time Is Not Causal Order

Timestamps assist with search and correlation, but they do not replace causal relationships. To determine ordering within a business flow, you can use:

- Sequence numbers issued by a single source.
- Monotonically increasing version numbers on an entity.
- Causal metadata or vector clocks in appropriate systems.
- Logical clocks such as Lamport clocks.
- Acknowledgments and protocol ordering.

A local monotonic clock is useful for a single node's timeouts, but cannot be compared directly across different nodes.

### 22.2. Propagating Deadlines Over the Network

Do not send a client's raw monotonic timestamp for the server to subtract against its own monotonic clock. You can send a wall-clock deadline along with synchronization error assumptions, or send the remaining budget and subtract transit/queue time per protocol policy.

The server must bound the budget according to its own policy; it should not blindly trust client-supplied deadlines, as clients may have skewed clocks or intentionally send excessively large values.

## 23. Choosing a Clock for Each Scenario

| Scenario | Clock to Consider | Reason |
| --- | --- | --- |
| Log/audit timestamps | Wall-clock UTC | Needs to correlate events with the calendar. |
| Measuring request latency | Monotonic | Unaffected by wall-clock steps. |
| Socket wait timeout | Monotonic / deadline API | More stable remaining-time calculation. |
| Measuring process CPU usage | Process CPU clock | Measures CPU time consumed. |
| Measuring a worker's CPU usage | Thread CPU clock if available | Separates cost across threads. |
| Local-time schedule | Civil time + timezone | Must obey local calendar rules. |
| Periodic repeating timer | Monotonic absolute deadline | Limits accumulated drift. |
| Deadline across suspend | Clock with suspend-inclusive semantics | Guarantees required elapsed-time budget. |
| Comparing multi-node events | Synchronized wall-clock + logical ordering | Timestamps have error; causal metadata needed when ordering matters. |

## 24. Diagnosing Time and Timer Bugs

When timeouts fire too early, too late, or timers drift, check:

| Question | What to Verify |
| --- | --- |
| Which clock type is being used? | Wall-clock, monotonic, boottime, or CPU time. |
| Are both readings in the same clock domain? | Do not subtract timestamps from different clocks. |
| Was the clock stepped or slewed? | Check NTP, administrators, and hypervisor. |
| Does the clock count suspend time? | Check platform semantics. |
| Was the deadline created once or reset per step? | Avoid unintended cumulative timeouts. |
| How far apart are timer expiration and callback dispatch? | Measure scheduler/event-loop latency. |
| Is timer coalescing active? | Check tolerance/slack settings. |
| Is the scheduler granting CPU to the thread? | Check priority, CPU quota, and contention. |
| Does CPU time differ greatly from wall time? | Distinguish compute from waiting. |
| Do nodes have clock skew? | Evaluate NTP/PTP and synchronization error. |

### 24.1. Symptoms and Investigation Directions

- **Negative duration:** Likely using a wall-clock that stepped backward.
- **Extended timeout after time change:** Timeout relies on wall-clock instead of monotonic clock.
- **Late timer callback:** Scheduler, event loop, CPU quota, or timer coalescing.
- **Periodic job drifting later over time:** Repeated relative sleep after work completes.
- **CPU time exceeds elapsed time:** Multiple threads executing in parallel.
- **Timestamps reversed across nodes:** Clock skew or synchronization delay.
- **Deadline still active after laptop resume:** The clock used for timeout calculation may exclude suspend time.
- **Nanosecond numbers but coarse readings:** API representation resolution exceeds the actual clock source.

## 25. Common Misconceptions

**"Wall-clock always advances steadily."** No. It can be stepped or slewed by synchronization and system adjustments.

**"Monotonic clock tells you today's date."** No. Monotonic origins usually carry no calendar meaning.

**"Monotonic always counts sleep/suspend time."** No. Suspend semantics depend on the clock and platform.

**"CPU time is how long the user waits."** No. CPU time measures CPU execution time, excluding most waiting time.

**"Process CPU time cannot exceed wall-clock time."** No. Multiple threads can accumulate CPU time in parallel.

**"A clock returning nanoseconds is accurate to the nanosecond."** No. Resolution, precision, and accuracy are distinct properties.

**"When a timer expires, the callback runs immediately."** No. The callback still waits for the scheduler or event loop.

**"Sleeping 1 second guarantees the thread runs in exactly 1 second."** No. The thread only becomes runnable; actual execution may occur later.

**"Looping `sleep(period)` creates an accurate periodic schedule."** No. Work duration and scheduler delay accumulate as drift.

**"A monotonic timestamp can be sent to another machine for comparison."** No. Each node has its own clock domain.

**"A newer timestamp always means the event happened later."** No. Clock skew can make wall-clock order differ from causal order.

## 26. Self-Check Scenarios

**Scenario A — Measuring latency.** A request starts and finishes within the same process. Should you take the difference of two wall-clock or monotonic timestamps? **Monotonic**, because you need to measure duration unaffected by calendar clock adjustments.

**Scenario B — Log timestamps.** You need to record when a user submitted a command to correlate with logs from other systems. What should you use? **Wall-clock timestamp**, typically stored in UTC while retaining information needed for timezone presentation.

**Scenario C — CPU profiling.** A task takes 8 seconds of wall time but uses only 0.3 seconds of CPU. What does that suggest? **Most of the time is spent waiting**, such as on I/O, locks, queues, or timers.

**Scenario D — Multi-threading.** A process runs for 2 seconds of wall time and has 5 seconds of process CPU time. Is this impossible? **No.** Multiple threads can execute across multiple cores and accumulate CPU time.

**Scenario E — Clock step.** A program measures duration using wall-clock; NTP steps the clock backward by 3 seconds. Can the duration be negative or wrong? **Yes.** Use a monotonic clock to measure durations.

**Scenario F — Suspend.** A laptop sleeps for 10 minutes. Should a 5-minute timeout be considered expired on wakeup? **Depends on requirements.** Choose a clock/API with suspend-inclusive semantics if the deadline is based on real elapsed time.

**Scenario G — Periodic job.** Work takes 30 ms, followed by a 1-second sleep. What is the actual period likely to be? **Around 1.03 seconds plus scheduler delay**, because the sleep starts after the work finishes.

**Scenario H — Timer dispatch.** A timer is set for 100 ms, yet the callback runs after 140 ms. Is the timer subsystem necessarily broken? **No.** The callback may be dispatched late because the scheduler or event loop is busy.

**Scenario I — Distributed logs.** Node B logs a timestamp 5 ms smaller than node A. Can you conclude event B happened before A? **No**, if clock skew can exceed 5 ms; sequence or causal metadata is needed.

**Scenario J — Deadline across multiple services.** A request has a 4-second budget across three services. Should each service be granted a fresh 4-second budget? **No**, if that is an end-to-end deadline. Propagate the shared deadline/budget and compute remaining time.

## 27. Key Takeaways

**Wall-clock** answers at what calendar time an event occurred; it can be adjusted and is suitable for timestamps. **Monotonic clock** measures durations and deadlines within the same clock domain; it carries no calendar epoch and its suspend semantics depend on the platform. **CPU time** measures how much CPU a process or thread executed, so it can be smaller than wall time when waiting or larger than wall time when multiple threads execute in parallel.

Do not infer accuracy from nanosecond units: resolution, precision, accuracy, stability, and jitter are distinct. Timer expiration also differs from when the scheduler runs the callback. Use monotonic deadlines for timeouts, absolute schedules to limit drift, UTC wall-clock for timestamps, and CPU clocks for profiling. In distributed systems, account for clock skew and use sequence/logical ordering when causal relationships matter. These principles apply to program and software runtimes in general, independent of programming language.
