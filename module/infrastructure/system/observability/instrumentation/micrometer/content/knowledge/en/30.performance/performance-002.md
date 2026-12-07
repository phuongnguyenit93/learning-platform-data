# Caching Meters or MeterProvider to Reduce Repeated Object Allocations

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, instrumentation often sits on execution paths called hundreds or thousands of times per second. If every invocation creates a `Meter.Builder`, attaches tags, registers the meter, and only then records a value, the application creates extra temporary objects and performs repeated registry lookups. Individual costs may be small, yet on a hot path they add allocation overhead and extra work for the garbage collector.

Micrometer recommends holding a reference to a meter when its name and tags are fixed. When part of the tags varies with processing outcomes, `MeterProvider` lets you create a template upfront and supply only the variable tags without instantiating a new builder on every call. Keep in mind that the registry still identifies meters by name and tag set: reusing a builder or provider does not eliminate cardinality if a tag receives unbounded distinct values.

## 1. Distinguish Meter Creation from Data Recording

A meter is typically registered once in the registry and updated many times over the application's lifecycle. For example, a `Counter` is created with the name `orders.created` and tag `channel=web`; each new order simply calls `increment()` on that counter.

```java
Counter ordersCreated = Counter.builder("orders.created")
    .tag("channel", "web")
    .register(registry);

ordersCreated.increment();
ordersCreated.increment();
```

Two increment operations do not create two meters. They update the same registered meter. This is the target pattern: declare meter configuration at component initialization boundaries, then reuse the meter reference across invocations.

With Spring Boot, instrumentation beans are usually singletons. You can inject `MeterRegistry` via the constructor, create meters in the constructor, and store them in `final` fields. Business services simply call methods on the metrics bean instead of building meters on every request.

## 2. The Registry Already Looks Up and Reuses Meters by Identity

Micrometer manages meters inside a `MeterRegistry`. A meter is identified by its name and tag set; meter type and other defining attributes must also remain consistent. When registering the same identity again in the same registry, the registry returns the existing meter instead of creating another independent meter for the same name and tags.

```java
Counter first = Counter.builder("orders.created")
    .tag("channel", "web")
    .register(registry);

Counter second = Counter.builder("orders.created")
    .tag("channel", "web")
    .register(registry);

// first and second reference the same meter in the registry.
```

This means calling `register()` repeatedly with the same identity does not necessarily increase the number of meters. However, every builder call still instantiates a `Builder` and may allocate temporary tag objects; the registry still has to perform a lookup to find the meter. On a hot path, keeping a direct reference avoids both builder construction and repeated lookups.

If tags differ, that forms a different identity and the registry creates or retrieves another meter. For instance, `channel=web` and `channel=mobile` are two separate time series. This is proper behavior when analytical dimensions have finite value sets, but dangerous if a tag is taken from a unique per-request ID.

## 3. Fixed Tags: Store Meters in Fields

If the name and tags are known at bean initialization, create the meter once and store it in a field:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final Counter accepted;
    private final Counter rejected;
    private final Timer processing;

    public CheckoutMetrics(MeterRegistry registry) {
        this.accepted = Counter.builder("checkout.requests")
            .description("Accepted checkout requests")
            .tag("result", "accepted")
            .register(registry);

        this.rejected = Counter.builder("checkout.requests")
            .description("Rejected checkout requests")
            .tag("result", "rejected")
            .register(registry);

        this.processing = Timer.builder("checkout.processing")
            .description("Time spent processing checkout requests")
            .register(registry);
    }

    public void accepted() {
        accepted.increment();
    }

    public void rejected() {
        rejected.increment();
    }

    public <T> T recordProcessing(java.util.function.Supplier<T> operation) {
        return processing.record(operation);
    }
}
```

Here, `accepted`, `rejected`, and `processing` are created once when Spring initializes the bean. Each request simply calls `increment()` or `record(...)`. This is the simplest option and usually carries the lowest cost when tags do not vary.

There is no need to store meters in a map when there are only a few fixed meters; `final` fields keep the code clear and avoid lookups by name/tag on each execution.

## 4. Patterns That Commonly Cause Allocations on Hot Paths

The following snippet creates a new builder every time the method is called:

```java
public void jobCompleted(String status) {
    Counter.builder("jobs.completed")
        .tag("job.type", "invoice")
        .tag("status", status)
        .register(registry)
        .increment();
}
```

If this method runs very frequently, every call allocates a builder and tag structures, then performs a registry lookup/registration. With a small set of `status` values, the registry can still return the existing meter for the same identity; the remaining issue is repeated allocations and lookups.

You can replace this with a `MeterProvider` to define a template once, or pre-create meters for every valid status if the value set is very small and fixed. Do not conclude that every `register()` call always creates a brand-new meter; the registry is designed to reuse meters with matching identities.

## 5. What Is MeterProvider?

`Meter.MeterProvider<T>` is a utility interface for creating or retrieving meters from a shared template, supplying only variable tags. The builder is configured once with the name, description, base unit, and fixed tags; `withRegistry(registry)` produces the provider. Calling `withTag(...)` or `withTags(...)` then returns the meter for the additional tags. A provider is not a separate meter cache; the registry still manages creating new meters or returning existing ones by identity.

`MeterProvider` was introduced in Micrometer 1.12.0. This API is currently supported for `Counter`, `Timer`, `LongTaskTimer`, and `DistributionSummary`. Not all meter types expose `withRegistry(...)` returning a provider.

Example of creating a counter provider:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Meter.MeterProvider;
import io.micrometer.core.instrument.MeterRegistry;

public class JobMetrics {
    private final MeterProvider<Counter> completedJobs;

    public JobMetrics(MeterRegistry registry) {
        this.completedJobs = Counter.builder("jobs.completed")
            .description("Number of completed jobs")
            .tag("job.type", "invoice")
            .withRegistry(registry);
    }

    public void completed(String status) {
        completedJobs.withTag("status", normalizeStatus(status)).increment();
    }

    private String normalizeStatus(String status) {
        return switch (status) {
            case "success", "failure", "cancelled" -> status;
            default -> "other";
        };
    }
}
```

The builder and fixed attributes are configured once in the constructor. Each time a job finishes, the code retrieves the meter corresponding to the `status` tag via the provider and calls `increment()`.

## 6. Using MeterProvider for a Timer When Tags Are Known Only After Execution

A common scenario is that the outcome or status is only known after an operation finishes. `Timer.Sample` allows starting timing beforehand, then selecting the target timer once the result is available:

```java
import io.micrometer.core.instrument.Meter.MeterProvider;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public class JobExecutionMetrics {
    private final MeterRegistry registry;
    private final MeterProvider<Timer> executionTimers;

    public JobExecutionMetrics(MeterRegistry registry) {
        this.registry = registry;
        this.executionTimers = Timer.builder("job.execution")
            .description("Execution duration of background jobs")
            .tag("job.name", "invoice")
            .withRegistry(registry);
    }

    public Result execute(Job job) {
        Timer.Sample sample = Timer.start(registry);
        String status = "failure";
        try {
            Result result = job.execute();
            status = normalizeStatus(result.status());
            return result;
        }
        finally {
            sample.stop(executionTimers.withTag("status", status));
        }
    }

    private String normalizeStatus(String status) {
        return switch (status) {
            case "success", "failure", "cancelled" -> status;
            default -> "other";
        };
    }
}
```

`Timer.Sample` measures from when `Timer.start(registry)` is called until `stop(timer)` runs. The provider selects the timer with the matching status tag without building a `Timer.Builder` after every job. If the operation throws an exception, the `finally` block still stops the sample and records the duration under `status=failure` before the exception propagates to the caller.

If you also need to measure checked exceptions, expand the method signature and handling branches to fit your business API. Every exit path must stop the sample exactly once. Never call `stop()` twice on the same sample.

## 7. When to Use Direct Registry Lookups?

If tags vary dynamically with context, `MeterProvider` is not always required. You can call the registry API directly:

```java
registry.counter(
    "jobs.completed",
    "job.type", "invoice",
    "status", status
).increment();
```

Micrometer's registry looks up the meter by identity and returns the existing meter if present. Micrometer documentation notes that this lookup is typically a hash lookup and is fast enough for most cases. When you need to optimize allocations on a hot path, `MeterProvider` avoids creating a new builder; if the tag set is small and very hot, you can store specific meters in a bounded map.

Do not optimize blindly. Choose the simple approach first, then measure allocation rates and CPU with a profiler or benchmark under a representative workload. If lookup cost is negligible compared to the main work, keeping readable code may be better than adding manual caches.

## 8. Comparing the Three Reuse Approaches

| Approach | Best When | Cost per Recording | Notes |
| --- | --- | --- | --- |
| Keep `Counter`/`Timer` in a field | Name and all tags are fixed | Direct call on the meter | Preferred choice for static tags |
| Keep a `MeterProvider` | Part of the tags varies across a controlled set | Retrieve meter by tag then record | Avoids creating a builder each time; still performs identity lookup |
| Call `registry.counter(...)`/`registry.timer(...)` | Need concise API, moderate frequency, or inline tags | Registry lookup | Usually fast enough for most use cases |

For a very small, fixed dynamic value set called extremely frequently, you can pre-initialize an `EnumMap<Status, Counter>` in the constructor. This eliminates lookup on each write while requiring explicit management of a finite meter set. `MeterProvider` is often a good compromise between shared configuration and dynamic tags; `withTag()` still creates/normalizes tags and looks up the meter in the registry, so it does not mean zero allocations.

Example of pre-creating meters for a status enum:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

import java.util.Collections;
import java.util.EnumMap;
import java.util.Locale;
import java.util.Map;

enum JobStatus {
    SUCCESS, FAILURE, CANCELLED
}

public class JobStatusMetrics {
    private final Map<JobStatus, Counter> counters;

    public JobStatusMetrics(MeterRegistry registry) {
        EnumMap<JobStatus, Counter> byStatus = new EnumMap<>(JobStatus.class);
        for (JobStatus status : JobStatus.values()) {
            byStatus.put(status, Counter.builder("jobs.completed")
                .tag("status", status.name().toLowerCase(Locale.ROOT))
                .register(registry));
        }
        this.counters = Collections.unmodifiableMap(byStatus);
    }

    public void completed(JobStatus status) {
        counters.get(status).increment();
    }
}
```

Because the number of statuses is fixed by the enum, every meter is pre-registered and recording only performs a map lookup. This pattern can fit extremely hot paths; weigh its cost and complexity against `MeterProvider`.

## 9. MeterProvider Does Not Solve High Cardinality

A provider helps reuse a template and avoid repeated builder allocations; it does not collapse different tag values into a single meter. Each distinct combination of name and tags remains a separate meter in the registry.

Dangerous example:

```java
// Do not use a unique ID per job as a tag.
completedJobs.withTag("job.id", jobId).increment();
```

If each job has its own ID, the number of meters and time series grows with the number of jobs. Even with a single `MeterProvider`, the registry still has to register or look up each tag combination and retain the corresponding meter. This increases memory usage as well as scrape, ingestion, and backend query costs.

Use tags with finite value sets such as `job.type`, `status`, `region`, or `result`. Put `jobId`, `userId`, request ID, email, and raw URLs into logs or traces when you need to trace a specific entity.

## 10. Normalize Tag Values Before Fetching a Meter

Tag values should be normalized into an allowed set before passing them to a provider. Accepting raw strings provided by users or external systems can generate thousands of near-duplicate values due to casing, whitespace, or unexpected inputs.

```java
import java.util.Locale;

private String normalizeChannel(String channel) {
    if (channel == null) {
        return "unknown";
    }

    return switch (channel.toLowerCase(Locale.ROOT)) {
        case "web", "mobile", "partner" -> channel.toLowerCase(Locale.ROOT);
        default -> "other";
    };
}
```

Normalization both controls cardinality and gives dashboards consistent groupings. Do not use `null` or an empty string to represent multiple distinct states; map them to a value such as `unknown` or `other` according to business conventions.

## 11. Meters and MeterProvider Can Be Shared Across Threads

In server applications, many requests may update the same meter concurrently. Standard Micrometer meters and registries are designed for multithreaded usage. Therefore, you can store meters/providers in `final` fields of a singleton bean and call them from multiple threads.

Do not create a separate meter per thread merely to avoid contention unless there is a specific requirement to measure per-thread metrics. Doing so typically creates extra series and fragments metrics. If you need to separate by worker pool, use an `executor` tag with a bounded set of pool names.

For `MeterProvider`, keep a single shared provider and call `withTag(s)` whenever you need a meter. A provider is not a place to store per-request business state; it is simply a way to create/retrieve meters from shared configuration. A provider can be safely shared across threads because standard Micrometer meters and registries support concurrent updates; per-request business data must still live in local variables or an appropriate context.

## 12. Testing Meter and MeterProvider Reuse

You can use `SimpleMeterRegistry` to verify that meters are updated accurately and that valid tags create the expected meter groups:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Meter.MeterProvider;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MeterProviderTest {
    @Test
    void reusesTemplateForBoundedStatusValues() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        MeterProvider<Counter> provider = Counter.builder("jobs.completed")
            .tag("job.type", "invoice")
            .withRegistry(registry);

        provider.withTag("status", "success").increment();
        provider.withTag("status", "success").increment();
        provider.withTag("status", "failure").increment();

        assertEquals(2.0, registry.get("jobs.completed")
            .tag("job.type", "invoice")
            .tag("status", "success")
            .counter().count(), 0.0);

        assertEquals(1.0, registry.get("jobs.completed")
            .tag("job.type", "invoice")
            .tag("status", "failure")
            .counter().count(), 0.0);
    }
}
```

The test verifies that two writes with the `success` tag update the same counter while `failure` gets its own meter. If you need to assert meter count, inspect `registry.getMeters()` after recording each valid value group. Avoid writing tests that depend on internal hash map implementations inside the registry.

## 13. Measuring Before and After Optimization

The goal of caching meters/providers is to reduce allocations and repeated work on hot paths, not to change metric semantics. When evaluating:

- Keep meter names, tags, and recording counts identical between the two versions.
- Compare allocation rates, the number of `Meter.Builder`/tag objects created, and CPU usage.
- Use a workload whose call frequency and tag distribution resemble production.
- Observe GC pauses and throughput over sufficiently long runs.
- Verify that meter/time series counts do not grow unexpectedly.

Microbenchmarks should avoid mixing registry initialization and warm-up time into recording measurements. In real systems, a profiler or allocation recording reveals whether builders/tags are actually a significant source of allocations.

Do not aim to eliminate every allocation. Micrometer and the registry may still allocate objects the first time a new tag identity is registered. The objective is to avoid repeatedly creating builders on every operation and to keep the number of meter combinations within controlled bounds.

## 14. Common Pitfalls

| Symptom | Causes to Check |
| --- | --- |
| New builder allocated per request | Builder is created inside a hot-path method instead of constructor/bean initialization |
| Registry has few meters yet allocations remain high | Re-registering the same identity returns the old meter, but temporary builders and tags are still allocated repeatedly |
| Meter count grows continuously | Tags contain unique values like IDs, URLs, or user-supplied data |
| `MeterProvider` does not reduce series count | Provider avoids builder allocations; it does not merge meters across distinct tags |
| Data is not broken down by status | Status was not passed to `withTag()` or code always uses a single fixed meter |
| `withRegistry()` does not compile | Micrometer version older than 1.12.0 or meter type does not support `MeterProvider` |
| `Timer` records wrong status | Target timer was not chosen based on final outcome or sample was not stopped exactly once |
| Using a map cache increases memory | Map stores unbounded tag values and holds extra references to meters |

When investigating, check the Micrometer version, where builders are created, actual names/tags, meter count in the registry, and allocation profiles. Do not confuse the registry reusing meters for the same identity with a builder creating no temporary objects.

## 15. Practical Guidelines

For fixed tags, create meters in the constructor or during initialization and store them in `final` fields. For varying tags with a finite value set, create a `MeterProvider` once via `withRegistry(registry)` and retrieve meters with `withTag()` or `withTags()`. If you only need simple lookups off the hot path, the direct registry API is usually fast enough.

`MeterProvider` has been available since Micrometer 1.12.0 and supports `Counter`, `Timer`, `LongTaskTimer`, and `DistributionSummary`. It avoids repeated builder creation but does not eliminate identity lookups and does not solve high cardinality. Normalize tags, bound value sets, safely share meters/providers across threads, and measure with a profiler before optimizing further.

## References

- [Micrometer: Meter Provider](https://docs.micrometer.io/micrometer/reference/concepts/meter-provider.html)
- [Micrometer: Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html)
- [Micrometer API: Meter.MeterProvider](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/Meter.MeterProvider.html)
