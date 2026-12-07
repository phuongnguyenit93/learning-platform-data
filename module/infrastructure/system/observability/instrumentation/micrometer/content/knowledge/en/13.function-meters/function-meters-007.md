# Duplicate Identity Registration and Limitations of Immutable Number Objects

Micrometer's function meters read metrics from an object and a value-accessor function. This is useful when a library or business component already maintains its own counters and total durations. However, the registry identifies meters by name and tag set. If you re-register the same identity with a different object, the subsequent registration does not replace the data source currently used by the meter.

Another issue arises when passing `Integer`, `Long`, or `Double` directly to a function meter. These numeric wrapper classes are immutable. The measurement function continues reading the exact object passed at registration time; reassigning a variable to a new number does not mutate the old object. For a function meter to reflect new values, you must supply an updatable state source with a sufficiently long lifecycle.

## 1. Function meters read state from an object

Function meters differ from meters updated directly via `increment()` or `record()` APIs. When registering a function meter, the application provides:

1. An object holding state.
2. A function reading one or more values from that object.
3. A meter name and tag set used for identification.

Micrometer calls the accessor function when the registry samples or exports metrics. The application does not call `increment()` on FunctionCounter or `record()` on FunctionTimer; instead, it updates the source object observed by the function meter.

Two common types:

- FunctionCounter reads a cumulative count value from the source object.
- FunctionTimer reads completion count and cumulative total time from the source object.

FunctionCounter example:

~~~java
AtomicLong completedJobs = new AtomicLong();

FunctionCounter.builder(
        "jobs.completed",
        completedJobs,
        AtomicLong::doubleValue
    )
    .description("Total number of completed jobs")
    .register(registry);
~~~

When a job completes, the application updates the source:

~~~java
completedJobs.incrementAndGet();
~~~

On the next read, FunctionCounter calls `AtomicLong::doubleValue` and retrieves the current value of that same `AtomicLong` object.

## 2. Registries identify meters by name and tags

The metric name and tag key/value pairs define a meter identity in a registry. For example:

- `jobs.completed{worker_pool=mail}`
- `jobs.completed{worker_pool=report}`

These two meters share the same name but have different tag values, so they are two distinct identities.

Conversely, two builders with the same name and the same tag set request the exact same identity, even if created with two different source objects. The registry does not treat the source object as an additional identifying dimension.

This has an important consequence for function meters: once an identity is registered, calling the builder again with another object is not how you swap the current meter's data source. The registry typically returns the existing meter for that identity. The function bound to the first source remains the one in use.

For example:

~~~java
AtomicLong firstSource = new AtomicLong(10);
AtomicLong secondSource = new AtomicLong(100);

FunctionCounter first = FunctionCounter.builder(
        "jobs.completed",
        firstSource,
        AtomicLong::doubleValue
    )
    .register(registry);

FunctionCounter second = FunctionCounter.builder(
        "jobs.completed",
        secondSource,
        AtomicLong::doubleValue
    )
    .register(registry);
~~~

Both builders use the same name and no tags. Registering `second` neither creates an independent series nor switches the meter to `secondSource`. The registry already holds the `jobs.completed` identity and continues using the function meter registered first.

If subsequently:

~~~java
firstSource.addAndGet(2);
secondSource.addAndGet(50);
~~~

the meter value is still read from `firstSource`. Changes to `secondSource` have no effect on the registered meter.

Do not rely on repeated builder calls to update the object, function, or metadata of an existing meter. Create the meter exactly once within the component's lifecycle and keep the corresponding data source stable.

## 3. How duplicate registration can corrupt metrics

This bug commonly appears when each service or component instantiation creates its own source object and registers it with the same name and tags.

~~~java
public class WorkerMetrics {
    private final AtomicLong completed = new AtomicLong();

    public WorkerMetrics(MeterRegistry registry) {
        FunctionCounter.builder(
                "jobs.completed",
                completed,
                AtomicLong::doubleValue
            )
            .register(registry);
    }
}
~~~

If two `WorkerMetrics` instances are created with the same registry and the same tags, both attempt to register `jobs.completed`. The registry holds only one meter for that identity. One instance ends up updating an object the meter does not read, causing that instance's metrics never to appear.

If the two instances genuinely need separate metrics, define a distinguishing dimension with finite cardinality, such as `worker_pool=mail` and `worker_pool=report`. If they are simply two instances of the same worker pool that should be aggregated, use a shared aggregate state source managed by a clearly designated owner component.

Do not add random instance IDs or task IDs to tags just to avoid collisions. Doing so turns every instance or every execution into a new time series and can cause uncontrolled cardinality growth.

### What about different registries?

Identity is managed per `MeterRegistry`. The same name and tags can be registered independently on two different registries, with each registry maintaining its own meter and source.

This is useful when an application exports the same metric to multiple backends. However, if two registries receive data from a single logical source, ensure they are configured intentionally and are not scraped or aggregated twice by mistake.

## 4. Why are immutable Integer and Long unsuitable as changing sources?

Numeric wrappers such as `Integer`, `Long`, `Double`, and corresponding `Number` classes are immutable. Once created, the value inside the object cannot change.

For example:

~~~java
Long initialValue = 10L;
Long completed = initialValue;

FunctionCounter counter = FunctionCounter.builder(
        "jobs.completed",
        initialValue,
        Number::doubleValue
    )
    .register(registry);

completed = 11L;
~~~

FunctionCounter remains bound to the original `Long` object holding 10. The `initialValue` variable continues holding a strong reference to that object, while the assignment `completed = 11L` only makes `completed` point to a different `Long` object. It does not modify the object passed to the builder. If no strong reference remains for the original `Long`, the function meter's weak reference may allow the garbage collector to reclaim it.

As a result, the meter continues reading the old value. This is a deceptive bug because looking at `completed`, a developer sees it equals 11, yet the function meter does not observe the local variable—it observes the object passed at registration time.

Likewise, the following snippet does not update the registered source:

~~~java
Integer active = 3;

Gauge.builder("jobs.active", active, Integer::doubleValue)
    .register(registry);

active = 4;
~~~

The function gauge keeps reading the original `Integer` object. If you need to observe mutable state, use a mutable object as the source.

## 5. Using AtomicLong for FunctionCounter

`AtomicLong` is a suitable source for FunctionCounter when you need a cumulative counter that can be updated from multiple threads.

~~~java
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.MeterRegistry;

import java.util.concurrent.atomic.AtomicLong;

public class JobMetrics {
    private final AtomicLong completedJobs = new AtomicLong();

    public JobMetrics(MeterRegistry registry) {
        FunctionCounter.builder(
                "jobs.completed",
                completedJobs,
                AtomicLong::doubleValue
            )
            .description("Total number of completed jobs")
            .register(registry);
    }

    public void jobCompleted() {
        completedJobs.incrementAndGet();
    }
}
~~~

`AtomicLong` serves two roles:

- Keeping the same source object throughout the meter's lifecycle.
- Providing atomic updates when multiple threads complete jobs concurrently.

FunctionCounter fits non-decreasing cumulative counts. Do not use it to represent running tasks or current connections because those states can both increase and decrease. Use Gauge for current state.

If throughput is needed, backends typically calculate the FunctionCounter's rate of increase over a time window. Do not reset the counter to 0 periodically if you want to preserve monotonic counter semantics; resetting can cause negative rates or hard-to-interpret gaps.

### Using LongAdder under heavy concurrent updates

For counters experiencing very high write load, `LongAdder` can reduce contention across threads. It does not extend `Number`, but the function can read `sum()`:

~~~java
LongAdder completedJobs = new LongAdder();

FunctionCounter.builder(
        "jobs.completed",
        completedJobs,
        adder -> adder.sum()
    )
    .register(registry);

// When a job completes:
completedJobs.increment();
~~~

`LongAdder` fits cumulative counters requiring high update throughput. The `sum()` value is an aggregated snapshot at the moment of reading; while multiple threads are updating, the snapshot may reflect state at slightly different instants across samples. Do not use `LongAdder` for operations needing compare-and-set or reading/writing a single value under complex atomic conditions.

## 6. If you must observe an immutable number

If an external data source supplies an immutable `Long` or `Integer`, you can wrap it in a mutable object like `AtomicReference`. The function meter holds the `AtomicReference` and reads the current value via `get()`:

~~~java
import io.micrometer.core.instrument.FunctionCounter;
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<Long> completed = new AtomicReference<>(10L);

FunctionCounter.builder(
        "jobs.completed",
        completed,
        reference -> reference.get().doubleValue()
    )
    .register(registry);

// Swap the Long object inside the reference:
completed.set(11L);
~~~

Here the registered object is `AtomicReference`, not `Long`. `AtomicReference` remains the same object and can point to a new `Long` value. The invoked function reads the current value inside the reference.

Because this is still a FunctionCounter, the returned value must remain cumulative and non-decreasing. If a new snapshot can be smaller than an older snapshot, FunctionCounter no longer has valid semantics; use a Gauge for state that can increase and decrease.

For simple numeric counters, `AtomicLong` is usually clearer and involves less indirection. Only use `AtomicReference` when you need to swap an immutable snapshot or a complex immutable state object.

Ensure the value inside the reference is never null, or handle null explicitly in the function. Never let the accessor function throw an exception when the registry scrapes metrics.

## 7. FunctionTimer also needs an updatable state object

FunctionTimer reads two cumulative quantities from an object:

- Count: the number of completed operations.
- Total time: the total duration of completed operations.

The meter can derive average duration from total time and count. It does not record individual runs like Timer and does not provide a full distribution from these two values alone.

Example state class:

~~~java
import java.util.concurrent.atomic.LongAdder;

public class TaskStatistics {
    private final LongAdder count = new LongAdder();
    private final LongAdder totalNanos = new LongAdder();

    public void record(long elapsedNanos) {
        if (elapsedNanos < 0) {
            throw new IllegalArgumentException("elapsedNanos must be non-negative");
        }
        count.increment();
        totalNanos.add(elapsedNanos);
    }

    public long count() {
        return count.sum();
    }

    public double totalNanos() {
        return totalNanos.sum();
    }
}
~~~

Register the FunctionTimer:

~~~java
import io.micrometer.core.instrument.FunctionTimer;

import java.util.concurrent.TimeUnit;

TaskStatistics statistics = new TaskStatistics();
FunctionTimer.builder(
        "tasks.execution",
        statistics,
        TaskStatistics::count,
        TaskStatistics::totalNanos,
        TimeUnit.NANOSECONDS
    )
    .description("Cumulative execution time of tasks")
    .register(registry);
~~~

When a task completes:

~~~java
long startedAt = System.nanoTime();
try {
    task.run();
} finally {
    statistics.record(System.nanoTime() - startedAt);
}
~~~

FunctionTimer reads `count` and `totalNanos` from the same `statistics` object. This object must live long enough and remain updated throughout the entire lifecycle of the meter.

In the `LongAdder` example, `count` and `totalNanos` are two separately read snapshots. Under concurrent updates, a scrape might read `count` just before an update and `totalNanos` just after that update. For aggregated metrics, small sampling-time discrepancies are usually acceptable. If the application requires a strictly consistent snapshot across multiple fields, design a dedicated synchronized snapshot source and weigh the locking cost.

If you need histograms, percentiles, or SLOs for individual completions, use a standard `Timer` instead of relying solely on `FunctionTimer`. FunctionTimer fits cases where the source component already maintains cumulative count and total time and the application simply needs to publish those aggregated metrics.

## 8. Managing the lifecycle and references of the source object

Function meters typically hold a weak reference to the source object. This ensures a meter does not keep a large object graph alive merely because it is registered in the registry.

Consequently, the application must hold a strong reference to the source object for as long as the meter needs to operate. The common pattern is storing the object in a field of a singleton bean or state-management component:

~~~java
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

import java.util.concurrent.atomic.AtomicLong;

@Component
public class JobMetrics {
    private final AtomicLong completedJobs = new AtomicLong();

    public JobMetrics(MeterRegistry registry) {
        FunctionCounter.builder(
                "jobs.completed",
                completedJobs,
                AtomicLong::doubleValue
            )
            .register(registry);
    }
}
~~~

Avoid creating the object inline in the builder call without keeping a reference anywhere:

~~~java
FunctionCounter.builder(
        "jobs.completed",
        new AtomicLong(),
        AtomicLong::doubleValue
    )
    .register(registry);
~~~

Once the method exits, no strong reference to the `AtomicLong` remains. The garbage collector can reclaim it, leaving the function meter unable to read state. Depending on the implementation, the meter may return NaN or fail to provide valid measurements.

For FunctionTimer as well, you must retain the statistics object and all required state. Register the meter once in the constructor or configuration step, then only update the source object.

## 9. Testing duplicate registration and immutable sources

You can use `SimpleMeterRegistry` to test that the same identity does not switch to a new source just because the builder is invoked again.

~~~java
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicLong;

import static org.junit.jupiter.api.Assertions.assertEquals;

class FunctionCounterIdentityTest {

    @Test
    void duplicateIdentityKeepsOriginalSource() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            AtomicLong firstSource = new AtomicLong(10);
            AtomicLong secondSource = new AtomicLong(100);

            FunctionCounter.builder(
                    "jobs.completed",
                    firstSource,
                    AtomicLong::doubleValue
                )
                .register(registry);

            FunctionCounter.builder(
                    "jobs.completed",
                    secondSource,
                    AtomicLong::doubleValue
                )
                .register(registry);

            firstSource.addAndGet(2);
            secondSource.addAndGet(50);

            assertEquals(
                12.0,
                registry.get("jobs.completed").functionCounter().count()
            );
        }
    }
}
~~~

This test proves the registry keeps reading the source from the first registration. Exact behavior on duplicate registration or meter type conflicts may vary by registry and version; the key point is not to rely on a second registration to replace an existing source.

Testing the limitation of immutable `Long`:

~~~java
@Test
void immutableLongDoesNotReflectVariableReassignment() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
        Long initialValue = 10L;
        Long completed = initialValue;

        FunctionCounter.builder(
                "jobs.completed.immutable",
                initialValue,
                Number::doubleValue
            )
            .register(registry);

        completed = 20L;

        assertEquals(
            10.0,
            registry.get("jobs.completed.immutable")
                .functionCounter()
                .count()
        );
    }
}
~~~

The `completed` variable points to a new `Long` with value 20, yet the meter still holds the original `Long` object with value 10.

Include additional tests for `FunctionTimer` to confirm count and total time increase with the same statistics source, as well as lifecycle tests to ensure the source object stays strongly referenced while the meter needs to function.

## 10. How to handle needing to swap sources or change identity

If you need to switch to a different source object, clarify your goal first:

| Need | Resolution |
|---|---|
| Update a count value over time | Keep an `AtomicLong` or `LongAdder` as the source |
| Swap an immutable snapshot | Wrap the snapshot in `AtomicReference` and have the function read the reference |
| Two independent metric groups | Use tags with a bounded value set or separate meter names |
| Replace the source of an existing meter | Manage registry/meter lifecycle and perform a controlled migration |
| Two backends receiving the same measurement | Register corresponding sources per registry or use a composite intentionally |
| Want to count increasing/decreasing state | Use `Gauge` with a mutable source |
| Want to record every event occurrence | Use `Counter` |
| Want to measure individual completion times and histograms | Use `Timer` |

Do not alter tags with unique IDs just to force the registry to create a new meter per object. If a new identity has business meaning, pick tags representing a stable classification dimension. If you merely want to swap the implementation or source object, do not create a new series just to work around duplicate registration rules; manage the source and meter lifecycle properly.

## 11. Common mistakes

- **Registering the same name and tags with a new object:** the registry does not automatically switch the function to the new object.
- **Assuming the source object is part of the identity:** the registry distinguishes meters primarily by name and tags.
- **Passing `Long` or `Integer` and then reassigning the variable to a new number:** the meter still reads the original immutable object.
- **Using FunctionCounter for state that can decrease:** cumulative counters must preserve monotonic semantics.
- **Creating temporary source objects:** weak references can allow the garbage collector to reclaim the object.
- **Registering meters on every request:** causes repeated lookups/registrations and makes identity hard to control.
- **Using the same name/tags for two different meter types:** may trigger warnings or registration conflicts.
- **Putting IDs into tags to avoid collisions:** cardinality grows with the number of objects or tasks.
- **Using FunctionTimer when histograms are needed:** count and total time cannot substitute for per-completion distributions.
- **Not keeping the statistics source alive long enough:** function meters lose data when the source object ceases to exist.

## 12. Implementation checklist

- [ ] Meter names and tags are defined stably before registration.
- [ ] No two different sources compete for the same identity in the same registry.
- [ ] FunctionCounter reads a non-decreasing cumulative counter.
- [ ] FunctionTimer reads count and cumulative total time from the same logical source.
- [ ] Immutable numeric wrappers are not passed directly if changing values must be observed.
- [ ] Mutable sources such as `AtomicLong`, `LongAdder`, or `AtomicReference` are stored in fields with an appropriate lifecycle.
- [ ] Accessor functions are fast, side-effect-free, and never throw exceptions during scrapes.
- [ ] Unique IDs are not placed in tags.
- [ ] Duplicate identity registration and first-source behavior have been tested.
- [ ] Source object lifecycle and FunctionTimer data have been tested.
- [ ] Direct `Timer` or `Counter` is used when semantics not offered by function meters are needed.

Function meters are appropriate when the application already has a cumulative state object and wants Micrometer to read it periodically. Register each identity once, keep the data source updatable and alive long enough, and never use immutable numeric wrappers as sources for values that need to change. These rules help avoid duplicate meters, frozen metrics, and data loss when source objects are garbage-collected.
