# Adding, Renaming, or Removing Tags and Renaming Meters

Micrometer uses a meter name and a set of tags to identify a meter ID. The name indicates the quantity being measured; tags add analytical dimensions such as route, method, provider, or outcome. In an application with extensive instrumentation, you may need to add common context, standardize tags from third-party libraries, drop unsuitable tags, or migrate metrics to a unified name.

`MeterFilter` lets you perform those transformations at the time a meter is registered. Filters can add, rename keys, change values, or drop tags; they can also map a meter name to a new name. Because these changes alter the meter ID, they affect cardinality, meter merging, and the time series names queried by dashboards or alerts.

## Objectives

After this lesson, you will be able to:

- Explain how `MeterFilter` transforms `Meter.Id` during registration.
- Add common tags to a registry or add conditional tags to a group of meters.
- Rename tag keys and normalize tag values.
- Remove unnecessary or high-cardinality tags.
- Rename meters by mapping `Meter.Id`.
- Anticipate collisions when multiple meters map to the same ID.
- Configure filters before binders and instrumentation register meters.

## Meter ID and the Role of MeterFilter

A meter ID consists of a meter name and a set of tags. For example:

~~~text
http.server.requests{method="GET", route="/orders/{id}", status="2xx"}
~~~

Renaming a meter or changing tags changes this identity. `MeterFilter` intervenes when the registry receives a meter registration request: it can accept/deny the meter, transform the ID, or adjust distribution statistics configuration.

~~~mermaid
flowchart TD
    A[Code or MeterBinder registers meter] --> B[MeterRegistry receives Meter.Id]
    B --> C[MeterFilter chain]
    C --> D[Accept, deny, or transform ID]
    D --> E[Registry looks up or creates meter by transformed ID]
    E --> F[Meter is updated and exported]
~~~

Filters are configured on the registry and applied when meters are registered. Therefore, add filters before binders or business code create meters. Adding a filter after meters already exist does not automatically scan and retroactively modify old meters.

## Adding Tags

### Adding common tags for a registry

If all meters in an application need shared context such as application and environment, use `commonTags` on the registry:

~~~java
registry.config().commonTags(
    "application", "checkout",
    "environment", "prod"
);
~~~

A meter registered afterward:

~~~java
Counter orders = registry.counter(
    "orders.created",
    "channel", "web"
);
~~~

will have both its own tag `channel=web` and the common tags `application=checkout`, `environment=prod`. Common tags are useful when every meter in a registry needs the same context. Use stable values with a finite domain; never add request IDs, user IDs, or per-request changing data.

### Adding conditional tags with MeterFilter

When only one group of meters needs an extra tag, you can write a custom filter to map `Meter.Id`. For example, adding `component=payment` to meters with the prefix `payment.`:

~~~java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.Tag;
import io.micrometer.core.instrument.config.MeterFilter;

registry.config().meterFilter(new MeterFilter() {
    @Override
    public Meter.Id map(Meter.Id id) {
        if (id.getName().startsWith("payment.")) {
            return id.withTag(Tag.of("component", "payment"));
        }
        return id;
    }
});
~~~

`withTag` creates a new ID with the added tag; the filter requires no changes to meter creation code in individual services. If the ID already contains the `component` key, define clear handling beforehand to avoid two values for the same key or inconsistent results.

Do not add tags with unique values per meter or per request without a clear reason. Each tag combination can produce a distinct meter ID and time series. A common tag with one fixed value typically does not multiply series counts within a single registry, though if its value varies across environments or instances, the backend still stores distinct series for each value.

## Renaming Tag Keys

Rename a key when an old tag name no longer follows conventions or when standardizing tags from external libraries. `MeterFilter.renameTag` takes a meter name prefix, old key, and new key:

~~~java
registry.config().meterFilter(
    MeterFilter.renameTag(
        "http.server.requests",
        "uri",
        "route"
    )
);
~~~

For meters whose names start with `http.server.requests`, the `uri` tag is renamed to `route`. Example input ID:

~~~text
http.server.requests{method="GET", uri="/orders/{id}"}
~~~

is normalized to:

~~~text
http.server.requests{method="GET", route="/orders/{id}"}
~~~

This renames the key, not the value. The value `/orders/{id}` stays unchanged. If the metric already has a `route` key, avoid mapping `uri` into the same key because the two tags can conflict. Before rolling out, check which instrumentation already emits the new key.

## Normalizing or Replacing Tag Values

Sometimes the key is already right, but the value has multiple spellings. For example, `SUCCESS`, `success`, and `Success` should be normalized to one unified value. You can use `MeterFilter.replaceTagValues`:

~~~java
import java.util.Locale;

registry.config().meterFilter(
    MeterFilter.replaceTagValues(
        "outcome",
        value -> {
            String normalized = value.toLowerCase(Locale.ROOT);
            if (normalized.equals("success") || normalized.equals("ok")) {
                return "success";
            }
            if (normalized.equals("error") || normalized.equals("failed")) {
                return "error";
            }
            if (normalized.equals("rejected")) {
                return "rejected";
            }
            return "other";
        },
        "payment.requests"
    )
);
~~~

In the example, the filter applies only to meters with the prefix `payment.requests`. Values are mapped to the finite set `success`, `error`, `rejected`, or `other`. Consequently, dashboards do not have to handle multiple casing variants and cardinality becomes more predictable.

Value normalization should preserve business meaning. Do not collapse fundamentally different states into one group merely to reduce series count if dashboards or alerts need to distinguish them. For input data that might contain personal information or secrets, strip it or replace it with safe categories before putting it into metrics.

## Removing Tags

`MeterFilter.ignoreTags` removes the specified keys from the meter's ID:

~~~java
registry.config().meterFilter(
    MeterFilter.ignoreTags("request_id", "user_id")
);
~~~

This filter is useful as a defensive layer when the registry receives meters from libraries or instrumentation you do not directly control. However, `request_id` and `user_id` should never be designed as metric tags in the first place. Use controlled logs or traces to correlate individual events.

When removing a tag, meters that previously differed only by that tag may map to the same meter ID. For example:

~~~text
orders.created{channel="web", region="north"}
orders.created{channel="web", region="south"}
~~~

If `region` is removed, both IDs above become `orders.created{channel="web"}`. This is a meaningful change: data from both regions will merge into the same meter after mapping. That may be right if the goal is nationwide aggregation, but inappropriate if dashboards still need regional comparisons.

Do not treat dropping a tag as harmlessly deleting a data column. It changes identity and can merge meters. Verify that transformed meters share the same type, unit, and meaning before applying it.

## Renaming Meters

Rename meters when standardizing legacy names, fixing naming mistakes, or migrating to a new convention. Micrometer lets you transform `Meter.Id` by overriding `map` in `MeterFilter` and calling `withName`:

~~~java
registry.config().meterFilter(new MeterFilter() {
    @Override
    public Meter.Id map(Meter.Id id) {
        if ("legacy.orders.created".equals(id.getName())) {
            return id.withName("orders.created");
        }
        return id;
    }
});
~~~

The filter above renames exact `legacy.orders.created` to `orders.created` while preserving tags. If you need to rename a group of names by prefix, check `id.getName().startsWith(...)` and construct the new name deterministically.

Renaming a meter directly affects the exported metric name. Existing dashboards, alerts, recording rules, SLOs, and queries may still reference the old name. Before deploying, locate consumers of the old name, update queries in the same rollout, and decide on the cutover timing. Filters do not automatically create aliases so the backend continues receiving both old and new names.

## Combining Multiple Transformations

One registry can use multiple filters. Consolidate configuration in one place and order it meaningfully: add common context, normalize keys/values, remove disallowed keys, and then map meter names to the final convention. The exact sequence must be tested because downstream filters see the ID already transformed by upstream filters.

Configuration example:

~~~java
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.Tag;
import io.micrometer.core.instrument.config.MeterFilter;

import java.util.Locale;

registry.config()
    .commonTags("application", "checkout", "environment", "prod")
    .meterFilter(MeterFilter.renameTag(
        "http.server.requests", "uri", "route"
    ))
    .meterFilter(MeterFilter.replaceTagValues(
        "outcome",
        value -> value.toLowerCase(Locale.ROOT),
        "payment.requests"
    ))
    .meterFilter(MeterFilter.ignoreTags("request_id", "user_id"))
    .meterFilter(new MeterFilter() {
        @Override
        public Meter.Id map(Meter.Id id) {
            if ("legacy.orders.created".equals(id.getName())) {
                return id.withName("orders.created");
            }
            return id;
        }
    });
~~~

This example illustrates the types of transformations; in a real project, pick rules tailored to your metrics. If a key is renamed and then dropped, or a value is normalized before another filter matches it, the outcome depends on configuration order. Maintain one consistent convention so the team can predict the final ID.

## When to Use commonTags vs. MeterFilter?

| Need | Suitable approach |
|---|---|
| Every meter needs the same application/environment | `registry.config().commonTags(...)` |
| Only meters in one group need an extra tag | Custom `MeterFilter` with `Meter.Id.map` |
| Rename a tag key for a family of meters | `MeterFilter.renameTag(...)` |
| Normalize tag values | `MeterFilter.replaceTagValues(...)` |
| Drop keys from meters | `MeterFilter.ignoreTags(...)` |
| Rename a metric | Custom `MeterFilter` and `id.withName(...)` |

`commonTags` is the concise approach for shared tags. `MeterFilter` fits when conditional rules or ID transformations are needed. Do not write a custom filter for something a dedicated API already expresses clearly; shorter, specific code is easier to review.

## Configuring Filters Before Registering Meters

Filters take effect when the registry registers a meter. Therefore, configure them before binders or application code create meters:

~~~java
MeterRegistry registry = new SimpleMeterRegistry();

// 1. Configure tags and filters.
registry.config().commonTags("application", "checkout");
registry.config().meterFilter(MeterFilter.renameTag(
    "http.server.request.events", "uri", "route"
));
registry.config().meterFilter(MeterFilter.ignoreTags("request_id"));

// 2. Register the meter after the registry has been configured.
Counter requests = registry.counter(
    "http.server.request.events",
    "uri", "/orders/{id}",
    "request_id", "req-123"
);
requests.increment();
~~~

Even though the example code registers the `request_id` tag, the filter removes that tag before the registry creates the meter. The final ID keeps `route` after the key rename and has the common tag `application`. In new application code, it is best not to emit identifier tags in the first place.

With Spring Boot Actuator, the registry is usually managed by auto-configuration. Use `MeterRegistryCustomizer` to add common tags and filters during registry configuration, before meter binders and business instrumentation run:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.boot.actuate.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;

@Bean
MeterRegistryCustomizer<MeterRegistry> metricsConfiguration() {
    return registry -> registry.config()
        .commonTags("application", "checkout")
        .meterFilter(MeterFilter.renameTag(
            "http.server.requests", "uri", "route"
        ))
        .meterFilter(MeterFilter.ignoreTags("request_id"));
}
~~~

Do not create a separate registry if the goal is to customize the registry Spring Boot uses. The customizer configuration must be registered in the application context, and ordering should be checked if the project has multiple customizers.

## Meter ID Collisions When Transforming Tags or Names

Transforming IDs can cause two distinct meters to end up with the same name and tag set. Common cases include:

- Dropping `region` merges per-region meters together.
- Renaming `uri` to `route` when the ID already has a `route` tag.
- Normalizing `outcome=SUCCESS` and `outcome=success` to the same value.
- Renaming two different legacy metric names to the same new name.

Before deploying, list the input IDs and transformed IDs. If two meters merge, verify they share the same meter type and unit. If they have different meanings, keep a useful distinguishing dimension or rename them according to a collision-free rule.

Do not casually rename or drop tags on a running system expecting historical data to migrate automatically. The backend will create new series; old series may persist until retention expires. Dashboards may show gaps or two series groups during the transition period.

## Testing MeterFilter

Use `SimpleMeterRegistry` to test transformed IDs without needing a backend. The example below verifies key renaming, tag removal, and meter renaming:

~~~java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

registry.config()
    .meterFilter(MeterFilter.renameTag(
        "http.server.request.events", "uri", "route"
    ))
    .meterFilter(MeterFilter.ignoreTags("request_id"))
    .meterFilter(new MeterFilter() {
        @Override
        public Meter.Id map(Meter.Id id) {
            if ("legacy.orders.created".equals(id.getName())) {
                return id.withName("orders.created");
            }
            return id;
        }
    });

Counter requestCounter = registry.counter(
    "http.server.request.events",
    "uri", "/orders/{id}",
    "request_id", "req-123"
);
requestCounter.increment();

assertEquals(
    1.0,
    registry.get("http.server.request.events")
        .tag("route", "/orders/{id}")
        .counter()
        .count()
);

Counter legacyCounter = registry.counter("legacy.orders.created");
legacyCounter.increment(2);

assertEquals(
    2.0,
    registry.get("orders.created").counter().count()
);

registry.close();
~~~

The assertions above verify that metrics can be retrieved by the new key and new name. You can also inspect `Meter.Id.getTags()` to confirm `request_id` is no longer in the ID. For value-normalization filters, test multiple input variants to confirm they map to the expected set of values.

Testing with `SimpleMeterRegistry` only verifies behavior inside the application registry. When renaming metrics or tags used by dashboards, also verify the export endpoint and backend queries in an integration environment.

## Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Adding filters after meters are already registered | Existing meters are not retroactively modified | Configure before binders and instrumentation; recreate registry if needed |
| Using commonTags for a tag that applies to one metric | Unnecessary tag appears on many meters | Use a conditional filter or declare the tag on the builder |
| Renaming a key when the ID already has the target key | Duplicate or conflicting tags | Inspect the input tag set before renaming |
| Dropping a tag causing multiple IDs to merge | Loss of analytical dimension or meter collision | Confirm the aggregation is intentional |
| Overly broad value normalization | Distinct states get lumped into one | Keep operationally meaningful groups |
| Renaming a meter without updating dashboards | Queries and alerts keep using the old name | Plan consumer migration at the same time |
| Using individual ID tags | High cardinality and backend cost | Drop identifier tags; use logs/traces for investigation |

## Key Takeaways

- `MeterFilter` transforms or controls meters during registration.
- Use `commonTags` for shared context; use custom filters to add conditional tags.
- `renameTag` renames keys; `replaceTagValues` normalizes values; `ignoreTags` drops keys.
- Rename meters by mapping `Meter.Id` and calling `withName(...)`.
- Configure filters before binders and business code register meters.
- Tag changes can merge meter IDs; name changes can affect dashboards, alerts, and recording rules.
- Inspect transformed IDs and keep tags within finite, stable value domains.
- Use logs and traces for request IDs or user IDs instead of putting them into metrics.

By managing tags and meter names at one clear configuration point, teams can standardize instrumentation across multiple components without modifying every meter creation site. The key is understanding the final ID after filtering, controlling cardinality, and updating metric consumers to follow the same conventions.

## References

- [Micrometer: Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html) — built-in filters, Meter.Id transformation, and configuration order.
- [Micrometer Core: MeterFilter API](https://javadoc.io/doc/io.micrometer/micrometer-core/1.16.6/io/micrometer/core/instrument/config/MeterFilter.html) — renameTag, ignoreTags, replaceTagValues, and custom map APIs.
