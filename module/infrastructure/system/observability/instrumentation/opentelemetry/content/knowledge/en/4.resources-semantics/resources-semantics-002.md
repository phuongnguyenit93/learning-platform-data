# Distinguishing Resource Attributes and Per-Event Attributes

OpenTelemetry uses attributes to add context to traces, metrics, and logs. However, not all attributes share the same scope. **Resource attributes** describe the entity emitting telemetry, such as a service, process, container, or host. **Per-event attributes** describe a specific operation, measurement, or log record, such as the HTTP method, response status code, order type, or an error that occurred during a single execution.

Placing attributes in the right scope ensures data can be grouped and queried consistently. Putting per-request data into a Resource can attach incorrect context to all telemetry. Putting stable service-identifying information onto every span or log duplicates data and makes analysis harder.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, this topic focuses on Java/Spring Boot applications emitting traces, metrics, and logs via the OpenTelemetry SDK or Java agent and exporting them through a Collector.

## 1. Two Different Questions: Who Emitted the Data and What Event Occurred?

When reading a telemetry record, operators typically need to answer two questions:

- **Who or what component emitted the telemetry?** This is the role of the Resource.
- **What happened during this specific execution?** This is the role of attributes attached to a span, log record, metric measurement, or span event.

For example, the `checkout-service` runs version `2.3.0` in the `production` environment. A specific request uses HTTP method `POST`, processes an `express` order, and ends in an error state. We can represent this as:

| Scope | Attribute | Example Value | Meaning |
| --- | --- | --- | --- |
| Resource | `service.name` | `checkout-service` | Service emitting telemetry |
| Resource | `service.version` | `2.3.0` | Running version |
| Resource | `deployment.environment.name` | `production` | Deployment environment |
| Span | `http.request.method` | `POST` | Method of the specific request |
| Span | `order.type` | `express` | Type of order being processed |
| Span | `error.type` | `PaymentTimeout` | Error type in the operation |
| Log record | `event.name` | `payment.authorization.failed` | Logged event |
| Metric point | `order.channel` | `mobile` | Dimension grouping the measurement |

Resource attributes are scoped to the telemetry-emitting entity. When a service creates many spans and log records, that data can share the same Resource. Event attributes have a narrower scope and change per operation or measurement.

## 2. Resource in OpenTelemetry

A Resource is a collection of attributes describing the entity generating telemetry. The entity can be a logical service, a process, a container, a pod, a virtual machine, or a host. Resources let the backend know where data came from without repeating that information in every event.

Common Resource attributes:

| Attribute | Purpose | Example |
| --- | --- | --- |
| `service.name` | Logical name of the service | `checkout-service` |
| `service.namespace` | Group or domain containing the service | `commerce` |
| `service.version` | Application version | `2.3.0` |
| `service.instance.id` | Identifier of an instance | `checkout-pod-7f8c9` |
| `deployment.environment.name` | Deployment environment | `production` |
| `host.name` | Host name | `node-03` |
| `container.id` | Container identifier | Value provided by the runtime |
| `k8s.namespace.name` | Kubernetes namespace | `commerce` |
| `k8s.pod.name` | Pod name | `checkout-7f8c9d` |
| `cloud.region` | Cloud region | `ap-southeast-1` |

Not every application needs all of these attributes. Choose attributes that accurately reflect the runtime environment and can be collected reliably. For Spring Boot applications, `service.name`, `service.version`, and `deployment.environment.name` are usually a useful starting point.

### 2.1 Resource Has a Stable Scope

A Resource describes the telemetry source over a defined timeframe. In a Spring Boot process, typically every span created from the same `TracerProvider` carries the same Resource. Metrics and logs also have Resources from their respective providers.

A single process can emit many events:

- Request A calls endpoint `POST /orders`.
- Request B calls endpoint `GET /orders/{id}`.
- A background task processes a queue.
- A log records a database connection timeout.
- A metric records the number of active requests.

If all of these are emitted by the same service and the same instance, they can share a Resource. Attributes of each individual operation still differ.

Resource does not mean every attribute is permanently immutable forever. For instance, `service.version` changes when deploying a new version, and `service.instance.id` changes when an instance is replaced. The key point is that Resource attributes describe the identity of the telemetry-emitting entity over the lifecycle that the Resource represents, not individual requests.

### 2.2 How Is a Resource Attached to Telemetry?

In the SDK, a Resource is configured on the provider or corresponding component. When the SDK exports data, the Resource accompanies telemetry records managed by that provider. The backend can use the Resource to filter or group data by service, version, instance, and environment.

The Java agent usually creates the Resource automatically from configured values and environment details it detects. If configuring the SDK manually in an application, the development team can create an explicit Resource and attach it to the provider.

Illustrative example with the OpenTelemetry Java SDK:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;

Resource resource = Resource.getDefault().merge(
    Resource.create(
        Attributes.of(
            AttributeKey.stringKey("service.name"), "checkout-service",
            AttributeKey.stringKey("service.version"), "2.3.0",
            AttributeKey.stringKey("deployment.environment.name"), "production",
            AttributeKey.stringKey("service.namespace"), "commerce"
        )
    )
);

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .setResource(resource)
    .build();
```

This example shows that the default Resource can be merged with attributes declared by the application. In a real application, you must manage the provider lifecycle and close it when the process stops. If the Java agent or Spring Boot starter already manages the SDK, use that mechanism's configuration instead of creating an independent `TracerProvider` for each service.

## 3. Per-Event Attributes

Event attributes describe an operation, a record, or a measurement. In OpenTelemetry, attributes can appear in multiple places, each with its own semantics.

| Attachment Point | Scope | Example |
| --- | --- | --- |
| Span attributes | One span | `http.request.method=POST` |
| Span event attributes | One event inside a span | `retry.number=2` |
| Log record attributes | One log record | `payment.provider=bank-a` |
| Metric measurement attributes | Recorded measurement and aggregated data points | `order.channel=mobile` |
| Resource attributes | Telemetry-emitting entity | `service.name=checkout-service` |

### 3.1 Span Attributes

Span attributes describe the operation represented by the span. They can indicate the endpoint, HTTP method, database operation name, business category, status, or error cause.

Example:

```java
span.setAttribute("order.type", "express");
span.setAttribute("order.payment.method", "card");
span.setAttribute("inventory.reservation.result", "success");
```

These attributes apply only to the span being updated. Another span in the same process may carry different values. Do not put `order.type` or `payment.method` into the Resource because they are operation data, not service identity.

Span attributes are well suited for investigating a specific trace. However, limit their count, size, and sensitivity. Avoid recording entire request bodies, query statements containing user data, or secret identifiers.

### 3.2 Span Event Attributes

A span can contain events marking significant milestones within an operation. An event has a name, timestamp, and its own set of attributes.

For example, a payment processing span can record a `payment.retry` event when the system retries:

```java
span.addEvent(
    "payment.retry",
    Attributes.of(
        AttributeKey.longKey("retry.number"), 2L,
        AttributeKey.stringKey("retry.reason"), "temporary_unavailable"
    )
);
```

Here, `retry.number` describes the specific retry attempt. It is not a Resource attribute and not necessarily a general attribute of the whole span. When a span has multiple events, each event can carry a different set of attributes.

Events are useful for recording meaningful milestones without creating a child span for every minor detail. If an operation has its own duration, start/end boundaries, and needs a clear parent-child relationship, a child span may be more appropriate.

### 3.3 Log Record Attributes

A log record describes an event logged at a point in time. Attributes add structured details to the log, such as component name, error type, result code, or operation name.

For example, a payment failure log might carry:

```text
event.name = payment.authorization.failed
payment.provider = bank-a
error.type = PaymentTimeout
retry.number = 2
```

When a log is emitted within the context of an active span, the log record can carry the trace ID and span ID to correlate with the trace. Trace context and log attributes still have distinct roles: trace ID links the record to the execution flow; attributes explain the log event.

Avoid repeating all Resource attributes inside the log payload if the pipeline already preserves the Resource. Repeating them bloats logs and causes discrepancies if one source updates the service name while another does not.

### 3.4 Metric Measurement Attributes

Metric attributes are dimensions for grouping measurements. For example, a Counter counting orders can record measurements with the `order.channel` or `order.result` attribute.

```java
Counter processedOrders = meter
    .counterBuilder("orders.processed")
    .setDescription("Number of orders processed")
    .setUnit("{order}")
    .build();

processedOrders.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("order.channel"), "mobile",
        AttributeKey.stringKey("order.result"), "success"
    )
);
```

The backend can aggregate order counts by channel or result. These attributes become metric dimensions after aggregation. Adding `order.id` could create a separate time series per order, causing cardinality to grow rapidly.

Metric attributes must be chosen more strictly than span attributes because each attribute combination can create a separate time series. Prefer small, stable value sets such as `payment.method`, `region`, or `result` when genuinely needed.

## 4. Distinguishing Resource, Context, and Instrumentation Scope

A Resource is neither trace context nor instrumentation scope. These three concepts often appear together in telemetry but answer different questions.

| Concept | Question Answered | Example |
| --- | --- | --- |
| Resource | Which entity emitted the telemetry? | `service.name=checkout-service` |
| Context | Which trace/span does the current operation belong to? | Trace ID, span ID, baggage |
| Instrumentation scope | Which library created the telemetry? | `com.example.checkout`, version `1.2.0` |

**Resource** is typically tied to the service or process. **Context** carries execution context across thread, request, and service boundaries. **Instrumentation scope** identifies the library or instrumentation component that emitted the telemetry.

For example, a span can simultaneously have:

- Resource: `service.name=checkout-service`, `service.version=2.3.0`.
- Context: trace ID and span ID of the current request.
- Instrumentation scope: `com.example.checkout`, version `1.2.0`.
- Span attributes: `order.type=express`, `http.request.method=POST`.

Do not put trace ID into the Resource because trace ID changes with every trace. Do not put the instrumentation library name into the Resource if the goal is to identify the library-level telemetry origin; that is the role of instrumentation scope.

Resources are also not automatically propagated via HTTP headers like trace context. When service A calls service B, trace context can be injected so B continues the trace. Service B still emits telemetry with its own Resource, such as `service.name=payment-service`. Consequently, a single trace can contain spans from multiple different Resources.

## 5. Applying Semantic Conventions at the Right Scope

Semantic conventions are standardized rules for attribute names, span names, metrics, and data structures for technologies or business domains. Conventions allow the backend to query data uniformly across applications.

Some examples:

| Scope | Convention Attribute | Purpose |
| --- | --- | --- |
| Resource | `service.name` | Identify service |
| Resource | `service.version` | Identify version |
| Resource | `deployment.environment.name` | Identify environment |
| HTTP span | `http.request.method` | Request method |
| HTTP span | `http.response.status_code` | Response status code |
| HTTP span | `url.path` | URL path per applicable convention |
| Database span | `db.system.name` | Database management system |
| Error | `error.type` | Error type |

Attribute names and stability status can change across semantic convention versions. When implementing, consult the conventions for your OpenTelemetry version and avoid inventing replacement names if an equivalent standard attribute exists.

Semantic conventions do not determine whether an attribute is a Resource or span attribute solely from its name. Scope is determined by the attribute definition. For example, `service.name` is a Resource attribute; `http.request.method` belongs to HTTP operation context. Attaching an attribute with the right name but wrong scope still produces confusing data or breaks queries.

## 6. How to Decide Whether an Attribute Belongs to Resource or Event

Before adding an attribute, ask yourself:

1. Does this value describe the service or instance emitting telemetry over the Resource's lifetime?
2. Does this value change between requests, spans, logs, or measurements?
3. Do operators want to filter data by emission source or by the operation that occurred?
4. Does this attribute have high cardinality or contain sensitive data?
5. Do semantic conventions already define a name and scope for this attribute?

You can apply the following practical rules:

| Question | Use |
| --- | --- |
| Which service emitted the data? | Resource: `service.name` |
| Which service version is running? | Resource: `service.version` |
| Which instance or pod emitted the data? | Resource: `service.instance.id`, `k8s.pod.name` |
| Which HTTP method did the request use? | Span attribute |
| Why did a payment operation fail? | Span attribute or log attribute |
| By which sales channel should the metric be grouped? | Metric measurement attribute |
| Which retry attempt is this inside the span? | Span event attribute or span attribute depending on semantics |
| Which instrumentation library created the span? | Instrumentation scope |

If a value changes per request or per event, it is usually not a Resource attribute. If a value identifies the service, instance, or environment emitting telemetry, Resource is usually the right place.

## 7. Configuring Resources in Java/Spring Boot

When using the OpenTelemetry Java agent, Resources can be configured via environment variables:

```bash
OTEL_SERVICE_NAME=checkout-service
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.3.0,deployment.environment.name=production
```

`OTEL_SERVICE_NAME` sets the logical service name. `OTEL_RESOURCE_ATTRIBUTES` adds other Resource attributes. Under OpenTelemetry configuration rules, `OTEL_SERVICE_NAME` takes precedence for `service.name` if there is a conflict with the same attribute inside `OTEL_RESOURCE_ATTRIBUTES`.

With the Java agent, these variables can be passed into the container or deployment configuration. With a self-managed SDK in a Spring Boot application, the Resource can be built in configuration beans and attached to providers. Avoid letting both the agent and a custom SDK emit telemetry independently if the goal is a unified pipeline.

### 7.1 Distinguishing service.name and service.instance.id

These two attributes are often confused:

- `service.name` identifies the logical service. All replicas of the same service should use the same name.
- `service.instance.id` distinguishes each instance. Each replica or process can have its own value.

Example:

| Instance | `service.name` | `service.instance.id` |
| --- | --- | --- |
| Pod A | `checkout-service` | `checkout-7f8c9` |
| Pod B | `checkout-service` | `checkout-4b2d1` |
| Pod C | `checkout-service` | `checkout-a83e0` |

If you put the pod name into `service.name`, the backend may treat every pod as a distinct service, fragmenting dashboards and alerts. If you use the same instance ID for all replicas, operators will have difficulty identifying which instance caused an error.

### 7.2 Environment and Version

`deployment.environment.name` distinguishes `staging`, `production`, or other environments according to organizational conventions. `service.version` enables comparing behavior across releases.

Do not append build timestamps or commit hashes to `service.name`. Those belong to version or deployment metadata if needed. The service name must remain stable so dashboards and alerts can track it across multiple releases.

## 8. Cardinality and Data Cost

Cardinality is the number of attribute value combinations that can appear in data. This is especially critical for metrics because each attribute combination can create a separate series.

Suppose metric `http.server.request.duration` has two attributes:

- `http.request.method`: 4 values.
- `http.response.status_code`: 5 value groups.

The maximum number of combinations across these two dimensions is 20. Adding `user.id` with 100,000 values increases the theoretical combinations up to 2,000,000. Storage and query costs rise very quickly.

Resource attributes can also affect how the backend partitions or groups data. For example, `service.instance.id` can create many instance-level groups, which is intentional when replica analysis is needed. Avoid adding per-request changing values to the Resource because they stop the Resource from describing a stable entity.

Control guidelines:

- Do not use request ID, user ID, order ID, or session ID as metric attributes.
- Do not put full URLs with query strings or identifiers into span names.
- Use route templates instead of paths containing actual IDs when appropriate.
- Limit attribute lengths and counts on spans, logs, and events.
- Keep only Resource attributes needed for identification and environment analysis.
- Evaluate cardinality before adding a new dimension to a metric.

Span attributes can tolerate somewhat higher distinctness than metric dimensions, but must still obey storage limits, privacy policies, and backend cost constraints.

## 9. Processing Resources and Attributes in the Collector

The OpenTelemetry Collector provides processors to modify data before exporting to the backend. You must distinguish operations on the Resource from operations on span, log, or metric attributes.

- **Resource processor** operates on Resource attributes, such as adding or updating `deployment.environment.name`.
- **Attributes processor** operates on span, log record, or data point attributes depending on pipeline and configuration.
- **Transform processor** enables transforming data using expressions and signal context.
- **Filter processor** can drop telemetry based on matching conditions.

Illustrative Resource processor configuration:

```yaml
processors:
  resource/add_environment:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource/add_environment, batch]
      exporters: [otlp/backend]
```

This snippet illustrates the processor and traces pipeline; receivers, exporters, and other components must be declared in a full deployment configuration. The processor must be included in the running Collector distribution.

Add a Resource attribute in the Collector only when the value genuinely applies to the processed telemetry source. If a gateway receives telemetry from multiple environments or services, hardcoding `production` for all data corrupts the dataset. It is better to pass accurate Resources from the application or use infrastructure-appropriate metadata detectors.

Do not use the Resource processor to turn request attributes into Resource attributes. For instance, `http.request.method` must stay on the request span, not become a service-identifying attribute.

## 10. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting `request.id` in Resource | Resource changes per request, making grouping difficult | Attach to span or log record if policy allows |
| Using pod name as `service.name` | Each replica is treated as a distinct service | Use logical service name and separate instance ID |
| Manually adding `service.version` to every span | Duplicates data and easily drifts across spans | Put it on the Resource |
| Putting `user.id` in metric attributes | Cardinality spikes and personal data may leak | Use bounded-domain dimensions; consider controlled traces/logs |
| Putting trace ID in Resource | All traces may be misattributed to one source identifier | Trace ID belongs to Span Context |
| Confusing instrumentation scope with Resource | Loses ability to identify which library produced telemetry | Use instrumentation scope name/version |
| Recording the same attribute in multiple scopes | Queries cannot determine which value is authoritative | Establish one canonical scope per semantics |
| Hardcoding environment at a Collector gateway | Data from multiple environments is misclassified | Attach accurate metadata at the source or via detector |

Another common mistake is treating Resource attributes and span attributes as two arbitrary interchangeable maps. Even though both are key-value pairs, they have different lifecycles, scopes, and purposes. Backends may provide distinct query syntax for each scope; attaching to the wrong scope causes queries not to return expected data.

## 11. End-to-End Example: One Request Generating Multiple Signals

Suppose a `POST /orders` request arrives at `checkout-service`, processes an express order, calls the payment service, and records a successful outcome.

Process Resource:

```text
service.name = checkout-service
service.namespace = commerce
service.version = 2.3.0
deployment.environment.name = production
service.instance.id = checkout-7f8c9
```

Request server span:

```text
name = POST /orders
http.request.method = POST
http.response.status_code = 201
order.type = express
```

Client span calling payment service:

```text
name = POST payment authorization
server.address = payment-service
payment.method = card
```

Span event on order confirmation:

```text
event.name = order.confirmed
order.result = success
```

Log record:

```text
event.name = order.confirmed
order.channel = mobile
trace_id = <trace-id>
span_id = <span-id>
```

Metric measurement:

```text
metric = orders.processed
value = 1
attributes:
  order.channel = mobile
  order.result = success
```

Spans from `checkout-service` carry the checkout service's Resource. Spans emitted by `payment-service` carry the payment service's Resource. They can still belong to the same trace via context propagation. Metrics and logs also carry the Resource of the entity emitting them, while attributes describe the corresponding operation or measurement.

By separating scopes properly, operators can filter all telemetry by `service.name`, compare versions via `service.version`, inspect failed requests via span attributes, and compute order ratios by `order.channel` using metric attributes.

## 12. Attribute Design Checklist

Before emitting a new attribute, verify:

- [ ] Does the attribute describe the telemetry-emitting entity or a specific event?
- [ ] If it is a Resource attribute, is the value stable over the service/instance lifecycle?
- [ ] If it is an event attribute, is it attached to the right span, span event, log record, or metric measurement?
- [ ] Do the name and data type follow semantic conventions?
- [ ] Are Resource attributes unnecessarily duplicated across every span or log?
- [ ] Do metric attributes have bounded cardinality?
- [ ] Does it contain tokens, personal data, or sensitive information?
- [ ] Do Java/Spring Boot services use consistent naming and value conventions?
- [ ] Is the Collector transforming data at the right scope?
- [ ] Can the backend query and group data for operational purposes?

Resource attributes identify the telemetry source consistently; per-event attributes explain what happened in a specific operation or measurement. Keeping this boundary clear allows Java/Spring Boot traces, metrics, and logs to be grouped by service and environment while retaining enough detail for cross-service request diagnostics.
