# Meter.Id and Identity by Name-and-Tag-Set Combination

In Micrometer, a meter is not identified by its name alone. Its identity within a `MeterRegistry` is determined by its **metric name and tag set**. Two meters with the same name but differing by at least one tag key-value pair are two distinct meters; two registrations with the same name and the same tag set point to the same identity in that registry.

`Meter.Id` is the object that describes this identity. Understanding `Meter.Id` properly helps you predict when a registration will reuse an existing meter, when a new time series is created, and why dynamic tags can cause cardinality to grow rapidly. This is foundational knowledge for designing stable Micrometer instrumentation in Java applications and when integrating Spring Boot with monitoring systems.

## 1. Meter, Meter.Id, and MeterRegistry

The three concepts play distinct roles:

- **Meter** is the object that records or provides measurements, such as `Counter`, `Gauge`, `Timer`, or `DistributionSummary`.
- **Meter.Id** describes the meter by its name and tags, and also carries metadata such as meter type, description, and base unit.
- **MeterRegistry** manages registered meters within that registry's scope and provides ways to read or export measurements to a backend.

You can think of `Meter.Id` as the key used by the registry to look up a meter. The current counter value, timer duration, or gauge value is not part of the identity. Two counters with the same identity can have their counts change over time while still being the same meter.

For example, a metric counting successful orders from the web channel:

```java
Counter ordersCreated = Counter.builder("shop.orders.created")
        .description("Number of successfully created orders")
        .tag("channel", "web")
        .tag("result", "success")
        .register(registry);

Meter.Id id = ordersCreated.getId();
```

In this example, the name is `shop.orders.created`; the tag set consists of `channel=web` and `result=success`. The counter's `Meter.Id` holds that identifying information. When you need to check what name and tags a meter is registered with, read `getId()` instead of guessing from the Java variable name holding the meter.

## 2. Components That Form Identity

### 2.1. Metric Name

The name describes the quantity being measured and should not describe a specific value of a single invocation. For example:

- `shop.orders.created` represents the number of created orders.
- `shop.orders.processing` represents the order processing duration.
- `shop.orders.inflight` represents the number of orders currently being processed.

Names should remain stable across runs and across instances of the same service. Naming according to business domain and measured quantity helps dashboard readers understand metrics without opening the source code.

The name is part of the identity. `shop.orders.created` and `shop.orders.cancelled` are two different meters, even when their tag sets are identical. Similarly, `shop.orders.created` and `shop.orders.created.total` are two different names at the Micrometer level; whether a backend normalizes or appends a suffix during export is a separate step.

### 2.2. Tag Keys and Tag Values

A tag is a key-value pair used to categorize measurements. For example:

```text
name = shop.orders.created
tags = {
  channel = web,
  result  = success
}
```

The tag key indicates the dimension of classification; the tag value indicates the specific group. For order metrics, dimensions such as `channel`, `result`, and `payment_method` can be useful if their value sets are bounded and serve a clear operational question.

Every tag participates in the identity. The following cases produce different identities:

| Name | Tag Set | Relationship |
| --- | --- | --- |
| `shop.orders.created` | `channel=web` | Identity A |
| `shop.orders.created` | `channel=mobile` | Different from A due to different value |
| `shop.orders.created` | `channel=web`, `result=success` | Different from A due to additional tag |
| `shop.orders.cancelled` | `channel=web` | Different from A due to different name |

A missing tag also produces a different identity from a tag with value `unknown` or an empty value. Therefore, standardize on a normalization policy: either always include the tag with a defined fallback value, or intentionally omit that tag. Avoid having the same metric sometimes include a tag and sometimes omit it merely because different code branches handle inputs differently.

### 2.3. Tag Order Does Not Create a New Identity

Semantically, a tag set is a set of key-value pairs; the order in which tags are passed does not change the identity. Micrometer normalizes tag order by key when constructing the `Tags` structure, so the following two registrations are equivalent:

```java
Counter fromWeb = Counter.builder("shop.orders.created")
        .tag("channel", "web")
        .tag("result", "success")
        .register(registry);

Counter sameIdentity = Counter.builder("shop.orders.created")
        .tag("result", "success")
        .tag("channel", "web")
        .register(registry);
```

Both builders supply the same name and the same tag pairs. Changing the declaration order does not mean creating a new data dimension. However, keys and values must match; changing `channel` to `sales_channel`, or changing `web` to `WEB`, changes the tag data and can create a different identity.

To avoid hard-to-find bugs, each classification dimension should have a consistent key name across the entire service. Do not use `status` in one place and `result` in another if both express the same business concept.

## 3. Other Metadata in Meter.Id

In addition to name and tags, `Meter.Id` also provides useful metadata:

| Metadata | Meaning | Does changing it create a new identity? |
| --- | --- | --- |
| `type` | Meter type such as counter, gauge, timer, or distribution summary | No; however, registering different meter types under the same name and tags is a design conflict to avoid. |
| `description` | Description of the metric's meaning | No |
| `baseUnit` | Base unit of the measurement, such as `bytes`, `seconds`, or `items` | No |

The key point is not to use description or base unit to distinguish two quantities. If two quantities have different meanings, give them different names. If the same quantity is recorded in multiple places, standardize the unit and description.

For example, two timers with the same name and tags where one records time in milliseconds while another converts manually using a different convention will make the measurements confusing. Let the timer API accept an explicit time unit and let Micrometer perform the conversion; do not change the meaning of the same meter across call sites.

You can read information from `Meter.Id` as follows:

```java
Meter.Id id = ordersCreated.getId();

String name = id.getName();
String channel = id.getTag("channel");
String description = id.getDescription();
String baseUnit = id.getBaseUnit();
Meter.Type type = id.getType();
Iterable<Tag> tags = id.getTags();
```

`description` and `baseUnit` may not be declared, so you should not assume they always have a value. When writing diagnostic tools or logging meter information, handle optional metadata safely.

## 4. Same-Identity Rules Within a Registry

Within a `MeterRegistry`, when registering a meter with the same name and the same tag set, Micrometer looks up the corresponding identity and reuses the already registered meter. As a result, multiple components in an application can record the same quantity together if they truly share the same meaning.

For example:

```java
Counter first = Counter.builder("shop.orders.created")
        .tag("channel", "web")
        .register(registry);

Counter second = Counter.builder("shop.orders.created")
        .tag("channel", "web")
        .register(registry);

first.increment();
second.increment();
```

Both variables reference the counter with the same identity in the registry. After two calls to `increment()`, the count of that meter increases by a total of two. This is useful behavior when multiple components record a shared event, though it can also cause confusion if two components accidentally share a name and tags for two different meanings.

If you add the tag `channel=mobile`, the registry manages a different meter:

```java
Counter mobileOrders = Counter.builder("shop.orders.created")
        .tag("channel", "mobile")
        .register(registry);
```

The web meter and mobile meter can be aggregated by metric name when querying, yet remain two separate time series because their tag values differ.

The scope of reuse is per registry. Two independent `MeterRegistry` instances can contain meters with the same `Meter.Id`, but they are objects in two different registries. When both registries export data to the same backend, the backend may receive time series with identical labels; design your export pipeline to avoid unintended duplicate collection.

### 4.1. Do Not Register Multiple Meter Types for the Same Identity

The name and tag set define the identity; the meter type is metadata describing how the measurement is taken. Therefore, you should not register a `Counter` and a `Gauge` with the same name and tags and expect them to become two independent measurements. They contend for the same identity in the registry and can lead to warnings or unintended registration results.

If you need to count total events and measure current state, assign separate names—for example, `shop.orders.created` for the counter and `shop.orders.inflight` for the gauge. Two metrics with different meanings require two different names even when their tags are identical.

## 5. Inspecting Meter.Id in Java Code

`Meter` provides `getId()` to read its identity. The following example prints the main components of a counter:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Meter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class MeterIdentityInspector {
    private final Counter ordersCreated;

    public MeterIdentityInspector(MeterRegistry registry) {
        this.ordersCreated = Counter.builder("shop.orders.created")
                .description("Number of successfully created orders")
                .baseUnit("orders")
                .tag("channel", "web")
                .tag("result", "success")
                .register(registry);
    }

    public void printIdentity() {
        Meter.Id id = ordersCreated.getId();

        System.out.println("name=" + id.getName());
        System.out.println("tags=" + id.getTags());
        System.out.println("channel=" + id.getTag("channel"));
        System.out.println("type=" + id.getType());
        System.out.println("description=" + id.getDescription());
        System.out.println("baseUnit=" + id.getBaseUnit());
    }
}
```

This is a way to inspect on the spot when a metric appears with unexpected tags. In a real application, use the application logger instead of `System.out.println`; the example focuses solely on the API for reading `Meter.Id`.

### 5.1. Finding Meters by Name and Tags

`MeterRegistry` also provides an API for finding meters. Use `find()` to query by name and filter by tags:

```java
Counter webSuccess = registry.find("shop.orders.created")
        .tags("channel", "web", "result", "success")
        .counter();

if (webSuccess != null) {
    double count = webSuccess.count();
}
```

The returned value can be `null` if the registry has no matching meter or if the meter is not a counter. When you need to find other meter types, you can use corresponding methods such as `timer()`, `gauge()`, or `meter()`. Do not assume that passing only the name is sufficient if the same metric has multiple tag sets.

## 6. Testing Identity with SimpleMeterRegistry

`SimpleMeterRegistry` is well suited for verifying registration rules without connecting to a monitoring system. The following test verifies that tag order does not change identity, while changing a value creates a separate meter:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class MeterIdentityTest {
    @Test
    void identityUsesNameAndTagSet() {
        try (var registry = new SimpleMeterRegistry()) {
            Counter first = Counter.builder("shop.orders.created")
                    .tag("channel", "web")
                    .tag("result", "success")
                    .register(registry);

            Counter sameIdentity = Counter.builder("shop.orders.created")
                    .tag("result", "success")
                    .tag("channel", "web")
                    .register(registry);

            Counter anotherIdentity = Counter.builder("shop.orders.created")
                    .tag("channel", "mobile")
                    .tag("result", "success")
                    .register(registry);

            assertThat(first).isSameAs(sameIdentity);
            assertThat(first.getId().getTag("channel")).isEqualTo("web");
            assertThat(registry.getMeters()).hasSize(2);

            first.increment();
            sameIdentity.increment();
            assertThat(first.count()).isEqualTo(2.0);
            assertThat(anotherIdentity.count()).isZero();
        }
    }
}
```

The test highlights three points:

1. The first two builders have the same name and the same tag pairs despite different declaration order, so they share the same meter.
2. The third builder changes `channel` from `web` to `mobile`, so the registry creates a different identity.
3. Incrementing twice through the two variables with the same identity increases the shared count to two; the mobile meter still has a count of zero.

When testing a service's instrumentation, initialize the service with `SimpleMeterRegistry`, perform the behavior to be measured, and inspect `Meter.Id` and meter values. This approach helps catch missing tags, wrong tag keys, incorrect names, or unintended duplicate registrations early.

## 7. From Meter.Id to Time Series and Cardinality

Monitoring systems typically represent a time series by a metric name plus labels. This maps directly to Micrometer's name-and-tag model. Each distinct tag combination creates a separate time series for the same metric name.

For example, suppose the metric `shop.orders.created` has two tags:

```text
channel = web | mobile | partner
result  = success | rejected | error
```

The maximum number of combinations is 3 × 3 = 9 identities for this metric name. If you add a `customer_id` tag with hundreds of thousands of values, the number of combinations can grow to hundreds of thousands or more. This is high cardinality and can significantly increase memory usage, storage capacity, scrape cost, and query latency.

Because tags are part of `Meter.Id`, deciding to attach a tag is also deciding to create an extra data dimension. Use tags with small, stable value sets that are useful for analysis, such as `channel`, `result`, `method`, or status code groups.

Do not put values that vary per request or per entity into tags:

- Order IDs, user IDs, emails, or session IDs;
- Request IDs, trace IDs, or transaction IDs;
- Full URLs containing path variables or query strings;
- Exception messages, search terms, or free-form input strings.

For example, use a route template `/orders/{id}` or a tag `route=order_detail` instead of letting `/orders/1001` and `/orders/1002` create different values for each URL. If you need to locate a specific request, logs and distributed traces are a better fit than metrics.

### 7.1. Normalizing Tags Before Registration

One way to control identity is to normalize input data into a predefined set of values:

```java
private String normalizeChannel(String channel) {
    return switch (channel) {
        case "web", "mobile", "partner" -> channel;
        default -> "other";
    };
}
```

When registering the meter, use only the normalized result:

```java
registry.counter(
        "shop.orders.created",
        "channel", normalizeChannel(channel)
).increment();
```

As a result, unexpected values do not create a new identity for every input string. Clearly define how `null`, empty strings, letter casing, and out-of-list values are handled so all call sites produce the same identity for the same business case.

## 8. Distinguishing Micrometer Identity from Backend Export Names

`Meter.Id` is the identity at the Micrometer layer. When exporting metrics, the registry can apply a `NamingConvention` to convert names and tags to the backend's conventions. For example, a dot-separated name may be converted to an underscore-separated name in Prometheus format; a timer may also be represented in the backend's standard time unit.

Therefore, the name seen on the metrics export endpoint may differ from how it is written in `Meter.Id`. This is a format transformation and does not necessarily mean the application registered a new meter. When writing queries or dashboards, check the actual names exported by the registry.

You should also watch for potential collisions after normalization. Two different names at the application layer can become identical if the backend strips or replaces certain characters. Choose a clear, consistent naming convention and inspect the registry output before deploying dashboards.

`MeterFilter` can be configured to deny meters, rename them, or normalize tags before a meter is registered. If filters are applied, account for the fact that a filter can change the final identity in the registry. Avoid having multiple independent filters modify the same tag with conflicting rules.

## 9. Common Design Mistakes

- **Looking only at the metric name:** assuming the same name means the same meter. In reality, you must consider the entire tag set as well.
- **Thinking tag order creates a new dimension:** changing tag declaration order does not create a new identity if the key-value pairs remain the same.
- **Inconsistent tag keys:** `channel` and `sales_channel` create different tag sets even when their values are identical.
- **Allowing dynamic tags:** per-request IDs or URLs generate too many identities and time series.
- **Using metadata to distinguish quantities:** descriptions, base units, or differently named Java variables do not create independent identities. Use a different metric name if the measurement meaning differs.
- **Sharing name and tags across meter types:** a counter and a gauge with the same identity create a design conflict; give each quantity its own name.
- **Assuming two registries share meter objects:** each registry manages its own set of meters, even though they may export identical labels.
- **Confusing code names with backend names:** naming conventions can transform names during export; verify the actual endpoint.
- **Inconsistent normalization:** using `WEB` in one place and `web` or `unknown` in another; different values create different identities.

## 10. Meter.Id Design Checklist

Before introducing a metric into an application, verify:

- [ ] The metric name describes a stable quantity and business meaning.
- [ ] Tag keys are named consistently across the entire service.
- [ ] Every tag value belongs to a bounded set and has normalization rules.
- [ ] No user IDs, transaction IDs, request IDs, or free-form data appear in tags.
- [ ] Components recording the same quantity use the same name and tag set.
- [ ] Different quantities use separate names, even when they share the same tags.
- [ ] Description and base unit are declared clearly and consistently.
- [ ] Tests verify that the same name and tag set are reused, while changing tags creates a different meter.
- [ ] Exported names and tags conform to backend conventions without unintended collisions.

Once you master `Meter.Id`, you can inspect the list of meters in a registry, explain why two recordings are merged into the same time series or split into different series, and predict each tag's impact on cardinality. This is the foundation for designing Micrometer instrumentation that is meaningful, consistent, and easy to operate.
