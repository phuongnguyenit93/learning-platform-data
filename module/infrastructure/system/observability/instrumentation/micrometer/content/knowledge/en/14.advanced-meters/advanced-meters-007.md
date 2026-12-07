# Registering Custom Meters with Measurement and Statistic

Micrometer provides Counter, Gauge, Timer, DistributionSummary, and several specialized meters out of the box. These types cover most application measurement needs. When a data source has a custom structure or needs to export multiple related quantities under a shared identity, you can implement a custom Meter.

A custom Meter describes its identity with Meter.Id and supplies Measurements via the measure() method. Each Measurement consists of a value source in the form of a DoubleSupplier and a Statistic indicating the meaning of that value. The registry invokes these suppliers when collecting or exporting metrics.

A custom Meter is appropriate when you need to integrate a specialized state model with Micrometer. Prefer built-in meters if the data's semantics are already accurately represented by Counter, Gauge, Timer, or DistributionSummary.

## 1. Structure of a Meter

Meter is the fundamental abstraction in Micrometer. A Meter has two key parts:

- **Meter.Id:** the meter's identifier, consisting of name, tags, base unit, description, and type.
- **Measurement:** the quantities the meter provides when collected.

The core contract of Meter consists of getId() and measure(). getId() returns a stable identifier; measure() returns the current collection of Measurements.

~~~mermaid
flowchart TD
    A["Application state source"] --> B["Custom Meter"]
    B --> C["Meter.Id<br/>name + tags + metadata"]
    B --> D["measure()"]
    D --> E["Measurement"]
    E --> F["DoubleSupplier"]
    E --> G["Statistic"]
    C --> H["MeterRegistry"]
    F --> H
    G --> H
    H --> I["Exporter / backend"]
~~~

A Meter is not required to store event data itself. It can read state managed by another component. If you want to measure how many times something occurred, the application must maintain a counter or use a built-in Counter; a custom Meter only provides a way to present those values to the registry.

## 2. Measurement and Statistic

A Measurement represents a single value that a meter can provide. At the API level, it pairs:

- A DoubleSupplier: a function returning a numeric value when read.
- A Statistic: the meaning of the value, such as COUNT, VALUE, or ACTIVE_TASKS.

Statistic helps the registry and exporter understand what kind of statistic the value describes. Common values include:

| Statistic | Meaning | Example |
| --- | --- | --- |
| COUNT | Number of counted events or elements | Total completed jobs |
| TOTAL | Cumulative total value | Total bytes processed |
| TOTAL_TIME | Cumulative total time | Total processing time |
| MAX | Maximum value according to meter semantics | Maximum processing time in window |
| VALUE | A current or aggregated value | Number of pending jobs |
| ACTIVE_TASKS | Number of currently active tasks | Number of busy workers |
| DURATION | Measured duration | Running time of active tasks |
| UNKNOWN | Statistic type not determined | Value without specialized semantics |

Only use a Statistic that matches the actual semantics. Do not assign COUNT to a current state value, and do not assign MAX to a configuration limit merely because it is the maximum number the application allows.

For example, pending jobs is VALUE; total completed jobs is COUNT; executing workers is ACTIVE_TASKS. These are distinct quantities even though all are numbers.

### When is DoubleSupplier read?

The supplier is called when the registry or exporter needs to collect measurements. It is not a callback invoked immediately when the application changes state. Therefore:

- The supplier must read the current state quickly.
- Do not perform I/O, database queries, or heavy computation inside the supplier.
- Do not mutate state or increment counters inside the supplier.
- The result must be safe when called from metrics collection threads.
- If the data source is no longer valid, provide an appropriate state representation instead of throwing an exception during scraping.

Do not capture the supplier result into an immutable variable when initializing the meter if the goal is to read fresh state. The supplier must reference the state source being updated.

## 3. Defining Meter.Id

Meter.Id describes the meter using metadata:

| Field | Role |
| --- | --- |
| name | Stable metric name describing the quantity |
| tags | Classification dimensions with controlled cardinality |
| baseUnit | Base unit of the value, if any |
| description | Description helping users understand the metric |
| type | Meter type; custom meters typically use OTHER |

Example of an ID for worker pool state:

~~~java
Meter.Id id = new Meter.Id(
    "jobs.pool.state",
    Tags.of("pool", "default"),
    null,
    "Current state of the worker pool",
    Meter.Type.OTHER
);
~~~

Names and tags should remain stable across restarts. Do not put job IDs, request IDs, user IDs, or transaction IDs into tags because each new value can create another time series. Base unit and description should accurately reflect the data the meter provides.

A registry generally does not allow two distinct meters to share the same name and tags identity. If you register a custom Meter whose identity collides with an existing meter, the result may be that the already-registered meter is reused or a conflict occurs depending on the meter type/implementation. Therefore, reserve dedicated names for custom meters and avoid colliding with standard meters or meters created by built-in binders.

## 4. Example: custom Meter for worker pool state

Suppose an application needs to export three quantities from a worker pool:

- Number of pending jobs.
- Number of executing workers.
- Total number of completed jobs.

These quantities are stored in AtomicLongs to support multi-threaded updates. The custom Meter simply reads those values via Measurements.

~~~java
import io.micrometer.core.instrument.Measurement;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.Statistic;
import io.micrometer.core.instrument.Tags;

import java.util.Arrays;
import java.util.concurrent.atomic.AtomicLong;

public final class WorkerPoolMeter implements Meter {

    private final Id id;
    private final Iterable<Measurement> measurements;

    public WorkerPoolMeter(
        String poolName,
        AtomicLong pendingJobs,
        AtomicLong activeWorkers,
        AtomicLong completedJobs
    ) {
        this.id = new Id(
            "jobs.pool.state",
            Tags.of("pool", poolName),
            null,
            "State of the worker pool",
            Type.OTHER
        );

        this.measurements = Arrays.asList(
            new Measurement(
                () -> pendingJobs.get(),
                Statistic.VALUE
            ),
            new Measurement(
                () -> activeWorkers.get(),
                Statistic.ACTIVE_TASKS
            ),
            new Measurement(
                () -> completedJobs.get(),
                Statistic.COUNT
            )
        );
    }

    @Override
    public Id getId() {
        return id;
    }

    @Override
    public Iterable<Measurement> measure() {
        return measurements;
    }
}
~~~

In this example:

- Meter.Id has the name jobs.pool.state and tag pool.
- The first Measurement reads pending jobs with Statistic.VALUE.
- The second Measurement reads active workers with Statistic.ACTIVE_TASKS.
- The third Measurement reads total completed jobs with Statistic.COUNT.
- The suppliers read the AtomicLongs at collection time, so values are not frozen at registration time.

The Measurements are created once in the constructor and reused in measure(). Each supplier still reads fresh values from the AtomicLong. This avoids recreating the measurement list on every scrape.

## 5. Registering a custom Meter with MeterRegistry

After implementing the Meter, register it with the registry used by the application:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

import java.util.concurrent.atomic.AtomicLong;

@Component
public class WorkerPoolMetrics {

    private final AtomicLong pendingJobs = new AtomicLong();
    private final AtomicLong activeWorkers = new AtomicLong();
    private final AtomicLong completedJobs = new AtomicLong();

    public WorkerPoolMetrics(MeterRegistry registry) {
        WorkerPoolMeter meter = new WorkerPoolMeter(
            "default",
            pendingJobs,
            activeWorkers,
            completedJobs
        );

        registry.register(meter);
    }

    public void jobQueued() {
        pendingJobs.incrementAndGet();
    }

    public void jobStarted() {
        pendingJobs.decrementAndGet();
        activeWorkers.incrementAndGet();
    }

    public void jobCompleted() {
        activeWorkers.decrementAndGet();
        completedJobs.incrementAndGet();
    }
}
~~~

The example illustrates where state updates occur; in a real system, these methods must be called at the exact state transitions of the worker pool. Decrement pendingJobs only when a job actually leaves the queue, and decrement activeWorkers only once when the job finishes or is cancelled after starting.

If a submission is rejected before the job is queued, do not increment pendingJobs. If a job is cancelled while still in the queue, there must be a corresponding branch decrementing pendingJobs. Keep state update logic in the component that owns the queue/workers so different services do not update the same counters under inconsistent rules.

## 6. Custom Meter vs. standard meters

A custom Meter is not the default choice. Before implementing one, check whether the quantities can be expressed clearly with standard meters:

| Need | Appropriate standard meter |
| --- | --- |
| Count completed jobs | Counter |
| Read pending job count | Gauge |
| Measure job processing time | Timer |
| Track long-running active jobs | LongTaskTimer |
| Measure payload size | DistributionSummary |
| Read cumulative stats from another object | FunctionCounter or FunctionTimer |

A custom Meter can group multiple Measurements under the same Meter.Id. That is useful when a component has a dedicated state contract. However, if each quantity needs to be queried, alerted on, or have histograms or percentiles handled differently, separate standard meters are usually easier to understand and more compatible with exporters.

Do not create a custom Meter merely to reduce lines of code or bundle all application metrics into a single object. Metric names, tags, and statistics still need to be clear enough for operators to understand and query independently.

## 7. Statistic and how backends represent data

Measurement provides Statistic so the registry/exporter can interpret the value. How a statistic is translated into a series name, suffix, or metric type depends on the registry implementation and backend conventions.

For example, a backend may represent COUNT or TOTAL_TIME as separate series, or apply its own naming convention. Do not assume every registry will export a custom Meter identically across Prometheus, Atlas, Datadog, or another system.

When choosing a Statistic:

1. Identify the exact quantity the supplier returns.
2. Choose the statistic with matching semantics.
3. Verify whether the target registry supports that representation.
4. Inspect the exposition or exported data to confirm names and units.
5. Write queries based on the actual data received by the backend.

If an exporter does not understand a statistic or custom meter type, measurements may be dropped, mapped differently than expected, or become hard to query. For systems that need backend portability, prefer standard meters and use custom Meters only when there is a specific requirement.

## 8. Thread safety and consistency of Measurement

The registry may collect metrics while the application is processing requests or jobs. Therefore, the state source must support concurrent access.

- Use AtomicLong or LongAdder for concurrently updated counters.
- Use the official state-reading API of the queue or pool instead of copying state into unsynchronized variables.
- Do not return a collection that can be concurrently modified while the registry iterates over it.
- Keep suppliers simple, fast, and side-effect-free.
- Do not hold locks for long inside measure() because scraping could block other collection threads.

In the worker pool example, each AtomicLong is read independently. If the three values must form a strictly consistent snapshot, take a synchronized snapshot from the state-owning component, such as creating an immutable snapshot under a short lock and having suppliers read from that snapshot. If near-real-time measurements are sufficient, minor discrepancies from reads occurring at slightly different instants are usually acceptable.

Measurement uses DoubleSupplier, so values are represented as double. Integers larger than 2^53 can no longer be represented with single-unit precision by a double. For counters that may exceed this threshold and require exact precision, consider the limits of the metrics pipeline or use a transactional data store suitable for exact figures.

## 9. Tags and cardinality of custom Meters

Custom Meters are still subject to the same cardinality rules as standard meters. Each combination of name and tags can create a separate time series. Therefore:

- Only use tags with a finite set of values such as pool=default, pool=priority.
- Do not use jobId, userId, requestId, or sessionId as tags.
- Do not create a new Meter per job or per request.
- Keep metric names and the set of tag keys stable across application releases.
- If classifying by outcome, use a small set of values such as success, failure, timeout.

If the application has many dynamic worker pools, limit which pools are instrumented or group them into operationally meaningful categories. Do not create a separate meter per customer if the number of customers is unbounded.

## 10. Testing custom Meters

You can use SimpleMeterRegistry to verify that the custom Meter is registered and its Measurements return updated values:

~~~java
import io.micrometer.core.instrument.Measurement;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.Statistic;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import java.util.Arrays;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;

import static org.assertj.core.api.Assertions.assertThat;

class WorkerPoolMeterTest {

    @Test
    void measurementsReadCurrentState() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        AtomicLong pending = new AtomicLong(4);
        AtomicLong active = new AtomicLong(2);
        AtomicLong completed = new AtomicLong(10);

        registry.register(
            new WorkerPoolMeter("default", pending, active, completed)
        );

        Meter meter = registry.getMeters().stream()
            .filter(candidate ->
                candidate.getId().getName().equals("jobs.pool.state")
            )
            .findFirst()
            .orElseThrow();

        Map<Statistic, Double> values = StreamSupport
            .stream(meter.measure().spliterator(), false)
            .collect(Collectors.toMap(
                Measurement::getStatistic,
                Measurement::getValue
            ));

        assertThat(values.get(Statistic.VALUE)).isEqualTo(4.0);
        assertThat(values.get(Statistic.ACTIVE_TASKS)).isEqualTo(2.0);
        assertThat(values.get(Statistic.COUNT)).isEqualTo(10.0);

        pending.set(1);
        completed.incrementAndGet();

        Map<Statistic, Double> updatedValues = StreamSupport
            .stream(meter.measure().spliterator(), false)
            .collect(Collectors.toMap(
                Measurement::getStatistic,
                Measurement::getValue
            ));

        assertThat(updatedValues.get(Statistic.VALUE)).isEqualTo(1.0);
        assertThat(updatedValues.get(Statistic.COUNT)).isEqualTo(11.0);

        registry.close();
    }
}
~~~

This test verifies that the suppliers read updated state after the AtomicLong values change. It does not prove an external exporter will represent those Statistics the same way.

Additional checks should include:

- Meter.Id has stable name and tags.
- Each Measurement uses a semantically accurate Statistic.
- No two Measurements share the same statistic in one Meter if the exporter cannot distinguish them.
- Suppliers do not throw exceptions, perform I/O, or mutate state.
- Values are updated safely when multiple threads operate concurrently.
- The registry registers only one meter for an expected identity.
- The export endpoint contains the expected series and units.

## 11. Common mistakes when implementing custom Meters

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Supplier returns a value captured in the constructor | Metrics do not change with real state | Read the state source inside the supplier |
| Using a Statistic with wrong semantics | Dashboards or exporters misinterpret the data | Choose Statistic matching the quantity's meaning |
| Supplier queries the database on every scrape | Increases load and slows down the metrics endpoint | Maintain state in memory or use a binder |
| Using plain variables in a multi-threaded environment | Measurements may lose updates | Use atomics or a synchronized snapshot |
| Colliding name and tags with another meter | Conflict or accidentally reusing an existing meter | Use a distinct identity and check the registry |
| Putting dynamic IDs into tags | Unbounded cardinality growth | Normalize tags to a finite set |
| Assuming every exporter handles statistics identically | Exported data differs from expectations | Inspect the target registry's exposition |
| Using a custom Meter instead of built-in Timer/Counter/Gauge | Loses standard semantics and features | Prefer standard meters when appropriate |

## 12. Custom Meter design workflow

When integrating a specialized data source:

1. Identify the quantity to export and the operational question it answers.
2. Check whether Counter, Gauge, Timer, DistributionSummary, LongTaskTimer, or a built-in binder already suffices.
3. Choose the name, tags, base unit, description, and Meter.Type.
4. Select the exact Statistic for each Measurement.
5. Create a DoubleSupplier that reads current state safely and quickly.
6. Implement Meter with a stable getId() and measure() returning the Measurements.
7. Register the custom Meter with the shared MeterRegistry.
8. Test values, tags, concurrency, and identity in SimpleMeterRegistry.
9. Inspect how the exporter/backend represents each Statistic.
10. Review cardinality and collection cost before broad rollout.

Measurement and Statistic form the contract for a custom Meter to expose application quantities to Micrometer. When Meter.Id is stable, suppliers are safe, and Statistics accurately reflect meaning, the registry can collect those values through the same metrics pipeline. Use this mechanism only when standard meters cannot represent the data model to observe; for common measurements, standard meters still provide clearer semantics and better compatibility.
