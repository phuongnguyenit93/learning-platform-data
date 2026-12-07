# Using AtomicInteger or AtomicLong for Mutable State

A Gauge in Micrometer represents the value of a state at the time it is read. When that state is updated by multiple threads, a plain integer variable may not be safe enough. `AtomicInteger` and `AtomicLong` provide atomic read, write, and update operations suitable as data sources for a Gauge.

Common examples are the number of running tasks, the number of active requests, the number of connections in use, or the total number of bytes currently in a buffer. The application updates the atomic value when state changes; the Gauge reads the current value from that object when the registry samples.

## 1. A Gauge Measures Current State

A Gauge differs from a Counter in semantics:

- A Counter counts cumulative events and only increases.
- A Gauge reflects state that can increase or decrease.
- A Timer records duration and execution count.
- A Distribution summary records the distribution of a quantity.

Suppose the application needs to know how many tasks are running concurrently. When a task starts, the value increases by one; when a task finishes, the value decreases by one. The value at any moment is the current state, so a Gauge is appropriate.

~~~text
Task starts         activeJobs = activeJobs + 1
Task finishes       activeJobs = activeJobs - 1
Gauge reads         current activeJobs
~~~

If the goal is to count the total number of tasks started over the entire runtime, use a Counter. Do not use a Gauge in place of a Counter simply because both hold an integer.

## 2. Why Use AtomicInteger or AtomicLong?

In a multithreaded application, multiple threads can update the same variable. A normal addition or subtraction consists of read, compute, and write-back steps. When these steps interleave, an update can be lost.

Example with a shared `int` variable:

~~~java
private int activeJobs;

public void jobStarted() {
    activeJobs++;
}
~~~

If two threads both read the value 5 before writing, both may write 6. The correct value should be 7, but the result is only 6. This is a race condition caused by a non-atomic increment.

You can synchronize using `synchronized`, but `AtomicInteger` provides convenient atomic update operations for simple numeric states:

~~~java
private final AtomicInteger activeJobs = new AtomicInteger();

public void jobStarted() {
    activeJobs.incrementAndGet();
}

public void jobFinished() {
    activeJobs.decrementAndGet();
}
~~~

The operations above are performed atomically. Multiple threads calling `incrementAndGet()` concurrently will not lose increments.

### How Do AtomicInteger and AtomicLong Differ?

| Type | Integer range | Suitable use cases |
|---|---:|---|
| AtomicInteger | -2,147,483,648 to 2,147,483,647 | Concurrent requests or tasks, bounded element counts |
| AtomicLong | -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 | Bytes, capacities, potentially large counts, or long-lived state counters |

Choose the type according to the practical bounds of the quantity. Using `AtomicInteger` for concurrent task counts is usually sufficient. Use `AtomicLong` for total bytes or quantities that may exceed the `int` limit.

Micrometer reads Gauge values as floating-point `double`. Therefore, even if the source is `AtomicLong`, very large integers exceeding the exact precision range of `double` (approximately 2^53) may lose precision when exported as metrics. For typical operational states, this limit is rarely an issue; do not use a Gauge as a channel for storing exact arbitrary-precision integers.

## 3. Registering AtomicInteger as a Gauge Source

Micrometer can register a Gauge that reads values directly from an `AtomicInteger`:

~~~java
AtomicInteger activeJobs = new AtomicInteger();

Gauge.builder("jobs.active", activeJobs, AtomicInteger::get)
    .description("Number of running tasks")
    .register(registry);
~~~

Three key components:

1. `"jobs.active"` is the metric name.
2. `activeJobs` is the object holding mutable state.
3. `AtomicInteger::get` is the function that reads the current value when the Gauge is sampled.

After registration, updating the atomic value changes the Gauge value on the next read:

~~~java
activeJobs.incrementAndGet();
// Gauge reads 1

activeJobs.incrementAndGet();
// Gauge reads 2

activeJobs.decrementAndGet();
// Gauge reads 1
~~~

You do not need to re-register the Gauge after each increment or decrement. The meter is registered once; the atomic object continues providing the new state.

### Keeping a Strong Reference to the Measured Object

Micrometer's Gauge typically holds a weak reference to the source object to prevent the meter from keeping the entire object graph alive indefinitely. Therefore, the application must hold a strong reference to the measured object for as long as observation is needed.

A safe approach is to store the atomic value in a field of a bean or long-lived component:

~~~java
@Component
public class JobState {
    private final AtomicInteger activeJobs = new AtomicInteger();

    public JobState(MeterRegistry registry) {
        Gauge.builder("jobs.active", activeJobs, AtomicInteger::get)
            .description("Number of running tasks")
            .register(registry);
    }
}
~~~

Avoid creating an atomic object solely inside the registration call:

~~~java
Gauge.builder(
    "jobs.active",
    new AtomicInteger(),
    AtomicInteger::get
).register(registry);
~~~

After the constructor or method finishes, no strong reference keeps that object alive. It can be reclaimed by the garbage collector, leaving the Gauge unable to read the expected value. A Gauge value without a valid source may be represented as `NaN` depending on the registry and backend.

## 4. Using AtomicLong for Capacity or Current Total Bytes

When state can exceed the `int` range, use `AtomicLong`. For example, the application needs to observe the total number of bytes currently in a buffer:

~~~java
private final AtomicLong bufferedBytes = new AtomicLong();

public void bytesAdded(long count) {
    if (count < 0) {
        throw new IllegalArgumentException("count must be non-negative");
    }
    bufferedBytes.addAndGet(count);
}

public void bytesReleased(long count) {
    if (count < 0) {
        throw new IllegalArgumentException("count must be non-negative");
    }

    bufferedBytes.updateAndGet(current -> {
        if (count > current) {
            throw new IllegalStateException("buffered byte count would become negative");
        }
        return current - count;
    });
}
~~~

Register the Gauge to read the value:

~~~java
Gauge.builder("buffer.bytes.current", bufferedBytes, AtomicLong::get)
    .description("Total bytes currently in the buffer")
    .baseUnit("bytes")
    .register(registry);
~~~

`addAndGet` atomically adds the byte increase. `updateAndGet` performs an update based on the current value and validates that the result does not go negative. The update function may be retried under contention, so the lambda should only compute from its input and the current value; do not put side effects inside the lambda.

If another component is already the authoritative source of capacity, you can use `set(currentValue)` to synchronize the snapshot. However, if multiple threads update by deltas concurrently, use atomic operations like `addAndGet` or `updateAndGet` instead of separate reads and writes.

## 5. Integrating Gauge with Spring Boot

In Spring Boot, you can create a bean dedicated to managing state and register the Gauge in the constructor. The following example tracks the number of running tasks:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

@Component
public class JobMetrics {
    private final AtomicInteger activeJobs = new AtomicInteger();

    public JobMetrics(MeterRegistry registry) {
        Gauge.builder("jobs.active", activeJobs, AtomicInteger::get)
            .description("Number of running tasks")
            .register(registry);
    }

    public <T> T trackJob(Supplier<T> operation) {
        activeJobs.incrementAndGet();
        try {
            return operation.get();
        } finally {
            activeJobs.decrementAndGet();
        }
    }

    public int activeJobs() {
        return activeJobs.get();
    }
}
~~~

The service uses the wrapper to track the task lifecycle:

~~~java
public Result process(Job job) {
    return jobMetrics.trackJob(() -> jobProcessor.process(job));
}
~~~

The increment occurs before processing and the decrement occurs in `finally`. Thus, whether processing completes normally or throws an exception, the running task count is still decremented exactly once.

Only increment after the task is actually accepted and starts executing. If you increment immediately upon submitting to an executor and the task is rejected or canceled before running, you must have a corresponding path to decrement; otherwise the Gauge can drift.

In an application with multiple task types, choose names and tags with low cardinality, such as `worker_pool=mail` or `worker_pool=report`. Do not attach task IDs, request IDs, or arbitrary filenames to tags.

## 6. Updating Atomic State Safely Across Multiple Threads

Common APIs of `AtomicInteger` and `AtomicLong` include:

| API | Meaning |
|---|---|
| `get()` | Reads the current value |
| `set(value)` | Writes a new value |
| `incrementAndGet()` | Increments by one and returns the updated value |
| `getAndIncrement()` | Increments by one and returns the previous value |
| `decrementAndGet()` | Decrements by one and returns the updated value |
| `addAndGet(delta)` | Adds delta and returns the result |
| `compareAndSet(expect, update)` | Updates only if the current value equals `expect` |
| `updateAndGet(function)` | Atomically computes and updates according to the function |

With a Gauge, you typically only need `get()` for reading and update operations to change state. Choose the API according to business semantics; do not use `set` if multiple threads are adding/subtracting deltas because a `set` can overwrite an update that just occurred on another thread.

### Guaranteeing Paired Increment/Decrement

For active task counts, every increment must have a corresponding decrement. A `try`/`finally` structure helps ensure this:

~~~java
activeJobs.incrementAndGet();
try {
    executeJob();
} finally {
    activeJobs.decrementAndGet();
}
~~~

Do not write:

~~~java
activeJobs.incrementAndGet();
executeJob();
activeJobs.decrementAndGet();
~~~

If `executeJob()` throws an exception, the decrement line will not execute and the Gauge remains permanently inflated.

Also ensure you do not decrement twice for the same task, such as decrementing in both a completion callback and a cancellation handler. Atomic operations guarantee updates are not lost; they do not automatically understand task lifecycle rules.

### Avoiding Negative State

If a Gauge represents an active count or current capacity, a negative value usually indicates a lifecycle management bug. Design clear increment/decrement points and test success, failure, timeout, cancellation, and rejection paths.

Do not hide bugs by always clamping negative values to 0 after every decrement. Clamping can make dashboards look valid while masking counting errors. Detect invariant violations at the update site and fix the root cause.

## 7. A Gauge Is a Snapshot, Not an Event History

A Gauge is sampled when the registry or backend reads metrics. If a value rises from 0 to 10 and returns to 0 between two scrapes, the backend may only see 0 on both reads. A Gauge does not retain peaks or every intermediate change.

Example:

~~~text
t0: scrape -> activeJobs = 0
t1: 10 tasks run concurrently
t2: all tasks finish
t3: scrape -> activeJobs = 0
~~~

The dashboard cannot conclude that the task count ever reached 10 from those two Gauge samples alone.

If you need to observe the current count, use a Gauge. If you need to count the total number of tasks run, use a Counter. If you need execution time, use a Timer. If you need to track maximum values or distributions over time, consider a meter or statistical mechanism suited to that question.

### Tracking Peak Values

You can use a separate `AtomicInteger` or `AtomicLong` to store the highest observed level:

~~~java
private final AtomicInteger peakActiveJobs = new AtomicInteger();

private void updatePeak(int current) {
    peakActiveJobs.accumulateAndGet(current, Math::max);
}
~~~

Register `peakActiveJobs` as a separate Gauge. This value represents the peak since the last reset, not the number of currently active tasks. If you need peaks per time window, you must design a clear reset interval and synchronization; do not share the same metric name for two different semantics.

## 8. Testing a Gauge Backed by AtomicInteger

You can use `SimpleMeterRegistry` to check Gauge values without Prometheus:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AtomicGaugeTest {

    @Test
    void gaugeReadsLatestAtomicIntegerValue() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            AtomicInteger activeJobs = new AtomicInteger(2);

            Gauge.builder("jobs.active", activeJobs, AtomicInteger::get)
                .register(registry);

            assertEquals(
                2.0,
                registry.get("jobs.active").gauge().value()
            );

            activeJobs.incrementAndGet();

            assertEquals(
                3.0,
                registry.get("jobs.active").gauge().value()
            );

            activeJobs.set(0);

            assertEquals(
                0.0,
                registry.get("jobs.active").gauge().value()
            );
        }
    }
}
~~~

The test verifies that the Gauge reads the current value of the same atomic object after updates. There is no need to re-register the meter after changing the value.

For a task-management class, test both success and exception cases:

- The value increases while the task is executing.
- The value returns to the initial level when the task completes.
- The value is still decremented when the task throws an exception.
- Multiple concurrent tasks do not lose increments/decrements.
- The value is non-negative after all tasks finish.

When testing concurrency, use latches or barriers to control when threads start and finish, rather than relying on `Thread.sleep` or random timing.

## 9. Common Mistakes

- **Using `int++` or `long++` on a shared variable:** Non-atomic increments can lose updates when multiple threads run concurrently.
- **Creating a temporary atomic object when registering a Gauge:** The object can be reclaimed by the garbage collector because Gauges typically hold weak references.
- **Registering the Gauge multiple times on every update:** Unnecessarily complicates the registry; register once and update the atomic value.
- **Forgetting to decrement on exception paths:** The running-task Gauge becomes higher than reality.
- **Decrementing twice on completion and cancellation:** The count can become negative.
- **Using a Gauge to count total events:** A Gauge only represents a snapshot; a Counter is more appropriate.
- **Calling `set` from multiple threads while others add deltas:** Updates can overwrite one another if the value source is not synchronized.
- **Using `AtomicInteger` for values that can exceed the `int` limit:** Risks overflow; consider `AtomicLong`.
- **Reading an expensive data structure in the Gauge function:** Sampling can cause load or lock contention; prefer fast, side-effect-free reader functions.
- **Using a Gauge to store history or peak values:** Separate meters and statistical logic are needed for those goals.

## 10. Implementation Checklist

- [ ] The quantity is genuinely a state that can increase and decrease.
- [ ] `AtomicInteger` or `AtomicLong` was chosen according to value range.
- [ ] The atomic object is stored in a field with a sufficiently long lifecycle.
- [ ] The Gauge is registered once with a stable name and tags.
- [ ] The Gauge reader function is fast, safe, and free of side effects.
- [ ] Updates use appropriate atomic operations.
- [ ] Tasks increment/decrement in pairs, including on exceptions or cancellations.
- [ ] Invariant checks ensure state does not go negative.
- [ ] IDs or high-cardinality values are not placed in tags.
- [ ] Continuous and multithreaded updates are tested.
- [ ] It is clearly established that a Gauge is a snapshot and is not used in place of event history.

When a numeric state is updated concurrently by multiple threads, hold it in an atomic object with a clear lifecycle, register a Gauge reading that object exactly once, and update it using atomic operations. This approach ensures measurements reflect the current state without losing updates due to race conditions.
