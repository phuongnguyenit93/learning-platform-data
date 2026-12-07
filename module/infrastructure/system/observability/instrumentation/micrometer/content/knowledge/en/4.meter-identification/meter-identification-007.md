# Conflicts When the Same Identity Is Registered with Different Meter Types

In Micrometer, a meter is registered in a `MeterRegistry` by its metric name and tags describing its context. The registry uses that identity to look up an existing meter or create a new one. Therefore, the same identity cannot stably represent two measurement types with different semantics—such as being both a `Counter` and a `Gauge`.

Conflicts typically arise when multiple components instrument the same activity: one place registers a counter while another registers a gauge with the same name and tags; or a custom meter collides with a meter automatically created by Spring Boot. When this happens, the application may fail immediately at registration time, or one registration may be ignored if it is a repeated registration of the same type. With exporting registries, additional constraints can also arise at the backend's metric family level.

This lesson explains how to recognize conflicts, how to reproduce them with `SimpleMeterRegistry`, how to locate the duplicate registration source, and how to design metric names to avoid conflicts.

## 1. Meter Identity in Micrometer

Within a `MeterRegistry`, a meter's identity is primarily determined by:

- **Metric name:** a stable name describing the quantity to measure, such as `jobs.completed`.
- **Tag set:** key/value pairs describing analytical dimensions, such as `queue=email` or `region=ap-southeast-1`.

You can picture the identity as:

```text
Meter ID = metric name + tag set
```

Example:

| Name | Tags | Identity |
|---|---|---|
| `jobs.completed` | `queue=email` | `jobs.completed{queue=email}` |
| `jobs.completed` | `queue=video` | `jobs.completed{queue=video}` |
| `jobs.completed` | `queue=email, region=ap-southeast-1` | Another identity |
| `jobs.failed` | `queue=email` | Another identity |

Two meters with the same name but different tags are usually two separate meters in the registry. Conversely, if both the name and the tag set are identical, the registry considers them the same identity. Meter type is not a way to create a second independent identity for the same name and tags.

A registry may apply `MeterFilter` rules to rename or normalize tags before storing a meter. Thus, two originally distinct meters can still become the same identity after filter transformations. During investigation, inspect both the name and tags after filters are applied.

Identity is managed within the scope of each `MeterRegistry`. Two independent registries can contain meters with the same name and tags. However, if they both export to the same backend or share a namespace, backend rules still need to be satisfied.

## 2. Why Cannot the Same Identity Be Used for Multiple Meter Types?

Each meter type has different recording and interpretation semantics:

| Meter Type | Meaning | How It Is Updated |
|---|---|---|
| **Counter** | Cumulative event count | Incremented via `increment()` |
| **Gauge** | Current state value | Read from an object or value-supplying function |
| **Timer** | Execution count and duration | Duration recorded via `record(...)` |
| **DistributionSummary** | Distribution of a numeric quantity | Samples recorded via `record(value)` |

Suppose an application registers:

```java
Counter completed = registry.counter(
    "jobs.completed",
    "queue", "email"
);
```

And another class registers:

```java
Gauge.builder(
        "jobs.completed",
        queueState,
        QueueState::size
    )
    .tag("queue", "email")
    .register(registry);
```

Both calls request the same name `jobs.completed` and the same tag `queue=email`, yet one meter is a Counter and the other is a Gauge. The registry already has a meter for this identity and cannot return an object that exhibits both Counter and Gauge behavior.

In current Micrometer versions, the registration flow checks the existing meter's type. When the requested type does not match the existing meter's type, `MeterRegistry` throws an `IllegalArgumentException` stating that a meter of a different type already exists with the same name. Exact message details may vary by version, but the root cause is that the same identity is being used for incompatible meter types.

## 3. Distinguishing Repeated Registration from Meter Type Conflict

Not every repeated registration is a type conflict. Distinguish the following cases:

| Case | Typical Outcome |
|---|---|
| Same name, same tags, same meter type | Registry returns the existing meter; does not create a second independent meter |
| Same name, same tags, different meter type | Registration fails due to type mismatch; typically throws `IllegalArgumentException` |
| Same name, different tags, same meter type | Registry can manage separate meters |
| Same name, different tags, different meter type | Can exist as separate IDs in the core registry, but the backend may enforce a rule that a metric family must share one type |
| Same identity in two independent registries | Each registry manages its own meter; exporting still depends on backend rules |

Repeatedly registering a Gauge or function-tracking meter with the same identity also deserves attention. The registry keeps only one meter for that identity; re-registering does not replace the tracked object or function. Micrometer may log a warning that the Gauge, FunctionCounter, or FunctionTimer has already been registered and the new registration is ignored.

For example, if a Gauge already tracks `queueA::size`, re-registering the same name and tags with `queueB::size` does not make the registry switch to tracking `queueB`. The original Gauge remains the registered meter. This mistake is easily confused with a type conflict because logs may merely say the registration was ignored.

## 4. Reproducing the Conflict with SimpleMeterRegistry

You can reproduce the error in a unit test without connecting to Prometheus or an external monitoring system.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

class MeterIdentityConflictTest {

    @Test
    void rejectsDifferentMeterTypesForTheSameIdentity() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        Counter counter = registry.counter(
            "jobs.completed",
            "queue", "email"
        );
        counter.increment();

        AtomicInteger queueSize = new AtomicInteger(3);

        assertThatThrownBy(() ->
            Gauge.builder(
                    "jobs.completed",
                    queueSize,
                    AtomicInteger::get
                )
                .tags(Tags.of("queue", "email"))
                .register(registry)
        ).isInstanceOf(IllegalArgumentException.class);
    }
}
```

The test creates a Counter first, then attempts to create a Gauge with the same name and tag. The Gauge registration call must fail because that identity already belongs to the Counter.

You can test the same-type registration case to verify how the registry reuses meters:

```java
import static org.assertj.core.api.Assertions.assertThat;

@Test
void reusesMeterWithTheSameIdentityAndType() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    Counter first = registry.counter(
        "jobs.completed",
        "queue", "email"
    );

    Counter second = registry.counter(
        "jobs.completed",
        "queue", "email"
    );

    assertThat(second).isSameAs(first);
}
```

The expected result is that both variables reference the same Counter in the registry. If both classes call `increment()`, they update one meter together. Therefore, repeated registration of the same type may not throw an exception yet still cause measurements to increment from multiple unexpected places. This is an instrumentation ownership and measurement semantics issue that should be reviewed even when the application has no runtime errors.

## 5. Real-World Scenarios That Cause Conflicts

### An Auto-Configured Meter Collides with a Custom Meter

Spring Boot Actuator and built-in instrumentations automatically register meters for HTTP servers, JVM, datasources, caches, or other platform components. If application code creates a custom meter whose post-filter name and tags match one of those, two places can collide on the same identity.

For instance, an application manually creates a Counter with a name already used by another instrumentation as a Timer. When both register into the same registry with the same tags, the second registration is incompatible with the existing type.

The solution is to check existing meters before creating custom ones, preserve standard auto-configured instrumentation names, and choose distinct, meaningful names for business measurements.

### Two Business Classes Share a Name with Different Meanings

One class uses `payment.amount` to measure total payment value with a DistributionSummary; another class uses the same name to count transactions with a Counter. Sharing a name while differing in unit and meaning prevents dashboards from interpreting the data consistently.

Even if tags are changed so the two IDs differ, giving the same name to two semantically different quantities creates difficulties for backends and dashboard readers. Assign separate names, such as:

- `payment.amount`: distribution of payment amounts.
- `payment.transactions`: number of transactions.

### MeterFilter Merges Two Identities into One

A filter can normalize names or tags. For example, two tags `region=SG` and `region=Singapore` may be normalized to the same value `region=Singapore`. If two places register two different meter types, they can collide after the mapping step.

When adding a filter, evaluate its impact on all existing meters. Do not drop tags or merge tag values if doing so turns meters of different types or meanings into the same identity.

### Two Meters with Different IDs Collide on Metric Family During Export

Identity in Micrometer core and backend naming rules are two separate layers. A Timer can be expanded into multiple metric series on export, with suffixes for time unit and statistics. Another meter whose name collides with a name generated during that conversion can cause a backend conflict even though the two initial `Meter.Id`s were not identical.

With Prometheus, series belonging to the same metric family must follow a consistent type and descriptor structure. Therefore, do not inspect only names and tags in Java; also inspect post-naming-convention names and the format exported by the registry. Validation rules and detection timing can vary across registry versions.

## 6. How to Find the Source of a Conflict

When encountering a meter registration type-mismatch error, investigate in order:

1. **Read the full exception and logs.** Identify the meter name, the existing type, and the requested type. Note the tags as well if provided in the message or logs.
2. **Search for all registration sites of that name.** Look for `registry.counter(...)`, `registry.gauge(...)`, `registry.timer(...)`, `DistributionSummary.builder(...)`, custom meters, and instrumentation annotations.
3. **Check auto-configured instrumentation.** Check whether Actuator, Spring Integration, client libraries, datasources, caches, or other components register a matching meter.
4. **Check MeterFilter rules.** Check whether filters rename, add, remove, or normalize tags in a way that merges two distinct IDs into one.
5. **Inspect the actual registry.** List registered meters and inspect their types, names, and tags.
6. **Inspect exported names.** If the error occurs during scraping or publishing, check the naming convention, suffixes, and backend rules.

You can print meters currently in the registry while debugging:

```java
registry.getMeters().forEach(meter -> {
    System.out.println(
        "name=" + meter.getId().getName()
            + ", type=" + meter.getId().getType()
            + ", tags=" + meter.getId().getTags()
    );
});
```

This snippet is useful in test or debug environments. Avoid printing all meters repeatedly on production request paths because a registry can contain many meters and tags.

## 7. Designing to Avoid Conflicts

### Choose Names by Quantity and Semantics

Metric names must clearly reflect the quantity being measured. Do not reuse a name merely because measurements relate to the same business area.

Example:

| Quantity | Appropriate Meter Type | Suggested Name |
|---|---|---|
| Completed jobs count | Counter | `jobs.completed` |
| Pending jobs count | Gauge | `jobs.queue.depth` |
| Job processing duration | Timer | `jobs.processing` |
| Job payload size | DistributionSummary | `jobs.payload.size` |

This naming clarifies the distinction between events, state, duration, and value distributions.

### Use Tags for Analytical Dimensions, Not to Hide Conflicts

Tags are appropriate for grouping the same quantity—for example, `queue=email` and `queue=video` for completed job counts. Tags should not be used merely to work around a conflict between a Counter and a Gauge.

Adding tags like `type=counter` or `type=gauge` to separate two measurements under the same name usually creates a confusing metric family and may still violate backend rules. When semantics differ, rename the metric.

### Define Instrumentation Ownership

For each important metric, designate the component responsible for registering and updating it. A meter can be used by multiple classes through the same injected Counter or Timer instance, but classes should not independently re-register the same name with their own semantics.

You can create a dedicated business metrics component providing methods such as `recordJobCompleted()`, `recordQueueDepth(...)`, or `recordJobDuration(...)`. Services call those methods instead of constructing meters in multiple locations.

### Normalize Names and Tags Before Registration

Tag sets must be stable, have controlled value counts, and remain consistent across instrumentation sites. If a MeterFilter normalizes tags, verify whether the transformation can cause meters to collide in identity.

With Prometheus, meters in the same metric family must also have consistent tag key sets and compatible data types. Thus, naming and tag conventions should be designed alongside the export backend.

## 8. Distinguishing Errors in Micrometer Core from Backend Errors

| Detection Layer | Symptom | Investigation Direction |
|---|---|---|
| Micrometer core | `IllegalArgumentException` when registering the same ID with a different meter class | Name, tags, registration order, and MeterFilter |
| Micrometer core, repeated same-type registration | Warning that Gauge or function meter already exists; new registration ignored | Where the first meter was created and which object is being tracked |
| Registry exporter | Error when registering, publishing, or scraping despite distinct core IDs | Naming convention, metric family, type, and descriptors after export |
| Dashboard/backend query | Metric missing or unexpectedly merged | Post-conversion name, tag keys, aggregation rules, and backend config |

Do not fix every error by randomly changing tags or removing meters from the registry. First determine whether the conflict lies in Micrometer identity or in post-export names and descriptors.

## 9. Verification Checklist

- [ ] Confirm the metric name and all tags of both registrations.
- [ ] Identify the meter type registered first and the type being requested.
- [ ] Check auto-configured instrumentations and custom meters sharing the registry.
- [ ] Check whether any MeterFilter alters names or tags.
- [ ] Write a test with `SimpleMeterRegistry` reproducing the conflict.
- [ ] Use a distinct metric name for each quantity with different semantics.
- [ ] Do not use a `type` tag to mask improper reuse of a metric name.
- [ ] Confirm meters in the same metric family satisfy backend rules.
- [ ] Inspect names and tags after the registry converts them for export.
- [ ] Designate a single owner for registering and updating business meters.

When the same identity is registered with different meter types, the registry cannot interpret that identity under two independent semantics. Clearly define the quantity to measure, pick one appropriate meter type, and use separate names when meanings differ. Combining post-filter ID inspection, `SimpleMeterRegistry` tests, and export format verification catches conflicts early before they affect metric collection and interpretation.

## References

- [Micrometer MeterRegistry source](https://github.com/micrometer-metrics/micrometer/blob/main/micrometer-core/src/main/java/io/micrometer/core/instrument/MeterRegistry.java) — how the registry looks up meters by ID and validates types on registration.
- [Micrometer Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html) — role of the registry and the one-meter-per-name-and-tag-combination principle.
- [Micrometer Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html) — behavior when re-registering a Gauge with the same identity.
- [Micrometer 1.18 Migration Guide](https://github.com/micrometer-metrics/micrometer/wiki/1.18-Migration-Guide) — additional checks in the Prometheus registry for metric family conflicts.
