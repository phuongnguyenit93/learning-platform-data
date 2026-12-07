# Resource Attributes and Individual Meter Tags

When Micrometer exports metrics over OTLP, each measurement can carry two sets of attributes at two different scopes: Resource attributes describe the entity emitting telemetry, while meter tags describe the classification dimensions of the measurement. Both are represented as key-value pairs in OTLP data, but they live at different layers and serve different purposes.

Resource attributes help the backend identify which service, version, environment, or instance metrics come from. Meter tags help analyze a metric by route, channel, operation, or processing outcome. Placing the right attributes in the right scope keeps queries consistent, reduces cardinality, and avoids losing the identity of individual instances.

This lesson belongs to the module OBSERVABILITY_INSTRUMENTATION_MICROMETER. This module guides using Micrometer to instrument Java applications with counters, gauges, timers, distribution summaries, and controlled labels; integrating with Spring Boot; exporting metrics to monitoring systems; controlling cardinality; testing instrumentation; and interpreting operational measurements.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish Resource attributes from individual meter tags.
- Recognize the Resource, instrumentation scope, metric metadata, and data point attributes layers in OTLP.
- Choose attributes that identify the service, environment, and instance.
- Attach low-cardinality tags to a Counter, Gauge, Timer, or DistributionSummary.
- Configure Resource attributes in OtlpConfig or Spring Boot.
- Understand how common tags are applied and why they remain meter tags.
- Inspect Resource and data point attributes in OTLP payloads.
- Avoid identity collisions across instances and control cardinality cost.

## 1. Two Attribute Scopes in OTLP

OpenTelemetry defines a Resource as the set of attributes describing the entity being observed. For a Java application, a Resource typically represents a running service instance in a specific environment.

Meter tags in Micrometer are converted into attributes on each individual data point in OTLP. They describe the analytical dimensions of the measurement, such as the checkout channel or HTTP request route.

Example:

- Resource: service is `checkout-api`, namespace is `commerce`, environment is `production`, instance is `checkout-api-01`.
- Metric: `checkout.completed`.
- Data point attributes: `channel=web`, `result=success`.
- Data point value: number of completed checkouts in the corresponding time interval.

You can visualize the OTLP structure across layers:

```mermaid
flowchart TD
    A["ResourceMetrics"] --> B["Resource attributes<br/>service.name, environment, instance"]
    A --> C["ScopeMetrics"]
    C --> D["Instrumentation scope<br/>library creating instrumentation"]
    C --> E["Metric"]
    E --> F["Name, description, unit, type"]
    E --> G["Data points"]
    G --> H["Data point attributes<br/>meter tags"]
    G --> I["Value / count / sum / buckets"]
```

The layers answer different questions:

| Layer | Description | Example |
| --- | --- | --- |
| Resource | Which entity is being observed? | `service.name=checkout-api` |
| Instrumentation scope | Which library created the instrumentation? | Library name and version |
| Metric metadata | Which quantity is being measured? | `checkout.completed`, unit `orders` |
| Data point attributes | Along which dimensions is it measured? | `channel=web`, `result=success` |
| Data point value | What value was recorded? | Count, gauge value, or histogram |

Resource attributes and data point attributes are both attributes in the OTLP model, but they do not live in the same place. You should not turn per-request tags into Resource attributes or use Resource to replace analytical dimensions of a metric.

## 2. Resource Attributes Describing Service and Instance

Resource attributes should describe stable characteristics of the telemetry-emitting entity over the Resource's lifetime. For a Java application, commonly used attributes include:

| Attribute | Meaning | Example |
| --- | --- | --- |
| `service.name` | Logical name of the service | `checkout-api` |
| `service.namespace` | Group or domain containing the service | `commerce` |
| `service.version` | Running application version | `1.4.0` |
| `service.instance.id` | Unique identifier of the instance within the service | `checkout-api-01` |
| `deployment.environment.name` | Deployment environment | `production` |
| `host.name` | Host or node name | `worker-node-3` |
| `k8s.namespace.name` | Kubernetes namespace | `commerce-prod` |
| `k8s.pod.name` | Name of the Pod running the application | `checkout-api-7f8c9d` |

### Choosing Stable and Meaningful Values

**service.name** should be identical across replicas of the same service. For example, all instances of the checkout service use `checkout-api`. Do not append replica numbers to service.name because the backend will then treat each replica as a different logical service.

**service.instance.id** distinguishes concurrently running instances. Each process or instance needs a unique identifier within the scope of the service. In Kubernetes, you can use the Pod UID or a value provided by the deployment platform. When an instance is replaced, a new identifier helps the backend distinguish the lifecycle of the new instance.

**service.version** represents the running application version or release. Do not use a request version or client-supplied version as a Resource attribute.

**deployment.environment.name** describes the environment such as development, staging, or production. The environment must come from deployment configuration, not from a request.

**host.name** and Kubernetes attributes provide additional infrastructure context. Only add attributes that are genuinely useful for searching and incident investigation.

Resource attributes apply to all metrics exported from that Resource. Therefore, they must remain consistent throughout the instance's lifetime. If an attribute changes per request, it is not a suitable Resource attribute.

### Resource and Multi-Instance Identity

Suppose three replicas are running together:

| Instance | service.name | service.instance.id | environment |
| --- | --- | --- | --- |
| A | checkout-api | checkout-api-a | production |
| B | checkout-api | checkout-api-b | production |
| C | checkout-api | checkout-api-c | production |

The three instances belong to the same logical service, yet each instance has its own Resource identity. The backend can group by service.name to view the whole service or filter by service.instance.id to investigate a specific replica.

If multiple processes send the same metric with identical Resource attributes and the same set of data point attributes at the same time, they can create metric streams with colliding identities. The OTLP model requires each metric stream to have a single logical writer. Therefore, provide enough Resource attributes to distinguish independent writers, especially the service instance.

## 3. Individual Meter Tags Describe Analytical Dimensions

A tag in Micrometer is a key-value pair attached to a Meter.Id. Tags typically describe dimensions that can vary across measurements within the same service or instance.

Checkout example:

```java
Counter completed = Counter.builder("checkout.completed")
        .description("Number of completed checkouts")
        .baseUnit("orders")
        .tag("channel", "web")
        .tag("result", "success")
        .register(registry);
```

In this example:

- Name `checkout.completed` identifies the type of measurement.
- Tag `channel=web` classifies by channel.
- Tag `result=success` classifies by outcome.
- Base unit `orders` describes the unit.
- The Counter records the number of completions.

If there is also a `mobile` channel, Micrometer registers another meter with the same name but a different tag value. In OTLP, these two meters produce different data point attributes belonging to the same Resource and the appropriate metric stream according to the export model.

### Choosing Tags Based on Measurement Meaning

| Metric group | Possible tags | Illustrative values |
| --- | --- | --- |
| HTTP server request | `method`, `route`, `status` | GET, `/orders/{id}`, 2xx |
| Checkout | `channel`, `result` | web, success |
| Database | `pool`, `operation` | primary, SELECT |
| Cache | `cache`, `operation` | product, hit |
| Queue | `queue`, `result` | invoice, processed |
| Worker | `worker`, `outcome` | image, success |

Tags must have a finite or clearly bounded set of values. Do not attach user ID, order ID, request ID, trace ID, email, session ID, raw URL, or payload content as tags. These values change constantly and cause the number of Meter.Ids to grow rapidly.

### Tags Are Part of the Meter Identity

A meter is identified by its name and tag set. If every call to the builder passes a different tag value, the registry can create a new meter for every combination.

Unsafe example:

```java
Counter.builder("checkout.completed")
        .tag("order.id", orderId)
        .register(registry)
        .increment();
```

If every order has a distinct order ID, the application will create many separate meters. This both increases cardinality and strips the metric of its aggregate meaning.

The appropriate approach is to use bounded dimensions:

```java
Counter.builder("checkout.completed")
        .tag("channel", normalizeChannel(channel))
        .register(registry)
        .increment();
```

If you need to trace a specific order, use traces or controlled logs instead of metric tags.

## 4. Distinguishing Individual Tags from Common Tags

Micrometer allows adding tags directly to individual meters or adding common tags to the registry.

An individual tag describes a dimension meaningful only to one meter:

```java
Timer paymentDuration = Timer.builder("checkout.payment.duration")
        .description("Payment processing duration")
        .tag("provider", "card")
        .tag("result", "success")
        .register(registry);
```

Common tags apply to all meters in the registry:

```java
registry.config().commonTags(
        "region", "ap-southeast-1",
        "cluster", "commerce-prod"
);
```

Common tags help add environment or deployment region dimensions consistently. However, they are still meter tags and become data point attributes in OTLP. They do not automatically become Resource attributes.

| Configuration method | Scope | Location in OTLP |
| --- | --- | --- |
| `Counter.builder(...).tag(...)` | Single meter | Data point attributes |
| `Timer.builder(...).tags(...)` | Single meter | Data point attributes |
| `registry.config().commonTags(...)` | All meters in registry | Data point attributes of each metric |
| `OtlpConfig.resourceAttributes()` | All metrics of the Resource | Resource attributes |

If you want to add `service.name`, `service.instance.id`, or `deployment.environment.name` for all metrics, configure Resource attributes. Do not use common tags as a substitute for Resource identity.

## 5. Configuring Resource Attributes in Standalone Micrometer OTLP

Micrometer provides `OtlpConfig` to configure `OtlpMeterRegistry`. The `resourceAttributes` property is a key-value map applied to all metrics exported from the registry.

Example creating configuration using a Map:

```java
import java.time.Clock;
import java.util.Map;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.registry.otlp.OtlpConfig;
import io.micrometer.registry.otlp.OtlpMeterRegistry;

public final class OtlpMetricsConfiguration {

    public static MeterRegistry createRegistry() {
        Map<String, String> properties = Map.of(
                "url", "http://localhost:4318/v1/metrics",
                "step", "30s",
                "resourceAttributes",
                "service.name=checkout-api,"
                        + "service.namespace=commerce,"
                        + "service.version=1.4.0,"
                        + "deployment.environment.name=production,"
                        + "service.instance.id=checkout-api-01"
        );

        OtlpConfig config = new OtlpConfig() {
            @Override
            public String get(String key) {
                return properties.get(key);
            }
        };

        return new OtlpMeterRegistry(config, Clock.SYSTEM);
    }

    public static void registerCheckoutMetric(MeterRegistry registry) {
        Counter completed = Counter.builder("checkout.completed")
                .description("Number of completed checkouts")
                .baseUnit("orders")
                .tag("channel", "web")
                .tag("result", "success")
                .register(registry);

        completed.increment();
    }
}
```

In this example:

- `url` is the endpoint receiving OTLP metrics over HTTP.
- `step` is the metrics export interval.
- `resourceAttributes` is a comma-separated list of Resource attributes in `key=value` format.
- `channel` and `result` remain meter tags.
- The registry sends Resource attributes along with metric data points when exporting data.

In real applications, do not hardcode the service version, instance ID, or endpoint. Source these values from deployment configuration or environment variables. For `service.instance.id`, each concurrent instance needs a distinct value.

### Micrometer Default Values

Under Micrometer OTLP's default configuration, the Resource typically includes these attributes:

| Key | Default value |
| --- | --- |
| `telemetry.sdk.name` | `io.micrometer` |
| `telemetry.sdk.language` | `java` |
| `telemetry.sdk.version` | micrometer-core version |
| `service.name` | `unknown_service` |

Declare `service.name` explicitly so the backend can distinguish services. If Resource attributes are not configured in OtlpConfig, the default implementation can read `OTEL_RESOURCE_ATTRIBUTES`. The `OTEL_SERVICE_NAME` variable is supported for setting the service name. Check precedence rules for the Micrometer version in use when specifying both configuration and environment variables.

## 6. Configuration in Spring Boot

Spring Boot can auto-configure OtlpMeterRegistry when the `micrometer-registry-otlp` dependency is on the runtime classpath.

With Gradle:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-otlp")
}
```

Configure the endpoint and export interval in `application.properties`:

```properties
management.otlp.metrics.export.url=http://otel-collector:4318/v1/metrics
management.otlp.metrics.export.step=30s
management.otlp.metrics.export.aggregation-temporality=cumulative
```

### Configuring Resource Attributes by Spring Boot Version

Property names for Resource attributes have changed across Spring Boot generations. Use the exact namespace supported by your project's version.

In Spring Boot 3.0 through 3.3, the common property is:

```properties
management.otlp.metrics.export.resource-attributes[service.name]=checkout-api
management.otlp.metrics.export.resource-attributes[service.namespace]=commerce
management.otlp.metrics.export.resource-attributes[service.version]=1.4.0
management.otlp.metrics.export.resource-attributes[deployment.environment.name]=production
management.otlp.metrics.export.resource-attributes[service.instance.id]=checkout-api-01
```

Starting in Spring Boot 3.4, the old property is replaced by shared Resource configuration:

```properties
management.opentelemetry.resource-attributes[service.name]=checkout-api
management.opentelemetry.resource-attributes[service.namespace]=commerce
management.opentelemetry.resource-attributes[service.version]=1.4.0
management.opentelemetry.resource-attributes[deployment.environment.name]=production
management.opentelemetry.resource-attributes[service.instance.id]=checkout-api-01
```

In current Spring Boot versions, the Micrometer OTLP registry does not directly consume the OpenTelemetry SDK `Resource` bean. However, `OTEL_RESOURCE_ATTRIBUTES`, `OTEL_SERVICE_NAME`, and `management.opentelemetry.resource-attributes` are still supported to configure the Resource for OTLP metrics. If an application defines its own Resource bean, do not assume that bean will automatically change the Resource of the Micrometer OTLP registry.

When upgrading Spring Boot, check deprecated application properties and the metadata of the exact version to migrate the configuration namespace. Do not declare both namespaces just to try them out; configuring a single effective source clearly avoids confusion when determining the final value.

### Configuration via Environment Variables

You can pass Resource attributes using standard environment variables:

```bash
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=1.4.0,deployment.environment.name=production,service.instance.id=checkout-api-01
```

`OTEL_RESOURCE_ATTRIBUTES` uses a comma-separated list of key-value pairs. If a value contains special characters outside the allowed range, percent-encode it according to OpenTelemetry rules. Avoid unencoded commas or equals signs in values because they can break parsing.

Environment variables are useful when the same image is deployed across multiple environments. Each environment can supply a different service version, environment, and instance ID without modifying source code.

## 7. Per-Meter Tags in Spring Boot

Business components can inject MeterRegistry and create meters with individual tags:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {

    private final Counter completed;

    public CheckoutMetrics(MeterRegistry registry) {
        this.completed = Counter.builder("checkout.completed")
                .description("Number of completed checkouts")
                .baseUnit("orders")
                .tag("channel", "web")
                .tag("result", "success")
                .register(registry);
    }

    public void checkoutCompleted() {
        completed.increment();
    }
}
```

The `channel` and `result` tags are exported with the metric's data points. The registry's Resource attributes still apply to this metric without needing to be re-added on the builder.

If you want to add common tags for the entire registry:

```java
registry.config().commonTags(
        "region", "ap-southeast-1",
        "cluster", "commerce-prod"
);
```

Keep the distinction clear:

- Resource attributes identify the service and instance.
- Common tags add shared analytical dimensions across all meters.
- Individual tags describe dimensions specific to one meter.
- Name, description, and base unit describe the metric itself.

### Tags from Micrometer Observation

When using Micrometer Observation, key-values are also classified by cardinality:

```java
Observation.createNotStarted("checkout.process", observationRegistry)
        .lowCardinalityKeyValue("channel", "web")
        .lowCardinalityKeyValue("result", "success")
        .highCardinalityKeyValue("order.id", orderId)
        .observe(() -> checkoutService.process(orderId));
```

Low-cardinality key-values are included in metrics and traces. High-cardinality key-values are included only in traces under Observation's default behavior and do not become metric tags. This keeps metric dimensions bounded while still allowing specific requests to be traced.

Do not put `order.id` into low-cardinality key-values. When using meter creation APIs directly, ensure you only register tags with finite value sets.

## 8. Choosing the Right Scope for Each Attribute

A practical question when designing metrics is: does this attribute describe the service, the instance, or a measurement?

| Attribute | Where should it go? | Reason |
| --- | --- | --- |
| Service name | Resource | Stable across all metrics of the service |
| Application version | Resource | Describes the running release |
| Deployment environment | Resource | Distinguishes production, staging, development |
| Instance ID | Resource | Distinguishes metric writers |
| Region | Resource or common tag per system convention | Resource if describing instance location; tag if needed as an intentional metric dimension required by backend |
| HTTP method | Meter tag | Classifies requests by operation |
| Route template | Meter tag | Analyzes latency or request count by endpoint |
| Checkout result | Meter tag | Analyzes success, failure, or rejection |
| Database operation | Meter tag | Classifies SELECT, INSERT, UPDATE |
| Order ID | Do not put in metrics | Identifier specific to a single business transaction |
| Request ID | Do not put in metrics | Identifier specific to a single call |
| Trace ID | Exemplar or trace context | Used to link metrics to traces, not as a dimension |

Region can appear as a Resource attribute or meter tag depending on goals and system conventions. If region describes the deployment location of the instance, Resource is the natural scope. If you need to analyze a metric by region and the backend requires a dimension on the data point, you can use a tag with a bounded set of region values. Do not add the same dimension in multiple places without a clear query reason.

## 9. Cardinality and Tag Cost

Cardinality is the number of distinct combinations of name and tags that form meters or metric streams. Each new tag can multiply the number of combinations by the number of values of that tag.

For example, the `http.server.requests` metric has:

- `method`: 5 values.
- `route`: 30 route templates.
- `status`: 5 status groups.

Maximum combinations:

`5 × 30 × 5 = 750`

If you add a `user.id` tag with 100,000 values, the theoretical combinations can grow up to:

`750 × 100,000 = 75,000,000`

This can increase application memory, export payloads, ingestion volume, and storage costs.

Resource attributes also play a role in metric stream identity. Having a separate Resource per instance is necessary to distinguish data sources, but you should not add per-request changing attributes to the Resource. Resource attributes must remain stable over the instance's lifetime.

### Design Rules

- Use enums or allow-lists for tag values.
- Normalize URLs into route templates.
- Use status groups such as 2xx, 4xx, 5xx when detailed status codes are unnecessary.
- Do not use email, user ID, session ID, request ID, or order ID.
- Do not put tokens, cookies, API keys, request bodies, or exception messages into attributes.
- Only add common tags that are truly needed for queries.
- Set cardinality limits with MeterFilter as an extra safeguard.
- Monitor the number of metric streams after exporting to the collector or backend.

Do not use Resource attributes as a way to bypass cardinality limits. Even though Resource and data point attributes live at different scopes, each new Resource identity still creates additional data streams to manage.

## 10. Verifying Resource and Meter Tag Data in OTLP

Checking at both the Micrometer layer and the OTLP layer confirms that attributes appear in the right places.

### Inspecting Meter.Id

For meters created directly, you can inspect the name and tags via the registry:

```java
Counter completed = Counter.builder("checkout.completed")
        .tag("channel", "web")
        .tag("result", "success")
        .register(registry);

assertThat(completed.getId().getName())
        .isEqualTo("checkout.completed");
assertThat(completed.getId().getTag("channel"))
        .isEqualTo("web");
assertThat(completed.getId().getTag("result"))
        .isEqualTo("success");
```

This test confirms the tags are attached to Meter.Id. It does not prove that Resource attributes are exported.

### Testing OtlpConfig Resource Attributes

You can create an OtlpConfig backed by a Map in a unit test to verify Resource attributes configuration parsing:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import io.micrometer.registry.otlp.OtlpConfig;
import org.junit.jupiter.api.Test;

class OtlpResourceAttributesTest {

    @Test
    void parsesResourceAttributes() {
        Map<String, String> properties = Map.of(
                "resourceAttributes",
                "service.name=checkout-api,"
                        + "deployment.environment.name=production"
        );

        OtlpConfig config = new OtlpConfig() {
            @Override
            public String get(String key) {
                return properties.get(key);
            }
        };

        assertThat(config.resourceAttributes())
                .containsEntry("service.name", "checkout-api")
                .containsEntry(
                        "deployment.environment.name",
                        "production"
                );
    }
}
```

This test verifies that the configuration map is parsed correctly at the OtlpConfig layer. It does not replace real export testing.

### Inspecting Payloads via OpenTelemetry Collector

In a test environment, you can configure the Collector to receive OTLP HTTP and use the debug exporter to inspect the telemetry structure:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    metrics:
      receivers: [otlp]
      exporters: [debug]
```

When the application sends metrics, the debug output helps confirm:

- Resource attributes appear in the metrics Resource.
- Metric name, description, and unit match the instrumentation.
- Meter tags appear in the data point attributes.
- Each instance has an appropriate Resource identity.
- No IDs or sensitive data appear in attributes.

Use the debug exporter only in test environments because the output can be large and contains full metrics metadata. Do not enable detailed verbosity in production without evaluating log volume and access controls.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting `service.name` as a tag on every meter | Repeats service info on every data point and complicates conventions | Place service identity in Resource |
| Using common tags to configure Resource | Assuming common tags become Resource attributes | Use OtlpConfig or Spring Boot Resource configuration |
| Not setting `service.name` | Backend shows `unknown_service` or makes grouping metrics difficult | Declare a stable service name |
| Using the same `service.instance.id` for all replicas | Multiple writers may share the same Resource identity | Assign a unique ID per instance |
| Putting user ID in meter tags | Cardinality spikes sharply | Use traces or controlled logs |
| Putting request ID in Resource | Resource identity changes per request | Keep Resource stable across process lifecycle |
| Changing Resource attributes mid-process | A single process may emit data with inconsistent identity | Initialize Resource attributes from stable config |
| Confusing metric metadata with attributes | Turning unit or description into tags | Use name, description, and base unit in their proper roles |
| Testing only Meter.Id | Fails to catch Resource export configuration errors | Test OtlpConfig and Collector payloads |
| Using old property namespace after upgrading Spring Boot | Resource attributes do not bind as expected | Check deprecated properties and new namespace |

## 12. Design Checklist

Before releasing OTLP metrics, verify:

1. Does Resource have a clear and stable `service.name`?
2. Does each instance have a distinct `service.instance.id`?
3. Are service version and environment sourced from deployment configuration?
4. Do Resource attributes stay unchanged over the instance lifecycle?
5. Do individual meter tags reflect needed analytical dimensions?
6. Are tag values low-cardinality and free of sensitive data?
7. Are common tags properly understood as meter tags?
8. Does the property namespace match the Spring Boot version?
9. Has the OTLP payload been inspected at the Collector or backend?
10. Can the backend group by service, environment, and instance as expected?

## Conclusion

Resource attributes identify the service and instance emitting telemetry; meter tags classify each measurement along dimensions such as route, channel, operation, or result. In OTLP, Resource attributes live in ResourceMetrics, while Micrometer tags become data point attributes. Common tags apply to all meters but still belong to the data point scope.

Place service.name, service.version, environment, and service.instance.id in Resource; place low-cardinality business dimensions in meter tags. Configure according to the Micrometer and Spring Boot version, then inspect payloads at the Collector to verify attributes appear at the right layer. This organization enables the backend to distinguish data sources, aggregate metrics accurately, and keep cardinality within operational limits.

## References

- [Micrometer OTLP Registry](https://docs.micrometer.io/micrometer/reference/implementations/otlp.html) — OtlpConfig configuration, resourceAttributes, metric types, and export.
- [OpenTelemetry Resource Data Model](https://opentelemetry.io/docs/specs/otel/resource/data-model/) — meaning and identity of Resource.
- [OpenTelemetry Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/) — Resource, instrumentation scope, metric stream, and data point attributes.
- [Spring Boot Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — registry, common tags, and OTLP export.
- [Spring Boot Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — Resource attributes and differences between Micrometer metrics and the OpenTelemetry SDK.
