# When to Use Meters That Read from an Object's Existing Statistics

## Function meters read metrics already maintained by an object

Micrometer provides **function meters** to retrieve metrics from reader functions on an existing object. Instead of calling Micrometer every time an event occurs, the registry reads the statistics that the source object has already accumulated when collecting metrics.

The two commonly used function meter types are:

- **FunctionCounter:** reads a cumulative count value, such as the total number of cache hits, the number of messages received, or the number of times a library performs an operation.
- **FunctionTimer:** reads the completion count and cumulative total time of operations from an object that already tracks its own statistics.

This approach is useful when a library or underlying component already provides reliable statistical metrics, but does not emit per-event callbacks for the application to record into a standard Counter or Timer. The application only needs to provide the source object and the value-reader functions.

Function meters fit the model of **reading existing statistics**. They do not create a new event history, do not store individual observations in Micrometer, and do not replace the source object responsible for updating the metrics.

## When should you choose a function meter?

Consider a function meter when all of the following conditions are met:

1. The source object already maintains cumulative statistics during operation.
2. The application can read those values through stable, lightweight, and collection-safe functions.
3. The values have semantics compatible with FunctionCounter or FunctionTimer.
4. The count and total time values do not decrease over the lifetime of the meter.
5. The source object is kept alive long enough for the registry to continue reading it.

For example, a cache library may provide total hit and miss counts; a client library may provide call count and total call duration; a processor may maintain the total number of completed records. If those statistics already exist, function meters help export them without maintaining a parallel Micrometer counter.

Do not use a function meter just because an integer can be read from an object. If the value represents current state and can both increase and decrease, a Gauge is more appropriate. If the application directly controls each event or duration, a standard Counter and Timer are usually clearer.

## FunctionCounter: reading a cumulative counter

### Principle

**FunctionCounter** reads a numeric value from a source object and represents it as a monotonically increasing counter. Micrometer retrieves the value through the supplied function when the registry collects metrics.

For example, a statistics object already tracks the total number of requests:

~~~java
public final class RequestStats {
    private final AtomicLong totalRequests = new AtomicLong();

    public void requestReceived() {
        totalRequests.incrementAndGet();
    }

    public double totalRequests() {
        return totalRequests.get();
    }
}
~~~

Register a FunctionCounter on that object:

~~~java
RequestStats stats = new RequestStats();

FunctionCounter.builder(
        "service.requests",
        stats,
        RequestStats::totalRequests
    )
    .description("Total number of requests received")
    .baseUnit("requests")
    .register(registry);
~~~

When a request arrives, the component owning RequestStats updates the metric via requestReceived. Micrometer does not need an additional increment call per request. During scraping or collection, the function meter reads totalRequests from the source object.

If the value increases from 100 to 125 between two collections, the backend receives the corresponding cumulative values. The backend can calculate the rate based on the difference between samples over time.

### Values must increase monotonically

FunctionCounter has the semantics of a cumulative counter. The returned value must not decrease over the lifetime of the meter. If the reader function returns 100 on the previous collection and 20 on the next because the object was reset, the data no longer adheres to counter semantics.

Some backends may treat a decrease as a counter reset, but resetting the object mid-meter-lifetime can make rates, totals, or alerts difficult to interpret. You should not rely on the backend to fix a data source with inconsistent semantics.

If the source object can reset, there are several options:

- Use a Gauge if the value is truly current state that can increase and decrease.
- Create a new meter lifecycle with an appropriate identity when a new statistics set actually begins, while controlling tags so you do not create unbounded cardinality.
- Keep the cumulative counter across component resets if business requirements call for a continuous total.
- Use a standard Counter if the application can record each event and needs explicit control over the counter's lifecycle.

Do not put random IDs or unique generations into tags on every reset just to work around a decreasing counter. That approach can create an unbounded number of time series.

### Do not call increment on FunctionCounter

FunctionCounter is updated through the source object. The application does not directly increment a FunctionCounter with increment like a standard Counter.

If you both update the source object and increment another Counter for the same event, the two metrics may be double-counted or drift out of sync if a code branch forgets to update one. Choose a single source of truth for the count.

## FunctionTimer: reading cumulative count and total time

### Principle

**FunctionTimer** retrieves two statistics from a source object:

- The number of completed operations.
- The cumulative total time of those operations.

The source object must update both values itself. Micrometer reads them when the registry collects metrics, and the registry then converts and exports them according to the backend's conventions.

For example, a task-processing library has its own statistics object:

~~~java
public final class OperationStats {
    private final AtomicLong count = new AtomicLong();
    private final AtomicLong totalNanos = new AtomicLong();

    public void completed(long elapsedNanos) {
        count.incrementAndGet();
        totalNanos.addAndGet(elapsedNanos);
    }

    public long count() {
        return count.get();
    }

    public double totalTimeNanos() {
        return totalNanos.get();
    }
}
~~~

Register the FunctionTimer:

~~~java
OperationStats stats = new OperationStats();

FunctionTimer.builder(
        "storage.operation",
        stats,
        OperationStats::count,
        OperationStats::totalTimeNanos,
        TimeUnit.NANOSECONDS
    )
    .description("Count and total time of storage operations")
    .register(registry);
~~~

When an operation completes, the component owning stats calls completed with the measured duration. FunctionTimer does not need record to be called for each operation; it reads count and totalTime from stats.

The unit passed to the builder must match the unit returned by the totalTime function. In the example, the function returns nanoseconds, so the unit is declared as NANOSECONDS. If the source object returns milliseconds, you must declare MILLISECONDS. Never declare a unit different from the actual data unit.

### Mean duration can be derived

From count and total time, the system can derive the mean duration:

~~~text
mean duration = total time / count
~~~

For example, if the source object reports a count of 200 and a total time of 10 seconds, the mean duration is 50 milliseconds.

FunctionTimer does not retain the duration of individual operations. Therefore, from count and total time alone, it is not possible to accurately reconstruct max, p95, p99, or a histogram of individual durations. If latency distribution analysis is needed, use a Timer that records each observation or a statistics source with an appropriate histogram.

### Count and total time must share the same lifecycle

Both values of a FunctionTimer must describe the same set of completed operations. If count increments before total time is updated, a scrape occurring right in between can read an inconsistent state. When computing the average, this desynchronization can cause the metric to fluctuate.

Update count and total time using a synchronization mechanism appropriate for the data source. If the library provides a consistent snapshot or a dedicated stats object, prefer that API. If two independent reader functions read atomic variables, understand that they may still be read at slightly different instants.

Both count and total time must be cumulative and non-decreasing over the lifetime of the meter. If the library resets statistics or recreates the object, define how that lifecycle transition is handled before putting the FunctionTimer on a dashboard.

## How do function meters differ from Counter, Timer, and Gauge?

| Need | Suitable Meter | Who updates the metric? |
|---|---|---|
| Record each new event | Counter | Application code calls increment |
| Read event total already accumulated by another object | FunctionCounter | Source object updates; Micrometer calls the reader function |
| Record the duration of each completed operation | Timer | Application code calls record or sample.stop |
| Read count and total time from existing statistics | FunctionTimer | Source object updates; Micrometer calls two reader functions |
| Read current state that can increase and decrease | Gauge | Source object provides the current value |

Choose based on where the data is owned:

- If the application controls each event, Counter is the direct choice.
- If a library already maintains a cumulative counter and only exposes a reader function, FunctionCounter avoids maintaining a duplicate counter.
- If the application measures each duration, Timer provides direct measurements and supports configuring histograms/percentiles.
- If a library already aggregates count and total time, FunctionTimer can export those statistics.
- If the value represents current state, Gauge reflects the semantics better than a counter.

FunctionCounter and FunctionTimer are still meters collected periodically by the registry. They do not cause metrics to appear immediately at the moment the source object changes; new values are observed at the next collection or scrape.

## Source object and strong references

Function meters typically hold a weak reference to the source object, similar to some other meters that read functions from an object. The application must hold a strong reference to that object throughout the desired measurement lifecycle.

For example, keep stats in a component field:

~~~java
@Component
public class StorageMetrics {

    private final OperationStats stats = new OperationStats();

    public StorageMetrics(MeterRegistry registry) {
        FunctionTimer.builder(
                "storage.operation",
                stats,
                OperationStats::count,
                OperationStats::totalTimeNanos,
                TimeUnit.NANOSECONDS
            )
            .register(registry);
    }

    public OperationStats stats() {
        return stats;
    }
}
~~~

The stats field keeps the source object alive along with the component. If you only create a temporary object during registration and retain no other strong reference, the garbage collector may reclaim the object. When that happens, the function meter can no longer read data; the backend may receive invalid values or no samples depending on the registry.

Do not store the source object in a local variable that only exists inside a constructor and assume the registry will keep it alive. Let the owning component, library, or a lifecycle-managing object hold the strong reference.

## Reader functions must be lightweight and safe

Function meters invoke reader functions when the registry collects metrics. These functions should:

- Return quickly from existing statistics.
- Not make HTTP calls or database queries.
- Not wait on long locks or perform I/O operations.
- Not mutate the metrics when read.
- Be safe when called concurrently with the source object's update threads.

Do not perform heavy work inside a reader function. If a library only provides an expensive snapshot API, consider updating a snapshot periodically on a separate thread and having the function meter read the prepared value, while documenting the snapshot staleness.

Reader functions must be purely observational. If every scrape increments the count or resets statistics, the results will depend on scrape frequency and will no longer reflect business events.

## Integrating function meters in Spring Boot

In Spring Boot, inject MeterRegistry and register function meters once in the component managing the statistics object:

~~~java
@Component
public class CacheMetrics {

    private final CacheStats stats;

    public CacheMetrics(MeterRegistry registry, CacheStats stats) {
        this.stats = stats;

        FunctionCounter.builder(
                "cache.hits",
                stats,
                CacheStats::hitCount
            )
            .description("Total number of cache hits")
            .baseUnit("hits")
            .register(registry);

        FunctionCounter.builder(
                "cache.misses",
                stats,
                CacheStats::missCount
            )
            .description("Total number of cache misses")
            .baseUnit("misses")
            .register(registry);
    }
}
~~~

CacheStats represents the statistics object managed by the cache or component. When the cache handles a hit or miss, that object updates the counters itself. FunctionCounter only reads the two cumulative values to export metrics.

If using an external library, check the semantics and lifecycle of the statistics the library provides. Some statistics may only be enabled under specific configuration; some may reset when the cache is invalidated or replaced. Do not assume a method name containing `count` guarantees a non-resetting cumulative counter.

With Spring Boot, dependency injection helps keep the source object and registry in the same application context. This approach also makes it easier to swap the statistics source with a fake or fixture during testing.

## Cardinality and meter identity

Function meters still follow meter identity rules based on name and tags. If you register a FunctionCounter per object with a tag containing a unique ID, the number of time series grows with the number of objects.

Use tags that represent bounded groups such as `cache_name`, `storage_type`, `operation`, or `region`. Do not use user ID, request ID, full file path, or individual task ID as a tag just to distinguish source objects.

If you need to measure individual short-lived objects separately, metrics are usually not the right tool. Consider using logs, traces, or a dedicated state-storage system for detailed lookup.

Also avoid registering multiple function meters with the same name and tags pointing to different objects. The registry identifies meters by name, type, and tags; registering duplicate identities does not create independent series as intended. If multiple sources need to be aggregated, create an aggregate object with clear semantics or distinguish them with tags that have a controlled set of values.

## Testing FunctionCounter and FunctionTimer

### Testing that FunctionCounter reads the source value

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
AtomicLong sourceCount = new AtomicLong(10);

FunctionCounter counter = FunctionCounter.builder(
        "test.events",
        sourceCount,
        AtomicLong::doubleValue
    )
    .register(registry);

assertThat(counter.count()).isEqualTo(10.0);

sourceCount.addAndGet(5);

assertThat(counter.count()).isEqualTo(15.0);
~~~

This test verifies that FunctionCounter reads the updated value from the source object. Do not call increment on FunctionCounter; mutating sourceCount is what changes the metric.

### Testing that FunctionTimer reads count and total time

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();
OperationStats stats = new OperationStats();

FunctionTimer timer = FunctionTimer.builder(
        "test.operation",
        stats,
        OperationStats::count,
        OperationStats::totalTimeNanos,
        TimeUnit.NANOSECONDS
    )
    .register(registry);

stats.completed(TimeUnit.MILLISECONDS.toNanos(100));
stats.completed(TimeUnit.MILLISECONDS.toNanos(300));

assertThat(timer.count()).isEqualTo(2);
assertThat(timer.totalTime(TimeUnit.MILLISECONDS))
    .isEqualTo(400.0);
~~~

This test verifies that FunctionTimer reads count and total time from the same stats source, while converting time to the requested unit when read.

Beyond unit tests, check the actual exporter to confirm the metric name, unit, and data type received by the backend. FunctionTimer may be represented as count and total time according to the registry's conventions; do not assume every backend exports identical names or suffixes.

Include test cases for:

1. Statistics source initially at 0.
2. Values increasing after new operations occur.
3. No new operations between two scrapes.
4. Source object remaining alive throughout the meter's lifecycle.
5. Source not resetting or decreasing unexpectedly.
6. Count and total time updated consistently.
7. Reader functions performing no I/O or side effects.
8. Exporter outputting the exact unit and data queried by the dashboard.

## Common mistakes

**Using FunctionCounter for values that can decrease.** FunctionCounter represents a monotonically cumulative counter. For current state, use Gauge.

**Using FunctionTimer when only a single average duration is available.** FunctionTimer requires cumulative count and total time from the same set of operations. A single average value is insufficient to represent these two statistics.

**Both reading source statistics and incrementing a separate Counter for the same event.** This can produce duplicated or skewed metrics. Choose a single source of truth.

**Resetting the source object while the meter still exists.** FunctionCounter or FunctionTimer values may decrease, breaking cumulative semantics. Define the lifecycle clearly or choose a different meter type.

**Failing to hold a strong reference to the source object.** The garbage collector may reclaim the object, leaving the function meter unable to read data. Keep the object in a field or managing component.

**Putting heavy work inside reader functions.** Scrapes can slow down or create extra load. Reader functions should be lightweight, fast, and side-effect-free.

**Expecting FunctionTimer to provide per-operation percentiles or max.** It only reads count and total time. If you need histograms or percentiles, use an appropriate distribution source or a Timer recording individual observations.

**Registering a meter per object with a unique tag.** Cardinality grows rapidly. Prefer grouped meters and use logs/traces for granular identifiers.

## Function meter selection checklist

Before registering a function meter, verify:

1. Does the source object already maintain the required statistics?
2. Do the reader functions return cumulative count or total time with proper semantics?
3. Does FunctionCounter have a non-decreasing value over the meter's lifecycle?
4. Does FunctionTimer have count and total time from the same set of operations?
5. Is the unit of total time declared accurately?
6. Is the source object held by a strong reference?
7. Are the reader functions lightweight, thread-safe, and free of side effects?
8. Is duplicate recording with another Counter or Timer for the same event avoided?
9. Do tags have a finite value set and is the meter identity stable?
10. Do tests verify both the source values and the exported data?

## Conclusion

FunctionCounter and FunctionTimer are suitable when an object or library already maintains cumulative statistics and Micrometer only needs to read them when collecting metrics. FunctionCounter reads a non-decreasing counter; FunctionTimer reads the completion count and cumulative total time.

Choose a function meter when the data source already exists and has matching semantics. Keep the source object alive long enough, ensure reader functions are lightweight and safe, do not reset metrics during the meter's lifecycle, and standardize units and tags. If the application needs to record individual events or individual durations, standard Counter and Timer are clearer; if you need state that can increase and decrease, Gauge is the right choice.
