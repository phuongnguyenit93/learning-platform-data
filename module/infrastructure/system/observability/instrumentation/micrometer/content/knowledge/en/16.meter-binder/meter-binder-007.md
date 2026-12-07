# Cleaning Up Meters When Dynamic Resources Are Created or Released

## Objectives

An application can create and release resources at runtime: worker pools, connection pools, consumers, sessions, tenant runtimes, or clients connecting to external services. Each resource may need a set of metrics to monitor active tasks, operation counts, processing times, or connection status.

When a resource is created, the application registers the corresponding meters into `MeterRegistry`. When the resource is released, that group of meters describes an object that no longer exists. If left uncleaned, the registry continues holding stale meters, the number of meters grows with every resource ever created, and exported data contains series that are no longer useful.

Micrometer provides `MeterRegistry.remove(...)` to remove a registered meter. However, the application must intentionally manage meter lifecycles:

- Keep track of the exact meters registered for a resource.
- Stop accepting new work and wait for in-flight operations to finish.
- Remove meters owned by the resource when the resource closes.
- Ensure the close operation is safe to call repeatedly.
- Never delete meters shared with other resources.

After this lesson, you will be able to distinguish `MeterBinder` from resource-lifecycle-bound meter registration, build a closeable meter management object, use `MeterRegistry.remove` properly, handle gauges and dynamic tags, and test meter cleanup.

## Meter Lifecycle Tied to a Resource

A dynamic resource typically has three phases:

1. **Create:** the resource is initialized; instrumentation registers the gauge, counter, timer, or related meters.
2. **Use:** the resource operates; business code updates the registered meters.
3. **Close:** the resource stops accepting new work; in-flight operations finish or are canceled per policy; then meters are removed from the registry.

Lifecycle diagram:

~~~text
Create resource
      |
      v
Register meters into MeterRegistry
      |
      v
Resource operates and records metrics
      |
      v
Stop accepting new work
      |
      v
Wait for or cancel in-flight work
      |
      v
Remove meters owned by the resource
      |
      v
Release resource
~~~

Removing meters is part of the instrumentation lifecycle. It does not by itself close a connection pool, stop an executor, or release business resources. Both actions must be coordinated by the same lifecycle-managing component.

## MeterBinder Fits Stable Resources

`MeterBinder` is an interface with a `bindTo(MeterRegistry)` method. A binder registers one or more meters to describe the state of an application or container component.

For example, a shared queue over the entire application lifetime can be instrumented using a `MeterBinder` bean:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.Queue;

@Configuration
public class QueueMetricsConfiguration {
    @Bean
    MeterBinder queueSize(Queue<?> queue) {
        return registry -> Gauge.builder(
                "worker.queue.size",
                queue,
                Queue::size
        ).register(registry);
    }
}
~~~

Spring Boot automatically binds `MeterBinder` beans into the Spring-managed `MeterRegistry`. This works well when the metric's dependency is a stable bean whose lifecycle is tied to the application context.

`MeterBinder` only provides the `bindTo` hook. The interface defines neither `unbind` nor `close`. Therefore, a binder bean living for the whole application lifetime is convenient for application-level metrics, whereas a resource that is continually created and destroyed needs a dedicated management object to track and remove meters.

Some specific Micrometer binders also implement `AutoCloseable` to release listeners or auxiliary resources created by the binder itself. That depends on the implementation; never assume calling `close()` on any `MeterBinder` will automatically remove meters from the registry. Check the contract of the specific binder and manage meter handles if you need to remove them.

## Registering Meters per Dynamic Resource

Suppose an application creates multiple worker pools at runtime. Each pool needs three metrics:

- A Gauge for the number of active workers.
- A Counter for the number of completed tasks.
- A Timer for task processing duration.

You can create a `WorkerPoolMetrics` object for each pool. This object owns the meter handles it registers:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;

public final class WorkerPoolMetrics implements AutoCloseable {
    private final MeterRegistry registry;
    private final WorkerPool pool;
    private final List<Meter> ownedMeters;
    private final Counter completedTasks;
    private final Timer taskDuration;
    private final AtomicBoolean closed = new AtomicBoolean();

    public WorkerPoolMetrics(
            MeterRegistry registry,
            WorkerPool pool,
            String poolName) {
        this.registry = registry;
        this.pool = pool;

        Gauge activeWorkers = Gauge.builder(
                "worker.pool.active",
                pool,
                WorkerPool::activeWorkers
        )
                .description("Number of active workers")
                .tag("pool", poolName)
                .register(registry);

        this.completedTasks = Counter.builder("worker.pool.tasks.completed")
                .description("Number of completed tasks in the worker pool")
                .tag("pool", poolName)
                .register(registry);

        this.taskDuration = Timer.builder("worker.pool.task.duration")
                .description("Task processing duration in the worker pool")
                .tag("pool", poolName)
                .register(registry);

        this.ownedMeters = List.of(activeWorkers, completedTasks, taskDuration);
    }

    public synchronized void recordCompletedTask(Duration elapsed) {
        if (closed.get()) {
            throw new IllegalStateException("Metrics have already been closed");
        }

        completedTasks.increment();
        taskDuration.record(elapsed);
    }

    @Override
    public synchronized void close() {
        if (!closed.compareAndSet(false, true)) {
            return;
        }

        for (Meter meter : ownedMeters) {
            registry.remove(meter);
        }
    }
}
~~~

The `WorkerPool` interface in this example only needs to provide the current active worker count:

~~~java
public interface WorkerPool extends AutoCloseable {
    double activeWorkers();

    @Override
    void close() throws Exception;
}
~~~

The `WorkerPoolMetrics` object holds a reference to `pool` throughout the metrics lifecycle. This is important for Gauges because Micrometer normally keeps a weak reference to the observed state object. Without a strong reference, the object may be reclaimed by the garbage collector and the gauge can no longer read useful state.

The `ownedMeters` list stores the exact meter instances returned by the builders. When closing, `registry.remove(meter)` removes the exact meters registered for this pool. This approach also avoids having to reconstruct `Meter.Id` manually after the registry has applied `MeterFilter`s.

The recording and closing methods in this example are synchronized to illustrate preventing concurrent metric writes while removing meters. In high-load systems, you can coordinate stopping task intake and waiting for workers to finish in the pool manager, then call `close()` once no further updates occur.

## Tying Cleanup to the Resource Lifecycle

The resource management class should close the resource first, then clean up metrics in a `finally` block so meters are always removed even if closing the resource throws an error:

~~~java
public final class ManagedWorkerPool implements AutoCloseable {
    private final WorkerPool pool;
    private final WorkerPoolMetrics metrics;

    public ManagedWorkerPool(
            WorkerPool pool,
            WorkerPoolMetrics metrics) {
        this.pool = pool;
        this.metrics = metrics;
    }

    @Override
    public void close() throws Exception {
        try {
            pool.close();
        } finally {
            metrics.close();
        }
    }
}
~~~

In a real example, `WorkerPool` could be an executor or another abstraction with `shutdown`/`close` methods. The shutdown sequence should:

1. Stop accepting new work.
2. Wait for in-flight work to complete within the allowed timeout.
3. Cancel remaining work if required by the shutdown policy.
4. Remove meters.
5. Finish releasing the resource.

If the pool has separate `shutdown` and `awaitTermination` APIs, execute both of those steps before `metrics.close()`. Never remove meters while the resource is still processing work, because subsequent operations will no longer be exported.

## What Options Does MeterRegistry.remove Provide?

`MeterRegistry` provides several methods for deleting meters:

| Method | How the meter is identified | When to use |
|---|---|---|
| `remove(Meter)` | Uses the meter handle received at registration | Most convenient option when the resource retains the handles |
| `remove(Meter.Id)` | Uses the mapped `Meter.Id` | When you have the ID after `MeterFilter`s were applied |
| `removeByPreFilterId(Meter.Id)` | Uses the ID prior to `MeterFilter` application | When only the original ID before mapping is available |
| `clear()` | Deletes all meters in the registry | Only when you truly want to wipe the entire registry |

Prefer storing `Meter` handles immediately upon registration and calling `remove(handle)` when the resource closes. The API documentation explicitly states that `remove(Meter)` expects a meter with the same `Meter.Id` as the meter returned on registration; that ID already incorporates applied `MeterFilter`s.

If you only store IDs, distinguish pre-filter from post-filter IDs:

- `remove(mappedId)` uses the ID as-is without running `MeterFilter`s on it.
- `removeByPreFilterId(preFilterId)` applies the registry's `MeterFilter`s to the input ID before looking up the meter.

The `remove` methods are marked Incubating in some Micrometer versions. Check the Javadoc of the version managed by your project's BOM before depending on this API in shared libraries.

Never call `registry.clear()` to close a single resource. A registry typically holds JVM, HTTP, database, and other component metrics. `clear()` would delete meters that do not belong to the resource being released.

## Managing Ownership and Avoiding Accidental Meter Deletion

A meter is identified by its name and tag set. If two resources register the same name and tags into a registry, they receive the same existing meter; the registry does not create independent meters per object simply because registration was called twice.

For example, two pools both register:

~~~java
registry.counter(
        "worker.pool.tasks.completed",
        "pool", "shared"
);
~~~

Both pools may update the same counter. If one pool closes and calls `remove(counter)`, the shared meter is removed even though the other pool is still active.

Choose one of the following management strategies:

- Each resource owns a unique set of names/tags, and only that owner removes its meters.
- If multiple resources intentionally share a meter, create a shared owning component and only remove the meter when the last resource stops using it.
- If only aggregated numbers are needed, register a single meter at the manager level rather than one meter per resource.

Do not use request IDs, session IDs, random UUIDs, or user data as tags solely to distinguish every resource creation. The number of meters can grow across the system lifetime. Prefer finite groupings such as worker type, pool role, fixed shard, or connection type.

## Cleanup Does Not Delete Backend History

Calling `registry.remove(meter)` excludes the meter from the set of meters that the registry continues collecting and exporting. It does not send a command to delete historical data to Prometheus, Datadog, or external storage systems.

Backends may continue retaining received samples until the data expires under the backend's retention policy or staleness mechanism. Cleanup therefore serves two distinct purposes:

- **In the application:** reduces active registered meters, stops exporting data for closed resources, and avoids holding unnecessary references.
- **In the backend:** historical data is governed by the monitoring system's storage and query policies.

If resources are continually created and destroyed with a unique ID tag, calling `remove` prevents the registry from holding infinitely many active meters, yet the backend may still store huge numbers of historical series. Reduce cardinality churn at the tag design stage.

## Testing Meter Registration and Cleanup

`SimpleMeterRegistry` is well suited for unit tests because it stores meters in memory and requires no backend:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class DynamicMeterLifecycleTest {
    @Test
    void removesMetersWhenResourceCloses() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        try {
            Counter counter = registry.counter(
                    "worker.pool.tasks.completed",
                    "pool", "batch"
            );

            counter.increment();
            assertThat(registry.find("worker.pool.tasks.completed")
                    .tag("pool", "batch")
                    .counter()).isNotNull();

            Meter removed = registry.remove(counter);

            assertThat(removed).isNotNull();
            assertThat(registry.find("worker.pool.tasks.completed")
                    .tag("pool", "batch")
                    .counter()).isNull();
        } finally {
            registry.close();
        }
    }
}
~~~

For a resource's metrics management class, test further:

- The constructor registers all expected meters.
- `recordCompletedTask()` increments count and timer while the resource is open.
- `close()` removes all registered meters.
- Calling `close()` multiple times causes no errors.
- No further metrics can be recorded after closing.
- Meters belonging to other resources remain in the registry.
- Two resources with different identities do not accidentally share a meter.

If you use `MeterFilter` to rename or add tags, test removal using the exact returned meter handle. This confirms the post-mapping ID is used properly when removing meters.

## Common Pitfalls

**Closing only the resource without removing meters.** The pool has stopped, yet its meters remain in the registry. Tie cleanup to the resource owner's close/dispose lifecycle.

**Relying on garbage collection to clean up meters.** A Gauge may hold a weak reference to its state object, yet the meter registration can remain in the registry. Remove meters explicitly.

**Creating a new meter per request.** Registering meters per dynamic ID or URL causes unbounded cardinality growth. Meters should be created per resource or group with a clear lifecycle and identity.

**Calling `clear()` when a single pool closes.** `clear()` affects every meter in the registry. Remove only meters owned by that pool.

**Deleting a shared meter.** Two resources with the same name/tags may receive the same meter. Enforce clear ownership or reference counting before removing.

**Removing meters before stopping updates.** In-flight tasks may keep writing to removed handles, and data will no longer be exported. Stop or drain work first.

**Assuming `remove` deletes backend history.** `remove` only modifies the local registry; previously exported data remains governed by backend retention.

## Checklist for Managing Meters by Resource Lifecycle

1. Clearly identify which component owns the resource and its meters.
2. Choose `MeterBinder` for stable components tied to the application context.
3. For dynamic resources, create a metrics manager object per resource or resource group.
4. Store the `Meter` handles returned from the builder/registry.
5. Use finite, meaningful tags that do not produce uncontrolled cardinality.
6. Stop accepting new work and wait for in-flight work before removing meters.
7. Remove the exact registered meters via `registry.remove(meter)`.
8. Make `close()` idempotent and avoid races with metric recording operations.
9. Never delete meters belonging to other resources or shared meters that still have active owners.
10. Test the registry after create, use, and close.
11. Confirm the backend stops receiving new samples; manage historical data with a dedicated retention policy.

## Conclusion

`MeterBinder` is well suited for registering metrics for stable components in an application, especially when Spring Boot automatically binds beans into the registry. Dynamic resources require an explicit lifecycle owner: register meters on creation, store the meter handles, and remove them when the resource closes. Use `MeterRegistry.remove(meter)` for the exact registered meters, stop updates prior to removal, and never delete shared meters. Cleanup keeps the registry lean and stops exporting metrics for released resources; history already sent to the backend continues to be governed by that backend's retention.

## References

- [Spring Boot - Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): how Spring Boot automatically binds `MeterBinder` beans into `MeterRegistry`.
- [Micrometer - MeterBinder API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/binder/MeterBinder.html): `bindTo(MeterRegistry)` contract.
- [Micrometer - MeterRegistry API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/MeterRegistry.html): `remove(Meter)`, `remove(Meter.Id)`, `removeByPreFilterId`, and `clear()`.
