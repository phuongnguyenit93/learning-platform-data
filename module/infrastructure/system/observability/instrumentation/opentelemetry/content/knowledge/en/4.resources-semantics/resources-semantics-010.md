# Data Types, Units, and Naming Rules

OpenTelemetry collects traces, metrics, and logs from multiple components within the same system. For data to be combined, queried, and compared, every value needs a clear data type, every measurement needs an appropriate unit declared, and every attribute needs a consistent, meaningful name.

In Java/Spring Boot applications, these decisions appear across many places: span attributes, metric attributes, service-identifying Resources, metric names, counter or histogram units, and log record fields. If the same concept is recorded with different names, types, or units, dashboards and alerts cannot be shared even when telemetry reaches the Collector successfully.

## 1. Three Concepts to Keep Separate

**Data type** specifies whether a value is a string, integer, floating-point number, boolean, or an array of values of the same type. For example, `order.channel` is a string, `retry.count` is an integer, and `payment.approved` is a boolean.

**Unit of measurement** indicates what quantity a numeric value represents. The number `250` could mean 250 milliseconds, 250 bytes, or 250 orders; looking at the number alone cannot reveal its meaning. Units attach to metric instruments and measurements rather than replacing data types.

**Naming rules** help humans and systems understand what an attribute or metric represents. Names should be stable, namespaced, consistent across services, and aligned with OpenTelemetry semantic conventions where conventions exist.

These three concepts complement one another. For instance, the metric `orders.processing.duration` records floating-point values in unit `s` and can carry a string attribute `order.channel` to break down results by order channel.

## 2. Attribute Data Types

OpenTelemetry uses key-value attributes to describe Resources, spans, events, metric data points, and log records. Common data types include:

| Type | Example | Use Case |
|---|---|---|
| String | `order.channel = "web"` | Operation name, HTTP method, sales channel |
| Boolean | `payment.approved = true` | Two-state status flag |
| Integer | `retry.count = 2` | Retry count, element count |
| Double | `cart.discount_ratio = 0.15` | Ratios, decimal measurements |
| Array | `feature.flags = ["coupon", "express"]` | Homogeneous set of values with clear meaning |

Attributes are statically typed. The same key must keep a consistent type and meaning across telemetry emissions. Do not record `retry.count` as an integer sometimes and a string like `"2"` other times; backends may treat them as different data types or drop records.

In OpenTelemetry Java, `AttributeKey` declares the key's type. Example:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;

AttributeKey<String> CHANNEL = AttributeKey.stringKey("order.channel");
AttributeKey<Long> RETRY_COUNT = AttributeKey.longKey("retry.count");
AttributeKey<Boolean> APPROVED = AttributeKey.booleanKey("payment.approved");
AttributeKey<Double> DISCOUNT_RATIO =
        AttributeKey.doubleKey("cart.discount_ratio");

Attributes attributes = Attributes.builder()
        .put(CHANNEL, "web")
        .put(RETRY_COUNT, 2L)
        .put(APPROVED, true)
        .put(DISCOUNT_RATIO, 0.15)
        .build();
```

The Java API also provides array key types such as `stringArrayKey`, `longArrayKey`, `doubleArrayKey`, and `booleanArrayKey`. Array elements must share the same type. Use arrays only when the list has a stable meaning and is needed for querying; do not stuff an arbitrary business object into an attribute.

There is no general nested-object type for attributes. If you need to describe a structured entity, pick distinct clearly named fields, use structured events/bodies where appropriate, or store details in business data stores and record only a safe identifier when needed. Avoid serializing large objects into JSON strings inside attributes, as they are hard to query, hard to bound in size, and can expose unnecessary data.

## 3. Choosing Where to Place Attributes: Resource, Span, Metric, or Log

The same key can appear across multiple signals, but it must be placed in the right scope:

| Scope | Description | Examples |
|---|---|---|
| Resource attributes | Identifies the telemetry-emitting entity, typically stable over process lifetime | `service.name`, `service.version`, `deployment.environment.name` |
| Span attributes | Describes a specific operation within a trace | `http.request.method`, `order.channel`, `payment.method` |
| Metric attributes | Groups measurements along controlled-value dimensions | `http.request.method`, `order.channel`, `region` |
| Log attributes | Adds context to a log event | `order.channel`, `error.type`, `event.name` |

A Resource is not a catch-all container. `service.name` fits at the Resource level because it identifies the process/service. `order.id` describes a specific order, so it must not be placed as a Resource attribute for the entire service. `order.channel` can be placed on spans and metrics when it describes the operation and has a bounded set of values.

Example creating a Resource for the checkout application:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;

Resource resource = Resource.getDefault().merge(
        Resource.create(Attributes.of(
                AttributeKey.stringKey("service.name"), "checkout-api",
                AttributeKey.stringKey("service.version"), "1.4.2",
                AttributeKey.stringKey("deployment.environment.name"), "production"
        ))
);
```

When configuring the SDK, this Resource is attached to the corresponding providers so emitted signals properly identify the service. In deployments using the Java agent or Spring Boot starter, Resources are typically configured via properties or environment variables; avoid declaring the same key in multiple places with conflicting values.

## 4. Units of Measurement for Metrics

Metric instruments record numeric values. Units help consumers understand what quantity a value represents and convert or display it consistently. OpenTelemetry recommends UCUM-compatible (Unified Code for Units of Measure) units recorded in the metric instrument's metadata.

| Quantity | Common Unit | Example |
|---|---|---|
| Duration | `s` | `orders.processing.duration` measured in seconds |
| Data | `By` | `http.response.body.size` measured in bytes |
| Count of discrete items | `{request}`, `{order}` | Number of requests or orders |
| Dimensionless ratio | `1` | Error ratio or CPU utilization ratio |
| Percentage | Usually represented as a 0-to-1 ratio with unit `1` | `0.25` represents 25% |

Units are case-sensitive. For example, `By` means bytes; do not arbitrarily change it to `by` or `bytes` when conventions specify the standard unit. Units like `{request}` or `{order}` denote counts of a specific item, helping readers distinguish them from dimensionless scalars.

Example recording processing duration in seconds:

```java
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.Meter;

Meter meter = openTelemetry.getMeter("com.acme.checkout", "1.0.0");

DoubleHistogram duration = meter.histogramBuilder("orders.processing.duration")
        .setDescription("Order processing duration")
        .setUnit("s")
        .build();

long startedAt = System.nanoTime();
// Perform business operation.
long elapsedNanos = System.nanoTime() - startedAt;
double elapsedSeconds = elapsedNanos / 1_000_000_000.0;
duration.record(elapsedSeconds);
```

`System.nanoTime()` is suitable for measuring durations within the same process because it uses a monotonic clock. Convert nanoseconds to seconds before recording because the instrument declares unit `s`. Never declare the unit as seconds while recording millisecond values directly; dashboards would be off by three orders of magnitude.

A metric's unit belongs in instrument metadata. Do not embed the unit in the metric name like `orders.processing.duration.seconds` when conventions specify `orders.processing.duration` with unit `s`. Keeping units in metadata keeps metric names stable across unit presentation conversions or normalization.

## 5. Numeric Types and Choosing Metric Instruments

The Metrics API uses integer or floating-point values depending on the instrument. Choose the type based on the quantity:

- Use an integer counter when counting discrete events such as orders or retries.
- Use a floating-point histogram when recording duration, size, or the distribution of a quantity that can have fractional values.
- Use an up/down counter when a value can both increase and decrease, such as active in-flight requests.
- Use an observable gauge when reading a current value at SDK collection time, such as open connections.

Do not use string metrics to store arbitrary states. If grouping is needed, place the state in an attribute with a bounded value set while keeping the measurement numeric. For instance, `orders.created` can record counts with a counter and use `order.channel` to distinguish `web`, `mobile`, or `store`.

## 6. Attribute Naming Rules

Attribute names should be readable, stable, and namespaced. OpenTelemetry Semantic Conventions use a dot-separated hierarchical structure to group domains, such as:

- `http.request.method`
- `http.response.status_code`
- `server.address`
- `db.system.name`
- `messaging.destination.name`
- `service.name`
- `deployment.environment.name`

Name segments typically use lowercase; multi-word segments use underscores, while dots separate namespaces. Thus, `http.response.status_code` aligns better with conventions than ad-hoc variants like `HTTPStatus`, `http-status`, or `http.statusCode`.

When a semantic convention exists for an attribute, use the exact defined name, data type, and meaning. For example, do not use `http.status` instead of `http.response.status_code`, and do not assign a custom business meaning to a standard key that already has another meaning. Identical names with differing meanings or types make cross-service queries unreliable.

For domain-specific custom attributes, use a domain or organizational namespace, such as `order.channel`, `payment.method`, or `checkout.experiment_group`. Avoid overly generic names like `type`, `name`, `value`, or `status` because it becomes impossible to tell what they describe once data from multiple services is combined.

Attribute names are part of the data contract. Once dashboards, alerts, and queries depend on them, renaming impacts data consumers. If a rename is necessary, establish a migration plan, update consumers, and avoid letting one key carry two meanings during the transition.

## 7. Metric Naming Rules

Metric names should describe the measured quantity using lowercase and dot-separated hierarchy. Prefer names with clear domain meaning that align with semantic conventions whenever a metric falls into a standardized domain.

Examples:

| Metric Name | Unit | Meaning |
|---|---|---|
| `http.server.request.duration` | `s` | Distribution of server HTTP request duration |
| `http.server.active_requests` | `{request}` | Number of active in-flight server requests |
| `db.client.operation.duration` | `s` | Client-side database operation duration |
| `orders.created` | `{order}` | Number of orders created |
| `orders.processing.duration` | `s` | Distribution of order processing duration |

Do not include service name, environment, or instance inside the metric name when those values can be represented by Resource attributes. For example, do not create separate `checkout_api_orders_created` and `payment_api_orders_created` metrics solely to separate services; use an appropriate metric name with the `service.name` Resource attribute.

Avoid embedding instrument type or unit in the name when metadata already captures that information. Metric names should not switch between counter and histogram if the measurement meaning stays the same; changing instrument types can change how the backend aggregates and queries data, so treat it as a data-contract change.

## 8. Cardinality and Data Protection

Each combination of metric attribute values can create a distinct time series. Adding `order.id`, `user.id`, email, or dynamic URLs causes combinations to grow with transaction volume instead of remaining bounded. This is high cardinality, increasing storage volume, query cost, and risk of overloading the metrics system.

Guidance on what to use:

| Attribute | Suitable for Metrics? | Reason |
|---|---|---|
| `order.channel = web/mobile/store` | Yes | Small, stable set of values |
| `http.request.method = GET/POST/...` | Yes | Bounded set of values per convention |
| `http.response.status_code` | Usually yes | Finite set of status codes |
| `order.id = 8f...` | No | Every order can produce a unique value |
| `user.email = ...` | No | High cardinality and contains personal data |
| `url.full = ...` | Usually no | May contain IDs, queries, and dynamic values |

Trace attributes can carry richer detail than metrics to support single-request investigation, yet must still bound size and avoid sensitive data. Baggage can be propagated across multiple services, so treat it with special caution. Never put tokens, passwords, payment details, or personal data into attributes without proper justification and safeguards.

## 9. Semantic Conventions: A Shared Semantic Contract

Semantic conventions define the names, data types, meanings, and usage context of attributes or metrics across common domains like HTTP, databases, RPC, messaging, runtimes, and cloud. They allow different instrumentations to emit data queryable by shared dashboards and alert rules.

When using semantic conventions:

1. Select conventions matching the operation and library version in use.
2. Use exact specified attribute names, data types, and meanings.
3. Verify convention stability status if it impacts schemas or dashboards.
4. Do not mix old and new conventions without a migration plan.
5. For custom fields, pick clear namespaces and document type, unit, cardinality, and owner.

For example, HTTP instrumentation should use the defined HTTP attributes rather than inventing `requestMethod`, `http.method`, or `status`. Database instrumentation should use the corresponding database conventions rather than overloading a single generic `db` key for engine, operation, and table name.

## 10. Combined Example in a Spring Boot Application

An order-processing step can record span attributes and metric attributes using the same convention:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.trace.Span;

public final class OrderTelemetry {
    private static final AttributeKey<String> CHANNEL =
            AttributeKey.stringKey("order.channel");

    private final LongCounter created;
    private final DoubleHistogram duration;

    public OrderTelemetry(Meter meter) {
        this.created = meter.counterBuilder("orders.created")
                .setUnit("{order}")
                .build();
        this.duration = meter.histogramBuilder("orders.processing.duration")
                .setUnit("s")
                .build();
    }

    public void record(String channel, double elapsedSeconds) {
        Attributes attributes = Attributes.of(CHANNEL, channel);
        Span.current().setAttribute(CHANNEL, channel);
        created.add(1, attributes);
        duration.record(elapsedSeconds, attributes);
    }
}
```

In this example, `order.channel` is a string with a bounded value set, `orders.created` counts orders with unit `{order}`, and `orders.processing.duration` records duration in seconds. `Span.current()` retrieves the active span from context; if no valid span exists, the call is a no-op rather than creating a new span. In real applications, inject `Meter` or the telemetry component into Spring beans rather than creating SDKs or providers inside business classes.

## Pre-Emission Telemetry Checklist

- [ ] Every attribute has a clear data type and keeps its type consistent.
- [ ] Scopes are used properly: Resource for source identity, span for operation, metric for grouping dimensions, log for events.
- [ ] Metric instruments declare units matching the values actually recorded.
- [ ] Metric and attribute names follow semantic conventions when applicable.
- [ ] Custom names are namespaced, lowercase, and documented.
- [ ] Units or environment names are not embedded into metric names when representable as metadata.
- [ ] Metric attributes have bounded cardinality; transaction IDs or personal data are never used as grouping dimensions.
- [ ] Dashboards and queries are checked whenever renaming, changing types, or changing units.
- [ ] Tokens, passwords, or sensitive data are never recorded in attributes or baggage.

When data types, units, and names are standardized from instrumentation onward, telemetry can be combined across services without guessing field meanings. This establishes the foundation for reliably comparing latency, tracking errors, and investigating cross-service traces.
