# Duplicate registration, mismatched meter type, or inconsistent tag key sets

## Objectives

Micrometer allows multiple components in an application to share a single MeterRegistry. This is convenient when controllers, services, binders, and libraries all want to record metrics. However, if components name meters or tags without following a shared convention, the registry may return an existing meter, reject a new meter, or the exporter may fail to output data as expected.

Three situations must be distinguished:

- The same meter name and the same tag values are registered multiple times.
- The same meter identity is used, but one place creates a Counter while another creates a Timer or Gauge.
- The same metric name is used, but meters use different sets of tag keys.

The first two situations involve identity and meter type in MeterRegistry. The third situation also depends on the backend registry and exporter version. Prometheus in particular strongly recommends a consistent metric schema; some older Micrometer Prometheus versions even enforced tag key set restrictions at registration time.

After this lesson, you can:

- Distinguish intentional repeated registration from repeated registration caused by a design error.
- Handle conflicts when the same identity is used for multiple meter types.
- Standardize the tag key set across all series of the same metric name.
- Choose fallback values for optional tags while preserving exact semantics.
- Use MeterFilter without accidentally merging or dropping series.
- Enable meter registration failure notifications and inspect actual exported data.

## How is meter identity formed?

A meter has a name and tags describing dimensions. Example:

~~~text
http.server.requests{
  method="GET",
  route="/orders/{orderId}",
  outcome="SUCCESS"
}
~~~

Within a registry, the name together with tag key/value pairs identifies the meter to look up or create. MeterFilter can transform Meter.Id before the registry stores the meter, so the final identity also depends on configured filters.

Description and base unit fields help describe the meter or convert units on export; they are not a way to create an independent meter with the same name/tags. If the same identity is registered again, the registry reuses the existing meter. Changing the description or histogram configuration in a later registration does not update the old meter.

| Case | Typical outcome |
|---|---|
| Same name, same tag keys and values, same meter type | Reuses the already-registered meter |
| Same name and tags, but different meter type | MeterRegistry throws IllegalArgumentException |
| Same name and tag keys, but different tag values | Creates distinct meters/series |
| Same name, but different tag key sets | Depends on registry; Prometheus recommends a consistent key schema |
| MeterFilter transforms two different IDs into the same ID | Registrations may converge onto the same meter |

Different tag values are the standard way to create series for the same metric. Tag keys need a stable schema so series can be queried and exported consistently.

## Situation 1: registering the same meter multiple times

### Same Counter or Timer registered repeatedly

Registering the same name, tags, and type multiple times does not create multiple independent meters. The registry returns the existing meter:

~~~java
Counter first = registry.counter(
        "business.orders.created",
        "channel", "web"
);

Counter second = registry.counter(
        "business.orders.created",
        "channel", "web"
);

first.increment();
second.increment();
~~~

Both variables reference the same meter. After two increments, the series count is 2. This can be the desired behavior when multiple components record the same event into the same metric.

However, repeated registration can hide inconsistent configuration. For example, the first component creates a Timer without histograms enabled; a later component registers the same name/tags with percentile histograms enabled. The later registration does not create a new Timer to replace the previous configuration. Configure the meter in one authoritative place and reuse that meter across other components.

### Repeated Gauge registration requires closer attention

A Gauge typically observes an object via a weak reference. When the same name/tags are registered again with a different object, the registry keeps the first gauge and ignores the later registration; some meter types such as Gauge, FunctionCounter, and FunctionTimer also log a double registration warning.

Error-prone example:

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

import java.util.concurrent.atomic.AtomicInteger;

void registerQueueGauge(MeterRegistry registry) {
    AtomicInteger queueSize = new AtomicInteger();

    Gauge.builder("worker.queue.size", queueSize, AtomicInteger::get)
            .tag("queue", "email")
            .register(registry);
}
~~~

Once the method finishes, no strong reference holds `queueSize`. Because Gauge holds a weak reference, the object may be garbage collected and the gauge value may stop being useful.

Keep the state object in a bean or field with a long lifecycle:

~~~java
public final class EmailQueueMetrics {
    private final AtomicInteger queueSize = new AtomicInteger();

    public EmailQueueMetrics(MeterRegistry registry) {
        Gauge.builder("worker.queue.size", queueSize, AtomicInteger::get)
                .tag("queue", "email")
                .register(registry);
    }

    public void updateSize(int size) {
        queueSize.set(size);
    }
}
~~~

Register a gauge only once for a state object with a clear lifecycle. Other places update the state object rather than creating a new gauge with the same identity.

### How to handle repeated registration

1. Determine whether sharing the meter across multiple components is intentional.
2. If the same event should be accumulated, inject the created meter or use the same name/tags/type.
3. If a different quantity is needed, give it a distinct metric name.
4. Centralize description, base unit, and distribution configuration in one place.
5. For Gauges, keep the state object in a field with a sufficiently long lifecycle.
6. Check startup logs for double registration warnings.

Do not try to force a new meter by adding fake tags just to silence a warning. Doing so creates extra series and alters metric meaning.

## Situation 2: same identity, different meter type

### Why does a conflict occur?

Suppose one component creates a Counter:

~~~java
registry.counter(
        "worker.job.execution",
        "queue", "email"
).increment();
~~~

Another component creates a Timer with the same name and tags:

~~~java
registry.timer(
        "worker.job.execution",
        "queue", "email"
).record(Duration.ofMillis(120));
~~~

This is the same identity with two different meter types. MeterRegistry cannot return a Counter when the caller requests a Timer. Micrometer throws `IllegalArgumentException` with a message similar to:

~~~text
There is already a registered meter of a different type
(CumulativeCounter vs. CumulativeTimer) with the same name
~~~

Exact class names depend on the registry implementation. Read the full exception to identify the previously registered meter and the requested meter type.

### Naming after the measured quantity

A Counter counts events. A Timer measures duration and also provides count and total time. If you need both job counts and execution duration, you can use two distinct metric names:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;

public final class JobMetrics {
    private final Counter submittedJobs;
    private final Timer jobDuration;

    public JobMetrics(MeterRegistry registry) {
        this.submittedJobs = Counter.builder("worker.jobs.submitted")
                .tag("queue", "email")
                .register(registry);
        this.jobDuration = Timer.builder("worker.job.duration")
                .tag("queue", "email")
                .register(registry);
    }

    public void recordSubmission() {
        submittedJobs.increment();
    }

    public void recordExecution(Duration duration) {
        jobDuration.record(duration);
    }
}
~~~

In this example, the Counter counts submissions while the Timer measures completed execution time; these are two different events so they have two separate names. If you only need the number of Timer completions, do not create a second Counter for the same event. Use `Timer.count()` or the count metric exported by the backend.

Suggested naming conventions:

| Quantity | Meter | Example name |
|---|---|---|
| Completed job count | Counter | worker.jobs.completed |
| Job execution duration | Timer | worker.job.duration |
| Current queue size | Gauge | worker.queue.size |
| Total bytes processed per payload | DistributionSummary | worker.payload.size |
| Active running tasks and current elapsed time | LongTaskTimer | worker.job.active |

Do not reuse the same name/tag set across Counter, Timer, Gauge, DistributionSummary, or FunctionCounter. If two quantities have different semantics, they need separate metric names even when grouped on the same dashboard.

### Same name with different tag values can still conflict at the backend

In core MeterRegistry, different tag values create different identities. However, a backend such as Prometheus also enforces metric family rules: the same metric name should not represent different data types.

Therefore, do not rely on adding a tag value to distinguish a Counter from a Timer sharing the same name. Give each quantity its own metric name and verify names after the registry applies its naming convention.

### Two distinct Micrometer names can collide upon export

The Prometheus exporter can add suffixes or generate auxiliary series. For example, a Counter gets a `_total` suffix; a Timer can emit count, sum, max, and bucket series. Thus, two different Micrometer names can still map to the same metric name in Prometheus:

~~~java
registry.counter("test").increment();
registry.counter("test.total").increment(42);
~~~

In older Micrometer versions, this case could cause one meter to shadow the other in scrapes. The 1.17.0 migration guide describes duplicate Prometheus name detection and registration failure handling for overlapping mappings. Another collision is a Gauge whose name matches an auxiliary series generated by a Timer, such as the `_seconds_max` suffix.

When diagnosing, inspect both the Micrometer name and the final name produced by the exporter. Avoid naming application metrics in ways that collide with standard suffixes used by the registry to export Counters, Timers, or histograms.

## Situation 3: inconsistent tag key sets

### Example of a missing tag key

Two components both create the metric `business.payment.attempts`:

~~~java
registry.counter(
        "business.payment.attempts",
        "channel", "web"
).increment();

registry.counter(
        "business.payment.attempts",
        "outcome", "rejected"
).increment();
~~~

The first meter has tag key `channel`; the second meter has tag key `outcome`. They are two distinct `Meter.Id`s, yet share the same metric name with different dimension schemas.

Prometheus recommends that all meters sharing a name use the same set of tag keys. Older Micrometer Prometheus versions may reject the subsequent registration and only log a warning; this causes a series to disappear from scrapes.

### The fix: always provide the full set of keys

If both dimensions belong to the same metric, every registration must supply both keys:

~~~java
registry.counter(
        "business.payment.attempts",
        "channel", "web",
        "outcome", "success"
).increment();

registry.counter(
        "business.payment.attempts",
        "channel", "not_applicable",
        "outcome", "rejected"
).increment();
~~~

In the second case, `channel=not_applicable` means the `channel` dimension does not apply to that event. If `channel` is genuinely unknown, use `unknown`; if the value is outside the supported list, use `other`. Do not use these values interchangeably if they carry distinct business meanings.

If a dimension makes no sense at all for a group of events, consider using a separate metric name rather than forcing all events into the same schema.

### Distinguishing a missing tag key from a missing tag value

These are two different situations:

~~~java
// Missing key: inconsistent schema.
registry.counter("business.payment.attempts", "channel", "web");
registry.counter("business.payment.attempts", "outcome", "success");

// Full keys present, with value indicating not applicable.
registry.counter("business.payment.attempts",
        "channel", "web", "outcome", "success");
registry.counter("business.payment.attempts",
        "channel", "not_applicable", "outcome", "rejected");
~~~

Do not omit a key/value pair when the input data is null. Normalize it into a fallback value before creating the meter.

## Building a centralized tag schema

An effective way to prevent discrepancies across components is creating a helper that produces tags. The helper must always return the same set of keys in the same conventional order:

~~~java
import io.micrometer.core.instrument.Tags;

public final class PaymentMetricTags {
    private PaymentMetricTags() {
    }

    public static Tags of(
            String channel,
            String outcome) {
        return Tags.of(
                "channel", normalizeChannel(channel),
                "outcome", normalizeOutcome(outcome)
        );
    }

    private static String normalizeChannel(String value) {
        if (value == null || value.isBlank()) {
            return "unknown";
        }
        return switch (value) {
            case "web", "mobile", "store" -> value;
            default -> "other";
        };
    }

    private static String normalizeOutcome(String value) {
        if ("success".equals(value)) {
            return "success";
        }
        if ("rejected".equals(value)) {
            return "rejected";
        }
        if ("failed".equals(value)) {
            return "failed";
        }
        return "other";
    }
}
~~~

Every component uses the same helper:

~~~java
Counter.builder("business.payment.attempts")
        .tags(PaymentMetricTags.of(channel, outcome))
        .register(registry)
        .increment();
~~~

Do not create separate helpers inside each service with differing normalization rules. If a new dimension is needed, update the schema in a controlled manner and update all related registration points.

### Tag keys are part of the metric contract

For each metric name, document:

- List of required tag keys.
- Meaning of each key.
- Allowed value set.
- Fallback values when data is missing.
- Component or module owning the schema.

Example:

| Metric name | Required tag keys | Fallback values |
|---|---|---|
| business.payment.attempts | channel, outcome | unknown, other |
| worker.job.duration | queue, result | unknown, other |
| http.server.requests | method, route, outcome | UNKNOWN, NOT_FOUND, UNKNOWN |

Tag key changes should be reviewed like telemetry API changes. Dashboards, alerts, recording rules, and queries may depend on that schema.

## How can MeterFilter help?

MeterFilter can deny meters, transform Meter.Id, or configure distribution statistics. Filters are applied in order and should be registered before the first meter is created.

### Adding common tags

If every meter needs the same `application` and `region` tags, you can add them at the registry:

~~~java
registry.config().commonTags(
        "application", "orders-api",
        "region", "ap-southeast-1"
);
~~~

Common tags are useful for shared deployment dimensions. They do not replace a metric's own tag schema. Do not declare the same key in both common tags and meter-specific tags with different values; designate a single authoritative source for each key.

### Dropping tags or normalizing tag values

Some utility filters:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;

import java.util.Set;

registry.config()
        .meterFilter(MeterFilter.ignoreTags("debug.id"))
        .meterFilter(MeterFilter.replaceTagValues(
                "channel",
                value -> Set.of("web", "mobile", "store").contains(value)
                        ? value
                        : "other"
        ));
~~~

`ignoreTags()` removes tag keys from meters in the registry. `replaceTagValues()` normalizes values of a key. These filters can reduce cardinality or drop unnecessary dimensions, but they can also cause distinct identities to converge into the same meter.

Before using a filter to merge values, confirm that the aggregation makes business sense. A filter cannot turn two different meter types into two valid metric families if they still share the same name.

### Limiting tag value counts does not fix a missing-key schema

`maximumAllowableTags()` caps the number of values for a tag key across a meter name prefix. It protects cardinality; it does not add missing tag keys to other meters.

If schema conversion is needed, perform it in a helper or instrumentation prior to registration. Use MeterFilter as an extra safeguard, not as a substitute for a consistent schema.

### Watch out when filters make two IDs converge

For example, a filter maps every channel outside an allow-list to `other`. If prior registrations differed only by channel, they can map to the exact same `Meter.Id`. Same type means data may merge; different types can cause conflicts.

Inspect both pre-filter and post-filter IDs when diagnosing. Do not change tag keys or values globally without checking the impact on already-registered meters.

## Prometheus registry version differences

Not all Prometheus registry versions handle differing tag key sets the same way:

- Older Micrometer Prometheus versions required meters sharing a name to have the same tag key set. Non-conforming registrations could be rejected; by default only a warning was logged, making failures easy to miss.
- The Micrometer 1.17.0 migration guide notes upgrading Prometheus Java client to 1.7.0 and removing the legacy registry restriction on differing tag name sets.
- Current Micrometer documentation still strongly recommends that meters with the same name use the same tag key set. This keeps schemas clear, easy to query, and more compatible across backends.
- `micrometer-registry-prometheus` uses the newer Prometheus Java client; `micrometer-registry-prometheus-simpleclient` uses the legacy client. Check actual dependencies and versions before assuming behavior.

Therefore, a consistent schema remains the safest choice for multi-backend instrumentation and helps avoid behavior shifts during upgrades.

## Enabling registration errors to catch issues early

By default, some registration failures may only be logged. In test environments, you can turn registration failures into exceptions:

~~~java
registry.config().onMeterRegistrationFailed((id, reason) -> {
    throw new IllegalStateException(
            "Meter registration failed: " + id + ": " + reason
    );
});
~~~

With `PrometheusMeterRegistry` on versions supporting the shortcut, you can enable:

~~~java
prometheusRegistry.throwExceptionOnRegistrationFailure();
~~~

Configure this in tests or development environments so schema errors surface immediately at registration time. In production, choose a policy matching your application's fault tolerance; at minimum, collect and alert on registration failures.

This listener handles registration failures reported by the registry. Conflicts with the same identity but different meter types are checked directly inside MeterRegistry and throw `IllegalArgumentException`; test or catch that error separately.

## Diagnostic workflow

When a metric does not appear, gets merged, or logs warnings, check in order:

1. Look for warnings or exceptions at application startup and when meters are created.
2. Identify the exact metric name before and after naming conventions.
3. List all meters sharing the same name in the registry.
4. Compare the meter type and tag key set of each `Meter.Id`.
5. Check whether tag values are null, missing, or normalized differently.
6. Check common tags and all MeterFilters in order.
7. Check whether meters share a name with different types or are converted by Prometheus into the same metric family.
8. Read the scrape output to confirm the meter is actually exported.
9. Compare behavior against the running Micrometer and Prometheus client versions.

You can list meters in the registry:

~~~java
registry.getMeters().stream()
        .filter(meter -> meter.getId().getName()
                .equals("business.payment.attempts"))
        .forEach(meter -> {
            System.out.printf("name=%s, type=%s, tags=%s%n",
                    meter.getId().getName(),
                    meter.getId().getType(),
                    meter.getId().getTags());
        });
~~~

This snippet shows meters registered in the registry and their current tags. It does not replace checking scrape output, because the exporter still applies naming conventions and its own rules.

### Common symptoms and causes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Gauge already registered warning | Multiple components create Gauges with the same ID | Register only once, share the state object |
| IllegalArgumentException for different meter type | Counter and Timer use the same name/tags | Rename metrics per measured quantity |
| Prometheus reports differing tag key sets | Some registrations omit tags | Standardize the schema and use fallback values |
| Meter in registry, missing from scrape | Registration failure or export name collision | Enable failure listener and inspect scrape |
| Histogram config unchanged | Meter already registered under the same ID | Configure before registration or use a separate ID for different semantics |
| Unexpectedly many series | Unnormalized tag values or filters creating distinct IDs | Normalize values and review cardinality |
| Two meters turn into the same series | MeterFilter drops/renames tags, causing IDs to converge | Check mappings and aggregation semantics |

## Testing to prevent regressions

### Testing repeated and mismatched-type registrations

`SimpleMeterRegistry` is well suited for testing core `MeterRegistry` behavior:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class MeterIdentityTest {

    @Test
    void sameIdentityReturnsTheExistingCounter() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        try {
            Counter first = registry.counter(
                    "business.jobs.completed", "queue", "email");
            Counter second = registry.counter(
                    "business.jobs.completed", "queue", "email");

            assertThat(second).isSameAs(first);
        } finally {
            registry.close();
        }
    }

    @Test
    void differentMeterTypeWithSameIdentityFails() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        try {
            registry.counter("worker.job.execution", "queue", "email");

            assertThatThrownBy(() ->
                    registry.timer("worker.job.execution", "queue", "email"))
                    .isInstanceOf(IllegalArgumentException.class)
                    .hasMessageContaining("different type");
        } finally {
            registry.close();
        }
    }
}
~~~

The first test verifies that registering the same identity does not create a second meter. The second test verifies that type conflicts are caught immediately in the core registry.

### Testing the tag key schema

Verify that the helper always generates the full set of keys, even when inputs are null:

~~~java
import io.micrometer.core.instrument.Tag;
import io.micrometer.core.instrument.Tags;
import org.junit.jupiter.api.Test;

import java.util.Set;
import java.util.stream.Collectors;

import static org.assertj.core.api.Assertions.assertThat;

class PaymentMetricTagsTest {

    @Test
    void alwaysReturnsTheSameTagKeySet() {
        Tags tags = PaymentMetricTags.of(null, "success");

        Set<String> keys = tags.stream()
                .map(Tag::getKey)
                .collect(Collectors.toSet());

        assertThat(keys).containsExactlyInAnyOrder("channel", "outcome");
        assertThat(tags.stream()
                .filter(tag -> tag.getKey().equals("channel"))
                .findFirst()
                .orElseThrow()
                .getValue()).isEqualTo("unknown");
    }
}
~~~

### Testing the Prometheus exporter

`SimpleMeterRegistry` does not simulate Prometheus export rules. If production uses Prometheus, add integration tests using the exact dependency and registry version deployed by the application:

- Create meters sharing the same name across all representative code paths.
- Call `scrape()` and verify the required series appear.
- Enable registration failure exceptions in tests if supported by the registry version.
- Verify there are no ignored warnings or registration failures.
- Check metric names after applying Prometheus naming conventions.

Do not lock tests to version-specific behavior if the project upgrades Micrometer/Prometheus client. Test the schema the application requires: stable tag keys, clear meter types, and valid scrape output.

## Common mistakes

**Assuming calling a builder multiple times creates multiple meters.** The same identity usually returns the existing meter. If you want a different quantity, use a different name.

**Using the same name for Counter and Timer.** Same name/tag identity with different types throws an exception. A Timer already has count, so a duplicate-named Counter is rarely needed.

**Registering a Gauge from a local object.** A Gauge can hold a weak reference; keep the state object in a long-lived bean or field.

**Adding a tag only when a value is present.** Registrations of the same metric name will end up with different key sets. Always supply a fallback or split the metric name.

**Using fallback values without semantics.** `unknown`, `other`, and `not_applicable` should have distinct meanings, not be used arbitrarily.

**Assuming every Prometheus registry version handles tag keys identically.** Check Micrometer and Prometheus client versions; maintain a consistent schema regardless for compatibility.

**Using MeterFilter to hide schema design flaws.** Filters can drop or rename tags, but can also merge series. Fix the schema at the source first.

**Defining a common tag that collides with a local tag.** Multiple sources owning the same key can cause inconsistent values. Designate one authoritative source.

**Ignoring registration warnings.** An unregistered meter can leave dashboards missing data even though code still executes.

**Testing only with SimpleMeterRegistry.** Core tests do not verify backend naming conventions and scrape rules. Add integration tests for the active exporter.

## Implementation checklist

1. Define each metric name around a single quantity and clear semantics.
2. Define a fixed tag key set for each metric name.
3. Normalize tag values and handle nulls with meaningful fallbacks.
4. Use the same meter type for the same identity.
5. Separate Counter, Timer, Gauge, and DistributionSummary with appropriate metric names.
6. Register Gauges once and keep state objects alive long enough.
7. Configure description, base unit, and histograms before the first registration.
8. Register common tags and MeterFilters before meters are created.
9. Verify filters do not cause distinct IDs to converge unintentionally.
10. Enable registration failure listeners in tests.
11. Inspect tag keys and `Meter.Id` in the registry.
12. Verify scrape output with the exact Prometheus registry version.
13. Review warnings after upgrading Micrometer or exporters.

## Conclusion

Meter registration errors usually stem from multiple components not sharing a single convention for names, types, and tag schemas. Repeated registration of the same identity reuses the first meter; same identity with different types throws an error; and sharing a metric name with differing tag key sets can cause exporters to reject registrations or behave differently across versions. Name metrics after their measured quantities, use a helper for a fixed tag schema, normalize missing values, configure MeterFilters prior to registration, and test both the registry and scrape output. These practices keep metrics consistent as applications grow or change backends.

## References

- [Micrometer - MeterRegistry API](https://docs.micrometer.io/micrometer/reference/api.html): how the registry manages meters and identity.
- [Micrometer - Prometheus Registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus): consistent tag key schema requirements, scrape output, and registration failure handling.
- [Micrometer - Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html): Meter.Id transformations, common tags, ignoreTags, replaceTagValues, and tag value limits.
- [Micrometer 1.17 Migration Guide](https://github.com/micrometer-metrics/micrometer/wiki/1.17-Migration-Guide): Prometheus Java client changes and metric name/label behavior on upgrade.
- [Micrometer MeterRegistry source](https://github.com/micrometer-metrics/micrometer/blob/main/micrometer-core/src/main/java/io/micrometer/core/instrument/MeterRegistry.java): registration behavior for the same ID and meter type checks.
