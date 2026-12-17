# Resolution, Accuracy, and Clock Read Cost

## 1. What Can a Time Value Tell Us?

Runtimes and software frequently read clocks to record timestamps, measure operation durations, compute deadlines, schedule timers, or determine event ordering. However, two consecutive clock reads do not necessarily tell you how much time elapsed down to the smallest represented unit. Clocks have limits in resolution, deviation from reference time, stability, and read cost.

Three concepts need to be distinguished:

- **Resolution:** The smallest change that a clock/API can represent or observe.
- **Accuracy:** How close the measured value is to the true reference time.
- **Read cost:** The time and resources required to obtain a value from the clock.

A clock may return values with many decimal digits yet not be accurate to every digit. A high-resolution clock may still have significant offset; a very accurate clock may have high read cost; and a fast-to-read clock may not be suitable for measuring real elapsed time.

This lesson belongs to the **Clocks and Timers** chapter of **RUNTIME_FUNDAMENTALS**, exploring the runtime of programs and software in general, independent of programming language. The focus is on understanding clock properties, choosing clocks by purpose, and evaluating how measurement cost affects the measurement itself.

| Term | Meaning |
|---|---|
| **Clock** | Source or mechanism providing time values |
| **Resolution** | Smallest observable/representable variation |
| **Accuracy** | Closeness to reference time |
| **Precision** | Repeatability/consistency across measurements |
| **Granularity** | Step size that the system/API actually processes |
| **Jitter** | Variability in timing or intervals across observations |
| **Monotonicity** | Property that clock values do not go backward |
| **Read cost** | Cost of reading the clock |
| **Quantization** | Error caused by rounding continuous values into discrete steps |
| **Timestamp** | Value representing a point in time |
| **Duration** | Time interval between two points in time |

## 2. Resolution

### 2.1. Resolution Is the Smallest Observable Step

Suppose a clock updates its value only once every 1 millisecond. Two reads 200 microseconds apart may return the exact same value, even though real time has passed:

~~~text
Real time:      10.0000 ms  10.0200 ms  10.0400 ms  10.2000 ms
Clock reading:  10 ms       10 ms       10 ms       10 ms or 11 ms
~~~

A 1 ms resolution does not mean every read is spaced exactly 1 ms apart. It only describes the quantization step or smallest change the clock/API exposes or observes.

### 2.2. More Digits Do Not Prove High Resolution

An API may return values formatted like `123.456789` milliseconds. The trailing digits may simply come from formatting or unit conversion; the underlying clock source might still update only once per 1 ms or have far larger error.

Distinguish among:

- **Representation precision:** Number of digits or bits used for representation.
- **Clock resolution:** Time step the clock can distinguish.
- **Measurement accuracy:** Closeness to the reference time value.

An integer nanosecond field in an API does not guarantee hardware measurement accurate to a nanosecond.

### 2.3. Documented Resolution vs. Actual Resolution

API documentation may state a nominal resolution. Actual resolution also depends on the clock source, OS, configuration, virtualization, power management, and runtime implementation. You can inspect clock info provided by the system, but empirical measurement remains necessary when performance depends on it.

## 3. Accuracy

### 3.1. How Close to Reference Time?

Accuracy describes the discrepancy between a clock's reading and a reference time considered true:

\[
error(t) = clock(t) - reference(t)
\]

This error can include initial offset, drift over time, short-term fluctuations, and synchronization error.

For example, the system clock reads 12:00:00 while reference time is 12:00:05. The clock can have 1-microsecond resolution while still being off by 5 seconds. High resolution does not fix an offset.

### 3.2. Offset and Drift

- **Offset:** Deviation at a point in time relative to the reference.
- **Drift:** Rate at which deviation changes over time, usually because the oscillator frequency differs from its nominal frequency.

A clock with a small offset today may gradually drift over hours or days if left uncorrected. Conversely, a synchronized clock may have a small offset right after correction while still exhibiting jitter and error between syncs.

### 3.3. Accuracy Depends on the Reference

To claim a clock is accurate, you must state accurate relative to what: UTC, an NTP server, a laboratory reference clock, GNSS, or another clock. The reference itself also has error and distribution delay. An accuracy measurement is meaningless without stating the reference source and its error bounds.

## 4. Precision, Repeatability, and Stability

In metrology, **precision** usually refers to how closely repeated measurements cluster together; **accuracy** refers to closeness to the reference value. These two properties are distinct:

~~~text
High accuracy, high precision:
    measurements are close to each other and close to the reference

High precision, low accuracy:
    measurements are close to each other, but share an offset from the reference

Low precision:
    measurements vary widely across reads
~~~

For example, a clock that consistently lags UTC by 2 seconds with very little variation may have good repeatability yet poor absolute accuracy. A clock with low average error but high jitter may be unsuitable for comparing closely spaced events.

**Stability** describes how well a clock maintains its frequency/offset characteristics over time. Short-term stability and long-term stability can differ. In time-measurement systems, both repeatability and long-term drift matter.

## 5. Granularity, Quantization, and Jitter

### 5.1. Granularity

Granularity is the step size at which the system actually processes or schedules. A timer API may accept nanosecond deadlines, yet the kernel only wakes threads at a coarser granularity or depending on ticks/timer hardware. Similarly, a timestamp may use nanosecond units while the clock source updates in larger steps.

### 5.2. Quantization Error

If continuous time values are rounded to a step \(\Delta\), measurements incur quantization error. With ideal round-to-nearest, quantization error is approximately bounded by:

\[
-\frac{\Delta}{2} \leq e_q \leq \frac{\Delta}{2}
\]

If the system always truncates/floors, the error is one-sided. Exact rules depend on the API and representation.

### 5.3. Jitter

Jitter is variability in the timing or intervals observed. For instance, a timer set with a 10 ms period actually runs callbacks after 10, 11, 14, 10, and 18 ms. Those uneven intervals are jitter.

Jitter can arise from:

- The scheduler and CPU load.
- Interrupts and preemption.
- The event loop executing long handlers.
- Timer coalescing or power-saving policies.
- Virtual machines being descheduled by the host.
- Network delay when timestamps are measured over a network.

High clock resolution does not eliminate scheduler or I/O jitter.

## 6. Wall Clock and Monotonic Clock

These two clock types serve different purposes.

### 6.1. Wall Clock

The wall clock represents calendar time, usually mapped to UTC or local time. It is suited for:

- Log and audit timestamps.
- Displaying time to users.
- Storing record creation/update times.
- Exchanging timestamps across systems.

Wall clocks can be adjusted by NTP, administrators, virtualization systems, or timezone/display formatting changes. Thus, values can jump forward or backward.

### 6.2. Monotonic Clock

A monotonic clock is designed not to go backward within a given boot/clock domain. It is suited for:

- Measuring durations.
- Computing timeouts/deadlines.
- Measuring latency.
- Scheduling relative intervals.

Monotonic clocks generally have no calendar meaning and cannot be compared directly across machines or across reboots unless specifically defined by the API.

### 6.3. Why Not Measure Duration Using Wall Clock?

Suppose a program reads the wall clock at the start and end. While running, the system clock is stepped backward by 3 seconds. Subtracting the two timestamps can yield a negative duration or one smaller than reality. Using a monotonic clock avoids errors caused by wall-clock adjustments.

### 6.4. Selection Table

| Need | Typically Suitable Clock |
|---|---|
| Display current date and time | Wall clock |
| Record timestamps exchangeable across machines | Synchronized wall clock with explicit timezone/UTC |
| Measure execution time of a function | Monotonic / high-resolution elapsed-time clock |
| 5-second timeout | Monotonic clock |
| Compare points in time across two hosts | Synchronized wall clock, with awareness of clock skew |
| Measure process/thread CPU time | CPU-time clock if provided by the platform |

## 7. Different Types of Clocks

Beyond wall clocks and monotonic clocks, systems may provide:

| Clock Type | What It Measures | Suitable For |
|---|---|---|
| **Realtime/wall clock** | Calendar point in time | Timestamps, logs, schedules |
| **Monotonic clock** | Non-decreasing elapsed time | Timeouts, latency, durations |
| **High-resolution performance counter** | High-frequency performance counter | Benchmarks and measuring short intervals |
| **Process CPU time** | CPU time consumed by a process | Analyzing CPU consumption |
| **Thread CPU time** | CPU time of a single thread | Thread profiling |
| **Cycle counter** | Architecture-specific CPU cycles/counter | Low-level analysis when semantics are well understood |
| **Hardware clock/RTC** | Time maintained by hardware | Boot time or tracking while powered off, platform-dependent |

Exact names and guarantees differ across OSes and runtimes. Do not infer semantics solely from API names; read documentation regarding monotonicity, suspend behavior, resolution, frequency, and domain.

## 8. Time Synchronization: NTP, Slew, and Step

Computers typically adjust their wall clocks using external time sources. NTP and synchronization services estimate offset and adjust the clock.

### 8.1. Step Adjustment

The clock can be jumped directly to a new time. If stepped forward, some timestamps are skipped; if stepped backward, new timestamps can be smaller than previously recorded ones.

### 8.2. Slew Adjustment

Instead of an instantaneous jump, the system can speed up or slow down the clock rate over an interval to gradually eliminate the offset. The wall clock continues advancing, though temporarily at a different rate than nominal time.

### 8.3. Leap Seconds and Time Representation

UTC defines leap seconds; systems and time services may handle them via repetition, stepping, smearing, or other methods depending on configuration. Thus, do not assume all systems represent leap seconds identically. For cross-system timestamps, understand the format, timescale, and sync policy.

### 8.4. Clock Skew Between Machines

Two machines with different wall clocks can log events with timestamps out of real-world order. When causal ordering is needed, combine:

- Request/correlation IDs.
- Sequence numbers or offsets issued by a source.
- Logical clocks or workload versions.
- Monotonic durations within each process.
- Wall-clock synchronization to aid investigation, without treating timestamps as absolute proof of ordering.

## 9. Clock Read Cost

Reading a clock has an operational cost. Depending on the platform, it may:

- Invoke a system call switching from user mode to kernel mode.
- Read shared memory maintained by the OS for the process.
- Read a hardware counter.
- Convert counter ticks into time units.
- Require memory barriers or special synchronization.
- Pass through a runtime wrapper or virtualized clock source.

A clock API may be very fast on one system via user-space mechanisms like vDSO, yet slower on another if it enters the kernel or reads a different clock source. There is no single fixed cost valid across all OSes, CPUs, and runtimes.

### 9.1. System Calls and User-Space Fast Paths

On some Unix-like systems, vDSO allows a process to read certain clocks without a full system call. Other platforms have analogous mechanisms or different implementations. Even on a fast path, the API must preserve clock semantics and may need to handle kernel-updated calibration data.

### 9.2. Hardware Counters Are Not Always Direct Time

CPUs may expose counters that increment by cycles or a clock source. The runtime/OS may have to calibrate frequency, offset, and synchronization across cores. Some counters vary with CPU power states or are unsynchronized across cores on older or specialized hardware.

Do not read a raw cycle counter and multiply by a nominal frequency without understanding invariance, cross-core migration, virtualization, and power management.

### 9.3. Unit Conversion Cost

Even when reading a raw counter is very fast, converting counter ticks to nanoseconds may require multiplication/division, frequency calibration, or reading calibration data. High-level APIs bundle these steps to deliver consistent semantics.

## 10. How Read Cost Affects Measurements

Suppose you need to time a very short operation:

~~~text
start = read_clock()
do_tiny_operation()
end = read_clock()
duration = end - start
~~~

The observed time includes:

\[
T_{observed} = T_{read,start} + T_{operation} + T_{read,end} + T_{other}
\]

Here `T_other` may include measurement harness code, scheduler interruptions, cache effects, and other runtime activity. If the operation only takes tens of nanoseconds while each clock read costs the same order of magnitude or more, the measurement may mostly reflect measurement overhead.

### 10.1. Measuring Baseline Overhead

You can measure back-to-back clock reads to estimate overhead:

~~~text
repeat many times:
    a = read_clock()
    b = read_clock()
    record(b - a)
~~~

The result is not an absolute constant. It reflects the read-cost distribution in that environment at that time. Observe median and tail values, not just a single sample.

### 10.2. Do Not Blindly Subtract Overhead

Taking a measured time and subtracting an average overhead value can introduce error if overhead varies, cache states differ, or the compiler/runtime reorders code. It is better to design the benchmark so the measured work is long enough or iterated enough that overhead is relatively small.

### 10.3. Measuring Multiple Operations in a Batch

If an operation is too short, run it N times between two clock reads:

~~~text
start = read_clock()
repeat N times:
    do_operation()
end = read_clock()

average = (end - start) / N
~~~

This amortizes the clock read cost. However, ensure the compiler does not optimize away the work, data/cache effects do not distort the workload, and dividing by N matches the measurement goal. Also run multiple batches to observe the distribution.

## 11. Benchmarks and Sources of Measurement Error

A benchmark can be distorted by:

- Clock resolution and quantization.
- Read cost.
- Scheduler preemption and context switches.
- CPU frequency scaling/turbo boost.
- Thermal throttling.
- Cache warm-up and memory allocation.
- Garbage collection or runtime background work.
- Interrupts and competing processes.
- Virtual machine scheduling and host contention.
- JIT compilation or lazy initialization if the runtime has those mechanisms.

### 11.1. Warm-Up

For runtimes with JIT, caches, or lazy initialization, initial runs can differ from subsequent runs. Warm-up helps measure steady-state if that is the goal. If the goal is startup latency, do not warm up and discard the very startup phase being measured.

### 11.2. Distributions Instead of a Single Number

Run multiple iterations and report median, p90/p95/p99, minimum/maximum, and sample count as needed. The minimum may approximate a low-noise case, but does not represent typical user-experienced latency. The mean can be skewed by outliers.

### 11.3. Measure Wall Duration and CPU Time Separately

Wall duration includes time spent waiting for I/O, descheduled, or waiting on locks. CPU time counts only CPU execution time allocated to the process/thread under the clock's semantics. The two quantities answer different questions.

## 12. Timer Resolution Is Not Scheduling Accuracy

A timer may allow setting deadlines in microseconds or nanoseconds, yet the callback is not guaranteed to start at that exact instant.

Actual timing also depends on:

- Timer hardware and the kernel timer subsystem.
- Timer coalescing and power policies.
- The scheduler and thread priority.
- Busy CPUs or quota limits.
- The event loop executing other callbacks.
- Virtualization and host scheduling.

For example, setting a 1 ms timer only means the API accepts a duration/deadline at that level by contract. The callback may run later because the thread has not yet been scheduled on a CPU. Timer resolution and dispatch latency are two distinct properties.

## 13. Clock Resolution vs. Timer Resolution

The clock API used to read time and the timer API used to schedule wakeups are related, but do not necessarily share the same resolution.

| Property | Clock Read | Timer |
|---|---|---|
| Purpose | Observe a point in time or duration | Request an action at a time/interval |
| Resolution | Smallest observable value step | Deadline/timer step that can be requested or handled |
| Error | Offset, drift, quantization | Expiration error, dispatch delay, jitter |
| Scheduler dependency | Does not necessarily affect the read value directly | Affects when the callback/thread actually runs |
| Example | Reading a monotonic timestamp | Sleeping 10 ms or scheduling a callback |

A high-resolution clock does not guarantee a high-resolution timer. Nor does a fine-grained timer guarantee the scheduler can run the handler on time.

## 14. Measuring Times Shorter Than Resolution

If an operation completes faster than the clock's resolution, many measurements may yield a duration of 0 or the same step:

~~~text
start = clock()  // 100 ms
operation()
end = clock()    // 100 ms
duration = 0 ms
~~~

This does not prove the operation took zero time. It only shows the difference was smaller than what the clock could distinguish in that reading.

Ways to handle this:

- Repeat the operation multiple times between two reads.
- Choose a suitable high-resolution monotonic/performance counter.
- Use a dedicated profiler or tracing tool.
- Increase workload size so the duration far exceeds resolution and read cost.
- Report measurement limits instead of treating 0 as an exact result.

Do not interpolate higher resolution from a few identical readings without an appropriate model and calibration.

## 15. Clock Frequency and Counter Conversion

A counter-based clock source may increment at frequency \(f\) ticks per second. The elapsed interval can be estimated as:

\[
\Delta t = \frac{counter_{end} - counter_{start}}{f}
\]

For this calculation to be valid, you must know:

- Does the counter advance uniformly with time?
- Is the frequency invariant or does it vary with CPU power states?
- Is the counter synchronized across cores/sockets?
- Can the thread migrate to another core between two reads?
- Does the virtual machine provide a stable counter?
- Can the counter wrap around or reset?

OSes and runtimes usually provide APIs that already handle these concerns. Using standard APIs is generally safer than interpreting raw counters yourself, unless writing a profiler or low-level system with appropriate knowledge and testing.

## 16. Suspend, Sleep, and Clock Domains

Not all monotonic clocks treat suspend time the same way. Some clocks continue advancing while the machine sleeps; others count only active running time. This difference is important for deadlines and timeouts:

- An in-flight request timeout may not need to count laptop sleep time.
- A real-world deadline may need to include machine suspend time.
- A watchdog needs to know how long a process has been unresponsive in the appropriate clock domain.

Check the clock API documentation regarding suspend behavior. Do not assume all monotonic clocks share identical semantics.

## 17. Choosing a Clock by Purpose

| Goal | Priority Property | General Choice |
|---|---|---|
| Log timestamps | Exchangeable calendar point | Wall clock, typically stored in UTC |
| Measure duration | Non-decreasing, sufficient resolution | Monotonic clock |
| Benchmark short operations | Low read cost, suitable resolution, monotonic | Performance counter / high-resolution monotonic API |
| Timeouts/deadlines | Immune to backward wall-clock updates | Monotonic clock; consider suspend semantics |
| CPU profiling | Measures actual CPU consumed | Process/thread CPU-time clock |
| Cross-machine timestamp alignment | Accuracy and clock sync | Synchronized wall clock; add ID/sequence to infer causal order |
| Timer control | Timer granularity and dispatch latency | Appropriate timer API with scheduler/event loop |

There is no single best clock for every task. Choosing the wrong clock can introduce logic bugs even when the API returns valid values.

## 18. Example: Measuring an Operation's Latency

One way to measure duration:

~~~text
start = monotonic_now()
result = perform_operation()
end = monotonic_now()

elapsed = end - start
record_latency(elapsed)
~~~

If the operation can fail, still decide whether to measure failure duration as well. If there are multiple phases, record separate monotonic checkpoints to break down latency:

~~~text
t0 = monotonic_now()
parse_request()
t1 = monotonic_now()
query_storage()
t2 = monotonic_now()
serialize_response()
t3 = monotonic_now()

parse_duration = t1 - t0
storage_duration = t2 - t1
serialize_duration = t3 - t2
~~~

Wall-clock timestamps can be logged alongside to correlate logs across systems, while durations should be computed from a monotonic clock within the same clock domain.

## 19. Example: Measuring CPU Time vs. Wall Time

Suppose a task takes 100 ms of wall time while consuming only 30 ms of CPU time:

- 30 ms is the CPU time allocated to the task per the CPU-time clock.
- The remaining 70 ms may be spent waiting on I/O, waiting on locks, descheduled, or waiting on other resources.

If the task runs multi-threaded, total process CPU time can exceed wall duration because multiple threads use CPUs in parallel. Therefore, never assume CPU time is always less than wall time.

Comparing the two clocks helps distinguish compute-bound workloads from workloads limited by I/O or scheduling, though further profiling is needed to pinpoint exact causes.

## 20. Controlled Measurement of Clock Read Cost

A clock-read benchmark should:

1. Select the exact clock type to evaluate.
2. Warm up the API and runtime if steady-state is the target.
3. Read the clock many times in a loop.
4. Minimize logging and allocations inside the measurement region.
5. Record the iteration count and total duration.
6. Repeat across multiple batches.
7. Report the distribution rather than a single sample.
8. Test on the actual hardware/OS/runtime targeted for deployment.

~~~text
for each batch:
    start = monotonic_now()
    repeat N times:
        value = read_clock()
        consume(value)  // prevent compiler elimination if needed
    end = monotonic_now()
    cost_per_read = (end - start) / N
~~~

This measurement still includes overhead from the loop, function call, storing the value, and the clock used to time itself. It estimates average cost under benchmark conditions, not an absolute constant for every call site.

### 20.1. Preventing the Compiler from Eliminating the Read

In optimized benchmarks, the compiler may eliminate or transform code if read results are not used observably. Use standard benchmark/profiler mechanisms or consume results properly, avoiding heavy synchronization that distorts the operation being measured.

### 20.2. Reading a Clock Can Affect Caches and CPU Pipelines

Reading a counter can alter pipeline state, cache state, or execution ordering. For ultra-short measurements, this overhead can be significant. Benchmark real workloads as well, not only the isolated clock API.

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Nanosecond unit means nanosecond accuracy." | Representation unit says nothing about clock accuracy. |
| "High resolution implies an accurate clock." | Resolution, accuracy, and precision are different properties. |
| "Two equal reads mean no time elapsed." | Duration may be smaller than resolution or quantized. |
| "Wall clocks always advance." | Wall clocks can step or be adjusted backward/forward. |
| "Using wall clock to measure duration is good enough." | Time adjustments can corrupt durations; use a monotonic clock. |
| "Monotonic clocks are for recording date/time." | They usually lack calendar meaning and cross-machine comparability. |
| "A 1 ms timer guarantees the callback runs after exactly 1 ms." | Scheduler/event loop can dispatch late; resolution differs from scheduling accuracy. |
| "Reading a clock is negligible." | Read cost can dominate measurements of very short operations. |
| "A fixed overhead can be subtracted from every measurement." | Read cost and noise vary; naive subtraction introduces error. |
| "CPU time and wall time are the same." | CPU time measures CPU execution; wall time includes waiting and scheduling delay. |
| "Raw CPU cycle counters are always synchronized across cores." | This depends on architecture, OS, virtualization, and clock source. |
| "Monotonic always counts machine sleep time." | Suspend behavior depends on the clock API. |
| "NTP only makes clocks jump." | Systems may step or slew depending on offset and policy. |
| "Timestamps across two machines establish causal order." | Clock skew means timestamps may not reflect causal order. |

## 22. Mental Model for Resolution, Accuracy, and Read Cost

~~~text
            CLOCK SOURCE
                 |
          READ CLOCK VALUE
                 |
      +----------+-----------+
      |          |           |
  RESOLUTION  ACCURACY   READ COST
      |          |           |
  Smallest    Reference   Overhead
    step       offset     per read
      \          |           /
       \         |          /
          MEASUREMENT QUALITY
                 |
       CHOOSE CLOCK BY PURPOSE
        /          |          \
    TIMESTAMP   DURATION     CPU PROFILE
    WALL CLOCK  MONOTONIC   CPU-TIME CLOCK
                 |
       ASSESS JITTER / QUANTIZATION
~~~

Resolution indicates the smallest time step a clock can distinguish; accuracy indicates closeness to the reference; precision/stability describe repeatability and drift; read cost indicates how much resource the measurement itself consumes. Timer granularity and scheduler latency further determine when callbacks actually run.

When choosing a clock, identify **whether you need a calendar timestamp or a duration, whether monotonicity is required, how much reference error is acceptable, whether resolution suffices for the workload, whether the clock can be adjusted or paused on suspend, and whether read cost will skew the measurement**. Evaluating these properties in the actual deployment environment makes timing measurement, scheduling, and diagnostics reliable across program runtimes, independent of any specific programming language.
