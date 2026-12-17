# Limitations of Manual Timing with nanoTime()

`System.nanoTime()` is an appropriate tool for measuring elapsed time inside a Java process. It uses a monotonic clock, not a calendar clock, and does not return a timestamp convertible into a date and time. However, having *nano* in the method name does not mean every call is accurate to one nanosecond, nor does it mean a measurement of a few dozen nanoseconds accurately reflects a method's cost.

Manual timing by reading `nanoTime()` before and after a snippet of code very easily produces misleading results. Results can be affected by timer resolution, clock-read overhead, JIT warm-up and optimizations, garbage collection, safepoints, OS scheduling, CPU frequency, contention, cache state, and the timing loop structure itself. A single fast run or a single average number is not enough to conclude which implementation is better.

This lesson explains the contract of `System.nanoTime()`, common error sources, how to design manual measurements with clear boundaries, and when to switch to JMH or load tests. The goal is to know what a measured number represents, why it can be wrong, and how to base performance conclusions on repeatable data.

## 1. The contract of System.nanoTime()

### 1.1 Monotonic clock for measuring elapsed time

`System.nanoTime()` returns a high-resolution time value from a monotonic time source provided by the JVM/OS. Its value has an arbitrary origin, typically unrelated to the Unix epoch or wall-clock date/time.

What matters is the difference between two readings:

```java
long start = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - start;

System.out.println("Elapsed: " + elapsedNanos + " ns");
```

The absolute value of `start` has no meaning as a timestamp. Only the delta between two reads in the same JVM is meaningful information.

### 1.2 Do not use nanoTime to get current wall-clock time

Do not convert `nanoTime()` results directly into dates/times. When you need a timestamp for logging, storing events, or displaying to users, use `Instant.now()` or `System.currentTimeMillis()`.

| Need | Appropriate API |
|---|---|
| Measure method duration or timeout | `System.nanoTime()` |
| Get current calendar instant | `Instant.now()` |
| Get epoch milliseconds | `System.currentTimeMillis()` |
| Compute deadline/timeout in same process | Store `nanoTime()` baseline and compare via subtraction |

The wall clock can be adjusted by time synchronization, administrators, or virtualization systems. A monotonic clock is built for elapsed time and prevents calendar clock backward/forward jumps from corrupting interval measurements.

### 1.3 Nanosecond is a unit, not an accuracy guarantee

The API returns values in nanoseconds, yet actual resolution depends on platform and runtime. If the clock updates in steps larger than one nanosecond, consecutive calls close together can return the exact same value or values separated by many nanoseconds.

Distinguish three concepts:

- **Unit:** the unit expressing the result; for `nanoTime()`, nanoseconds.
- **Resolution:** the smallest step the clock source can distinguish in the current environment.
- **Accuracy:** closeness to true elapsed time.

Fine resolution does not automatically guarantee high accuracy. Conversely, an API with nanosecond units can still work well for longer timeouts even if the clock cannot distinguish individual nanoseconds.

### 1.4 Compare differences, never absolute timestamps

Do not write timeout logic like this:

```java
long deadline = System.nanoTime() + timeoutNanos;
if (System.nanoTime() >= deadline) {
    // timeout
}
```

Comparing absolute timestamps can fail when the `long` value wraps around. A safer pattern compares the delta between current time and start time:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

long start = System.nanoTime();
long timeoutNanos = TimeUnit.SECONDS.toNanos(3);

while (!condition()) {
    if (System.nanoTime() - start >= timeoutNanos) {
        throw new TimeoutException("Operation timed out");
    }
}
```

Subtraction still works across counter overflow as long as the measured interval is smaller than roughly half the `long` range (approximately 292 years in nanoseconds). For ordinary application timeouts, this condition holds.

### 1.5 Convert units properly

Avoid manually multiplying large numbers without considering overflow:

```java
import java.util.concurrent.TimeUnit;

long start = System.nanoTime();
long timeoutNanos = TimeUnit.SECONDS.toNanos(5);
long elapsedNanos = System.nanoTime() - start;
long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(elapsedNanos);
```

`TimeUnit` expresses units explicitly and reduces millisecond-vs-nanosecond mistakes. If multiplying `seconds * 1_000_000_000L` manually, ensure the multiplication does not overflow.

## 2. What does a manual measurement actually measure?

### 2.1 Interval surrounding the code snippet

Basic pattern:

```java
long start = System.nanoTime();
long result = calculate(input);
long elapsed = System.nanoTime() - start;
```

This number includes everything occurring between the two clock reads in the measuring thread, such as:

- Execution time of the invoked code.
- Method call and data access costs.
- Cache misses, memory stalls, and branch mispredictions.
- OS scheduler pausing the thread and resuming it later.
- Safepoints or GC pauses occurring during the interval.
- Lock contention or waiting for synchronized resources.
- Part of the instrumentation and timer overhead.

Thus, `elapsed` is monotonic wall-clock time elapsed between two points, not necessarily the method's CPU time. If the thread is descheduled for 5 ms mid-measurement, elapsed time includes those 5 ms even though the thread used zero CPU during that gap.

### 2.2 Wall elapsed time differs from CPU time

If you need to know how long a thread/process consumed CPU, use an appropriate CPU-time tool, such as `ThreadMXBean` for platform thread CPU time where supported, or an OS profiler/JFR. `nanoTime()` does not separate CPU execution time from waiting or scheduler delays.

| Quantity | Includes descheduled/waiting time? | Answers |
|---|---|---|
| Elapsed time from `nanoTime()` | Yes | How long did the caller wait? |
| Thread CPU time | Excludes time thread is off CPU | How long did the thread actually consume CPU? |
| Process CPU time | Sum of thread/process CPU time | How much CPU did the process use? |
| Throughput | Operations completed per time unit | How much work did the system process? |

Never compare elapsed time of one snippet against CPU time and treat them as the same quantity.

### 2.3 Measuring one operation or the whole system?

Measuring one method in one thread does not represent end-to-end request latency, multi-threaded throughput, or whole-system performance. Real requests can traverse queues, networks, connection pools, databases, serialization, locks, and retries.

Before measuring, define the question:

- How long does a CPU-bound operation take?
- What is the latency distribution of an end-to-end request?
- How many requests/second does a service handle?
- How much CPU does a thread consume?
- How does a change affect allocation or GC?

Each question requires a different measurement approach and tool.

## 3. Cost and limits of the timer itself

### 3.1 Reading the clock takes time too

Every `System.nanoTime()` call has a cost. This cost depends on CPU, OS, JVM, and how the runtime reads the clock. When the target snippet takes only a few dozen nanoseconds, the cost of two clock reads can represent a huge fraction of the total work.

For example, if an operation takes 20 ns while timer calls and measurement instructions cost roughly as much, the number cannot simply be read as "the method takes 20 ns." The measurement may mostly reflect the harness.

### 3.2 Do not blindly subtract a constant timer overhead

A common habit is timing an empty block, averaging it, and subtracting that from every result. This is unreliable because:

- Timer cost fluctuates with CPU/cache state and runtime state.
- JIT may optimize an empty block differently from real code.
- Two clock reads do not have a strictly fixed cost.
- Schedulers, interrupts, and safepoints affect passes differently.
- Subtraction can make noise larger than the signal being measured.

Instead of trying to subtract a constant, increase the work per measurement to a sufficient duration, run controlled iterations, and use a benchmark harness like JMH.

### 3.3 Measuring overly short snippets

If elapsed time equals only one or a few clock ticks, results can read 0 or jump in quantization steps. Dividing `elapsed / iterations` does not create new precision; it merely divides total error across iterations.

Measuring a larger batch lowers timer overhead ratio, yet does not fix JIT optimizations, loop overhead, or behavioral changes caused by batching. JMH handles many of these problems far better.

## 4. JIT compilation and warm-up

### 4.1 Java code does not run in a single fixed state

In HotSpot, methods can be interpreted or compiled through multiple tiers. Once a method becomes hot, the runtime collects profiles and JIT compiles more optimized machine code. Measuring immediately after startup may measure interpreted or low-tier compiled code, while a later measurement runs optimized code.

Factors altering results:

- Class loading and class initialization.
- Interpreter execution before the method heats up.
- Tiered compilation and OSR (On-Stack Replacement).
- JIT compilation running concurrently with the benchmark.
- Deoptimization when speculative assumptions break.
- Code cache pressure or compilation queue backlogs.

Therefore, do not run a method once and use it as a stable performance baseline.

### 4.2 Warm-up is not just calling a method a few times

Warm-up must bring code and data to a state representative of the target workload. A method might not reach top compilation tiers after a few calls, or warming up with monomorphic inputs may build a profile unlike production where receivers/types/data vary.

Uncontrolled warm-up causes two kinds of bias:

- Measuring too early: code is not yet compiled/optimized.
- Warming up on the wrong workload: code is optimized for different data types or branches than the real workload.

JMH provides separate warm-up iterations and executes benchmarks in multiple forks to reduce profile/JVM state carryover from previous measurements.

### 4.3 Dead-code elimination

If computed results are unused, JIT can eliminate the computation:

```java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    compute(i); // Result is discarded.
}
long elapsed = System.nanoTime() - start;
```

If `compute()` creates no observable side effects and the result goes unused, JIT can drop part or all of the work. The benchmark then measures a program optimized into something different from the author's intent.

Properly returning and consuming results, or JMH `Blackhole`, makes results observable to the harness. Still, avoid adding heavy side effects inside every iteration, as those side effects alter the workload itself.

### 4.4 Constant folding and fixed data

If a benchmark always passes a constant, the compiler can precompute results or optimize branches around that data. Example:

```java
int result = multiply(7, 9);
```

If all inputs are known at compile time, the calculation can be constant-folded. Use state/inputs varying in a representative manner, without generating random numbers or reading files per iteration unless those belong to the benchmark question.

### 4.5 Inlining, escape analysis, and other optimizations

JIT can:

- Inline small methods into callers.
- Eliminate allocations via escape analysis/scalar replacement.
- Hoist loop invariants out of loops.
- Unroll loops or vectorize computations.
- Prune unreachable branches or code paths per profile.
- Eliminate locks in certain cases.

Wrapping a large loop around a method can cause JIT to optimize the entire loop in ways that never occur in application code. Conversely, calling a method via a monomorphic interface in a benchmark creates a different call site than polymorphic production calls.

### 4.6 Deoptimization and profile contamination

When a speculative assumption breaks, the JVM can deoptimize and fall back to less-optimized execution before recompiling. Benchmarks can exhibit outliers or sharp shifts when input/type profiles change.

Running multiple implementations inside the same JVM lets profiles, class loading, code cache, and GC state interfere with one another. JMH uses separate forked processes to reduce cross-benchmark contamination.

## 5. Garbage collection and allocation

### 5.1 GC can fall inside the measurement window

If a snippet allocates objects, GC can trigger during measurement. Elapsed time then includes application pauses or allocation/GC work. One run with GC and one without GC can look wildly different.

Example:

```java
long start = System.nanoTime();
for (int i = 0; i < 100_000; i++) {
    byte[] bytes = new byte[1024];
}
long elapsed = System.nanoTime() - start;
```

If the objects do not escape and are unused, JIT can eliminate the allocation. If allocation does happen, GC behavior depends on heap state and prior execution history.

### 5.2 Do not strip GC from benchmarks if production has GC

Calling `System.gc()` before every pass or sizing heap huge to avoid GC can make benchmarks unrepresentative of production. If production workloads allocate and trigger GC, benchmarks must measure allocation rate, bytes/op, and GC cost as part of the system.

If the question is strictly CPU cost of pure math, you can design the benchmark to avoid unintended allocation. Make explicit that it is a pure computation microbenchmark, not a real request-path measurement.

### 5.3 Heap state and execution order

Benchmark A running earlier can leave heap occupancy, object graphs, or compiled code affecting benchmark B. Re-running in reverse order or using separate forks helps uncover order dependencies. JMH forks isolate processes; warm-up and measurement iterations stabilize state within each fork.

## 6. OS and hardware noise

### 6.1 OS scheduling and context switches

The measuring thread can be paused by the scheduler for other threads, interrupts, or kernel work. `nanoTime()` still counts this interval. On shared machines, another process can grab CPU right in the middle of a benchmark.

### 6.2 CPU frequency and thermal behavior

Modern CPUs adjust clock frequency based on load, temperature, power budgets, and system policies. A benchmark run while the CPU is boosting can be faster than a later run once the CPU heats up or hits power limits.

Do not infer fixed performance from a single short measurement. Monitor CPU frequency, temperature/throttling where the platform exposes it, and keep the benchmark environment stable.

### 6.3 Caches, TLB, NUMA, and memory locality

The first pass may hit cold caches; subsequent passes may benefit from data sitting in L1/L2/L3. Memory allocation and thread migration also affect NUMA locality, TLBs, and cache coherence.

If production processes datasets larger than CPU caches, benchmarking a small array that fits in cache yields overly optimistic numbers. Choose data sizes, locality, and concurrency matching the question.

### 6.4 Container CPU throttling

Inside containers, CPU quotas can throttle threads even when the host has idle CPUs elsewhere. `nanoTime()` records throttling wait time just like normal elapsed time. An unthrottled laptop measurement and a quota-limited container measurement cannot be compared directly without accounting for environment differences.

When benchmarking in containers, record CPU quota, cpuset, memory limit, throttling counters, and competing processes in the same cgroup.

### 6.5 Virtualization and shared hosts

VMs/cloud hosts can share CPU, memory bandwidth, and storage with other workloads. Hypervisor scheduling or noisy neighbors cause runtimes to fluctuate. Fixing JDK and code does not eliminate infrastructure-layer variance.

## 7. Concurrency and lock contention

### 7.1 Single-threaded does not represent multi-threaded

Measuring a method on one thread reveals nothing about throughput when 16 or 64 threads call it simultaneously. As concurrency climbs, cache coherence, lock contention, false sharing, queueing, and CPU saturation can dominate cost.

### 7.2 Do not time every single call when the goal is throughput

Calling `nanoTime()` before/after every operation under high concurrency adds overhead and can add contention on timers or result recording. For throughput, typically measure operations completed over a sufficiently long interval using a multi-thread-capable benchmark harness.

### 7.3 Lock contention and wait time

Thread elapsed time can include waiting on monitors/locks. To tell whether a method is slow due to CPU or locks, combine JFR monitor contention events, thread dumps, and CPU profiles. `nanoTime()` alone cannot categorize the cause.

### 7.4 False sharing and benchmark state

Two threads updating independent variables located on the same cache line cause cache-line ping-pong across cores. Poorly designed benchmark state can measure false sharing instead of the intended algorithm. JMH provides `@State` and `@Group` to structure state/threads; `@Contended` has usage conditions and depends on the JDK.

## 8. Biases from how the measurement is written

### 8.1 Single measurement

A single sample can coincide with thread descheduling, GC, or a CPU frequency shift. Never draw conclusions from one run.

### 8.2 Writing a large manual loop

A large loop allows the compiler to unroll/vectorize, hoist invariants, or optimize the method around an unrepresentative call site. Dividing total elapsed by iteration count also amortizes loop and harness overhead into the result.

### 8.3 Writing output inside the measured block

`System.out.println`, logging, file I/O, or updating a shared counter inside the measured region can cost far more than the target operation. Store results in local state and print/write after measurement completes.

### 8.4 Creating inputs inside the measured block

If the goal is measuring an algorithm, yet every iteration constructs inputs, generates random numbers, parses strings, or reads files, the measurement sums all of those tasks. Include setup inside measurement only when setup belongs to the real workload.

### 8.5 Alternating A/B order

Always running A then B can let B benefit from warm caches or suffer from thermal/CPU state compared to A. Run multiple forks, swap order, or interleave A/B to detect order effects. For production code changes, measure under identical conditions and traffic profiles.

## 9. Statistics: a single mean is not enough

### 9.1 Time distributions

Latency typically has a right-skewed distribution: most requests are fast, while a small fraction are slow due to GC, queues, locks, I/O, or scheduling. The mean can hide the tail.

Inspect at least:

- Sample count and measurement duration.
- Median (p50).
- p90/p95/p99, or p99.9 if sample size is sufficient.
- Minimum/maximum as supporting context, not primary conclusions.
- Mean and standard deviation when distribution and goal fit.
- Confidence intervals or variation across forks/runs.

### 9.2 Outliers

Never automatically drop all outliers. An outlier may be environmental noise, or it may reflect a real GC pause or production tail latency. Investigate the cause and state filtering rules beforehand if excluding samples.

### 9.3 Meaningful comparisons

If implementation A has median 100 ns and B has 98 ns while cross-fork variation is 10 ns, there is not enough evidence that B is faster. Differences must exceed the noise floor and repeat across multiple runs.

Do not report improvement percentages to several decimal places when measurement uncertainty exceeds the observed delta.

### 9.4 Coordinated omission in load tests

A load generator that sends the next request only after the previous finishes can stop generating load while the system stalls. Histograms then omit intervals during which requests should have arrived; this phenomenon is called coordinated omission.

This is a system-level load-generation/latency-measurement issue, not a bug in `nanoTime()` itself. Use load generators with appropriate request schedules and tools that handle coordinated omission when needed.

## 10. Proper manual timing patterns for elapsed time

### 10.1 Measuring a sufficiently long task or batch of tasks

```java
import java.util.concurrent.TimeUnit;

public final class ElapsedTimeExample {
    public static void main(String[] args) {
        long start = System.nanoTime();
        long result = performUsefulWork();
        long elapsed = System.nanoTime() - start;

        System.out.printf(
                "result=%d elapsed=%d ms%n",
                result,
                TimeUnit.NANOSECONDS.toMillis(elapsed));
    }

    private static long performUsefulWork() {
        long value = 0;
        for (int i = 1; i <= 1_000_000; i++) {
            value += (long) i * 31;
        }
        return value;
    }
}
```

This pattern is useful for coarse-grained task timing or logging a phase duration. It is not a reliable microbenchmark: JIT warm-up, process startup, CPU state, and GC can still alter results.

### 10.2 Taking multiple passes and recording individual samples

```java
long[] samples = new long[20];
long checksum = 0;

for (int i = 0; i < samples.length; i++) {
    long start = System.nanoTime();
    long result = performUsefulWork();
    samples[i] = System.nanoTime() - start;
    checksum += result;
}

// Log results after the timing loop; never log inside the measured region.
System.out.println(checksum);
```

This remains a basic measurement. Separate warm-up is still needed, avoid logging inside the timed block, use representative inputs, and recognize that samples within one process are not fully independent because they share JIT profiles, heap, caches, and environment.

### 10.3 Never compute deadlines from wall clock

```java
import java.util.concurrent.TimeUnit;

long startedAt = System.nanoTime();
long timeout = TimeUnit.MILLISECONDS.toNanos(500);

while (!isReady()) {
    if (System.nanoTime() - startedAt >= timeout) {
        return false;
    }
    Thread.onSpinWait(); // Only suited to certain short polling loops.
}
return true;
```

This example illustrates timeout measurement with a monotonic clock. `Thread.onSpinWait()` is not a default wait mechanism for all cases; spin loops consume CPU and can cause contention. For longer waits, use appropriate blocking/synchronization primitives.

## 11. When to use JMH?

### 11.1 What is JMH?

Java Microbenchmark Harness (JMH) is a framework for JVM microbenchmarks. It handles warm-up, measurement iterations, forks, thread counts, result consumption, and many harness details that manual timing overlooks.

JMH does not turn every benchmark into a perfect production model. The author must still choose state, inputs, benchmark scope, and workloads fitting the question. Yet for measuring the cost of a Java method/operation, JMH is generally far more reliable than wrapping `nanoTime()` around a loop.

### 11.2 Minimal JMH example

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class ArithmeticBenchmark {
    private long input = 123_456L;

    @Benchmark
    public long multiplyAndAdd() {
        return input * 31 + 7;
    }
}
```

JMH receives the benchmark method's return value to consume results, reducing dead-code elimination risk. For complex benchmarks, `Blackhole` can consume multiple outputs without creating unwanted side effects.

### 11.3 Warm-up, measurement, and forks

Example JMH command:

```bash
java -jar target/benchmarks.jar ArithmeticBenchmark \
  -wi 5 -i 8 -f 3 -t 1
```

- `-wi 5`: 5 warm-up iterations.
- `-i 8`: 8 measurement iterations.
- `-f 3`: 3 forked JVM processes.
- `-t 1`: one benchmark thread.

These numbers are examples. Adjust iteration duration/count and forks based on stability, runtime, and workload. Fresh forked processes isolate JIT profiles, heaps, and runtime states across benchmarks.

### 11.4 Choosing a benchmark mode

| Mode | Meaning |
|---|---|
| `AverageTime` | Average time per operation under benchmark conditions. |
| `Throughput` | Operations per unit of time. |
| `SampleTime` | Samples operation durations to inspect distribution. |
| `SingleShotTime` | Measures one execution per iteration; useful for certain cold/startup problems with careful design. |

Pick the mode according to the question. Average time does not replace end-to-end tail latency; microbenchmark throughput does not represent throughput of a service with networks/databases.

### 11.5 State scope and concurrency

- `Scope.Thread`: each benchmark thread has its own state.
- `Scope.Benchmark`: threads share one state.
- `Scope.Group`: state shared within a benchmark thread group.

State scope affects contention and cache behavior. If measuring a concurrent data structure, design thread counts and shared state to match the real question. If state is accidentally shared, the benchmark may measure unintended lock contention.

### 11.6 Blackhole and preventing benchmarks from optimizing away

When benchmarking multiple results or an operation with no useful return value:

```java
@Benchmark
public void consumeResult(org.openjdk.jmh.infra.Blackhole blackhole) {
    blackhole.consume(computeValue());
}
```

`Blackhole` makes results observable to the harness. Never use `System.out.println()` to keep results alive in a benchmark, as I/O will overwhelm the operation.

## 12. JMH does not replace load tests and production profiling

### 12.1 Microbenchmarks answer narrow questions

JMH fits comparing algorithms, collections, parsers, math, or JVM code snippets. It does not automatically simulate networks, databases, queues, load balancing, retries, TLS, or production resource limits.

### 12.2 Load tests answer system questions

When you need end-to-end latency and throughput, use load tests with:

- Representative request mixes and payloads.
- Well-defined concurrency/rates.
- Warm-up and steady-state durations.
- p50/p95/p99/p99.9 latency distributions.
- Error rates, timeouts, queue depth, and downstream saturation.
- Load generation avoiding coordinated omission.

### 12.3 JFR and profilers answer root-cause questions

When you know an operation is slow without knowing why, use JFR/CPU profilers/`async-profiler` or suitable tools to pinpoint CPU hot spots, allocations, GC, lock contention, thread states, and I/O. A timer tells you "how long"; a profiler helps find "where the time went."

## 13. Workflow for designing a trustworthy measurement

1. Write a clear hypothesis and target quantity: elapsed time, CPU time, throughput, or end-to-end latency.
2. Select code boundaries and decide which setup belongs to the workload and which stays outside the timed region.
3. Use representative inputs/datasets; avoid constants that trigger JIT constant folding or overly monomorphic profiles.
4. Ensure outputs are observable; avoid dead-code elimination and avoid measurement side effects dominating the operation.
5. Warm up sufficiently to reach the appropriate JIT/runtime state; use separate forks when comparing implementations.
6. Collect enough samples/forks; save raw data and report distributions instead of a single mean.
7. Record JDK vendor/version, JVM flags, OS, CPU, memory, container quotas, and benchmark version.
8. Monitor GC, allocations, safepoints, CPU frequency/throttling, and background load.
9. Run A/B comparisons under equivalent conditions, alternating order if needed to detect order effects.
10. Use JMH for microbenchmarks, load tests for systems, and JFR/profilers for root causes.
11. Repeat measurements and inspect variance; never claim improvements smaller than noise as solid conclusions.
12. Archive benchmark code, raw outputs, and environment metadata so runs remain reproducible after JDK or hardware changes.

## 14. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| `nanoTime()` has exact one-nanosecond accuracy. | Unit is nanoseconds; resolution/accuracy depend on platform. |
| `nanoTime()` values are epoch timestamps. | Origin is arbitrary; only use deltas between two reads. |
| `nanoTime()` measures method CPU time. | It measures elapsed time, including descheduled or waiting time. |
| Measuring once is enough. | One sample can be skewed by JIT, GC, scheduler, and CPU state. |
| Calling a method a few times is always enough warm-up. | Warm-up must bring code/profiles to a representative state; use JMH warm-up/forks. |
| Unused results still benchmark accurately. | JIT can eliminate unobservable computations. |
| Subtracting fixed timer overhead yields exact numbers. | Timer cost and runtime noise vary; subtraction can increase error. |
| Dividing loop elapsed time by iteration count gives method cost. | Loops, JIT optimizations, setup, and harness alter measurements. |
| Having no GC in a benchmark is better. | If production has allocation/GC, omitting GC makes benchmarks less representative. |
| Mean suffices to describe latency. | Distributions and tail percentiles can matter more than the mean. |
| JMH replaces load tests. | JMH measures microbenchmarks; load tests measure end-to-end system behavior. |
| Seeing no GC pauses means code is fast. | CPU contention, locks, I/O, schedulers, and downstream services can still dominate latency. |

## 15. Checklist before trusting a nanoTime number

| Question | If unclear |
|---|---|
| Are you measuring elapsed time or CPU time? | Re-select metric and tool. |
| Is the interval long enough relative to timer resolution/overhead? | Measure a batch or use JMH. |
| Has code warmed up and JIT stabilized? | Separate warm-up/measurement and use forks. |
| Are results consumed? | Avoid dead-code elimination via return/`Blackhole`. |
| Are inputs representative? | Avoid constant folding and skewed profiles. |
| Are GC/safepoints/lock contention occurring? | Collect GC logs, JFR, and thread data. |
| Is CPU/container throttled or facing noisy neighbors? | Record quotas, cpuset, CPU load, and environment. |
| Are there enough samples and multiple runs? | Report distributions and variation. |
| Are results reproducible? | Save JDK, flags, code, raw data, and environment. |
| Is the question microbenchmark or service latency? | Pick JMH or load testing at the proper scope. |

## 16. Key takeaways

- `System.nanoTime()` measures elapsed time using a monotonic clock; its origin is arbitrary and it is not a calendar timestamp.
- Nanosecond units do not guarantee one-nanosecond timer resolution or accuracy.
- Use subtraction `System.nanoTime() - start` for elapsed/timeouts; avoid direct comparison of two absolute timestamps.
- Elapsed time includes time the thread is delayed by the scheduler, waiting on locks, safepoints, or GC; it is not CPU time.
- Timer calls have cost; measuring overly short blocks lets overhead and clock resolution dominate results.
- JIT warm-up, tiered compilation, OSR, inlining, constant folding, dead-code elimination, escape analysis, and deoptimization alter measurements.
- GC, allocations, heap state, caches, CPU frequency, thermal behavior, cgroup throttling, and background loads create noise.
- A single measurement or a single mean is insufficient; multiple samples/forks and inspection of distributions, tails, and variance are needed.
- JMH manages warm-up, measurement, forks, state, and result consumption for microbenchmarks; authors still must pick the right workload.
- Load tests measure end-to-end latency/throughput; JFR/profilers help find where costs occur.
- Do not strip GC or inject measurement side effects if doing so makes benchmarks diverge from production workloads.
- Record JDK, flags, hardware, container limits, inputs, and raw results so measurements remain reproducible.

Whenever you see a `nanoTime()` number, ask which interval it measured, under what JIT state, on what environment, and what waiting periods were included. Use manual timing for coarse-grained task durations and timeouts; use JMH for microbenchmarks; use load tests with JFR/profilers for production behavior. Keeping these distinctions clear prevents turning an attractive nanosecond figure into a wrong performance conclusion.
