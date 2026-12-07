# Cost of Meter Registration, Lookup, and Recording on Hot Paths

## Why Does Instrumentation Cost Matter?

Micrometer is designed so that metrics recording can be used frequently in Java applications. However, instrumentation still consumes CPU, memory, and execution time. On a high-traffic endpoint, a small operation called tens of thousands of times per second can accumulate noticeable overhead.

It helps to distinguish three categories of cost:

1. **Meter registration:** creating `Meter.Id`, normalizing names and tags, running `MeterFilter`s, and querying the registry to find an existing meter or create a new one.
2. **Meter lookup:** retrieving a `Counter`, `Timer`, `Gauge`, or other meter from the registry by name and tags. Repeated lookups on a hot path can introduce unnecessary work.
3. **Recording measurements:** calling `increment`, `record`, `observe`, or updating the data source of a `Gauge`. The cost depends on meter type, histogram configuration, tag count, concurrency level, and registry.

Beyond these three categories, there is also the cost of collecting and exporting data. A Prometheus scrape may iterate over many meters and read `Gauge`s; an OTLP registry may batch and send data periodically; the backend continues processing, storing, and querying time series. Those costs usually do not occur synchronously on every `increment`, but they still affect total system resource usage.

The goal is not to remove instrumentation from execution paths. The goal is to register meters stably, reuse references, bound cardinality, choose the right meter type, and measure overhead under realistic load.

## Lifecycle of a Meter

### Register Once, Record Many Times

A meter typically has an identity based on its name and set of tags. When an application registers a meter with the same identity in the same registry, the registry normally returns the existing meter. When the name or tags differ, the registry may create a new meter.

Appropriate flow:

~~~text
Application startup
       |
       v
Create MeterRegistry
       |
       v
Register Counter / Timer / Gauge
       |
       v
Cache meter references in bean
       |
       v
Request hot path
       |
       +--> counter.increment()
       |
       +--> timer.record(...)
       |
       v
Registry collects / exports later
~~~

Registering meters when a Spring bean is created or inside a `MeterBinder` keeps meter creation costs at startup. Every subsequent request simply uses an existing reference.

For example, a `Counter` for completed orders should be registered in the constructor of a metrics component. There is no need to invoke the builder and register again each time an order completes.

### Repeated Registration Still Has Cost Even When the Registry Returns an Existing Meter

Some convenience APIs such as `registry.counter(name, tags)` can look up a registered meter and return the same meter when the identity matches. That avoids creating a new meter on every call, but the call still has to process the name, tags, and perform a registry lookup.

Repeatedly calling `Counter.builder(...).register(registry)` on every request can also allocate extra builders, `Meter.Id` instances, and temporary structures before the registry determines the meter already exists. This pattern is unsuitable for hot paths.

Repeated registration with dynamic tags is even worse: each new tag combination can create a new meter and a new time series. Therefore, clearly separate the instrumentation setup phase from the recording phase.

## Caching Meter References in Components

### Example: Registering Counter and Timer During Bean Initialization

~~~java
@Component
public class OrderMetrics {

    private final Counter completed;
    private final Counter failed;
    private final Timer processing;

    public OrderMetrics(MeterRegistry registry) {
        this.completed = Counter.builder("orders.completed")
            .description("Committed orders")
            .baseUnit("orders")
            .register(registry);

        this.failed = Counter.builder("orders.failed")
            .description("Failed order processing attempts")
            .baseUnit("attempts")
            .register(registry);

        this.processing = Timer.builder("orders.processing")
            .description("Order processing duration")
            .register(registry);
    }

    public void recordCompleted() {
        completed.increment();
    }

    public void recordFailure() {
        failed.increment();
    }

    public void recordProcessing(Runnable action) {
        processing.record(action);
    }
}
~~~

The component holds references in `final` fields. Frequently called methods only operate on already-registered meters.

This approach also centralizes meter names, descriptions, base units, and tags in one place. When a name or tag needs to change, code review can clearly spot cardinality impacts.

### Avoid Unnecessary Registry Lookups on Every Execution

The following example should be avoided on hot paths:

~~~java
public void completeOrder() {
    registry.counter("orders.completed").increment();
}
~~~

This call may return the existing meter if the name and tags are stable, yet it still performs a lookup each time. A better approach is to inject a component holding the registered `Counter`:

~~~java
public void completeOrder() {
    orderMetrics.recordCompleted();
}
~~~

There is no need to turn every meter into a global singleton. Keep references inside a bean responsible for instrumentation and use dependency injection. This makes lifecycle management and testing clearer.

### For Tags with a Finite Value Set, Cache by Enum

If you need to classify outcomes, you can pre-register one meter per value of a small, stable enum:

~~~java
public enum Outcome {
    SUCCESS,
    FAILURE,
    TIMEOUT
}

@Component
public class PaymentMetrics {

    private final Map<Outcome, Counter> outcomes;

    public PaymentMetrics(MeterRegistry registry) {
        Map<Outcome, Counter> meters = new EnumMap<>(Outcome.class);

        for (Outcome outcome : Outcome.values()) {
            meters.put(
                outcome,
                Counter.builder("payments.operations")
                    .tag("outcome", outcome.name().toLowerCase(Locale.ROOT))
                    .register(registry)
            );
        }

        this.outcomes = Map.copyOf(meters);
    }

    public void record(Outcome outcome) {
        outcomes.get(outcome).increment();
    }
}
~~~

This example creates only three meters because `Outcome` has three fixed values. On the hot path, the code looks up a small map and increments an existing `Counter`.

Do not apply this pattern to large or unbounded value sets. Caching millions of meters merely shifts the memory cost from the registry into your application's own heap structures.

## Cardinality Is a Long-Term Cost

### Every Tag Combination Can Create a Time Series

A meter can be differentiated by combinations of tags. If there are 4 `method` values, 3 `outcome` values, and 5 `region` values, the number of combinations can reach:

~~~text
4 x 3 x 5 = 60 time series
~~~

If you add a `userId` with one million values, the number of combinations can grow exponentially. With histograms, each tag combination is further multiplied by the number of buckets and associated series such as `count`, `sum`, or `max` depending on the registry.

Never place unbounded values into tags:

- Request ID, trace ID, span ID.
- User ID, order ID, payment reference.
- Full URLs containing resource IDs.
- Exception messages or arbitrary SQL statements.
- File names, keys, or message IDs whose values vary continuously.

Use bounded value sets such as `method`, `outcome`, route template, `operation`, `region`, or provider type. When you need to locate a specific request, use trace/log correlation or exemplars instead of metric tags.

### Avoid Creating Meters from Request Data

Example to avoid:

~~~java
Counter.builder("orders.completed")
    .tag("order.id", orderId)
    .register(registry)
    .increment();
~~~

Every order ID can create a separate meter. The registry must store the meter, the backend must ingest the series, and the query system must manage unbounded data growth.

Instead, use an `outcome` or `channel` tag with a finite set of values:

~~~java
Counter.builder("orders.completed")
    .tag("channel", channelGroup)
    .register(registry);
~~~

Even better, pre-register meters for channels defined in configuration or an enum and keep references as shown in the previous example.

### MeterFilter Is a Guardrail, Not a Cardinality Design

`MeterFilter` can cap the number of meters or reject inappropriate names or tags. However, filters do not replace avoiding dynamic meter identities. Every time code attempts to register a new meter, it may still allocate an ID and run through filter/lookup processing before being denied.

Limits such as `maximumAllowableMetrics` or `maximumAllowableTags` should be treated as a last line of defense. Good design still starts with stable names and tags from the outset.

## Recording Cost by Meter Type

### Counter

`Counter.increment()` updates an accumulated value. Once the meter is registered, this is usually a lightweight operation and thread-safe across concurrent writers. Still, there is synchronization or internal data-structure update overhead; do not assume it is completely free.

There is no need to read a `Counter` back from the registry after every increment. If business logic requires a total count, manage business state separately; a `Counter` is an observability instrument, not a transactional data source.

### Timer

`Timer.record(...)` measures duration and updates `count`, total time, and configured statistics. When percentile histograms or multiple SLO buckets are enabled, each observation can update additional statistical structures.

Choose statistics based on the questions you need to answer. Histograms enable aggregated percentile calculation on the backend, but increase recording overhead, memory footprint, and time series count. Do not enable all percentiles or buckets on every `Timer` without a clear use case.

For synchronous blocks, `Timer.record(Runnable)` provides a clean API:

~~~java
processingTimer.record(() -> orderProcessor.process(command));
~~~

If you need explicit control over start/stop boundaries, you can use `Timer.Sample`. Avoid creating `Timer.Sample` or querying the registry more often than necessary. Measure actual overhead before replacing convenience APIs with manual code.

### Gauge

A `Gauge` reads a value from an object or supplier at the time the registry collects metrics. It does not record an observation on every state change. Therefore, a `Gauge` callback should be lightweight, fast, and non-blocking.

~~~java
@Component
public class QueueMetrics {

    private final AtomicInteger queueDepth = new AtomicInteger();

    public QueueMetrics(MeterRegistry registry) {
        Gauge.builder(
                "jobs.queue.depth",
                queueDepth,
                AtomicInteger::get
            )
            .description("Current number of queued jobs")
            .baseUnit("jobs")
            .register(registry);
    }

    public void updateDepth(int depth) {
        queueDepth.set(depth);
    }
}
~~~

Micrometer `Gauge`s typically hold a weak reference to the observed object. The component must keep a strong reference to `queueDepth` as a field like in the example; if the object is garbage-collected, the `Gauge` may no longer read the intended value.

Never run database queries, make HTTP calls, or scan large collections inside a `Gauge` supplier. The callback may execute during a scrape or export, and a slow callback drives up metrics collection cost.

### DistributionSummary

`DistributionSummary` records the distribution of numeric values such as payload size or batch size. Each `record` call updates `count`, total amount, and distribution statistics if enabled.

Keep units consistent and do not create a new meter for each size or ID. Size is the observation value; it should not become a tag.

### Observation and AOP

An `Observation` can be processed by multiple handlers, such as metrics and tracing. Each lifecycle incurs the cost of creating a context, opening/closing scopes, and invoking handlers. Custom handlers should keep callbacks short, free of I/O, and avoid creating dynamic meters.

`@Timed` via Spring AOP also carries proxy/advice overhead. It is convenient at bean method boundaries, but you should avoid stacking multiple overlapping AOP layers on the same code path. Pick one clear instrumentation mechanism and measure overhead under high traffic.

## Export and Scrape Also Consume Resources

Recording to an already-registered `Counter` or `Timer` normally updates in-process data. With common registries, sending data to the backend happens via a separate collection mechanism:

- A Prometheus scrape endpoint reads data when Prometheus scrapes.
- An OTLP registry typically batches and exports metrics on a step interval.
- Some registries or integrations may have different export behaviors; inspect the specific implementation.

Accordingly, do not describe every `increment` as a network request. However, the greater the number of meters, tags, histogram buckets, and `Gauge` callbacks, the more CPU, memory, bandwidth, and ingestion cost scraping/exporting consumes.

The exposition endpoint may have to iterate through many meters and format many samples. If an application has tens of thousands of meters or histograms with many tag combinations, scraping can become a significant load even if business code only calls lightweight `increment` operations.

Monitor scrape duration, payload size, series count, meter count, and export cost. Do not benchmark only the method recording a `Counter` and conclude that the entire metrics pipeline has zero overhead.

## Practices to Avoid on Hot Paths

| Practice | Why It Is Costly or Risky | Appropriate Alternative |
|---|---|---|
| Builder/register meter on every request | Creates ID, tags, lookup, and potentially allocates a new meter | Register during bean initialization |
| Repeated registry lookup when meter already exists | Unnecessary lookup on a frequent execution path | Cache `Counter`/`Timer` reference |
| Tagging with unique IDs | Creates many meters and time series | Use bounded value sets |
| Creating meters per dynamic event name | Registry grows continuously | Use one `Counter` or a fixed set of events |
| Gauge supplier querying a database | Scrape/export can be slow or add DB load | Read an in-memory updated snapshot |
| Logging or I/O in `ObservationHandler` | Increases operation latency | Keep callbacks short and non-blocking |
| Enabling histograms on every meter | Increases statistics updates, memory, and series | Enable only on metrics serving SLOs/percentiles |
| Iterating the registry on every request | Repeats diagnostic work and enumeration | Inspect only in tests or diagnostic tools |
| Registering multiple aspects on the same method | May double-record and increase overhead | Use one clear instrumentation mechanism |
| Using metrics as a business data source | Meters do not guarantee transactional durability | Use a database/event ledger for authoritative data |

## Measure Overhead Instead of Guessing

### Compare Controlled Configurations

To evaluate instrumentation, create comparison cases:

1. Baseline without instrumentation.
2. Pre-registered `Counter` with a cached reference.
3. `Counter` lookup on every call.
4. `Timer` recording with basic statistics configuration.
5. `Timer` with histogram/SLO.
6. `Observation` with metrics handler.
7. `@Timed` via proxy if the application uses AOP.

Use the same workload, JVM, configuration, and input data. Warm up the JVM before measuring; run multiple forks or iterations to reduce the effects of JIT, GC, and machine state.

Measure at least:

- Throughput.
- p50, p95, and p99 latency.
- CPU utilization.
- Allocation rate and garbage collection.
- Meter count and time series count.
- Scrape/export payload size.
- Scrape or export duration.

Do not look only at average latency. Instrumentation might barely affect average throughput while increasing tail latency when the registry creates new meters or when concurrent scrapes run.

### JMH for Microbenchmarking

JMH is well suited for comparing small operations such as incrementing a cached meter versus repeated registry lookups. Design benchmarks so results are not optimized away, warm up adequately, and include multiple threads if real workloads are concurrent.

Microbenchmarks do not fully simulate Spring Boot, exporters, networks, scrapes, or backend load. Use them to understand the relative cost of operations, not as a single nanosecond figure to forecast production.

### Load Testing and Profiling for the Whole Application

After microbenchmarking, run load tests on an application close to the deployment environment. Keep instance count, registry, tags, histograms, and scrape/export intervals similar to production.

Use Java Flight Recorder or a profiler to identify:

- CPU time in registry lookup or meter creation.
- Allocations related to builders, tags, and `Meter.Id`.
- Lock contention or histogram statistics updates.
- Slow `Gauge` callbacks.
- CPU-intensive `Observation`/AOP handlers.
- Formatting and export exposition overhead.

If instrumentation accounts for a small fraction of the profile while the system is still slow, investigate the main bottleneck instead of blindly optimizing metrics.

## Testing to Prevent Unintended Meter Growth

### Verify Stable Meter Count

A test can run many operations with the same tags and verify the registry contains only one meter for that identity:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

Counter completed = Counter.builder("orders.completed")
    .tag("outcome", "success")
    .register(registry);

for (int i = 0; i < 10_000; i++) {
    completed.increment();
}

assertThat(registry.getMeters()).hasSize(1);
assertThat(completed.count()).isEqualTo(10_000.0);
~~~

This test confirms that the registered reference is reused and the count increments properly. It does not benchmark the cost of the registry or exporter.

### Verify Tags Do Not Grow with Request IDs

Execute many requests with different IDs while sharing valid dimensions. Verify that the meter count does not grow with the number of requests. If an ID is only needed in traces/logs, it must not appear as a metric tag.

### Verify Gauge Callbacks

`Gauge` tests should verify that the value changes alongside the data source and that the callback does not depend on a database or network. Keep the source object alive throughout the test to avoid weak-reference reclamation.

### Verify Histogram Configuration

Confirm that only `Timer`/`DistributionSummary` meters requiring percentiles or SLOs have histograms enabled. Inspect bucket boundaries, series counts, and exporter payloads to catch cardinality changes after configuration updates.

## Instrumentation Optimization Checklist

Before placing a meter on a hot path, verify:

1. Is the meter registered once during initialization?
2. Does the component hold a stable `Counter`/`Timer` reference?
3. Are there any registry lookups or `builder/register` calls per request?
4. Are meter names and tags stable and bounded?
5. Do the number of tag combinations and histogram buckets stay within budget?
6. Do `Counter`, `Gauge`, `Timer`, and `DistributionSummary` match their intended semantics?
7. Is the `Gauge` source strongly referenced and is the callback lightweight?
8. Are `ObservationHandler` and AOP advice doing duplicate work?
9. Do instrumentation callbacks avoid I/O and blocking?
10. Is scrape/export impacted by the number of meters, buckets, and `Gauge` callbacks?
11. Does the benchmark compare a baseline against instrumentation using the same workload?
12. Does the load test check p95/p99, CPU, allocations, and GC?
13. Do tests verify that meter count remains stable as request volume grows?
14. Was a profiler used to identify the bottleneck before optimizing?

## Conclusion

Instrumentation cost depends on where meters are registered, how they are looked up, the measurement type, and the number of series the registry must manage. Register meters stably during bean initialization, cache references in components, and use only tags with finite value sets. Avoid `builder/register`, unnecessary lookups, and dynamic-ID meters on hot paths.

Recording to an already-registered meter is typically lighter than creating new meters, but `Timer` histograms, `Observation` handlers, `Gauge` callbacks, scraping, and exporting still consume resources. Choose statistics according to your actual needs, keep callbacks short, measure micro-operations with JMH, and run load tests/profiling for the whole application. Test meter counts and cardinality under growing workloads to ensure instrumentation provides operational signals without becoming a bottleneck of the application itself.
