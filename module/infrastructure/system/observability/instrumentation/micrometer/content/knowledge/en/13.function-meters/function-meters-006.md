# Object Lifecycle, Resetting Statistics, and Replacing the Observed Source

## Function meters are bound to a specific source object

Function meters read metrics through functions on a source object supplied at registration time. With **FunctionCounter**, the reader function returns a cumulative counter; with **FunctionTimer**, the reader functions return completion count and cumulative total time.

When registering a meter, Micrometer creates the meter identity from its name, type, and tags, while holding a reference to the source object according to the function meter mechanism. Subsequent collections continue invoking the reader functions on that registered object.

This has an important consequence for object lifecycle: if the application reassigns a variable holding an object to a new object, the already-registered function meter does not automatically switch to the new object. It continues reading the old object passed to the builder. Reassigning a reference variable at the application layer does not change the meter's source.

Therefore, when using function meters, you must explicitly design who owns the source object, how long the object lives, when statistics are reset, and how to replace the source while preserving metric semantics.

## Source object lifecycle

### Keep a strong reference as long as the meter needs to read

Function meters typically use a weak reference to the source object. This prevents the registry from accidentally keeping an object alive solely because it is being measured.

The application must keep a strong reference to the source object for the entire time the meter needs to operate. A common approach is to store the object in a component field or in a lifecycle-managing object.

For example:

~~~java
@Component
public class CacheMetrics {

    private final CacheStats stats;

    public CacheMetrics(CacheStats stats, MeterRegistry registry) {
        this.stats = stats;

        FunctionCounter.builder(
                "cache.hits",
                stats,
                CacheStats::hitCount
            )
            .register(registry);
    }
}
~~~

The `stats` field keeps the source object alive alongside `CacheMetrics`. If you only create a temporary object in the constructor, register the function meter, and keep no reference anywhere else, the garbage collector may reclaim the object. Then the reader function loses its data source; depending on the function meter type and registry, the value may become NaN or fail to export as a valid sample.

Do not rely on the registry to manage the lifecycle of business objects. The component or library owning the statistics must be responsible for keeping the object alive long enough.

### Registered meters remain bound to the original object

The following example illustrates a common mistake:

~~~java
CacheStats currentStats = cache.stats();

FunctionCounter.builder(
        "cache.hits",
        currentStats,
        CacheStats::hitCount
    )
    .register(registry);

// Later, the cache is replaced.
currentStats = replacementCache.stats();
~~~

After the final assignment, `currentStats` points to the new object. However, the registered `FunctionCounter` remains bound to the old object passed into the builder. If the old object is still alive, the meter keeps reading the old metrics; if the old object is garbage-collected, the meter may stop reading any value.

This differs from a `Gauge` reading a field through a supplier that closes over a stable holder. With function meters, you must actively provide a stable intermediate object if the source can change.

## Do not reset cumulative counters within the same meter lifecycle

### FunctionCounter requires non-decreasing values

FunctionCounter represents a cumulative counter. The value returned by the reader function must not decrease during the meter's lifecycle.

Suppose a cache has 1,000 hits. FunctionCounter reads 1,000. After the cache is invalidated, the library recreates its statistics and the hit count starts from 0. On the next collection, FunctionCounter reads 0. The value dropped from 1,000 to 0, breaking cumulative counter semantics.

The backend may treat the decrease as a counter reset, but not all backends interpret this identically and dashboards can produce confusing results. In particular, if resets occur without clear lifecycle boundaries, rates and totals can become inaccurate.

If you need to measure hits since a new cache was created, treat that as a meter scoped to the cache lifecycle. If you need total hits across multiple cache replacements, maintain a cumulative counter at a higher management layer.

### FunctionTimer also requires cumulative count and total time

FunctionTimer reads count and total time from the same statistics object. Both values must reflect the same set of operations and must not decrease during the meter's lifecycle.

If count is reset to 0 while total time keeps its old total, the mean derived from the two values becomes meaningless. If total time is reset while count is not, average duration can drop suddenly. If both reset simultaneously, the backend still sees a decreasing counter and treats it as a reset.

Therefore, do not reset FunctionTimer statistics while a meter with the same identity is still in use, unless you have explicitly designed how to represent the new lifecycle.

## Strategies when statistics need to be reset

When a source object needs to be reset or replaced, choose a strategy based on the question the metrics need to answer.

### 1. Keep a continuous accumulator outside the resettable object

If the dashboard needs a total spanning the application's lifetime, maintain a stable accumulator. The cache or client object can be replaced, while the accumulator continues adding values from each generation of the source.

For example, a management layer can receive hit/miss events from cache instances and update its own cumulative counter. FunctionCounter reads this counter instead of reading the changing cache's statistics directly.

This approach works well when the application controls the events or can take a final snapshot of the old source before replacing it.

### 2. Use a stable holder pointing to the current source

If the function meter needs to always read statistics from the currently active object, register the meter on a long-lived holder. The function meter's reader functions take the holder and access the current source through it.

A simple holder:

~~~java
public final class CacheStatsHolder {
    private volatile CacheStats current;

    public CacheStatsHolder(CacheStats initial) {
        this.current = initial;
    }

    public CacheStats current() {
        return current;
    }

    public void replace(CacheStats next) {
        this.current = next;
    }

    public double hitCount() {
        return current.hitCount();
    }
}
~~~

Register the function meter on the holder:

~~~java
FunctionCounter.builder(
        "cache.hits",
        holder,
        CacheStatsHolder::hitCount
    )
    .baseUnit("hits")
    .register(registry);
~~~

The meter always keeps the same holder; when the holder switches to a new `CacheStats`, the reader function reads values from the current source.

However, this simple holder is only safe for source replacement if the new values still adhere to cumulative semantics. If the new cache starts its hit count at 0, FunctionCounter will read a smaller value than before. The holder solved swapping the object, but did not solve resetting the metric.

To keep the counter monotonic, the holder must accumulate the final total of the old source plus the increments of the new source, or the new source must continue a cumulative counter from the previous value.

### 3. Preserve an offset when replacing the source

If you need a total across multiple object generations, you can store an offset accumulated from previous sources. When the old source stops receiving updates, capture its final value, add it to the offset, and switch the holder to the new source.

Illustrative example for a statistics source with a cumulative count:

~~~java
public final class CumulativeStatsHolder {
    private CacheStats current;
    private long completedOffset;

    public CumulativeStatsHolder(CacheStats initial) {
        this.current = initial;
    }

    public synchronized void replaceAfterQuiescence(CacheStats next) {
        completedOffset += current.hitCount();
        current = next;
    }

    public synchronized double hitCount() {
        return completedOffset + current.hitCount();
    }
}
~~~

The `replaceAfterQuiescence` method must only be called after the old source has stopped receiving updates. This condition avoids missing a hit that arrives right as the final value is captured. In a concurrent system, you need quiescing, locking, or a consistent snapshot provided by the library before replacing.

With FunctionTimer, offsets must be preserved for both count and total time. Both offsets must be added from the same source generation and the same set of completed operations. If a strictly consistent snapshot of count and total time is required, the statistics source must provide an appropriate snapshot mechanism; two separate reader functions may be called at different collection moments.

Do not use offsets to mask bugs in how the statistics source is updated. Offsets only make sense when there are clear lifecycle boundaries and a reliable final snapshot can be taken.

### 4. Use a Gauge when values are allowed to reset

If what needs to be observed is hits since the last reset, the current value of a cache generation, or the number of active tasks—and dropping back to 0 is part of the business logic—a Gauge may match the semantics better than FunctionCounter.

Gauge describes current state; it does not promise monotonically increasing values. Dashboards must interpret the measurement as the state of the current source, not a cumulative total over the entire application lifecycle.

### 5. Create separate meters for each bounded lifecycle

Sometimes business needs genuinely require distinguishing between source generations. You can use a tag dimension representing a finite set of generations, such as `active`/`standby` or `primary`/`secondary`, if those values have stable meaning.

Do not use a UUID, timestamp, or ever-increasing sequence number as a tag for each object replacement. Every new tag value creates a new time series and can cause cardinality to grow without bound.

If the old meter is no longer needed, you can remove it from the registry using the appropriate API and lifecycle and re-register a new meter. This alters the time series lifecycle; the backend may observe the counter restarting and dashboards must handle resets or data gaps. Only do this when intentionally starting a new measurement series and when removal, re-registration, and querying are all controlled.

## Replacing the observed source without corrupting meter identity

### Re-registering with the same name and tags does not replace the source

Meters in a registry are identified by name, type, and tags. If you register a new FunctionCounter with the same identity as an existing meter, the registry usually returns the existing meter instead of replacing the reader function and source object.

Therefore, calling the builder again with a new object under the same name and tags is not a mechanism for updating the source. The old meter may continue reading the old object.

If the source changes over the application lifecycle, choose one of two approaches:

- Hold a stable holder and have the reader function access the current source, while preserving cumulative values if semantics require it.
- Explicitly manage removing the old meter and registering a new meter as a new lifecycle, accepting series resets and updating dashboards accordingly.

Do not register a new meter on every object replacement without controlling identity. That can create duplicate meters, or cause the registry to ignore the new source because a meter with the same ID already exists.

### Replacing the object while preserving measurement meaning

Before replacing a source, determine:

1. Does the new object represent the same business quantity?
2. Is the new object's initial value 0 or an existing snapshot?
3. Have updates to the old object completely stopped?
4. Does the old value need to be added to the cumulative total?
5. Will the function meter continue using the same name and tags?
6. Will the backend see a counter reset or a new series?

If you cannot answer these questions, replacing the object can cause dashboards to display a semantically wrong metric series even though the code runs cleanly.

## Lifecycle in Spring Boot

In Spring Boot, a component usually holds the statistics object and registers the function meter in its constructor or an appropriate initialization method. When the application context stops, the component and registry also end their lifecycle.

For example:

~~~java
@Component
public class StorageStatsMetrics {

    private final OperationStats stats;

    public StorageStatsMetrics(
            OperationStats stats,
            MeterRegistry registry
    ) {
        this.stats = stats;

        FunctionTimer.builder(
                "storage.operation",
                stats,
                OperationStats::count,
                OperationStats::totalTimeNanos,
                TimeUnit.NANOSECONDS
            )
            .description("Count and total time of storage operations")
            .register(registry);
    }
}
~~~

The `stats` field keeps the source object alive alongside the component. If `StorageStats` is a singleton bean, the object normally lives as long as the application context. If the bean has a shorter scope or is replaced dynamically, explicitly control when the meter stops reading the old source and switches to the new one.

Do not register a function meter every time a request or task starts. Register the meter once per stable identity; updating statistics belongs to the source object.

When the application context shuts down, let Spring manage the lifecycle of exporters and statistics components. If a source is closed or reset before the registry stops scraping, the function meter may read a terminated object or reset metrics. Shutdown ordering should stop collection or stop source updates in a controlled manner before releasing objects.

## Synchronization when updating and replacing sources

Function meters may read concurrently with business threads updating the object. Reader functions must be fast, thread-safe, and free of side effects.

For count and total time, updating both values must describe the same set of operations. If count increments before total time finishes adding, a scrape can observe an intermediate state. Use a snapshot or appropriate synchronization mechanism if strict consistency is required.

When replacing the source, do not synchronize only the reference assignment. You must also synchronize stopping updates to the old object, taking the final snapshot, updating the offset, and switching to the new object. If operations are still running on the old source, decide whether they belong to the old or new generation and ensure they are counted exactly once.

Avoid reader functions that take long locks, perform I/O, or do expensive computation. A registry may collect many meters in a single cycle; one slow reader function can degrade the entire scrape process.

## Testing resets and source replacement

### Verifying FunctionCounter does not decrease on replacement

Tests should prove that the value read by the function meter continues increasing or remains unchanged when switching sources. With an offset-tracking holder, you can test cumulative logic after the old source has stopped receiving updates:

~~~java
CacheStatsHolder holder = new CacheStatsHolder(firstStats);
FunctionCounter counter = FunctionCounter.builder(
        "cache.hits",
        holder,
        CacheStatsHolder::hitCount
    )
    .register(registry);

firstStats.recordHits(10);
assertThat(counter.count()).isEqualTo(10.0);

holder.replaceAfterQuiescence(secondStats);
secondStats.recordHits(3);

assertThat(counter.count()).isEqualTo(13.0);
~~~

This illustrative test assumes the holder adds the old source's final value to the offset upon replacement. Do not use a holder that merely reassigns `current` if the new source resets to 0 and you still expect FunctionCounter to preserve the cumulative total.

### Checking FunctionTimer across multiple generations

With FunctionTimer, check both count and total time after replacing the source:

~~~java
assertThat(functionTimer.count()).isEqualTo(expectedCount);
assertThat(functionTimer.totalTime(TimeUnit.MILLISECONDS))
    .isEqualTo(expectedTotalMillis);
~~~

If the source was replaced, `expectedCount` and `expectedTotalMillis` must include the finalized old source values plus the new source values. Do not check count alone because total time could reset independently and corrupt the mean.

Scenarios to cover:

1. Initial source has count and total time equal to 0.
2. Cumulative source increases after each operation.
3. Old source stops receiving updates before taking the final snapshot.
4. Replacing with a new source whose initial value is 0.
5. Function meter value does not decrease after switching sources if the same cumulative meter is kept.
6. Count and total time are accumulated over the same set of operations.
7. Old object is garbage-collected after the holder switches sources while the meter can still read the holder.
8. Resets are represented with a Gauge or a separate meter lifecycle when appropriate.
9. No unbounded time series are created from generation tags.
10. Exporter and dashboard interpret resets or new series accurately.

You can use `SimpleMeterRegistry` to test source and holder logic. With exporter registries, verify that the backend sees counter resets, new series, or cumulative values as designed.

## Common mistakes

**Merely reassigning a variable to a new object.** The function meter still reads the object passed at registration. Use a stable holder or manage the meter lifecycle explicitly.

**Resetting count within the same FunctionCounter lifecycle.** Decreasing values break cumulative semantics and can make rates or totals confusing. Use a continuous accumulator, or a Gauge if resettable values are needed.

**Resetting count and total time at different times.** FunctionTimer may read two statistics belonging to two different sets of operations. Maintain a consistent lifecycle and snapshot.

**Re-registering the same name/tags to replace the source.** The registry usually reuses the meter with the same identity; the new object does not automatically replace the old one. Use a holder or intentional remove/register.

**Allowing the old object to keep receiving updates after finalizing the offset.** Those updates may be lost from the cumulative total. Quiesce the old source before snapshotting and switching.

**Not holding a strong reference to the holder or source object.** The function meter may lose the ability to read when the object is reclaimed by the garbage collector. Keep the holder in a managing component.

**Using ever-increasing generation tags.** Every generation creates a new time series and cardinality grows unboundedly. Only use a bounded generation dimension if it has business meaning.

**Assuming the backend automatically handles every reset.** Backends differ in how they detect and process counter resets. The source must still maintain clear semantics.

**Reading statistics with heavy or side-effecting functions.** Scrapes can slow down or alter the metrics. Reader functions must be lightweight and purely observational.

## Function meter lifecycle management checklist

Before using a function meter with replaceable or resettable objects, verify:

1. Who owns the source object and keeps it alive throughout the meter's lifecycle?
2. Which object is the function meter bound to?
3. Could an application variable be reassigned to a new object while the meter still reads the old one?
4. Can the source value decrease or reset during the meter's lifecycle?
5. If reset, should the measurement represent current state or a cumulative total?
6. Is there a stable holder or accumulator to preserve totals across generations?
7. Has the old source stopped receiving updates before taking the final snapshot?
8. Does FunctionTimer keep count and total time aligned on the same set of operations?
9. Does replacing the source require remove/register and accepting a counter reset?
10. Do generation tags have a finite value set?
11. Are reader functions lightweight, thread-safe, and free of side effects?
12. Do tests verify values after resets, source replacement, and exporter output?

## Conclusion

FunctionCounter and FunctionTimer remain bound to the source object passed at registration time. Reassigning a variable in application code to a new object does not automatically move the function meter to the new object; resetting statistics within the same lifecycle can also make counts or total times decrease, breaking cumulative semantics.

Keep the source alive long enough, do not reset cumulative metrics while the meter retains the same identity, and establish a clear strategy when replacing objects. A stable holder can point to the current source; if a continuous total is required, add the old source's final snapshot to an offset before switching. For data that naturally increases and decreases, use a Gauge or intentionally start a new meter lifecycle. Test count, total time, object references, and backend output to ensure dashboards continue reflecting accurate business meaning.
