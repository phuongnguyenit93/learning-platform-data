# Real-Time Clocks, Monotonic Clocks, and Choosing a Clock for Measuring Duration

In the **Computer Science System Foundations** module, learners need to understand how computer systems represent and use time. Time appears in operating system scheduling, network timeouts, logging, recording data creation timestamps, performance measurement, and coordination among machines in distributed systems. A common mistake is using the same type of clock for every purpose. In practice, a clock used to answer "what date and time is it now?" has different requirements from a clock used to answer "how long did an operation take?".

This lesson distinguishes a **real-time or wall clock** from a **monotonic clock**, clarifies the role of a hardware real-time clock (RTC), and explains how to choose an appropriate time source. The key principle is to use calendar time to represent an instant that has meaning outside the system, and to use a monotonic clock to measure intervals and control timeouts.

## Learning Objectives

After this lesson, learners can:

- Distinguish an *instant*, a *duration*, and calendar date-time display by timezone.
- Explain the roles of the hardware RTC and the system clock.
- Describe the characteristics of real-time clocks and monotonic clocks.
- Explain why a real-time clock can jump forward or backward, while a monotonic clock is suitable for measuring durations.
- Choose the appropriate clock API for timestamps, benchmarks, timeouts, and scheduling.
- Recognize limitations in resolution, accuracy, time synchronization, and clock skew across machines.

## 1. Three Concepts to Separate: Instant, Duration, and Display Time

A system typically handles three related but distinct concepts:

- **Instant**: a specific point on the timeline, such as when an order is created or when a server receives a request.
- **Duration**: the distance between two instants, such as a request taking 120 milliseconds to complete.
- **Calendar/local time**: a way of expressing an instant using a calendar, timezone, and human conventions, such as `09:30 on 29-11-2026` at a given location.

A timestamp is typically used to represent an instant. A timer or duration value is used to represent a time interval. Display date-time is produced by converting an instant into the appropriate timezone and format.

For example, a system can store an event's instant as a Unix timestamp, then render it in Vietnam time for the user. When measuring how long it takes to process that event, the system should take two readings from a monotonic clock and compute their difference. A calendar timestamp should not be treated as a stable duration counter.

### Epoch and Timezones

Many systems represent an instant as the number of seconds or fractions of a second elapsed since a conventional reference point called an **epoch**. For Unix time, the standard epoch is `1970-01-01 00:00:00 UTC`. A Unix timestamp value describes an instant according to a global time convention; it does not carry the user's display timezone on its own.

**UTC** is the reference time standard commonly used to exchange and store timestamps. A timezone such as `Asia/Ho_Chi_Minh` is a rule for converting a UTC instant into local time. One timestamp can be displayed as different times in different timezones while still referring to the same instant.

You should not store a string like `09:30` without a date and timezone if the system needs to pinpoint an exact instant. Conversely, a recurring appointment at 09:30 local time may need to store the timezone rule, because local time is part of the appointment's meaning.

## 2. Hardware RTC and System Clock

A computer may have a **hardware Real-Time Clock (RTC)**. An RTC is typically a low-power clock circuit with a battery or backup power source to keep time when the machine is turned off. At startup, firmware or the operating system can read the RTC to obtain an initial time value.

Once the operating system boots, it maintains the clocks that programs access through APIs. The system clock is updated based on hardware counters, system clock sources, and time adjustment mechanisms. The operating system may also synchronize time with external servers using a protocol such as NTP.

The hardware RTC and the real-time clock read by applications are related, but they are not the same concept:

| Component | Role | Notes |
|---|---|---|
| Hardware RTC | Keeps date and time when the machine is off or loses main power | Can drift and needs calibration; whether it stores UTC or local time depends on system configuration |
| System clock (wall clock) | Provides the current instant to the OS and applications | Can be adjusted by administrators, sync services, or virtualization environments |
| Monotonic clock | Provides an increasing value over time to measure intervals between readings | Not intended to represent calendar date/time; its origin is usually meaningless to users |

The RTC is generally not the source applications use directly for benchmarks. Applications should use the operating system's time APIs, because those APIs provide clock semantics suited to the purpose and hide hardware differences.

## 3. Real-Time Clock (Wall Clock)

A **real-time clock** (in an API context, also called a *system clock* or *wall clock*) represents the current instant according to the calendar. Programs use it when they need to record timestamps, display date and time, handle calendar-based expirations, or persist when an event occurred.

Examples:

- Recording `created_at` for a database row.
- Recording when a transaction was accepted.
- Displaying the current time in the UI.
- Checking whether a report has reached its release date.
- Scheduling a task to run at a specific date and time.

This clock can be represented as seconds since the epoch or as a date-time structure. Its value has meaning outside the process because it can be converted into a date, time, and timezone.

### Why Can a Wall Clock Change?

The system's real-time clock does not necessarily advance smoothly and continuously at exact physical seconds. It can be adjusted because:

- An administrator or user changes the system date and time.
- A time synchronization service detects that the machine's clock is fast or slow compared to a reference source.
- A virtual machine is restored from a snapshot or adjusted by the hypervisor.
- The system handles a step jump or represents a leap second according to platform policy.
- Misconfiguration, a weak RTC battery, or an unreliable time source causes clock skew.

An adjustment can make the clock jump forward or backward. Some synchronization mechanisms adjust clock speed gradually (*slewing*) to reduce jumps, but applications should not assume every change happens that way. Therefore, computing `end_wall_clock - start_wall_clock` can yield incorrect results if the clock is adjusted between the two readings.

For example, a task starts at 10:00. After running for 30 seconds, an administrator sets the clock back by 2 minutes. When the task finishes, the wall clock may show an end time earlier than the start time. The difference between the two timestamps is negative even though the task actually ran for a positive duration.

The wall clock is still the right choice for recording event instants. The caveat is that it can change according to calendar and synchronization policies, so it is unsuitable as the sole measure for short durations or active timeouts.

## 4. Monotonic Clock

A **monotonic clock** is a clock designed so that observed values never decrease over time. It is typically backed by a hardware counter or a stable time source provided by the operating system. Its starting epoch is not necessarily the Unix epoch and usually has no calendar meaning.

Applications care about the difference between two readings:

\[
\Delta t = C(t_2) - C(t_1)
\]

Where `C` is the value of the monotonic clock. If the clock guarantees non-decreasing values, this difference is appropriate for computing the elapsed duration between two readings within the same clock domain.

Typical use cases:

- Measuring the execution time of a function or request.
- Calculating remaining time before a timeout.
- Controlling retries with increasing wait intervals (backoff).
- Measuring latency within a process or on the same machine.
- Scheduling an operation after a relative duration.

A monotonic clock does not have its origin shifted when a user changes the system calendar time the way a wall clock does. However, that does not mean every monotonic clock has an absolutely accurate frequency. The operating system may adjust the clock's rate to compensate for drift. What matters is that values do not go backward and are suitable for measuring durations.

### The Origin Is Not a Timestamp

Values read from a monotonic clock are usually measured from an internal origin chosen by the OS, such as boot time or an unspecified epoch. That value cannot be converted directly into a calendar date and time without a platform-supported mapping.

You should not persist monotonic values as long-term timestamps, send them to another machine for comparison, or reuse them across a machine reboot. The origin can change across reboots, and values from two different machines do not lie on the same timeline.

### Monotonic Clocks and System Suspend

One difference across APIs is how time is counted while the machine is suspended (*suspend*). Some monotonic clocks pause during system sleep; boot-time style clocks continue counting through the suspend interval. This affects timeout policies.

For example, a background task timeout might need to include time spent while a laptop lid is closed and asleep. A measurement of CPU time or active execution time while the machine is awake may need different semantics. Check your platform's API documentation to pick a clock with the appropriate suspend behavior.

## 5. Distinguishing Clock Types and Time Quantities

Not every API named "timer" measures the same kind of time. The following table summarizes common options:

| Time type | Description | Use when |
|---|---|---|
| Wall clock | Current calendar instant; can be adjusted | Timestamps, displaying time, calendar schedules |
| Monotonic clock | Non-decreasing value with an internal origin | Timeouts, duration measurement, relative deadlines |
| High-resolution performance counter | High-resolution time source, usually with monotonic semantics | Benchmarks and measuring short intervals |
| CPU time | Actual CPU time spent on a process or thread | Profiling CPU usage, separating CPU time from wait time |

**Resolution** describes the smallest step an API can represent or observe. **Accuracy** describes how close it is to true time or a reference standard. **Stability** refers to how much the clock's rate varies. An API returning nanoseconds does not mean the measurement is accurate to the nanosecond; representation units and physical accuracy are two different things.

A benchmark measuring real elapsed time usually needs a monotonic/performance clock. If you need to know how much work the CPU performed, measure CPU time. An I/O-bound program can have a long wall duration but very small CPU time.

## 6. Choosing a Clock by Purpose

Clock selection rules can be summarized as follows:

| Need | Recommended clock | Reason |
|---|---|---|
| Record when an event occurred | Wall clock, typically stored in UTC | Can be exchanged, displayed, and correlated by calendar |
| Display current date and time | Wall clock converted to the appropriate timezone | Users need meaningful calendar time |
| Measure duration of a function or request | Monotonic or performance clock | Calendar jumps will not corrupt the time difference |
| Set a 5-second timeout from now | Monotonic clock | Needs a stable relative interval |
| Run a task at 09:00 tomorrow | Wall clock and timezone rules | This is a calendar-based instant |
| Measure CPU time of a process | CPU time API | Counts only CPU time consumed |
| Compare instants across multiple machines | Synchronized wall clock, with awareness of error bounds | Machines need a shared time reference; timestamps still have bounded uncertainty |

Before choosing an API, ask yourself: does the result need calendar meaning or just an interval measurement? Does it need to count time while the machine is suspended? Will the value be persisted long-term or sent to another machine? These questions usually determine which clock type to use.

## 7. Example: Measuring Duration with a Monotonic Clock

The Python example below measures the real elapsed time of an operation. `time.perf_counter_ns()` returns a performance counter in nanoseconds; take the difference of two readings to compute duration:

```python
import time

start_ns = time.perf_counter_ns()

perform_work()

end_ns = time.perf_counter_ns()
elapsed_ns = end_ns - start_ns
elapsed_ms = elapsed_ns / 1_000_000

print(f"Elapsed: {elapsed_ms:.3f} ms")
```

`perf_counter_ns()` is appropriate for interval measurement because it uses a monotonic performance clock on supported Python platforms. Using the `_ns` variant avoids precision loss from floating-point conversion when integer nanoseconds are needed. Even so, the result is still affected by the scheduler, system load, caches, I/O, and other processes.

If you need to measure CPU time instead of real elapsed time, you can use `time.process_time()` or an equivalent CPU time API. The two measurements can differ greatly: a function waiting 500 ms for a network response may consume only a tiny amount of CPU time.

### Example: Deadline-Based Timeout

An error-prone approach is repeatedly sleeping for a fixed interval after each iteration:

```python
while not finished:
    do_small_step()
    time.sleep(1)
```

Actual elapsed time between runs will be longer than one second because processing time and scheduler latency are added. Drift accumulates over many iterations.

Instead, compute a deadline from the monotonic clock and calculate the remaining time on each iteration:

```python
import time

deadline = time.monotonic() + 5.0

while not finished:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("Operation timed out")

    wait_for_event(timeout=remaining)
```

The example uses `wait_for_event` as a hypothetical wait function to illustrate the calculation. In real code, use your library's timeout-capable wait API and handle *spurious wakeups* or unready events. After each wakeup, recheck the condition and the remaining time. Using a deadline avoids resetting the entire timeout on every wait.

## 8. Examples in C++ and Common Platforms

In C++, the `<chrono>` library distinguishes two important clock types:

- `std::chrono::system_clock` represents instants according to the system clock and can be adjusted.
- `std::chrono::steady_clock` is designed never to go backward, making it suitable for measuring durations.

Example:

```cpp
#include <chrono>
#include <iostream>

int main() {
    using clock = std::chrono::steady_clock;

    const auto start = clock::now();
    perform_work();
    const auto finish = clock::now();

    const auto elapsed = finish - start;
    const auto milliseconds =
        std::chrono::duration_cast<std::chrono::milliseconds>(elapsed);

    std::cout << "Elapsed: " << milliseconds.count() << " ms\n";
}
```

The function name `perform_work()` in the example represents the operation being measured. Using `steady_clock` ensures the measurement relies on a monotonic clock. If you need to record when an event occurred, you can use `system_clock::now()` and convert it to the appropriate timestamp format.

Some common APIs across other environments:

| Platform | Wall clock | Monotonic or performance clock |
|---|---|---|
| Python | `time.time()` | `time.monotonic()`, `time.perf_counter()` |
| C++ | `std::chrono::system_clock` | `std::chrono::steady_clock` |
| Java | `Instant.now()` or `System.currentTimeMillis()` | `System.nanoTime()` |
| POSIX | `clock_gettime(CLOCK_REALTIME, ...)` | `clock_gettime(CLOCK_MONOTONIC, ...)` |
| Windows | `GetSystemTimePreciseAsFileTime()` or an appropriate system time API | `QueryPerformanceCounter()` |

Exact names and implementation details may vary by OS or runtime version. Read the official documentation for the API you use, especially regarding resolution, suspend time accounting, and monotonicity guarantees.

## 9. Clock Synchronization Across Machines

On a single machine, a monotonic clock is suitable for measuring local durations. In a distributed system, however, multiple machines have separate clocks and do not share a single monotonic counter. Each machine's wall clock can differ due to different reference sources, hardware drift, network latency, or adjustment timing.

**Clock skew** is the difference between clock values across machines at the same real instant. **Clock drift** describes how a clock's rate differs from a reference rate, causing the offset to grow over time. Time synchronization via NTP or PTP reduces skew, but it does not turn distributed clocks into a single completely accurate and uniform time source.

For example, machine A logs an event at `10:00:01.200`, while machine B logs an event at `10:00:01.150`. You cannot conclude with certainty that the event on B happened before the event on A without knowing the clock offset and error bounds between the two machines. Timestamps are useful for observability and correlation, but they do not establish absolute causal order on their own.

When you need to determine update ordering or causality in a distributed system, the system may need sequence numbers, ordered logs, consensus mechanisms, or logical clocks. Those techniques solve a different problem from measuring duration on a single machine.

## 10. Common Mistakes When Using Clocks

**Using a wall clock to measure duration.** If system time is adjusted during measurement, the difference between two readings can be wrong or negative. Use a monotonic/performance clock.

**Using a monotonic value as a persisted timestamp.** The clock's origin has no calendar meaning and can change across reboots. Store wall-clock timestamps for events that must persist long-term.

**Assuming nanosecond resolution means nanosecond accuracy.** An API may represent nanoseconds, but the clock source, OS, and scheduler do not guarantee error bounds that small.

**Comparing monotonic values across two machines.** Two machines have independent origins. Only compare time differences within the same clock domain, unless a specific protocol provides a reliable mapping.

**Resetting the timeout after each wait.** Always waiting for the full timeout interval again can extend the total wait time indefinitely. Compute a deadline once and update the remaining time.

**Confusing real elapsed time with CPU time.** A program may spend a long time waiting on the network while using very little CPU. Choose the measurement that matches the question you need to answer.

**Ignoring machine suspend time.** Different monotonic APIs may or may not count suspend intervals. Choose according to your application's timeout and scheduling policies.

## 11. Process for Choosing and Testing a Clock

When designing a time-related feature, you can follow this sequence:

1. **Identify the meaning to measure:** calendar instant, elapsed duration, CPU time, or future execution time.
2. **Select the clock type:** wall clock for calendar instants; monotonic/performance clock for durations; CPU clock for CPU processing time.
3. **Determine the scope:** whether the value is used only within a single run, persisted long-term, or exchanged across machines.
4. **Verify platform behavior:** resolution, monotonicity, suspend handling, and return units.
5. **Account for error bounds:** do not assume clocks are exact; factor in the scheduler, I/O, network synchronization, and clock source skew.
6. **Test edge cases:** system time jumping forward or backward, machine sleeping and waking, timeout expiration, spurious wakeups, and clock skew across machines.

Good design makes the type of time stored clear right in variable names and data structures. For example, `created_at_utc` suggests a calendar timestamp, `elapsed_ns` suggests a duration in nanoseconds, and `deadline` should clearly document whether it was created from a monotonic clock or a wall clock.

## Key Takeaways

A wall clock answers what calendar instant it currently is and is appropriate for timestamps, displaying date-time, or calendar schedules. A monotonic clock provides non-decreasing values and is appropriate for measuring durations, timeouts, and relative deadlines. The hardware RTC keeps time when the machine is off; the system clock provides instants to applications and can be adjusted. High resolution does not imply absolute accuracy, and clocks across multiple machines can always exhibit skew. Choose a clock based on the meaning of the data you need to represent: instant, duration, or CPU time.
