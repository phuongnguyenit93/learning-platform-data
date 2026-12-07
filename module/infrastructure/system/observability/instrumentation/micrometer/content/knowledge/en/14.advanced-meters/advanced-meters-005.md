# Limitations on Meter Types Supporting MeterProvider by Version

`MeterProvider` in Micrometer is a utility that creates meters from a shared configuration and then adds tags that vary per recording. Instead of recreating a builder every time a new tag combination is needed, an application creates a provider once with `withRegistry(registry)`, then calls `withTag(...)` or `withTags(...)` to obtain the corresponding meter.

This API does not apply to every meter type. Micrometer documentation lists exactly four types that can use `MeterProvider`: `Counter`, `Timer`, `LongTaskTimer`, and `DistributionSummary`. Their corresponding builders provide `withRegistry(MeterRegistry)`. The API was introduced in Micrometer 1.12.0; in older versions, code calling `withRegistry` or referencing `Meter.MeterProvider` will not compile.

Therefore, before adopting it, verify the actual `micrometer-core` version your application resolves, choose the right meter type, and control dynamic tag values. A provider reduces boilerplate and repeated builder creation; it does not limit cardinality on the application's behalf.

## 1. What problem does MeterProvider solve?

A common situation is that an operation's outcome is only known when the operation completes. For example, an application runs a job and wants to measure duration by `success` or `failure` status.

If creating a builder upon every completion:

~~~java
Timer.Sample sample = Timer.start(registry);

Result result = job.execute();

Timer timer = Timer.builder("job.execution")
        .tag("job.name", "nightly")
        .tag("status", result.status())
        .register(registry);

sample.stop(timer);
~~~

Every run creates a new `Timer.Builder`. Fixed attributes such as the name, description, and `job.name` are also repeated in multiple places. On a frequently executed code path, this is unnecessary boilerplate and creates extra builder objects for the garbage collector.

`MeterProvider` lets you split configuration into two parts:

- **Fixed tags:** declared when creating the builder and provider, such as `job.name=nightly`.
- **Dynamic tags:** determined only at the moment the meter is needed, such as `status=success` or `status=failure`.

The provider retains the shared configuration template and uses the supplied tags to register or retrieve the corresponding meter.

## 2. Version where support begins

`Meter.MeterProvider<T>` and the `withRegistry(MeterRegistry)` method on supported builders have been available since Micrometer **1.12.0**.

| Micrometer version | MeterProvider availability |
|---|---|
| 1.11.x and below | No MeterProvider/withRegistry API introduced in 1.12.0 |
| 1.12.0 and above | API available on supported builders |
| Current branches | Still limited to Counter, Timer, LongTaskTimer, and DistributionSummary per Micrometer documentation |

This is a Micrometer version milestone, not a Spring Boot version milestone. Spring Boot manages the Micrometer version via dependency management/BOM. A project upgrading Spring Boot or overriding dependencies can resolve a different `micrometer-core` version than expected if the dependency tree is not checked.

Before writing code, check the actual resolved version:

With Gradle:

~~~shell
./gradlew dependencyInsight --dependency micrometer-core --configuration runtimeClasspath
~~~

With Maven:

~~~shell
mvn dependency:tree -Dincludes=io.micrometer:micrometer-core
~~~

If the result is 1.11.x or older, you cannot simply add the import to use this API. You need to upgrade Micrometer to a compatible version through the appropriate BOM or dependency management, while ensuring Micrometer modules across the application do not drift in version.

## 3. The four supported meter types

According to Micrometer's Meter Provider documentation, only the following four types have builders providing `withRegistry`:

| Meter type | Provider type | Dynamic tag examples |
|---|---|---|
| `Counter` | `MeterProvider<Counter>` | Event outcome, result category |
| `Timer` | `MeterProvider<Timer>` | Operation status known at completion |
| `LongTaskTimer` | `MeterProvider<LongTaskTimer>` | Task group known at start |
| `DistributionSummary` | `MeterProvider<DistributionSummary>` | Payload type or batch group |

`Gauge`, `FunctionCounter`, `FunctionTimer`, `TimeGauge`, and `MultiGauge` are not in the list of supported MeterProvider types. Do not assume that every meter can call `withRegistry` just because they are all managed by `MeterRegistry`.

## 4. MeterProvider is a nested type inside Meter

In the Micrometer API, `MeterProvider` is an interface nested inside `Meter`, with a generic type:

~~~java
import io.micrometer.core.instrument.Meter.MeterProvider;
~~~

A provider offers the following ways to obtain a meter:

- `withTag(String key, String value)`: adds one dynamic tag.
- `withTags(String... tags)`: adds multiple tags as key/value pairs.
- `withTags(Iterable<? extends Tag> tags)`: adds a collection of Tags.

Example:

~~~java
Counter counter = counterProvider.withTag("outcome", "success");

Timer timer = timerProvider.withTags(
        "status", "success",
        "region", "ap-southeast"
);
~~~

Fixed tags declared on the builder are retained; tags passed through the provider are added when creating the meter. The return value is the concrete meter, so you can call `increment()`, `record()`, or `start()` depending on the type.

## 5. Using MeterProvider with Counter

Counter is suitable for events with cumulative counts. If the event status is only known after processing, a provider can create meters by a bounded outcome tag.

~~~java
final class JobMetrics {
    private final MeterProvider<Counter> executions;

    JobMetrics(MeterRegistry registry) {
        this.executions = Counter.builder("job.executions")
                .description("Number of completed job executions")
                .tag("job.name", "nightly-import")
                .withRegistry(registry);
    }

    void recordCompletion(String outcome) {
        executions.withTag("outcome", outcome).increment();
    }
}
~~~

Here `job.name` is a fixed tag. `outcome` is a dynamic tag because the result is only available after the job finishes. On each recording, the provider returns the Counter for the corresponding tag combination.

The set of values for `outcome` should be normalized, for example only `success`, `failure`, and `cancelled`. Do not pass exception messages or request IDs into tags.

## 6. Using MeterProvider with Timer

Timer often needs an outcome tag determined at the end of an operation. `Timer.Sample` allows starting timing first, then selecting the specific Timer when stopping the sample.

~~~java
final class JobMetrics {
    private final MeterProvider<Timer> executionTimer;
    private final MeterRegistry registry;

    JobMetrics(MeterRegistry registry) {
        this.registry = registry;
        this.executionTimer = Timer.builder("job.execution")
                .description("Job execution duration")
                .tag("job.name", "nightly-import")
                .withRegistry(registry);
    }

    void execute(Runnable operation) {
        Timer.Sample sample = Timer.start(registry);
        String status = "success";

        try {
            operation.run();
        } catch (RuntimeException | Error error) {
            status = "failure";
            throw error;
        } finally {
            sample.stop(executionTimer.withTag("status", status));
        }
    }
}
~~~

The sample starts before running the work. In `finally`, the provider returns the Timer with the appropriate `status` tag, and the sample records the duration into that Timer. As a result, both successes and failures are measured, while the outcome tag is decided at completion time.

Do not put arbitrary exception types or error messages into the `status` tag. If you need error classification, map them to a small, stable set of categories such as `timeout`, `validation`, `dependency`, or `unknown`.

## 7. Using MeterProvider with LongTaskTimer

LongTaskTimer tracks the duration of tasks that are still running. Dynamic tags are usually known before starting, such as synchronization source or task group.

~~~java
final class RefreshMetrics {
    private final MeterProvider<LongTaskTimer> activeRefreshes;

    RefreshMetrics(MeterRegistry registry) {
        this.activeRefreshes = LongTaskTimer.builder("data.refresh.active")
                .description("Active data refresh tasks")
                .withRegistry(registry);
    }

    void refresh(String source, Runnable operation) {
        LongTaskTimer timer = activeRefreshes.withTag("source", source);
        LongTaskTimer.Sample sample = timer.start();
        try {
            operation.run();
        } finally {
            sample.stop();
        }
    }
}
~~~

The provider creates or retrieves a LongTaskTimer by the `source` tag. The sample is stopped in `finally` so failed tasks are not reported as active indefinitely.

The `source` value must come from a controlled set, such as `inventory`, `pricing`, or `catalog`. If each run passes a separate UUID or batch ID, the number of meters will grow with the number of runs and create unbounded cardinality.

## 8. Using MeterProvider with DistributionSummary

DistributionSummary records the distribution of a non-time numeric quantity, such as payload size or number of records in a batch.

~~~java
final class PayloadMetrics {
    private final MeterProvider<DistributionSummary> payloadSizes;

    PayloadMetrics(MeterRegistry registry) {
        this.payloadSizes = DistributionSummary.builder("request.payload.size")
                .description("Request payload size")
                .baseUnit("bytes")
                .withRegistry(registry);
    }

    void record(String payloadType, int bytes) {
        payloadSizes.withTag("type", payloadType).record(bytes);
    }
}
~~~

The name, description, and unit are defined once. The `type` tag classifies the payload at recording time. Use finite categories such as `json`, `xml`, or `binary`, not filenames or full URLs.

## 9. Why is Gauge not in the list?

Gauge observes the current state of an object or a value-reading function. The typical usage is registering a Gauge with a long-lived object and then updating that object's state directly.

~~~java
final class QueueMetrics {
    private final AtomicInteger depth = new AtomicInteger();

    QueueMetrics(MeterRegistry registry) {
        Gauge.builder("jobs.queue.depth", depth, AtomicInteger::get)
                .description("Current queue depth")
                .register(registry);
    }

    void enqueued() {
        depth.incrementAndGet();
    }

    void dequeued() {
        depth.updateAndGet(value -> Math.max(0, value - 1));
    }
}
~~~

A Gauge does not need to be recreated per outcome tag after each operation finishes. If you need a Gauge per queue group, register each controlled group once with stable tags and retain the corresponding state object. Do not use `MeterProvider<Gauge>` because Gauge's builder does not provide the `withRegistry` API like the four listed types.

## 10. Other meters not in the list

The following types are not listed as supported in the Meter Provider documentation:

| Meter type | Typical registration approach |
|---|---|
| `Gauge` | `Gauge.builder(...).register(registry)` with a long-lived state object |
| `FunctionCounter` | `FunctionCounter.builder(...).register(registry)` observing a cumulative data source |
| `FunctionTimer` | `FunctionTimer.builder(...).register(registry)` observing count and total time from a data source |
| `TimeGauge` | `TimeGauge.builder(...).register(registry)` with a reading function and TimeUnit |
| `MultiGauge` | Create a MultiGauge and call `register(rows, ...)` to update rows according to its model |

If you need varying tags for one of these types, design an explicit registration lifecycle. For example, register separate Gauges for each pre-known group, or build a component that manages meters over a finite catalog. Avoid creating new meters with unbounded tags.

Do not create your own `MeterProvider` interface with the same name as the Micrometer API to make unsupported meter types look as if they share the same contract. If a project needs a common abstraction, give it a distinct name and explicitly define lifecycle, caching, tags, and cardinality limits.

## 11. Versions older than 1.12.0: what approach to use?

When a project cannot yet upgrade Micrometer to 1.12.0, you can continue using a builder and register the meter once all tags are known:

~~~java
Timer.Sample sample = Timer.start(registry);

Result result = job.execute();

Timer timer = Timer.builder("job.execution")
        .tag("job.name", "nightly-import")
        .tag("status", result.status())
        .register(registry);

sample.stop(timer);
~~~

This is how it worked before MeterProvider. It remains valid, though each pass through the code path creates a new builder. For simple meters, the registry also has convenience methods like `registry.counter(name, tags...)` or `registry.timer(name, tags...)`; choose the API that matches your metadata and distribution configuration needs.

If dynamic tags are known after the operation finishes, `Timer.Sample` is especially useful because the target Timer only needs to be selected when calling `stop(timer)`. You do not need MeterProvider to use this pattern.

## 12. MeterProvider does not replace cardinality control

A provider makes creating meters by tags more concise, but each distinct tag combination can still create a distinct meter ID in the registry. If a dynamic tag has millions of values, the registry and backend still have to manage millions of time series.

Safer example:

~~~java
provider.withTag("status", "success");
provider.withTag("status", "failure");
~~~

High-cardinality risk example:

~~~java
provider.withTag("request.id", requestId);
provider.withTag("customer.id", customerId);
~~~

Do not use request ID, user ID, customer ID, order ID, timestamp, dynamic URL, or exception message as metric tags. Put investigation identifiers into logs or traces according to the application's data policy.

Estimate the number of tag combinations before deploying. With 3 statuses, 4 sources, and 2 modes, the maximum number of meters for that name can be 24 combinations. Adding a tag with unbounded values makes the number of combinations unpredictable.

## 13. Testing MeterProvider

SimpleMeterRegistry is sufficient to verify that the provider returns meters by tag and recordings are aggregated correctly:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

MeterProvider<Counter> provider = Counter.builder("job.executions")
        .tag("job.name", "nightly")
        .withRegistry(registry);

provider.withTag("status", "success").increment(2.0);
provider.withTag("status", "failure").increment();

assertThat(registry.get("job.executions")
        .tag("job.name", "nightly")
        .tag("status", "success")
        .counter()
        .count()).isEqualTo(2.0);

assertThat(registry.get("job.executions")
        .tag("job.name", "nightly")
        .tag("status", "failure")
        .counter()
        .count()).isEqualTo(1.0);
~~~

Also test that:

1. The provider preserves fixed tags configured on the builder.
2. Dynamic tags create the expected meter for each valid value.
3. Calling again with the same tag combination retrieves the existing meter and continues recording into the same time series.
4. No dynamic ID tags leak into the registry.
5. Each meter type is used with the right API and semantics.
6. The code compiles against the Micrometer version declared in the application's BOM.

If you need to verify the exporter, add tests with the concrete registry. Unit tests with SimpleMeterRegistry only verify the Micrometer layer; they do not prove the metric names or formats emitted to the backend.

## 14. Common mistakes

**Assuming every Meter supports MeterProvider.** Only Counter, Timer, LongTaskTimer, and DistributionSummary are supported according to the documentation. Gauge and other types require their own registration approach.

**Using the API with Micrometer prior to 1.12.0.** `MeterProvider` and `withRegistry` do not exist in older versions. Check the actual resolved dependency instead of looking only at the declared Spring Boot version.

**Confusing MeterProvider with MeterRegistry.** The registry manages meters; MeterProvider is a template for obtaining meters of the same type with additional tags.

**Creating a provider per request.** That defeats the configuration-reuse benefit. Initialize the provider once in the component and reuse it.

**Supplying fixed tags on every call.** Declare invariant tags on the builder; pass only the dynamic tags via `withTag` or `withTags`.

**Using uncontrolled dynamic tags.** The provider still registers a meter per tag combination. Restrict the set of values.

**Assuming the provider stores business results.** The provider only creates or retrieves meters; it does not replace durable storage and does not hold business state.

**Using MeterProvider to replace Gauge.** Gauge needs to observe the current state of a long-lived object. Register it once and update that object.

## 15. API selection checklist

Before using MeterProvider, verify:

- [ ] Actual Micrometer version is 1.12.0 or later.
- [ ] Meter type is Counter, Timer, LongTaskTimer, or DistributionSummary.
- [ ] The meter type's builder provides the `withRegistry(MeterRegistry)` method.
- [ ] Fixed tags are declared once on the builder.
- [ ] Dynamic tags consist only of values from a finite, normalized set.
- [ ] The provider is created once and reused.
- [ ] Timer.Sample is considered if the outcome tag is only known after the operation completes.
- [ ] For Gauge or unsupported types, the appropriate dedicated registration API is used.
- [ ] Unit tests verify meters for each tag combination.
- [ ] The build checks compatibility with the actual Micrometer version.

## 16. Conclusion

`MeterProvider` is a utility for meters that need to maintain a shared configuration and add dynamic tags. In Micrometer, this API has existed since 1.12.0 and supports only four types: Counter, Timer, LongTaskTimer, and DistributionSummary. Each corresponding builder provides `withRegistry(registry)`; the provider returns a meter via `withTag` or `withTags`.

For Gauge, FunctionCounter, FunctionTimer, TimeGauge, and MultiGauge, use each type's own registration mechanism. Before adopting it, check the resolved `micrometer-core` version, keep the provider at component lifecycle scope, and bound the set of dynamic tags. Doing these things right reduces repeated builders, keeps configuration consistent, and avoids creating uncontrolled cardinality.

## References

- [Micrometer – Meter Provider](https://docs.micrometer.io/micrometer/reference/concepts/meter-provider.html)
- [Micrometer 1.12.13 – Meter Provider](https://docs.micrometer.io/micrometer/reference/1.12/concepts/meter-provider.html)
- [Micrometer – Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html)
- [Micrometer – Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Micrometer – Long Task Timers](https://docs.micrometer.io/micrometer/reference/concepts/long-task-timers.html)
