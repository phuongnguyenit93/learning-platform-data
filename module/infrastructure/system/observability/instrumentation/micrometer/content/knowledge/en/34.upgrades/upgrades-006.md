# Evaluating New APIs Such as MeterProvider or MeterConvention Against Actual Versions

When upgrading Micrometer, seeing a new API name in the current documentation does not mean it exists in the version your project uses. You must determine the exact resolved version of `micrometer-core`, the Spring Boot/BOM version managing dependencies, and the version of the registry implementation. Only then can you evaluate whether the API is available, what problem it solves, and how it affects the metric schema.

Two notable APIs are `Meter.MeterProvider` and `MeterConvention`. `MeterProvider` lets you reuse a shared meter configuration while attaching dynamic tags per outcome. `MeterConvention` describes the canonical name and tags of a meter belonging to a specific instrumentation. They solve different problems and do not replace `MeterFilter`, `NamingConvention`, or `ObservationConvention`.

According to the current Micrometer documentation referenced for this lesson, `Meter.MeterProvider` has existed since Micrometer 1.12.0; `MeterConvention` and `SimpleMeterConvention` since 1.16.0; and the new builders for customizing conventions on certain JVM binders since 1.18.0. Therefore, when reading examples from newer documentation, verify API availability milestones rather than copying snippets directly into a project running an older version.

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module. This module teaches how to use Micrometer to instrument Java applications with counters, gauges, timers, distribution summaries, and controlled labels; integrate with Spring Boot; export metrics to monitoring systems; control cardinality; test instrumentation; and interpret operational measurements.

## Learning Objectives

After this lesson, you will be able to:

- Identify the actual Micrometer version resolved by Gradle or Maven.
- Distinguish APIs introduced in 1.12.0, 1.16.0, and 1.18.0.
- Use `Meter.MeterProvider` to reuse builders with dynamic tags.
- Use `MeterConvention` to standardize names and tags for an instrumentation type.
- Identify which JVM binders provide convention-customization builders.
- Distinguish Micrometer's `MeterProvider` from OpenTelemetry's `MeterProvider`.
- Distinguish `MeterConvention`, `NamingConvention`, `MeterFilter`, and `ObservationConvention`.
- Evaluate cardinality, metric schemas, and dashboard compatibility when changing conventions.
- Write tests verifying meter IDs, tags, and values after adopting the new APIs.

## 1. Why Must APIs Be Evaluated Against Actual Versions?

Current Micrometer documentation generally displays examples from the latest release. An API may have been introduced after your project locked its dependency versions, or an older constructor may have been deprecated in newer releases while still remaining active in your application.

Three versions must be distinguished:

1. Your application's Spring Boot version.
2. The Micrometer version resolved by the Spring Boot BOM or dependency management.
3. The versions of registry implementations and related Micrometer modules.

Spring Boot normally manages a compatible set of Micrometer versions. Bumping only `micrometer-core` while leaving registries or `micrometer-observation` on another version can trigger compile errors, `NoSuchMethodError`, or inconsistent behavior.

### Key API Milestones

| API | Since | Purpose |
| --- | --- | --- |
| Meter.MeterProvider | Micrometer 1.12.0 | Create meters from a shared builder template, adding tags as needed |
| MeterConvention | Micrometer 1.16.0 | Describe canonical name and tags of a specific meter |
| SimpleMeterConvention | Micrometer 1.16.0 | Simple implementation of MeterConvention |
| JVM binder convention interfaces | Micrometer 1.16.0 | Provide conventions for meters in JVM binders |
| Convention-customization builders on certain JVM binders | Micrometer 1.18.0 | Configure individual conventions via a builder API |
| `openTelemetryConventions()` on supported binders | Micrometer 1.18.0 | Select the OpenTelemetry convention set supported by the binder |

The milestones in this table indicate when the corresponding Micrometer API appeared, not Spring Boot milestones. Spring Boot requires compatible dependency management for your application to use that version.

### Checking the Resolved Dependency Version

With Gradle:

~~~bash
./gradlew dependencyInsight --dependency micrometer-core --configuration runtimeClasspath
~~~

To check the API on the compile classpath:

~~~bash
./gradlew dependencyInsight --dependency micrometer-core --configuration compileClasspath
~~~

With Maven:

~~~bash
mvn dependency:tree -Dincludes=io.micrometer:micrometer-core
~~~

If the project uses the Spring Boot BOM, verify the active dependency management and avoid overriding a single Micrometer module to another version. Modules such as `micrometer-core`, `micrometer-observation`, registries, and tracing bridges should stay aligned via the Boot BOM or an appropriate Micrometer BOM.

Do not rely on a version written in one build file snippet if dependencies can be overridden by constraints, platforms, dependency management, or plugins. Dependency insight/tree output shows which version is actually resolved.

## 2. Meter.MeterProvider Solves Meter Creation with Dynamic Tags

A common scenario is recording a Timer for a task where the `outcome` tag is known only after execution completes.

Direct approach:

~~~java
Timer.Sample sample = Timer.start(registry);

Result result = job.execute();

Timer timer = Timer.builder("job.execution")
        .tag("job.name", "reconcile")
        .tag("outcome", result.outcome())
        .register(registry);

sample.stop(timer);
~~~

This works, but every execution constructs a new `Timer.Builder` and repeats the static configuration. When there are many meters or workflows, shared configuration becomes verbose and hard to keep consistent.

`MeterProvider` allows defining a template once:

~~~java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class JobMetrics {

    private final Meter.MeterProvider<Timer> timerProvider;
    private final MeterRegistry registry;

    public JobMetrics(MeterRegistry registry) {
        this.registry = registry;

        this.timerProvider = Timer.builder("job.execution")
                .description("Job execution duration")
                .tag("job.name", "reconcile")
                .withRegistry(registry);
    }

    public void execute(Job job) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            job.execute();
        } catch (RuntimeException | Error error) {
            outcome = "failure";
            throw error;
        } finally {
            sample.stop(timerProvider.withTag("outcome", outcome));
        }
    }
}
~~~

Fixed attributes are defined on the builder: meter name, description, and `job.name` tag. Per-execution tags are added via `withTag()` when retrieving the Timer from the provider.

### How It Works

1. `Timer.builder()` defines the template.
2. `withRegistry(registry)` creates a `MeterProvider` bound to that registry.
3. `withTag()` or `withTags()` appends dynamic tags.
4. The provider registers or retrieves the meter matching the name and tag combination.
5. `Timer.Sample.stop(timer)` records the duration into the selected Timer.

Builder tags are combined with tags passed to the provider. Avoid reusing the same tag key in both places with different values, as it obscures conventions and can cause conflicts when building `Meter.Id`.

### Meters Supporting MeterProvider

Per the current API, `MeterProvider` is supported for:

- `Counter`
- `Timer`
- `LongTaskTimer`
- `DistributionSummary`

Not every `Meter` has `withRegistry()` returning a `MeterProvider`. For instance, `Gauge` does not use this builder pattern for dynamic-tag meter creation.

### Using MeterProvider for Counter

~~~java
Meter.MeterProvider<Counter> jobCounter =
        Counter.builder("job.executions")
                .description("Number of job executions")
                .tag("job.name", "reconcile")
                .withRegistry(registry);

// Record outcomes using tags with a finite value set.
jobCounter.withTag("outcome", "success").increment();
jobCounter.withTag("outcome", "failure").increment();
~~~

`MeterProvider` is helpful when a meter has multiple fixed attributes and only one or two tags vary at recording time. It eliminates repetitive builders and centralizes common configuration.

## 3. When Is MeterProvider Actually Useful?

Not every meter needs `MeterProvider`. If you only create a Counter with static tags, `registry.counter()` is usually more concise:

~~~java
Counter counter = registry.counter(
        "checkout.completed",
        "channel", "web"
);
~~~

Consider `MeterProvider` when:

- Multiple recording sites for the same meter share name, description, unit, and most tags.
- One or two tags are known only after processing finishes.
- You want to centralize static configuration in a constructor or configuration component.
- Existing code repeatedly allocates builders on a hot path and you want less boilerplate.
- You need to guarantee multiple recording branches adhere to one meter schema.

Do not adopt `MeterProvider` simply because it is newer. For a simple meter, it can lengthen code with no added benefit.

### Evaluating Builder Allocation Cost

Micrometer documentation notes that one reason to use `MeterProvider` is to avoid creating a new `Timer.Builder` on every execution. This reduces builder object allocations and makes code less repetitive. However, you should not assume it automatically yields major performance gains.

If a recording path sees very high throughput, benchmark with a realistic workload. Actual cost also depends on the registry, tag count, meter cache, backend, and contention when registering new meters.

`MeterProvider` does not make creating millions of tag combinations cheap. Each distinct combination of name and tags can still allocate a new `Meter.Id` and a new time series.

## 4. Controlling Cardinality When Adding Dynamic Tags

`MeterProvider` makes dynamic tags easier to pass, but it does not control cardinality on its own. Every distinct tag value can create a distinct meter.

Safe example:

~~~java
jobCounter.withTag("outcome", "success").increment();
jobCounter.withTag("outcome", "failure").increment();
~~~

The two `outcome` values form a finite set.

Risky example:

~~~java
jobCounter.withTag("order.id", orderId).increment();
jobCounter.withTag("request.id", requestId).increment();
~~~

Order IDs and request IDs are typically nearly unique. Using them as metric tags can cause time series counts to grow alongside request or order volume.

Use bounded value groups:

| Tag | Appropriate values | Avoid |
| --- | --- | --- |
| outcome | success, failure, timeout | Exception messages |
| region | ap-southeast-1, eu-west-1 | Free-form user-supplied regions |
| channel | web, mobile, partner | Full URLs or user agents |
| job.name | reconcile, cleanup, export | Unique job ID per run |
| status | accepted, rejected, retry | Request IDs, trace IDs |

If per-request or per-job identifiers are needed, use log or trace attributes per appropriate data policies. Metrics should retain dimensions with predictable value counts.

## 5. MeterConvention Describes a Meter's Naming and Tag Rules

`MeterConvention` is an abstraction for direct instrumentation via the Metrics API. It describes:

- The canonical name of the meter.
- The tags belonging to that meter.
- How to derive tags from an instrumentation context, if applicable.

The interface takes a generic context type:

~~~java
import io.micrometer.core.instrument.Tags;

public interface MeterConvention<C> {
    String getName();

    default Tags getTags(C context) {
        return Tags.empty();
    }
}
~~~

`SimpleMeterConvention` is the basic implementation, supporting a name with static tags or a function extracting tags from the context.

Example convention for `MemoryPoolMXBean` memory usage:

~~~java
import java.lang.management.MemoryPoolMXBean;

import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.binder.MeterConvention;
import io.micrometer.core.instrument.binder.SimpleMeterConvention;

MeterConvention<MemoryPoolMXBean> memoryUsedConvention =
        new SimpleMeterConvention<>(
                "runtime.jvm.memory.used",
                pool -> Tags.of("pool", pool.getName())
        );
~~~

When the binder creates the Gauge, it obtains the name and tags from the convention:

~~~java
Gauge.builder(
        memoryUsedConvention.getName(),
        memoryPool,
        pool -> pool.getUsage().getUsed()
)
.tags(memoryUsedConvention.getTags(memoryPool))
.description("Amount of memory currently used in pool")
.baseUnit("bytes")
.register(registry);
~~~

This separates data-collection logic from naming and tagging policy. You can swap conventions to change the schema without rewriting how values are read from `MemoryPoolMXBean`.

### MeterConvention Does Not Register Meters Automatically

`MeterConvention` only describes the name and tags. The binder or instrumentation must read the convention and apply it when building the meter.

It is not a global registry configuration. When you want a broad policy applied across all meters in a registry, `MeterFilter` is typically more appropriate.

## 6. Creating a Custom Convention for a Custom MeterBinder

Suppose an application has several queues and wants uniform names and tags for queue depth. You can define a dedicated convention:

~~~java
import java.util.concurrent.BlockingQueue;

import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.binder.MeterConvention;
import io.micrometer.core.instrument.binder.SimpleMeterConvention;

final class QueueMetricContext {

    private final String queueName;
    private final BlockingQueue<?> queue;

    QueueMetricContext(String queueName, BlockingQueue<?> queue) {
        this.queueName = queueName;
        this.queue = queue;
    }

    String queueName() {
        return queueName;
    }

    BlockingQueue<?> queue() {
        return queue;
    }
}

MeterConvention<QueueMetricContext> queueDepthConvention =
        new SimpleMeterConvention<>(
                "worker.queue.depth",
                context -> Tags.of("queue", context.queueName())
        );
~~~

The binder uses the convention when registering the Gauge:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;

public final class QueueDepthBinder implements MeterBinder {

    private final QueueMetricContext context;
    private final MeterConvention<QueueMetricContext> convention;

    public QueueDepthBinder(
            QueueMetricContext context,
            MeterConvention<QueueMetricContext> convention
    ) {
        this.context = context;
        this.convention = convention;
    }

    @Override
    public void bindTo(MeterRegistry registry) {
        Gauge.builder(
                convention.getName(),
                context.queue(),
                queue -> queue.size()
        )
        .tags(convention.getTags(context))
        .description("Number of tasks waiting in the queue")
        .register(registry);
    }
}
~~~

In larger designs, the convention can be injected or built from configuration. The key point is that every meter created by the binder follows the same naming and tagging rules.

Queue names must come from a controlled set. If queue names are dynamically created per tenant or request, a convention can still cause high cardinality.

## 7. MeterConvention in Built-In JVM Binders

Micrometer provides conventions for several JVM metrics. Related binders include:

- `ClassLoaderMetrics`
- `JvmMemoryMetrics`
- `JvmThreadMetrics`
- `ProcessorMetrics`

In newer versions, these binders offer builders allowing customization of individual conventions or selection of OpenTelemetry semantic conventions.

Example configuring a custom name and tag for JVM memory used:

~~~java
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.binder.jvm.JvmMemoryMetrics;
import io.micrometer.core.instrument.binder.jvm.convention.JvmMemoryUsedMeterConvention;

JvmMemoryMetrics memoryMetrics = JvmMemoryMetrics.builder()
        .memoryUsedConvention(
                JvmMemoryUsedMeterConvention.of(
                        "runtime.jvm.memory.used",
                        pool -> Tags.of("pool", pool.getName())
                )
        )
        .build();

memoryMetrics.bindTo(registry);
~~~

The builder lets you override the convention for one specific meter in the binder while the remaining meters continue using defaults.

### Migrating from Legacy Convention Constructors to Builders

In Micrometer 1.16.x, some JVM binders allowed passing a conventions object to a constructor. Example with the memory binder:

~~~java
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.binder.jvm.JvmMemoryMetrics;
import io.micrometer.core.instrument.binder.jvm.convention.micrometer.MicrometerJvmMemoryMeterConventions;

new JvmMemoryMetrics(
        Tags.empty(),
        new MicrometerJvmMemoryMeterConventions()
).bindTo(registry);
~~~

Constructors accepting `JvmMemoryMeterConventions` were marked deprecated in Micrometer 1.18.0, guiding users toward the builder to configure individual meters:

~~~java
JvmMemoryMetrics.builder()
        .openTelemetryConventions()
        .build()
        .bindTo(registry);
~~~

When upgrading, do not mechanically swap the constructor for the builder. Migrate each active convention to its corresponding builder method—such as `memoryUsedConvention()`, `memoryCommittedConvention()`, or `memoryMaxConvention()`—and verify that output names and tags do not change unintentionally.

### Selecting OpenTelemetry Semantic Conventions

Supported binders provide the convenience method `openTelemetryConventions()` on their builder. Use the static `builder()` method to create the builder:

~~~java
JvmMemoryMetrics.builder()
        .openTelemetryConventions()
        .build()
        .bindTo(registry);
~~~

The same pattern applies to `ClassLoaderMetrics`, `JvmThreadMetrics`, and `ProcessorMetrics` when your Micrometer version provides the corresponding builders.

Convenience methods may introduce new conventions in minor releases as related OpenTelemetry semantic conventions become stable and supported by Micrometer. If you require strict schema stability across upgrades, configure each individual convention explicitly instead of relying on an expanding preset.

### Avoid Registering Binders Twice

Spring Boot may already auto-register JVM binders. If you manually create and bind a customized binder, check auto-configuration settings to avoid creating duplicate meters or emitting a parallel set of names/tags.

If you need to customize conventions on a binder managed by the application, configure the actual bean/binder being used. Do not add a second binder without checking existing meters.

## 8. Distinguishing MeterConvention, NamingConvention, MeterFilter, and ObservationConvention

These APIs can all affect names or tags, yet they operate at different layers.

| API | Scope | Primary responsibility | When to use |
| --- | --- | --- | --- |
| MeterConvention | One meter type in instrumentation/binder | Defines canonical name and tags | Customizing the schema of a specific binder |
| NamingConvention | Registry/backend | Translates names and tag keys to backend format | Prometheus, Graphite, or backends with specific naming rules |
| MeterFilter | MeterRegistry | Accept, deny, map, or configure meters | Registry-wide policies |
| ObservationConvention | Observation | Standardizes operation name, contextual name, and key-values | Instrumenting requests or operation lifecycles via Observation |

### MeterConvention vs. NamingConvention

`MeterConvention` defines a meter's canonical name prior to registration. `NamingConvention` converts canonical names and tag keys into backend syntax.

For example, a meter with canonical name `runtime.jvm.memory.used` may be converted by Prometheus's naming convention to `runtime_jvm_memory_used` or the form required by exporter rules.

Do not use `MeterConvention` as a substitute for `NamingConvention`. One convention can serve multiple registries, whereas each registry may require a distinct backend representation.

### MeterConvention vs. MeterFilter

`MeterFilter` runs on the registry at registration time. It can rename or modify tags across meters broadly. `MeterConvention` places naming rules close to the binder or instrumentation creating that meter.

Use `MeterConvention` when changes apply only to a specific meter type. Use `MeterFilter` when a policy applies broadly to the registry—for example, denying meters by prefix or applying common transformations.

### MeterConvention vs. ObservationConvention

When measuring an operation with duration and lifecycle—such as an HTTP request, database call, or checkout—the `Observation` API is usually a better fit. `ObservationConvention` standardizes Observation names and key-values.

`MeterConvention` targets direct instrumentation using the Metrics API such as `Gauge`, `FunctionCounter`, or resource meters. Do not use `MeterConvention` to replace `ObservationConvention` for request lifecycles.

## 9. Distinguishing Micrometer's Meter.MeterProvider from OpenTelemetry's MeterProvider

The name `MeterProvider` also appears in the OpenTelemetry API. These two types are not the same.

Micrometer:

~~~java
Meter.MeterProvider<Timer> timerProvider =
        Timer.builder("job.execution")
                .tag("job.name", "reconcile")
                .withRegistry(registry);
~~~

OpenTelemetry has its own API to obtain a `MeterProvider` or `Meter` from an `OpenTelemetry` instance and then build instruments like `Counter`, `Histogram`, or `ObservableGauge`. Its package and lifecycle differ from Micrometer.

When importing, specify the Micrometer type explicitly:

~~~java
import io.micrometer.core.instrument.Meter;
~~~

Do not confuse it with:

~~~java
import io.opentelemetry.api.metrics.MeterProvider;
~~~

Do not mix both APIs in the same example if your goal is simply creating meters with Micrometer. If the application is migrating from Micrometer Metrics to OpenTelemetry Metrics, evaluate bridges, instrument semantics, naming, temporality, and exporters separately.

## 10. Assess Metric Schema Impact When Changing Conventions

Names and tags are part of `Meter.Id`. Changing a convention can alter the name-and-tag combination, creating a new time series.

Before:

~~~text
jvm.memory.used{area=heap,id=G1 Old Gen}
~~~

After changing convention:

~~~text
runtime.jvm.memory.used{pool=G1 Old Gen}
~~~

Even though both measure the same quantity, the backend treats them as two distinct series. Dashboards, alerts, recording rules, and SLO queries built on the old names/tags will not update automatically.

Before changing a convention, determine:

- Old and new canonical names.
- Old and new tag keys.
- Whether tag value semantics change.
- Whether units and meter types remain unchanged.
- Whether backend naming conventions transform the names differently.
- Which dashboards, alerts, and recording rules reference the existing series.
- Whether a transition window is needed to update queries.

Do not change metric names or tags merely for cosmetic uniformity without a clear benefit. The metric schema is the interface between the application and the monitoring system.

### Controlled Migration Plan

1. Inventory affected meters and the queries using them.
2. Finalize the target convention and verify cardinality.
3. Write tests for the new `Meter.Id` and actual exposition.
4. Update dashboards, alerts, and recording rules.
5. Roll out by environment and inspect the new series.
6. Confirm consumers have switched to the new schema.
7. Retire the old schema according to plan if running a parallel window.

If historical continuity is required, either keep the old schema or migrate at the query/backend layer. Emitting two meters concurrently should only be done with a clear end date because it increases series counts and ingestion costs.

## 11. Testing MeterProvider

You can use `SimpleMeterRegistry` to verify that a provider creates meters with fixed and dynamic tags:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MeterProviderTest {

    @Test
    void createsMetersFromCommonTemplateAndDynamicTags() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            Meter.MeterProvider<Counter> provider =
                    Counter.builder("job.executions")
                            .tag("job.name", "reconcile")
                            .withRegistry(registry);

            provider.withTag("outcome", "success").increment();
            provider.withTag("outcome", "failure").increment();
            provider.withTag("outcome", "success").increment();

            assertThat(registry.get("job.executions")
                    .tag("job.name", "reconcile")
                    .tag("outcome", "success")
                    .counter()
                    .count())
                    .isEqualTo(2.0);

            assertThat(registry.get("job.executions")
                    .tag("job.name", "reconcile")
                    .tag("outcome", "failure")
                    .counter()
                    .count())
                    .isEqualTo(1.0);
        }
    }
}
~~~

The test confirms that the provider retains the static `job.name` tag and creates two meters by `outcome`. You should also assert the total number of registered meters if you want to catch accidental creation of excessive tag combinations.

## 12. Testing MeterConvention

You can test a convention in isolation before using it in a binder:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Tag;
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.binder.MeterConvention;
import io.micrometer.core.instrument.binder.SimpleMeterConvention;
import org.junit.jupiter.api.Test;

class MeterConventionTest {

    @Test
    void definesCanonicalNameAndContextTags() {
        MeterConvention<String> convention =
                new SimpleMeterConvention<>(
                        "runtime.jvm.memory.used",
                        poolName -> Tags.of("pool", poolName)
                );

        assertThat(convention.getName())
                .isEqualTo("runtime.jvm.memory.used");
        assertThat(convention.getTags("test-pool"))
                .containsExactly(Tag.of("pool", "test-pool"));
    }
}
~~~

The test uses a small context to verify both the canonical name and tags derived from the context. When testing a binder, inspect `Meter.Id` after binding:

~~~java
Meter meter = registry.find("runtime.jvm.memory.used")
        .tag("pool", "test-pool")
        .gauge();
~~~

This snippet illustrates querying a meter by convention. In real tests, provide a valid Gauge source and keep a strong reference to that source.

### Testing Exposition

Canonical names in `Meter.Id` may differ from exported names. Therefore, in addition to convention unit tests, include integration tests for the target registry:

- Verify canonical meter names and tag sets.
- Verify `NamingConvention` performs the expected conversion.
- Verify units and suffixes match expectations.
- Verify backend exposition introduces no unexpected tags.
- Verify histogram or percentile configuration is preserved if the meter tracks distribution statistics.

## 13. Diagnosing Missing or Non-Working APIs

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `withRegistry()` not found | `micrometer-core` older than 1.12 or builder does not support providers | Check version and meter type |
| `MeterConvention` not found | `micrometer-core` older than 1.16 | Check resolved dependencies |
| `SimpleMeterConvention` not found | `micrometer-core` older than 1.16 or wrong package import | Use the correct binder package |
| `JvmMemoryMetrics.builder()` missing | Binder version lacks the builder API | Check the 1.18 milestone and use a supported API |
| `openTelemetryConventions()` missing | Binder or version does not provide the preset | Configure individual conventions or keep defaults |
| Compiles but throws `NoSuchMethodError` at runtime | Micrometer module version mismatch | Align versions via Spring Boot/Micrometer BOM |
| Meter exists but name differs from convention | Binder did not use convention or `NamingConvention` transformed it | Inspect `Meter.Id` and exposition |
| Two sets of JVM metrics appear | Both default binder and custom binder registered | Check auto-configuration and beans |
| Series count spikes after migration | Dynamic tags or convention adds extra dimensions | Bound tag values and review schema |
| Dashboards lose data after rename | Queries still use old names/tags | Update dashboards and alerts per plan |

## 14. Process for Evaluating New APIs During Upgrades

When spotting a new API in documentation or release notes, follow these steps in order:

1. Identify the real problem: reducing builder repetition, standardizing names/tags, or changing Observations.
2. Look up the API in the Javadoc of the exact resolved version.
3. Verify the `@since` milestone and any deprecation status.
4. Check whether the API belongs to `micrometer-core`, `micrometer-observation`, or another module.
5. Check whether the registry implementation and Spring Boot BOM are compatible.
6. Build a small proof-of-concept compiling against the project's actual dependencies.
7. Write tests for `Meter.Id`, tags, and exposition.
8. Evaluate cardinality and meter creation overhead.
9. Check impacted dashboards, alerts, SLOs, and recording rules.
10. Only then decide whether to switch production instrumentation to the new API.

### Gradle and Maven During Upgrades

Never bump a single Micrometer module when a BOM manages the full version set. To evaluate a new API, upgrade the platform/BOM compatibly and inspect the dependency tree before editing code.

Gradle can use `dependencyInsight` to show why a version was selected. Maven can use `dependency:tree` to identify resolved versions and which dependencies pull them in.

If an API is not yet available in the current version, there are three options:

- Keep the existing implementation if it still fits.
- Upgrade the platform version under a compatibility plan.
- Write a temporary internal abstraction if code must remain shared across versions.

Do not use reflection to paper over API differences when proper compile-time dependencies solve the problem cleanly.

## 15. API Selection Decision Table

| Need | API to consider | Reason |
| --- | --- | --- |
| Create a Timer with fixed tags and one dynamic `outcome` tag | `MeterProvider` | Retains a shared builder, adds tag on completion |
| Create Counters across a finite set of states | `MeterProvider` | Reuses a template and reduces boilerplate |
| Change meter name/tags in a specific binder | `MeterConvention` | Rules live close to the meter-creating instrumentation |
| Standardize names/tags across many meters in a registry | `MeterFilter` | Registry-level policy |
| Convert canonical names to Prometheus format | `NamingConvention` | Backend-specific formatting rules |
| Measure an HTTP request or business operation | `Observation` and `ObservationConvention` | Manages lifecycle, metrics, and tracing together |
| Switch JVM metrics to OpenTelemetry semantic conventions | JVM binder convention builder (if supported by version) | Selects supported convention schemas |

## 16. Pre-Adoption Checklist for New APIs

Before merging `MeterProvider` or `MeterConvention` changes, confirm:

1. Was the actual `micrometer-core` version verified using dependency insight/tree?
2. Which version introduced the API, and does the project meet it?
3. Are the Spring Boot BOM and registry implementation compatible?
4. Does `MeterProvider` genuinely reduce builder repetition in this case?
5. Do dynamic tags have a finite value set?
6. Is `MeterConvention` applied to the intended binder or instrumentation?
7. Does the backend's `NamingConvention` transform names/tags unexpectedly?
8. Are any `MeterFilter` instances or common tags modifying the same meters?
9. Are both default and custom binders accidentally registered?
10. Does the new metric schema affect dashboards, alerts, or SLOs?
11. Do tests verify both `Meter.Id` and exposition?
12. Is there a migration plan if names or tags change?

## Conclusion

`Meter.MeterProvider` and `MeterConvention` address two different needs. `MeterProvider` reuses a builder as a template and attaches dynamic tags when creating `Counter`, `Timer`, `LongTaskTimer`, or `DistributionSummary` meters. `MeterConvention` defines the canonical name and tags of a meter for a specific instrumentation; it is useful when customizing a `MeterBinder` without applying a broad `MeterFilter` across the entire registry.

Verify actual versions before adopting them: `MeterProvider` arrived in 1.12.0, `MeterConvention` in 1.16.0, and convention builders on certain JVM binders in 1.18.0. Distinguish them from `NamingConvention`, `MeterFilter`, `ObservationConvention`, and OpenTelemetry's `MeterProvider`. Finally, check cardinality and the metric schema because changing names or tags creates new time series and can break dashboards, alerts, or SLO queries.

## References

- [Micrometer Meter Provider](https://docs.micrometer.io/micrometer/reference/concepts/meter-provider.html) — template builders, `withRegistry()`, `withTag()`, and `withTags()`.
- [Meter.MeterProvider Javadoc](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/Meter.MeterProvider.html) — API and `@since` 1.12.0 milestone.
- [Micrometer Meter Convention](https://docs.micrometer.io/micrometer/reference/concepts/meter-convention.html) — purpose and usage of `MeterConvention`.
- [MeterConvention Javadoc](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/binder/MeterConvention.html) — canonical name, context tags, and `@since` 1.16.0 milestone.
- [Micrometer JVM Metrics](https://docs.micrometer.io/micrometer/reference/reference/jvm.html) — builder conventions, OpenTelemetry semantic conventions, and JVM binders.
- [Micrometer Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html) — registry accept, deny, map, and configure policies.
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html) — Observation lifecycle and `ObservationConvention`.
