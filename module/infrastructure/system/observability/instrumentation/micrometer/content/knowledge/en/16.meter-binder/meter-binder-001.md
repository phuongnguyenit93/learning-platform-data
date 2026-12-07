# MeterBinder Encapsulates Instrumentation for a Component

A Java component often owns state that an application wants to observe: how many elements are in a queue, how many entries a cache currently holds, how many workers in an executor are busy, or how many operations a client has performed. If every call site registers meters on its own, instrumentation logic easily becomes scattered and hard to reuse.

**MeterBinder** allows you to encapsulate the registration of a group of meters into a dedicated component. A binder receives a **MeterRegistry** through its **bindTo(registry)** method and registers the meters that reflect the state or activity of the object it monitors. As a result, business code can focus on updating state, while the binder is responsible for describing that state with metrics.

MeterBinder is especially useful when instrumentation depends on other beans or resources. In Spring Boot, beans implementing MeterBinder are automatically bound to the Spring-managed registry. In a standalone Java application, you can call bindTo directly for the registry in use.

## 1. What problem does MeterBinder solve?

Without a binder, a component can register meters itself in a constructor or initialization method:

~~~java
public final class JobQueue {
    private final Queue<Job> queue;

    public JobQueue(MeterRegistry registry) {
        this.queue = new ConcurrentLinkedQueue<>();

        Gauge.builder("jobs.queue.size", queue, Queue::size)
            .description("Current number of jobs in the queue")
            .register(registry);
    }
}
~~~

This approach works, but `JobQueue` has to know about `MeterRegistry` and the Micrometer API. When you want to test queue logic independently or reuse the same component in an environment where metrics are disabled, the instrumentation dependency becomes part of the business code.

You can extract meter registration into a binder:

~~~java
public final class JobQueueMetrics implements MeterBinder {

    private final Queue<Job> queue;

    public JobQueueMetrics(Queue<Job> queue) {
        this.queue = queue;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder("jobs.queue.size", queue, Queue::size)
            .description("Current number of jobs in the queue")
            .register(registry);
    }
}
~~~

`JobQueueMetrics` only needs a reference to `queue` and knows how to expose its size. The registry is passed in when binding. The business component does not need to register meters itself.

This separation provides several benefits:

- Groups meters related to the same component in one place.
- Keeps business code less coupled to the instrumentation API.
- Makes it easy to reuse a set of measurements across multiple applications or multiple registries.
- Clarifies which object supplies data for a Gauge, FunctionCounter, or other meters.
- Allows testing metrics registration independently from business processing.

## 2. The MeterBinder Contract

MeterBinder is an interface in the **io.micrometer.core.instrument.binder** package. Its primary contract is the method:

~~~java
void bindTo(MeterRegistry registry);
~~~

When bind is called, the binder registers the necessary meters into the passed-in registry. The binder does not create a new registry and does not decide which backend will receive the data. The registry is responsible for holding the meters and forwarding data according to its corresponding implementation.

A binder typically performs the following steps:

1. Receives the objects or state sources to be measured via its constructor.
2. Inside `bindTo`, creates meters with appropriate names, descriptions, tags, and types.
3. Uses those state sources as the target objects observed by a Gauge or FunctionCounter.
4. Lets component code update state or cumulative counters during operation.
5. Ensures that binding to a registry does not produce meters with conflicting names or tags.

A binder should hold configuration and references to the objects being measured. Avoid storing a single Meter field registered during the first bind if the same binder may be bound to multiple registries. Each registry needs its own meter; create or look up meters inside `bindTo(registry)`.

## 3. Complete Example: Measuring a Queue and Accepted Job Count

Suppose a service uses a queue to hold jobs waiting to be processed. We want to observe two quantities:

- The number of jobs currently in the queue: a value that can increase and decrease, so use a Gauge.
- The total number of jobs accepted: a cumulative value that only increases, so use a FunctionCounter.

The binder receives the queue and an `AtomicLong` storing the total number of accepted jobs:

~~~java
import io.micrometer.core.instrument.FunctionCounter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;

import java.util.Queue;
import java.util.concurrent.atomic.AtomicLong;

public final class JobQueueMeterBinder implements MeterBinder {

    private final Queue<Job> queue;
    private final AtomicLong acceptedJobs;

    public JobQueueMeterBinder(
            Queue<Job> queue,
            AtomicLong acceptedJobs) {
        this.queue = queue;
        this.acceptedJobs = acceptedJobs;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder("jobs.queue.size", queue, Queue::size)
            .description("Number of jobs waiting to be processed")
            .register(registry);

        FunctionCounter.builder(
                "jobs.accepted",
                acceptedJobs,
                AtomicLong::get
            )
            .description("Total number of accepted jobs")
            .register(registry);
    }
}
~~~

The Gauge reads the queue size at the moment the registry samples the value. When a worker takes a job from the queue, the Gauge value decreases. The FunctionCounter observes the `AtomicLong` and publishes the cumulative value; business code increments the `AtomicLong` when accepting a job.

Example of updating state:

~~~java
public void submit(Job job) {
    queue.add(job);
    acceptedJobs.incrementAndGet();
}
~~~

Do not call increment directly on a FunctionCounter. A FunctionCounter reads a function that supplies a monotonically increasing value from the source object. Therefore, the source must maintain a monotonically increasing value over the process lifetime. If you need a counter where code calls increment directly, register a Counter instead of a FunctionCounter.

For concurrent queues, choose an appropriate implementation and size-reading operation. Some queues have a `size()` operation with linear cost in the number of elements or only provide an estimate during concurrent updates. A Gauge is read on scrape; do not place an expensive computation or one with side effects inside the value-supplier function.

## 4. Registering MeterBinder Manually

In a Java application not using Spring, create the binder and bind it to the registry:

~~~java
MeterRegistry registry = new SimpleMeterRegistry();

Queue<Job> queue = new ConcurrentLinkedQueue<>();
AtomicLong acceptedJobs = new AtomicLong();

JobQueueMeterBinder binder =
    new JobQueueMeterBinder(queue, acceptedJobs);

binder.bindTo(registry);
~~~

After binding, the component can update `queue` and `acceptedJobs`. The registry reads the current state when polling the corresponding meters.

If the application exports metrics to multiple backends, you can bind the same binder to each registry:

~~~java
binder.bindTo(prometheusRegistry);
binder.bindTo(statsdRegistry);
~~~

Each registry holds its own meters while observing the component's shared state sources. This approach is useful when an application has multiple independent registries. If the application already uses `CompositeMeterRegistry`, you can bind to the composite according to the application's registry architecture so that child registries receive the meters through the composite mechanism.

With a composite registry, finish adding child registries and configuring filters before binding meters. Meters created before a child registry is added to the composite may not forward recordings that occurred prior to adding that registry.

Do not call `bindTo` repeatedly and arbitrarily on the same registry. Choose a clear initialization point and bind each binder once per registry. Duplicate registrations can produce warnings or confusing behavior if meter IDs do not match, or if binders reference different data sources.

## 5. Integrating MeterBinder with Spring Boot

Spring Boot automatically binds beans implementing `MeterBinder` into the Spring-managed `MeterRegistry`. Therefore, when using Spring Boot, you normally only need to declare the binder as a bean.

~~~java
@Configuration(proxyBeanMethods = false)
public class JobMetricsConfiguration {

    @Bean
    MeterBinder jobQueueMetrics(
            Queue<Job> jobQueue,
            AtomicLong acceptedJobs) {
        return new JobQueueMeterBinder(jobQueue, acceptedJobs);
    }
}
~~~

When the `ApplicationContext` initializes and the registry is configured, Spring Boot binds the `MeterBinder` bean. The binder receives the exact Spring-managed dependencies. This guarantees that the queue and state counter are already provided before the Gauge or FunctionCounter reads data.

If the binder is a standalone component, you can also annotate the class with **@Component** and inject dependencies via its constructor. Use one registration approach that fits the application architecture; avoid both declaring a bean and manually calling `bindTo` on the same registry.

A common tags configuration can be applied before meters are registered:

~~~java
@Bean
MeterRegistryCustomizer<MeterRegistry> metricsCommonTags() {
    return registry -> registry.config()
        .commonTags("service", "job-worker", "environment", "production");
}
~~~

`MeterRegistryCustomizer` is used to configure the registry, such as common tags or `NamingConvention`. `MeterBinder` registers component-specific meters. The two mechanisms have different responsibilities and can coexist in an application.

## 6. Dependency Relationships and When a Gauge Is Read

An important benefit of `MeterBinder` in Spring Boot is expressing the dependency relationship between a metric and the bean that supplies its value. For example, a binder receives a `Queue` bean through a `@Bean` method parameter, and the Gauge reads that queue during scrapes.

A Gauge typically holds a weak reference to the observed object. If the object only exists in a local variable and has no other strong references, the garbage collector can reclaim it. In that case, the Gauge may no longer return the expected value.

Therefore:

- The bean or component owning the state must keep the object alive for as long as the meter is in use.
- The binder should retain a reference to the object observed by the Gauge if the binder is the appropriate owner of that link.
- With manual binding, keep the binder or source object in a sufficiently long-lived scope; calling `bindTo` and then letting all references to the source disappear can cause the Gauge to lose its observed object.
- Do not take a numeric copy at bind time if the goal is to observe a value that changes over time.
- Use a data source with safe reads when multiple threads update it concurrently.

The following example registers a Gauge from the current value at initialization time:

~~~java
registry.gauge("jobs.queue.size", queue.size());
~~~

This is an overload that accepts a numeric value, not a live state source. If the queue changes afterward, the passed number does not update automatically. To observe the current state, pass the object along with a value-reading function:

~~~java
Gauge.builder("jobs.queue.size", queue, Queue::size)
    .register(registry);
~~~

## 7. Choosing the Right Meter Type for Component Data

`MeterBinder` does not restrict meter types. A binder can register a group of meters reflecting multiple aspects of the same component.

| Component data | Appropriate meter | Example |
|---|---|---|
| Current queue size | Gauge | jobs.queue.size |
| Total accepted jobs | FunctionCounter or Counter | jobs.accepted |
| Processing time per job | Timer | jobs.execution |
| Number of long-running active jobs | LongTaskTimer | jobs.active |
| Processed payload size | DistributionSummary | jobs.payload.size |

If a binder measures an executor, it can register Gauges for active threads, queued tasks, and pool size; a FunctionCounter for completed tasks; and a Timer for execution duration or wait time. Built-in Micrometer binders such as `ExecutorServiceMetrics` already handle most of this for supported `ExecutorService` types.

Do not create a meter just because a data source is available. Every meter should have a specific operational question and a clear unit. For state that can go up and down, use a Gauge; for cumulative events, use a Counter or FunctionCounter; for durations, use a Timer or LongTaskTimer depending on the question you need to answer.

## 8. A MeterBinder Can Encapsulate Multiple Meters

A binder can register an entire group of meters related to the same component. For example, a binder for a cache can publish:

- Current entry count using a Gauge.
- Cumulative hit and miss counts using FunctionCounters.
- Total cache capacity or size using a Gauge.
- Load operation duration using a Timer if the data source can provide those events.

Keep meters in the same binder when they depend on the same object and share the same lifecycle. If a binder grows too large, depends on many unrelated components, or becomes hard to test, split it into smaller binders along component boundaries.

A binder should not become a dumping ground for all metrics in the application. Its goal is to encapsulate a set of measurements with a clear relationship to one component or one group of resources.

## 9. Idempotency, Multiple Registries, and Avoiding Duplicate Registrations

In Spring Boot, a `MeterBinder` bean is usually bound automatically. In an application with multiple registries, the same binder may be bound to each registry. Therefore, binder design should account for the following cases:

- **One binder, one registry**: register the component's meters into the registry.
- **One binder, multiple registries**: each registry receives its own meters, all observing the shared data source.
- **One binder bound repeatedly to the same registry**: avoid duplicate calls caused by manual initialization or duplicate bean configuration.
- **Multiple binders registering the same meter ID**: agree on a single owner for the meter to avoid conflicting configuration or data sources.

Use stable meter names and tag sets. Do not add a unique tag per bind attempt to work around duplicates, because that increases cardinality and produces data that cannot be aggregated properly.

Do not store a single `Counter`, `Timer`, or `Gauge` in a binder field and reuse it across all registries. A meter is tied to the registry where it was registered. Call the builder with the current registry inside `bindTo`; if you need to update meters directly on events, design the component to use the appropriate registry or maintain source state and let each registry's meters observe that state.

## 10. Cardinality and Tag Conventions

A binder typically associates meters with a specific component, but that does not mean every attribute of the component is suitable as a tag.

Examples of tags with a bounded set of values:

- `queue=priority`, `queue=standard`, `queue=bulk`.
- `result=success`, `result=failure`, `result=rejected`.
- `region=ap-southeast`, `region=eu-west`.

Examples of tags to avoid:

- Per-run job IDs.
- User IDs or request IDs.
- Arbitrary file names or URLs containing IDs.
- Exception content or full error messages.

Every tag combination can produce a meter ID and one or more time series. If a binder monitors thousands of queues with unique IDs and adds the ID as a tag, the number of series can grow with the number of resources. Consider grouping resources by type or priority level, and use logs/traces to investigate individual runs.

Also keep the same set of tag keys for meters with the same name. If one branch registers a `result` tag while another branch adds `exception` or omits `result`, the schema may be incompatible with the backend and make queries hard to maintain.

## 11. Distinguishing MeterBinder, MeterRegistryCustomizer, and MeterFilter

These three mechanisms often appear together in Spring Boot applications, but they solve different problems:

| Mechanism | Responsibility | Example |
|---|---|---|
| MeterBinder | Registers meters for a component | A queue binder registers a queue-size Gauge |
| MeterRegistryCustomizer | Configures the registry before meters are registered | Adds common tags, configures NamingConvention |
| MeterFilter | Adjusts or restricts meter IDs on registration | Denies unwanted meters or normalizes tags |

`MeterBinder` does not replace `MeterFilter`. If you need to block high-cardinality tags or cap the number of meters, put those rules in the instrumentation API and/or `MeterFilter`. If you need to add `service`, `region`, or `environment` across the entire registry, use common tags via a customizer.

Configure the registry before binders register meters so that meters inherit the shared conventions. In Spring Boot, customizers are applied during registry configuration before meters are registered.

## 12. Built-in Binders in Micrometer

Micrometer provides many binders to observe the JVM, operating system, and library resources. You do not need to write a custom binder if the library already provides an appropriate one.

Some commonly used examples:

| Binder | Typical data |
|---|---|
| ClassLoaderMetrics | Number of classes currently loaded, loaded, or unloaded |
| JvmMemoryMetrics | Heap, non-heap, and memory pool usage |
| JvmGcMetrics | Garbage collection details and pause times |
| JvmThreadMetrics | Live, daemon, and peak thread counts |
| ProcessorMetrics | System and process CPU usage |
| ExecutorServiceMetrics | Thread pool, active/queued/completed tasks, and execution duration |
| DiskSpaceMetrics | Free and total disk space |
| FileDescriptorMetrics | Open and max file descriptors |

Example of binding JVM meters to a registry:

~~~java
new ClassLoaderMetrics().bindTo(registry);
new JvmMemoryMetrics().bindTo(registry);
new JvmGcMetrics().bindTo(registry);
new ProcessorMetrics().bindTo(registry);
new JvmThreadMetrics().bindTo(registry);
~~~

For `ExecutorService`:

~~~java
new ExecutorServiceMetrics(
    executorService,
    "background-worker",
    Tags.of("pool", "reporting")
).bindTo(registry);
~~~

The list of meters and support conditions can vary by Micrometer version, executor type, and Java version. Some binders manage listeners or auxiliary resources and may implement `AutoCloseable`; when used outside a lifecycle-managed container, close them according to the specific binder's documentation. Do not assume every `MeterBinder` needs closing or that every binder only registers pure meters.

## 13. Testing MeterBinder

You can use `SimpleMeterRegistry` to verify that a binder registers the expected meters and that the meters read the current state.

~~~java
@Test
void bindsQueueSizeAndAcceptedJobCount() {
    try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
        Queue<Job> queue = new ConcurrentLinkedQueue<>();
        AtomicLong acceptedJobs = new AtomicLong();

        JobQueueMeterBinder binder =
            new JobQueueMeterBinder(queue, acceptedJobs);

        binder.bindTo(registry);

        queue.add(new Job());
        queue.add(new Job());
        acceptedJobs.set(2);

        assertEquals(
            2.0,
            registry.get("jobs.queue.size").gauge().value()
        );

        assertEquals(
            2.0,
            registry.get("jobs.accepted").functionCounter().count()
        );
    }
}
~~~

The test verifies that the Gauge reads the queue after the queue changes and that the FunctionCounter reads the cumulative value from `AtomicLong`. This checks that the binder registers a live state source rather than recording only a snapshot at initialization time.

You should also verify:

- Meter names, meter types, descriptions, and tags follow conventions.
- Gauges reflect changes in the source object.
- FunctionCounters only observe monotonically increasing values.
- The binder works with every registry the application supports.
- No two binders register the same meter ID with conflicting data sources or configuration.
- The `ApplicationContext` initializes and closes bean dependencies properly.
- Auxiliary resources of the binder are cleaned up if required by the specific binder.

`SimpleMeterRegistry` is sufficient for testing in-memory meter registration and reading. If you need to verify metric names after `NamingConvention`, exporter formatting, or backend behavior, add integration tests with the target registry.

## 14. Common Pitfalls

| Pitfall | Consequence | Resolution |
|---|---|---|
| Registering meters directly across many components | Scattered and duplicated instrumentation logic | Group related meters into a binder |
| Creating a MeterRegistry inside a binder | Isolates data from the application registry | Accept the registry via `bindTo` |
| Storing a meter from the first registry in a field and reusing it for another | Meter is not registered in the target registry | Create meters in `bindTo` for each registry |
| Binding the same binder multiple times to one registry | Duplicate registration or conflicting configuration | Choose one clear binding point |
| Gauge only receives a snapshot value | Does not reflect state changes | Pass the object along with a value-reading function |
| Gauge target object is reclaimed by the garbage collector | Gauge no longer yields reliable data | Keep a strong reference for the measurement lifetime |
| FunctionCounter observes a value that can decrease | Violates cumulative counter semantics | Use a Gauge or Counter as appropriate |
| Using per-resource IDs as tags | Cardinality spikes sharply | Use bounded tag groups |
| Writing a custom binder when a standard binder already exists | Increases maintenance code and risk of diverging conventions | Check built-in binders first |

## 15. Implementation Checklist

- [ ] Clearly identify the component or resource that the binder is responsible for measuring.
- [ ] Inject source objects through the constructor or dependency injection.
- [ ] Register meters inside `bindTo(MeterRegistry)`.
- [ ] Do not create a new registry inside the binder.
- [ ] Do not reuse a meter bound to one registry for another registry.
- [ ] Keep objects observed by Gauges alive throughout the meter's lifetime.
- [ ] Use FunctionCounter only with cumulative, monotonic data sources.
- [ ] Keep tags low-cardinality with a stable set of keys.
- [ ] In Spring Boot, register the binder as a bean so it is automatically bound.
- [ ] In standalone applications, bind explicitly once per registry.
- [ ] Test meters and data sources using `SimpleMeterRegistry`.
- [ ] Check lifecycle and auxiliary resources of the specific binder if applicable.

`MeterBinder` creates a clear boundary between the component supplying state and the registry publishing metrics. The binder receives the object to measure, registers meters in `bindTo`, and lets those meters read the component's current state or cumulative counters. Use a binder when a component has a related set of measurements, leverage Spring Boot auto-binding or invoke it manually in standalone apps, and control Gauge sources, tags, and binding counts so operational data stays reliable.

## References

- [Metrics — Spring Boot Reference](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [JVM Metrics — Micrometer Reference](https://docs.micrometer.io/micrometer/reference/reference/jvm.html)
- [Netty Instrumentation — Micrometer Reference](https://docs.micrometer.io/micrometer/reference/reference/netty.html)
