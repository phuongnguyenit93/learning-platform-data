# Identity Collisions After Dropping Tags or Renaming

`MeterFilter` lets you normalize, rename, or remove tags and change meter names before meters are registered into a `MeterRegistry`. This is a useful way to control cardinality and standardize metric conventions across components. However, a transformation can cause two meters that originally had distinct identities to end up with the same identity.

For example, two meters `orders.process{tenant=acme}` and `orders.process{tenant=globex}` are two separate meters before applying a filter. If a filter drops the `tenant` tag, both become `orders.process`. The registry now has only one slot for that transformed identity.

The outcome depends on meter type and data semantics:

- If both meters are the same type, the registry typically reuses the already-registered meter. Recordings from both sources are summed into the same meter.
- If the two meters have different types, such as Counter and Gauge, registration can fail because the same identity cannot represent two different meter types.
- Even when registration succeeds, merging data can lose important analytical dimensions such as tenant, route, or origin.

Therefore, when configuring `MeterFilter`, evaluate the post-transformation identity rather than looking only at original names and tags.

## 1. Meter Identity Before and After MeterFilter

Within a registry, meters are looked up by name and tag set. When the application registers a meter, filters configured on the registry can transform `Meter.Id` before the registry looks up or creates the corresponding meter.

You can describe this flow as follows:

```mermaid
flowchart TD
    A["Application registers meter<br/>initial name + tags"]
    B["MeterFilter chain"]
    C["Transformed Meter.Id<br/>normalized name + tags"]
    D{"Does registry already have this ID?"}
    E["Register new meter"]
    F{"Is meter type compatible?"}
    G["Reuse existing meter<br/>recordings are merged"]
    H["Registration fails<br/>meter type conflict"]

    A --> B --> C --> D
    D -->|No| E
    D -->|Yes| F
    F -->|Yes| G
    F -->|No| H
```

For example, two initial identities:

```text
orders.process{operation=create, tenant=acme}
orders.process{operation=create, tenant=globex}
```

After dropping the `tenant` tag:

```text
orders.process{operation=create}
orders.process{operation=create}
```

The two meters have merged into one identity. The registry no longer retains information to distinguish which tenant the data came from.

## 2. Dropping Tags Can Merge Multiple Meters

A common way to drop tags is using `MeterFilter.ignoreTags(...)`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;

import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> removeTenantDimension() {
        return registry -> registry.config()
            .meterFilter(MeterFilter.ignoreTags("tenant"));
    }
}
```

After this configuration, the `tenant` tag is stripped from meter identities when the registry processes registration. If two meters differ only by that tag, they can be merged.

Example:

| Identity before filter | Identity after filter |
|---|---|
| `orders.created{tenant=acme, channel=web}` | `orders.created{channel=web}` |
| `orders.created{tenant=globex, channel=web}` | `orders.created{channel=web}` |
| `orders.created{tenant=acme, channel=mobile}` | `orders.created{channel=mobile}` |

Dropping the `tenant` tag may be intentional if dashboards only need total orders by channel. However, if per-tenant comparisons are needed, the filter has stripped a required data dimension.

Do not treat cardinality reduction as sufficient reason to delete every tag. Before dropping a tag, determine whether distinct values can be merged while preserving the metric's meaning.

## 3. Renaming Tags Can Cause Two Identities to Merge

`MeterFilter.renameTag(...)` renames a tag key for meters matching a configured prefix. This is useful when unifying tag conventions across libraries or modules.

Example:

```java
registry.config().meterFilter(
    MeterFilter.renameTag(
        "orders.process",
        "channel",
        "source"
    )
);
```

Suppose one component registers a meter with `channel=web`, while another already uses `source=web`:

```text
orders.process{channel=web, operation=create}
orders.process{source=web, operation=create}
```

After renaming `channel` to `source`, both share the identity:

```text
orders.process{source=web, operation=create}
```

Renaming a tag does not always cause a collision. A collision occurs when the transformed result matches another identity that already exists or will be registered later. Therefore, inspect both old tag keys and target tag keys currently used in the application.

## 4. Normalizing Tag Values Can Also Merge Meters

A filter can replace multiple tag values with a canonical value. For example, dynamic routes:

```text
/orders/101
/orders/205
/orders/987
```

can be normalized to a route template:

```text
/orders/{id}
```

This is generally desirable because full URLs containing dynamic IDs can create high cardinality. However, if two operationally distinct values are normalized to the same value, metrics get merged.

For instance, normalizing `region=sg` and `region=ap-southeast-1` to the same tag can make sense if they genuinely represent the same deployment region. Conversely, collapsing `result=success` and `result=failure` into `result=other` loses failure information.

Distinguish between:

- **Intentional normalization:** multiple values representing the same concept are converted to one canonical value.
- **Accidental merging:** values with distinct meanings are converted to the same value and distort metric interpretation.

## 5. Same Meter Type: Data Can Be Merged

When two meters after filtering share the same identity and same type, the registry usually returns the existing meter instead of creating a second independent meter.

For example, two tenants both record order counts:

```java
Counter acmeOrders = registry.counter(
    "orders.created",
    "tenant", "acme"
);

Counter globexOrders = registry.counter(
    "orders.created",
    "tenant", "globex"
);
```

If the registry has `MeterFilter.ignoreTags("tenant")` configured, both calls can return the same `Counter`. When each tenant increments its counter, total orders are recorded into the same meter.

This can be useful if the goal is measuring system-wide total orders. However, it is no longer suitable if dashboards need to compare tenants individually.

A subtle consequence is that code still runs normally and numbers keep rising, yet the analytical dimension has vanished. Therefore, tests must check post-filter meter identities and confirm whether merging matches business requirements.

## 6. Different Meter Types: Registration Can Fail

If two meters of different types are transformed into the same identity, the registry cannot use the same ID for both types.

For example, one component registers a Counter:

```java
Counter queueDepth = registry.counter(
    "worker.queue.depth",
    "queue", "email",
    "tenant", "acme"
);
```

Another component registers a Gauge:

```java
AtomicInteger currentDepth = new AtomicInteger(5);

Gauge.builder(
        "worker.queue.depth",
        currentDepth,
        AtomicInteger::get
    )
    .tag("queue", "email")
    .tag("tenant", "globex")
    .register(registry);
```

If the registry drops the `tenant` tag, both transformed IDs become:

```text
worker.queue.depth{queue=email}
```

One meter is a Counter, and the other is a Gauge. Registering the second meter can throw `IllegalArgumentException` because the meter type mismatches the existing meter.

This is an error that should be caught early during application startup or in instrumentation tests. Do not handle it by arbitrarily changing tags just to avoid the exception; review the measurement semantics and choose appropriate meter names.

## 7. Renaming Metrics Can Also Create Collisions

`MeterFilter` can change a metric name. If two different names are converted into the same name and share the same tags after transformation, the registry treats them as the same identity.

For example:

```text
legacy.orders.created{channel=web}
orders.created{channel=web}
```

If a filter renames `legacy.orders.created` to `orders.created`, the two meters can merge into one ID.

Consolidating names can be helpful when migrating from an old convention to a new one, but consider:

- Do both meters share the same unit and semantics?
- Do they have the same meter type?
- Are they measuring the same set of events?
- Do both metrics need to be retained during a transition period?
- Do existing dashboards, alerts, and consumers depend on the old name?

If two meters end up with the same name after transformation but measure two different quantities, keep distinct names. Do not use renaming to mask semantic differences.

## 8. Filter Order and Configuration Timing

`MeterFilter` is applied when meters are registered. Thus, configure filters before business components or auto-instrumentation create meters.

For example, if a bean creates a Timer in its constructor before filters are added to the registry, the Timer is already registered with its ID at that point. Adding a filter afterward does not automatically re-identify the existing meter. Only subsequent registrations are affected by the new filter configuration.

If multiple filters transform the same ID, configuration order also matters. For example:

1. Rename tag `channel` to `source`.
2. Drop tag `source`.

The final result differs from dropping the tag first and then renaming. When multiple filters collaborate, inspect the identity after the entire transformation chain.

A clean configuration should be centralized where the registry is initialized, comment the rationale for each transformation, and be tested alongside critical meters.

## 9. Testing Collisions After Dropping Tags

You can use `SimpleMeterRegistry` to test whether two distinct pre-filter meters become the same post-filter meter.

```java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import java.time.Duration;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class MeterFilterIdentityTest {

    @Test
    void ignoredTagMergesMetersWithTheSameRemainingIdentity() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        registry.config().meterFilter(
            MeterFilter.ignoreTags("tenant")
        );

        Timer acme = registry.timer(
            "orders.process",
            "operation", "create",
            "tenant", "acme"
        );

        Timer globex = registry.timer(
            "orders.process",
            "operation", "create",
            "tenant", "globex"
        );

        assertThat(globex).isSameAs(acme);

        acme.record(Duration.ofMillis(100));
        globex.record(Duration.ofMillis(300));

        assertThat(acme.count()).isEqualTo(2);
        assertThat(acme.totalTime(java.util.concurrent.TimeUnit.MILLISECONDS))
            .isEqualTo(400.0);
    }
}
```

The test proves that two Timers of the same type merge after dropping the `tenant` tag. Two recordings via two references update the same meter.

If this is desired behavior, the test protects the aggregation rule. If data needs to stay separated by tenant, keep the tag or choose another grouping scheme.

## 10. Testing Cross-Type Meter Collisions

You can test the case of identical post-filter identities with different types:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.config.MeterFilter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

class MeterFilterTypeConflictTest {

    @Test
    void rejectsDifferentMeterTypesAfterTagRemoval() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();

        registry.config().meterFilter(
            MeterFilter.ignoreTags("tenant")
        );

        Counter counter = registry.counter(
            "worker.queue.depth",
            "queue", "email",
            "tenant", "acme"
        );

        AtomicInteger currentDepth = new AtomicInteger(5);

        assertThatThrownBy(() ->
            Gauge.builder(
                    "worker.queue.depth",
                    currentDepth,
                    AtomicInteger::get
                )
                .tag("queue", "email")
                .tag("tenant", "globex")
                .register(registry)
        ).isInstanceOf(IllegalArgumentException.class);
    }
}
```

The Counter is registered first. When the Gauge is registered, the filter removes the `tenant` tag, giving the Gauge the same identity as the Counter. Because meter types are incompatible, registration fails.

The two tests above verify both key outcomes: same type can merge data; different types detect conflict. Do not only check meter counts because that does not tell whether merging is semantically valid.

## 11. Designing Safe Filters

Before dropping tags, renaming, or normalizing values, evaluate against these principles:

1. **Define the aggregation goal.** If you want system-wide numbers, dropping the tenant tag may fit. If per-tenant breakdown is needed, keep that dimension.
2. **Inspect all meters with the same name.** A filter applied to a broad prefix can affect multiple distinct instrumentations.
3. **Preserve semantics.** Merge only meters measuring the same quantity, unit, and type.
4. **Check post-transformation names.** Ensure renaming does not fold metrics of different meanings into the same name.
5. **Check post-transformation tags.** Inspect both keys and values; two originally different tag sets can become identical.
6. **Configure filters early.** Add filters before meters are created.
7. **Write tests for edge cases.** Test same-type meters, cross-type meters, and tags prone to colliding.
8. **Monitor dashboards after deployment.** Confirm counts, total times, and breakdowns still reflect expected data.

If the goal is purely reducing cardinality, normalize dynamic routes into route templates or fold error values into a finite set. Do not delete a business-meaningful tag without assessing its impact on dashboards and alerts.

## 12. Distinguishing Intentional Merging from Accidental Collisions

| Situation | Assessment | Handling |
|---|---|---|
| Merging tenants to track only total orders | Potentially valid | Document the metric as aggregated and test it |
| Dropping route tag when dashboards need per-endpoint breakdowns | Unsuitable | Keep route template as a tag |
| Renaming tag to unify schema where target key is unused | Potentially valid | Inspect all post-transformation IDs |
| Renaming tag causing two different meter types to share an ID | Collision | Fix map rule or meter name/type |
| Normalizing multiple dynamic URLs to one route template | Usually reasonable | Keep route templates within a bounded value set |
| Renaming two metrics with different units to the same name | Semantically invalid | Maintain separate metric names |

Merging data is not automatically an error. It is valid only when the merged metric still answers the original operational question. An aggregate dashboard may accept losing the tenant dimension, whereas a per-tenant SLA report will not.

## 13. Pre-Deployment MeterFilter Checklist

- [ ] List pre-transformation meter names and tags.
- [ ] Identify exact filters that drop tags, rename keys, replace values, or rename meters.
- [ ] Compute identities after the full filter chain for key meters.
- [ ] Check whether post-transformation IDs collide.
- [ ] If they collide, confirm they share the same meter type and semantics.
- [ ] Check whether merging removes a needed analytical dimension.
- [ ] Register filters before meters are created.
- [ ] Write tests for both same-type and cross-type meter cases.
- [ ] Verify dashboards, alerts, and exported series names.
- [ ] Monitor cardinality and real metrics after rollout.

`MeterFilter` is a powerful tool for standardizing meter identities and controlling cardinality. Yet any tag removal, renaming, or value normalization can cause separate meters to collapse into one. Inspect post-transformation identities, confirm compatible semantics and meter types, and use tests to protect intended aggregation behavior. That way, reducing cardinality will not silently skew metrics or trigger registration failures at application startup.

## References

- [Micrometer Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html) — filters for renaming, tag normalization, and meter limits.
- [Micrometer MeterRegistry API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/MeterRegistry.html) — registration flow and meter management in registries.
- [Micrometer MeterFilter API](https://javadoc.io/doc/io.micrometer/micrometer-core/latest/io/micrometer/core/instrument/config/MeterFilter.html) — built-in filters such as `ignoreTags` and `renameTag`.
