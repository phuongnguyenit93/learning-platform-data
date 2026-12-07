# Tag, Tags, and Building a Consistent Label Set

In Micrometer, a meter often needs multiple dimensions of information to answer operational questions: which region a request came from, which operation is running, whether the outcome succeeded or failed, or which channel an order was created through. Micrometer represents those dimensions using **tags**. A tag is a key/value pair; a collection of tags is used when registering or looking up a meter.

Tag design determines how metrics are grouped and queried in the receiving system. If meters use inconsistent tag names and values, dashboards become difficult to compare and queries become complex. If a tag accepts too many distinct values, the number of time series can grow rapidly. Therefore, you should establish a label convention that is stable, business-meaningful, and bounded in cardinality.

## 1. Tag and Tags in Micrometer

Micrometer provides two basic API types:

- **Tag** represents a single label consisting of a key name and a value.
- **Tags** represents a collection of Tag objects passed into meter registration APIs. It is an immutable collection type; combining operations create a new Tags instance rather than mutating the original.

Example:

~~~java
import io.micrometer.core.instrument.Tag;
import io.micrometer.core.instrument.Tags;

Tag region = Tag.of("region", "ap-southeast-1");

Tags dimensions = Tags.of(
    Tag.of("operation", "create"),
    Tag.of("result", "success"),
    region
);
~~~

You can also create Tags directly from key/value pairs:

~~~java
Tags dimensions = Tags.of(
    "operation", "create",
    "result", "success",
    "region", "ap-southeast-1"
);
~~~

Each key should describe a stable classification dimension; the value indicates which group the meter belongs to along that dimension. In the example, operation classifies the action, result classifies the outcome, and region classifies the deployment or processing region.

In the metrics ecosystem, some backends call these pairs labels. For example, Prometheus represents Micrometer tags as labels on exported metrics. In application code, use Micrometer's Tag/Tags terminology and APIs; the backend may apply its own naming rules when exporting data.

## 2. How Do Tags Participate in Meter Identity?

The meter name describes the quantity being measured, while tags add analytical dimensions. For example, orders.created is the number of created orders; the tags channel=web and result=success identify the group of orders to observe.

For the same meter name, each distinct combination of tags can produce a separate time series in the backend. You can picture it as:

~~~text
orders.created{channel="web", result="success"}
orders.created{channel="mobile", result="success"}
orders.created{channel="web", result="failure"}
~~~

These three series all measure the number of created orders, but represent three different groups. This allows the monitoring system to compare sales channels and processing outcomes.

In Micrometer, when registering a meter with the same name and the same tags on the same registry, the application normally gets back the already registered meter to continue updating measurements. Thus, you can look up a meter by tags on each operation if the values belong to a finite set. If tag values change continuously per request, each new combination can increase the number of meters and time series.

Do not use the meter name to encode classification dimensions that can be represented by tags. For example, instead of creating separate orders.created.web and orders.created.mobile meters, use a single orders.created meter with a channel tag. This makes querying and comparing groups more consistent.

## 3. Building a Structured Tags Set

A good tag set has three characteristics:

1. **Clear meaning:** each key answers a specific analytical question.
2. **Consistency:** meters in the same business domain share the same key spelling and value convention.
3. **Boundedness:** each key accepts only a finite, predictable number of values.

Example convention for an order service:

| Key | Meaning | Example Value Set |
| --- | --- | --- |
| service | Service emitting the metric | order-service, payment-service |
| environment | Runtime environment | dev, staging, production |
| region | Deployment region | ap-southeast-1, ap-southeast-2 |
| operation | Business operation | create, cancel, refund |
| result | Operation outcome | success, failure, timeout |
| channel | Order creation channel | web, mobile, partner, other |

The keys above are just examples. A meter does not need to carry all of these keys. Only add a data dimension when it helps answer an operational question for that meter. For instance, an order count metric may need channel and result; a payload size metric may only need operation.

### Conventions for Keys

- Use short, meaningful names written in a uniform style, such as lowercase with underscores: payment_method, deployment_zone.
- Keep the same key for the same concept across the entire application. Do not alternate between status, result, and outcome if all three represent the processing result.
- Do not generate keys dynamically from request data. Keys must be predefined in code or configuration.
- Do not name keys specifically for a particular backend. Micrometer can transform names during export via the registry's NamingConvention.

### Conventions for Values

- Normalize letter casing, whitespace, and spelling before recording.
- Use a finite value set with a clear list or enum.
- Use a fallback value such as other or unknown for unrecognized data.
- Do not put null values, arbitrary strings, or free-form error text into tags.
- Keep the same meaning for a value. For example, success should always mean the business operation completed successfully—not used elsewhere to mean the request was merely accepted.

## 4. Using Tag and Tags When Registering a Meter

MeterRegistry APIs accept a Tags collection to look up or register a meter. The following example records the count of successfully created orders by channel:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tag;
import io.micrometer.core.instrument.Tags;
import org.springframework.stereotype.Service;

@Service
public class OrderMetrics {

    private final MeterRegistry registry;

    public OrderMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordCreated(String channel) {
        Tags tags = Tags.of(
            Tag.of("channel", normalizeChannel(channel)),
            Tag.of("result", "success")
        );

        Counter counter = registry.counter("orders.created", tags);
        counter.increment();
    }

    private String normalizeChannel(String channel) {
        if (channel == null) {
            return "unknown";
        }

        return switch (channel.trim().toLowerCase(java.util.Locale.ROOT)) {
            case "web" -> "web";
            case "mobile" -> "mobile";
            case "partner" -> "partner";
            default -> "other";
        };
    }
}
~~~

The normalizeChannel function maps input data into one of four defined values. If a client sends a new or unexpected string, the metric is recorded under the other group instead of creating a new time series for each value.

The same approach can be used for a Timer:

~~~java
Timer timer = Timer.builder("orders.create.duration")
    .description("Time spent processing order creation")
    .tags(Tags.of(
        "channel", "web",
        "result", "success"
    ))
    .register(registry);

timer.record(() -> orderRepository.save(order));
~~~

The snippet above illustrates attaching tags when registering a Timer. In a real flow, result should reflect the actual outcome of the operation; if the operation can fail or time out, record those cases in the corresponding instrumentation branches. Do not hardcode result=success for every execution if the outcome can vary.

### Combining Tags Sets

Tags can be reused and combined. For example, an application can create a shared tag set for a business context and then add specific dimensions:

~~~java
Tags serviceTags = Tags.of(
    "service", "order-service",
    "environment", "production"
);

Tags operationTags = serviceTags.and(
    "operation", "create"
);

Tags successTags = operationTags.and(
    "result", "success"
);
~~~

Calls to and produce new tag sets. serviceTags keeps its original contents; operationTags and successTags are separate sets. Do not repeatedly add the same key with conflicting values on a single meter. If a dimension is application-wide information, consider configuring common tags on the registry instead of adding them manually in every service.

## 5. Common Tags and Meter-Specific Tags

Common tags are dimensions applied to most or all metrics in an application, such as service, environment, or region. Micrometer allows configuring them on the registry:

~~~java
registry.config().commonTags(
    "service", "order-service",
    "environment", "production"
);
~~~

In Spring Boot, common tags can be configured centrally via MeterRegistryCustomizer:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonTags() {
        return registry -> registry.config().commonTags(
            "service", "order-service",
            "environment", "production"
        );
    }
}
~~~

Common tags give all metrics a consistent deployment context. Meter-specific tags describe dimensions unique to the measurement, such as operation, result, or channel.

Before choosing common tags, consider:

- Is the value truly the same for every meter in the registry?
- Is this dimension needed to filter or group metrics on dashboards?
- Is the value stable over the entire process lifecycle?
- Could the key collide with meter-specific tags added by services?

Do not use common tags for data that changes per request. Common tags are typically configured once at registry initialization; they are not a place to pass per-request context.

## 6. Cardinality and the Impact of Tag Sets

Cardinality is the number of distinct label combinations generated for a metric. Each combination of metric name and tags typically corresponds to a separate time series in the backend.

Suppose the metric orders.created has these dimensions:

- channel has 4 values.
- result has 3 values.
- region has 2 values.

If all combinations occur, the metric can create at most:

\[
4 \times 3 \times 2 = 24
\]

time series. Adding customerId with hundreds of thousands of values can make the series count grow dramatically. Histograms can also export many additional series for buckets, count, and sum depending on the registry and backend.

| Low-Cardinality Tags | High-Cardinality Tags |
| --- | --- |
| result=success/failure/timeout | request_id with a nearly unique value per request |
| channel=web/mobile/partner | customer_id with one value per customer |
| method=GET/POST/PUT/DELETE | Raw URL whose path contains resource IDs |
| region=ap-southeast-1/ap-southeast-2 | email, session ID, or order code |

High-cardinality tags increase:

- The number of meters and memory required in the application process.
- The number of time series and storage volume in the backend.
- Collection, transmission, and query costs.
- Complexity when building dashboards and alerts.

Put data that identifies a specific request or entity into traces or logs when detailed investigation is needed. Metrics are better suited for aggregated numbers across bounded dimensions.

### Normalizing Routes Instead of Using Actual URLs

For HTTP server metrics, do not use URLs containing actual IDs such as /orders/839201 as a tag. Use the route template /orders/{id}. Requests to the same endpoint are then grouped together while still preserving the route information needed for analysis.

Similarly, do not put exception messages, SQL queries, tokens, email addresses, or user-supplied input into tags. These values are hard to bound and are usually not suitable aggregation dimensions.

## 7. Protecting the Registry with MeterFilter

Designing tags in code is the first layer of control. You can add a MeterFilter to limit the number of values for a tag on a given group of meters:

~~~java
import io.micrometer.core.instrument.config.MeterFilter;

registry.config().meterFilter(
    MeterFilter.maximumAllowableTags(
        "orders.",
        "channel",
        4,
        MeterFilter.deny()
    )
);
~~~

This example limits the channel tag to at most four distinct values for meters whose names start with orders.. When the threshold is exceeded, the filter is configured to deny new meters with out-of-limit tag values.

Install filters during registry configuration, before relevant meters are registered. Choose thresholds based on the designed list of valid values. A filter is an additional safeguard; it does not replace input normalization and does not delete time series already stored by the backend.

## 8. Maintaining Consistent Tag Conventions

In applications with multiple services or development teams, tag conventions should be managed as part of the metrics contract.

A practical way to organize this:

1. Create a shared key catalog documenting meaning, data type, and valid value sets.
2. Use enums or normalization functions to map input data to canonical values.
3. Define metrics helpers or components for shared business domains.
4. Use common tags for stable deployment context.
5. Use meter-specific tags for each meter's analytical dimensions.
6. Review cardinality before adding a new tag to frequently exported metrics.

Example of a helper for operation outcomes:

~~~java
public enum OperationResult {
    SUCCESS("success"),
    FAILURE("failure"),
    TIMEOUT("timeout");

    private final String tagValue;

    OperationResult(String tagValue) {
        this.tagValue = tagValue;
    }

    public String tagValue() {
        return tagValue;
    }
}
~~~

When recording a metric, use tagValue() so every place represents the outcome with the same set of values:

~~~java
Tags tags = Tags.of(
    "operation", "create",
    "result", result.tagValue()
);

registry.counter("orders.operation", tags).increment();
~~~

You do not need to force every metric in an application to carry the exact same tag set. What must be consistent is that the same key carries the same meaning, the same concept uses the same naming, and each meter carries only dimensions useful for analyzing it.

## 9. Testing Tag Sets

You can use SimpleMeterRegistry to verify that meters are registered with the right name and tags without starting a backend:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Tags;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

SimpleMeterRegistry registry = new SimpleMeterRegistry();
Tags tags = Tags.of(
    "channel", "web",
    "result", "success"
);

Counter counter = registry.counter("orders.created", tags);
counter.increment();

assertThat(counter.count()).isEqualTo(1.0);
assertThat(counter.getId().getTag("channel")).isEqualTo("web");
assertThat(counter.getId().getTag("result")).isEqualTo("success");
~~~

Useful tests should cover:

- Valid input values map to the expected tag values.
- Null or out-of-list values convert to other or unknown.
- The same concept uses the same keys and values across related meters.
- No IDs, raw URLs, or free-form data leak into tags.
- Tag combinations stay within expected cardinality limits.
- Common tags appear on meters registered through the configured registry.

Testing with SimpleMeterRegistry verifies registration and recording behavior in the application. To verify transformed label names or data reaching the backend, inspect the export endpoint and the target registry's configuration.

## 10. Checklist When Designing a New Tag

Before adding a tag to a meter, answer:

- Which operational question does this tag help answer?
- Does the key already exist with the same meaning elsewhere?
- Does the value have a finite set and can it be normalized?
- What is the expected maximum number of tag combinations?
- Can a route template, enum, or value bucket be used instead of raw data?
- Is this an application-wide dimension or specific to this meter?
- Should tests or a MeterFilter be added to protect cardinality?

Tag and Tags are a simple mechanism for grouping metrics, yet data quality depends on the conventions the application enforces. A small, well-defined, and consistent label set makes dashboards easy to read, queries easy to write, and monitoring costs predictable. Treat each tag as part of your operational data contract: define its meaning first, bound its values, use it consistently, and test it before going to production.
