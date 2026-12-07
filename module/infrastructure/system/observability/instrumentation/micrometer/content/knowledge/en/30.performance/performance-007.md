# Cleaning Up Meters for Dynamic Resources and Controlling Lifetimes

## Why Do Dynamic Resource Meters Need Cleanup?

Micrometer is commonly used with meters that live for the entire application lifetime: request counts, HTTP processing durations, JVM memory, or connections of a steady pool. These meters are typically registered once at Spring context startup and updated throughout the application's uptime.

Some applications also create and destroy resources at runtime, such as dynamically loaded worker pools, queues, partitions, schedulers, or connectors. If each resource registers its own meters, the registry can accumulate meters after those resources are gone. Consequently, memory usage rises, time series counts grow, scrapes/exports slow down, and stale data keeps appearing as if the resource were still active.

Meter lifecycles must be managed alongside resource lifecycles:

1. **Create:** register meters for the resource when it is created.
2. **Update:** record metrics while the resource remains active.
3. **Quiesce:** stop accepting new work and wait for in-flight updates to finish.
4. **Remove:** remove meters owned by the resource from the registry.
5. **Release:** drop references to data sources and meter handles.

Not every dynamic resource needs dedicated meters. If resources are numerous or change continuously, prefer aggregated metrics with bounded-value tags. Create per-resource meters only when the resource count is bounded and per-resource visibility delivers clear operational value.

## Meter Identity and Why Meters Do Not Disappear Automatically

### The Registry Identifies Meters by Name and Tags

A meter is primarily identified by its name and tag set. Two registrations sharing the same identity in the same registry typically return the same registered meter. When tags differ, a different meter can be created.

For example, each worker pool creates a `Gauge`:

~~~java
Gauge.builder("worker.active", pool, WorkerPool::activeCount)
    .tag("pool", poolName)
    .register(registry);
~~~

If the application creates pools A, B, and C, the registry may retain three corresponding meters. When pool B closes, B's meter does not vanish automatically simply because the pool object stopped running. The application must handle removing the meter if it wants it out of the registry.

### MeterRegistry Does Not Automatically Track Business Object Lifecycles

`MeterRegistry` manages meters; it does not manage the lifecycle of worker pools, queues, or plugins. Closing a resource, garbage-collecting it, or removing it from a business map does not mean its meters have been removed.

`Gauge`s typically hold a weak reference to the observed object, so the source object can be garbage-collected if the application drops all strong references. When that happens, the `Gauge` may no longer read the intended value. With `Counter` and `Timer`, meters can continue existing in the registry even when no business object updates them anymore.

Therefore, distinguish:

- **Object lifecycle:** the resource is created, used, and closed.
- **Meter lifecycle:** the meter is registered, updated, and removed from the registry.
- **Backend time series lifecycle:** already-sent data may persist according to backend retention and rules.

Removing a meter from the registry only controls future published data. It is not a command to delete historical data stored in Prometheus, an OTLP backend, or another monitoring system.

## When Should You Create Dedicated Meters for Dynamic Resources?

Dedicated meters are useful when the resource count is small, bounded, and per-resource diagnostics are needed. Examples:

- A few worker pools with fixed names.
- A handful of queues created from deployment configuration.
- A bounded set of connectors/plugins.
- A few stable technical partitions requiring individual tracking.

Dedicated meters are generally unsuitable for:

- Every HTTP request or session.
- Every user, order, payment, or message.
- Every tenant if tenant count is large or fluctuates continuously.
- Every file, job ID, or correlation ID.
- Ephemeral resources created thousands of times per minute.

If each resource has a unique tag value, every lifecycle can create a new series. Even after the meter is removed from the application, the backend may retain historical data. Continuously creating and destroying meters increases churn, complicates queries, and drives up ingestion costs.

### Prefer Aggregated Metrics Whenever Possible

If you only need the system-wide count of active worker pools, a single aggregated `Gauge` is usually enough:

~~~java
@Component
public class WorkerFleetMetrics {

    private final AtomicInteger activePools = new AtomicInteger();

    public WorkerFleetMetrics(MeterRegistry registry) {
        Gauge.builder(
                "worker.pools.active",
                activePools,
                AtomicInteger::get
            )
            .description("Number of active worker pools")
            .register(registry);
    }

    public void poolStarted() {
        activePools.incrementAndGet();
    }

    public void poolStopped() {
        activePools.decrementAndGet();
    }
}
~~~

A single meter tracking total active pools has stable cardinality regardless of how many times pools are created and destroyed. Ensure each pool calls `start`/`stop` only once and prevent negative counts during lifecycle errors.

If breakdown is needed, use a tag such as `pool.type` or `role` with a finite value set. Avoid dynamic `pool.id` tags unless pool count is bounded and per-pool visibility is an explicit requirement.

## API for Removing Meters from the Registry

Micrometer's `MeterRegistry` provides `remove` by meter or `Meter.Id`, as well as `clear` for the entire registry. When managing dynamic resources, remove only the meters owned by that resource.

~~~java
registry.remove(meter);
registry.remove(meter.getId());
~~~

Keeping the meter reference at registration time makes removal exact and avoids reconstructing names/tags when closing the resource. If you only retain `Meter.Id`, ensure the ID comes from the registered meter itself and belongs to the right registry.

### Remove vs. Clear

| API | Scope | Use Case |
|---|---|---|
| `remove(meter)` | One specific meter | Closing a resource that owns that meter |
| `remove(meter.getId())` | Meter matching that identity | Removing a meter when only `Meter.Id` is stored |
| `clear()` | Every meter in the registry | Only when resetting the entire registry in tests or isolated lifecycles |

Never call `clear()` to clean up a single worker pool. A shared registry can hold JVM, HTTP, database pool, cache, and business metrics from many components. Calling `clear()` can wipe out meters needed by other active resources.

### MeterFilter Does Not Replace Remove

`MeterFilter` determines whether a meter is accepted or transformed at registration time. Filters are not a mechanism for cleaning up existing meters along resource lifecycles.

Cardinality caps such as `maximumAllowableMetrics` or `maximumAllowableTags` do not manage resource shutdown timing either. They act as guardrails when registering new meters, not as substitutes for cleanup.

## Managing Meters with an Explicit Ownership Handle

### One Handle per Resource

You can create an object representing the meters belonging to a resource. The handle holds the registry, meter references, `Gauge` sources, and closed state. When the resource stops, the handle performs cleanup exactly once.

Example for a worker pool whose count is bounded and whose name comes from configuration:

~~~java
public final class WorkerPoolMetrics implements AutoCloseable {

    private final MeterRegistry registry;
    private final Counter completed;
    private final Gauge activeGauge;
    private final AtomicInteger activeWorkers = new AtomicInteger();

    private boolean closed;

    public WorkerPoolMetrics(
            MeterRegistry registry,
            String poolName
    ) {
        this.registry = registry;

        this.completed = Counter.builder("worker.tasks.completed")
            .tag("pool", poolName)
            .register(registry);

        this.activeGauge = Gauge.builder(
                "worker.active",
                activeWorkers,
                AtomicInteger::get
            )
            .tag("pool", poolName)
            .register(registry);
    }

    public synchronized void taskCompleted() {
        if (!closed) {
            completed.increment();
        }
    }

    public synchronized void updateActiveWorkers(int count) {
        if (!closed) {
            activeWorkers.set(count);
        }
    }

    @Override
    public synchronized void close() {
        if (closed) {
            return;
        }

        closed = true;
        registry.remove(completed);
        registry.remove(activeGauge);
    }
}
~~~

The handle owns both meters and the `Gauge`'s data source. `close()` is idempotent, so calling it multiple times will not repeat cleanup. Recording methods synchronize with `close()` in this example so no new writes occur after the meters are removed.

Using `synchronized` makes lifecycle ordering clear, yet locking can impact hot paths if recording happens at very high frequency. In high-load systems, you can use a protocol that stops admitting new work and drains active writers before calling `close()`, instead of locking every write. Whichever approach you pick, guarantee no writers continue using meters once cleanup completes.

`poolName` in this example must belong to a bounded value set. If `poolName` is generated arbitrarily with thousands or millions of values, switch to aggregated meters or tag by pool type/role.

### Managing the Handle Where the Resource Is Created

The component creating a worker pool should also own its corresponding metrics handle:

~~~java
public final class ManagedWorkerPool implements AutoCloseable {

    private final ExecutorService executor;
    private final WorkerPoolMetrics metrics;

    public ManagedWorkerPool(
            MeterRegistry registry,
            String poolName,
            int threads
    ) {
        this.executor = Executors.newFixedThreadPool(threads);
        this.metrics = new WorkerPoolMetrics(registry, poolName);
    }

    public void submit(Runnable task) {
        executor.submit(() -> {
            try {
                task.run();
            } finally {
                // Update state according to actual lifecycle.
            }
        });
    }

    @Override
    public void close() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Worker pool did not terminate; metrics remain registered"
                    );
                }
            }
            metrics.close();
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Interrupted while draining worker pool; metrics remain registered",
                ex
            );
        }
    }
}
~~~

This snippet illustrates ownership and waiting for the executor to drain. If termination times out or the closing thread is interrupted, `close` throws an error and leaves meters registered so still-running tasks do not write to removed meters. The owner must handle incomplete shutdown and re-invoke cleanup once the executor terminates. In real systems, wait timeouts and `shutdownNow` policies must match the workload type.

If an executor cannot drain within the allotted time, decide explicitly whether to drop metrics from remaining tasks or retain meters until tasks finish. Never allow the handle to close while callbacks still update the meters.

## Synchronizing Cleanup with In-Flight Writes

### Avoiding Races Between Record and Remove

A race condition can occur:

1. Thread A checks that the resource is still active.
2. Thread B closes the resource and removes the meter.
3. Thread A proceeds to increment on the old reference.

A removed meter object can still be held via a reference in Thread A. Calling `increment` on that reference does not automatically re-register the meter in the registry, yet measurements may no longer be scraped/exported. This leaves gaps or drops final metrics.

Define a clear lifecycle protocol:

- Stop accepting new work.
- Mark the resource as closing.
- Wait for in-flight writers to finish.
- Record any final required metrics.
- Remove the meters.
- Clear unneeded references.

You can use locks, reference counts, `Phaser`, structured task lifecycles, or the executor's built-in drain mechanism. Choose a solution matching the resource's concurrency model.

### Never Let Cleanup Break Business Logic

Metrics are telemetry. If cleanup fails or a meter has already been removed, it must not break resource shutdown or core business transactions.

Log the issue or increment a single aggregated cleanup-error metric if needed. Never create a new meter per cleanup error, as that can spike cardinality right when the system is already unhealthy.

## Gauges and Source Object Lifetime

`Gauge`s typically read values from a registered object, and Micrometer holds a weak reference to the source object. This prevents the registry from pinning entire business objects forever, yet also means the application must maintain a strong reference for as long as the `Gauge` needs to function.

In the handle example, the `activeWorkers` field keeps the source object alive throughout the handle's lifetime. When the handle closes, `registry.remove(activeGauge)` removes the `Gauge`; afterward, the handle and `AtomicInteger` source can be garbage-collected if no other references remain.

Do not register a `Gauge` with a temporary object and let it lose its reference:

~~~java
Gauge.builder(
        "worker.active",
        new AtomicInteger(0),
        AtomicInteger::get
    )
    .register(registry);
~~~

The passed-in object may be garbage-collected because no strong reference remains. The `Gauge` may then return values that are no longer useful.

Never use a `Gauge` supplier to execute database queries or network calls. When the registry scrapes or exports, callbacks can be invoked unpredictably; a slow callback increases collection overhead and puts extra load on dependencies.

## Dynamic Resources Sharing the Same Meter.Id

### Two Owners Should Not Remove a Shared Meter

If two handles register meters with the same name and tags in one registry, the registry may return the same meter instance. When one handle closes and removes that meter, the other handle loses its meter from the registry even though the second resource is still active.

Therefore, meters with dedicated lifecycles require one clear owner. Avoid having multiple resource handles own the same `Meter.Id`.

If multiple resources genuinely need to update one aggregated meter, create a central metrics component owning that meter. Resources call the central component to record; never let individual resources remove a shared meter on their own.

If sharing a meter across multiple owners is unavoidable, manage a reference count or centralized lifecycle: remove only when the final owner finishes. A single owner is usually simpler and safer.

### Do Not Reuse IDs Arbitrarily

When one resource closes and a new resource reuses the same name/tags, a new meter may be created with values starting over. The backend may observe a gap or a reset depending on scrape/export timing and temporality.

Counters should be understood as cumulative over the meter/series lifetime. If the objective is total events across multiple resource lifecycles, use a long-lived aggregated meter rather than removing and recreating counters per resource.

## Impact of Removal on the Backend

Removing a meter from the registry stops the registry from publishing that meter in subsequent scrapes/exports. However, historical data already sent to the backend remains governed by backend retention and semantics.

With Prometheus pull, series absent from the next successful scrape can be marked stale according to Prometheus rules. Historical data remains queryable within the retention window.

With OTLP push or other backends, previously sent data is usually kept per backend retention policies. `Registry.remove` is not an API to delete remote time series. Do not assume removing a meter immediately clears dashboards or historical records.

When recreating the same metric name and label set, the backend may continue seeing the same series identity while counter values restart. Check how your backend handles gaps, resets, start timestamps, and temporality before interpreting `rate`/`increase`.

## Multiple Registries and CompositeMeterRegistry

An application may export meters to multiple backends. When using `CompositeMeterRegistry` or multiple independent registries, verify which registry meters are registered in and removed from.

Do not assume holding a `Meter` reference from one custom registry and removing it automatically cleans up all other registries. Behavior of composites and constituent registries depends on how they are wired and the Micrometer version.

Practical rules:

- Use the same lifecycle owner for meters exported to multiple backends.
- Know which registry owns the meter and which reference is used for removal.
- Check whether meters still exist in constituent registries after cleanup.
- Never call `clear()` on a shared registry just to clean up one resource.
- Test removal behavior against the actual registry type used in deployment.

If one backend still shows data after another registry removed the meter, that may reflect differences in export timing or retention rather than a failed removal.

## When Should Meters NOT Be Removed?

Not every meter should be removed when an object finishes. JVM, HTTP server, application connection pool, or service-level business `Counter` meters belong to the application lifecycle and must outlive individual requests or short-lived resources.

Remove meters only when they truly belong to a resource with its own lifecycle and keeping them after resource shutdown holds no value.

Cases where aggregated meters should be kept:

- Total jobs completed in the service.
- Total errors by operation type.
- Number of currently active queues.
- Total throughput of the worker fleet.
- `Timer`s by operation type rather than per worker instance.

If you need historical records for closed resources, consider storing events or metadata in an appropriate system. Metrics are not a detailed resource-lifecycle audit store.

## Testing Cleanup with SimpleMeterRegistry

You can use `SimpleMeterRegistry` to verify meters appear when the handle is created and disappear after `close`:

~~~java
@Test
void removesMetersWhenResourceCloses() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    WorkerPoolMetrics metrics =
        new WorkerPoolMetrics(registry, "critical");

    metrics.taskCompleted();

    assertThat(registry.find("worker.tasks.completed")
        .tag("pool", "critical")
        .counter()).isNotNull();

    metrics.close();

    assertThat(registry.find("worker.tasks.completed")
        .tag("pool", "critical")
        .counter()).isNull();

    assertThat(registry.find("worker.active")
        .tag("pool", "critical")
        .gauge()).isNull();
}
~~~

This test verifies the registry no longer returns the meters after cleanup. You can add a test calling `close` twice to verify idempotency, and a test verifying other registries/application meters remain intact.

### Testing Races Between Writers and Close

For concurrent resources, launch multiple writers and close the resource while workload runs. Verify:

- No new writers proceed once the resource enters the closing state.
- Already-started writers drain or terminate according to policy.
- No exceptions break business logic due to removed meters.
- Cleanup executes only after no valid writers remain.
- Meters are not unintentionally re-registered.
- Meters not belonging to the resource remain present.

Use `CountDownLatch`, `Phaser`, or synchronization utilities in tests to control ordering. Avoid relying on `Thread.sleep`, which makes race conditions hard to reproduce reliably.

### Testing Cardinality and Churn

Run a loop creating and closing many resources in an isolated registry. Check meter counts after each phase:

1. Create \(N\) resources with valid identities.
2. Verify meter count increases by the expected number of resources.
3. Close all resources.
4. Verify dynamic meters are removed.
5. Verify aggregated and application-level meters remain present.
6. Repeat cycles to catch leaked or duplicate-registered meters.

Beyond registry meter counts, check series count and payload size at the exporter/backend when evaluating the full pipeline.

## Common Mistakes

**Assuming garbage collection automatically removes meters.** The registry manages meters independently of business object lifecycles. Remove meters explicitly when the resource closes.

**Calling `clear()` to clean up one resource.** `clear()` can wipe meters belonging to every component sharing the registry. Remove only meters owned by the resource.

**Removing before writers finish.** Old references can still receive updates after meter removal, losing final measurements. Stop admitting work and drain writers before cleanup.

**Creating dedicated meters per request or user.** Cardinality and churn skyrocket. Use aggregated meters with bounded tags.

**Letting multiple handles own the same `Meter.Id`.** One handle removing the meter affects the other. Use a single owner or centralized lifecycle/reference counting.

**Holding a `Gauge` source in a local variable.** Weak references allow the object to be collected. Retain a strong reference in a sufficiently long-lived handle or component.

**Assuming removal deletes backend data.** Removal only affects the local registry; the backend retains history per its retention policy.

**Using `MeterFilter` in place of cleanup.** Filters primarily apply at registration; they do not clean up existing meters along resource lifecycles.

**Removing a service-level `Counter` when one worker terminates.** Aggregated counters belong to the service lifecycle, not an individual worker. Assign the right owner to each meter.

**Not testing composite registries.** Constituent registries may behave differently across lifecycles. Verify removal on the actual deployment configuration.

## Meter Lifecycle Management Checklist

Before creating meters for dynamic resources, verify:

1. Is the resource count finite and does it truly need dedicated meters?
2. Could an aggregated metric with finite tags serve instead?
3. Does each meter have a single owner and clear lifecycle?
4. Does the handle retain the `Meter` reference or `Meter.Id` for exact removal?
5. Does the resource stop accepting new work before cleanup?
6. Are in-flight writers drained before removal?
7. Is `close()` idempotent and safe from breaking business operations?
8. Does the `Gauge` source have a strong reference throughout the measurement lifetime?
9. Is there any risk of shared meters being removed by another owner?
10. Are only the resource's meters removed, without clearing the whole registry?
11. Has behavior been verified against the real registry/composite setup?
12. Is it understood that removal does not purge backend history and may cause counter resets/churn?
13. Do tests cover cleanup, races, cardinality, and repeated create/close cycles?

## Conclusion

Meters for dynamic resources require a clear lifecycle owner. Register them when the resource is created, update them while active, stop writers and drain work before removing each meter by reference or `Meter.Id`. Keep `Gauge` sources alive long enough, never call `clear()` on a shared registry, and never allow multiple owners to remove the same `Meter.Id`.

Create dedicated meters only when resource counts are bounded and per-resource visibility adds value. For continuously changing resources, prefer aggregated metrics and finite tags to reduce cardinality and series churn. Finally, remember that removal only stops publishing from the registry; historical backend data continues following backend retention and semantics. Test cleanup, concurrency, and real registry behavior to guarantee meters never outlive the resources they represent.
