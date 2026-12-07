# Attribute Combinations (Cardinality) and Series Limits

Metrics help operations teams track trends such as request counts, error rates, latency, and pending tasks. However, a single metric can generate huge numbers of data series if each measurement attaches attributes with too many distinct values. As the number of attribute combinations grows rapidly, memory, storage, query cost, and export overhead rise alongside it. This phenomenon is commonly called **high cardinality**.

In the OpenTelemetry Java SDK, a cardinality limit caps the number of distinct attribute sets aggregated for a metric stream. When that limit is exceeded, the SDK uses an overflow attribute set to merge measurements beyond the threshold. This mechanism protects resources, though it sacrifices separate analysis across the merged attribute values. Therefore, attribute design and limit configuration must be addressed when designing metrics.

## What is Cardinality?

Every time a metric is recorded, the application can attach an attribute set. Measurements sharing the same metric stream and identical attribute set are aggregated into the same data point during a collection interval. Each distinct attribute set can produce a separate time series in the backend.

For example, a counter `http.server.request.count` has two attributes:

```text
http.request.method = GET | POST
http.response.status_code = 200 | 400 | 500
```

Considering only these two attributes, there are at most (2 \times 3 = 6) combinations. Adding `http.route` with 40 distinct routes increases the maximum combinations to (2 \times 3 \times 40 = 240). Adding `user.id` with hundreds of thousands of values causes combinations to explode rapidly.

Cardinality is not just the number of values of a single attribute. It is the number of distinct attribute combinations appearing in a metric stream. A metric with three attributes, each having only a few values, can still produce many combinations when those dimensions multiply together.

## Metric Series and Data Dimensions

In metrics systems, a data series is typically identified by metric name together with data point dimensions/labels; the backend may also add Resource attributes and emitter metadata into separate labels or metadata. In OpenTelemetry, distinguish:

- **Metric instrument:** defines the measurement, such as counter `orders.created` or histogram `http.server.request.duration`.
- **Data point attributes:** dimensions varying per recording, such as `order.channel` or `http.response.status_code`.
- **Resource attributes:** identify the entity emitting telemetry, such as `service.name`, `service.version`, and `deployment.environment.name`.
- **Instrumentation scope:** identifies the library or component creating the metric.
- **Metric stream:** metric data after the SDK applies Views, aggregation, and corresponding Resource/scope.

The SDK cardinality limit applies to the number of attribute sets aggregated within a metric stream. The backend may enforce additional ingestion limits or series caps per tenant, metric, project, or cluster. Thus, staying under the SDK limit does not guarantee total backend series will remain under backend limits.

## Why Unbounded Attributes Cause High Cardinality

The following attributes typically have huge, continuously changing value sets:

| Risky attribute | Why cardinality is high | Better design |
| --- | --- | --- |
| `user.id` | Every user can produce a unique value. | Group by account tier or channel if aggregate analysis is needed. |
| `order.id` | Almost every order is a new value. | Use aggregate metrics by order status or order type. |
| `request.id` / `trace_id` | Every request/trace has a unique identifier. | Use traces to investigate individual requests; never use as metric dimensions. |
| `session.id` | User sessions rotate continuously. | Use session groups or normalized behavior categories. |
| Raw URL path | `/orders/123`, `/orders/124` create distinct values. | Use route templates like `/orders/{orderId}` per Semantic Conventions. |
| `exception.message` | Messages may contain IDs, input payloads, or stack-specific text. | Use exception type or bounded error categories. |
| Literal SQL query | Queries may contain varying literals or parameters. | Use normalized operation/statement summaries per data policy. |

Metrics should answer aggregate questions like "what is the error rate by route?" or "how does latency change by HTTP method?". Traces and logs are better suited when locating a specific request, order, or failure. Do not turn every trace/log identifier into metric attributes.

## Estimating Cardinality Before Instrumenting

Before adding attributes to an instrument, list the possible values for each dimension. If dimensions are independent, the product of their value counts is an upper bound on combinations:

```text
method:       4 values
route:       25 values
status_code:  6 values
region:       5 values

Max estimate = 4 x 25 x 6 x 5 = 3,000 combinations
```

This is a conservative estimate; some combinations may never occur in practice. However, it highlights whether a metric could exceed default thresholds before deployment. Adding a `customer.id` dimension with tens of thousands of values could push cardinality into tens of millions of combinations.

When evaluating, account for:

- Maximum and practical value counts of each attribute.
- Which dimensions frequently co-occur on the same instrument.
- Number of services/instances/environments emitting the metric.
- Number of metric instruments and how histograms/aggregations are stored by the backend.
- Number of environments and retention duration.

Resource attributes like `service.instance.id` can multiply total series counts when backends split data per replica. This may be an operationally necessary dimension, but should be used deliberately. Avoid duplicating the same information in both Resource and data point attributes without a clear query need.

## Cardinality Limits in the OpenTelemetry SDK

The OpenTelemetry Metrics SDK specifies a cardinality limit per metric stream. The default limit in the SDK specification is **2,000 attribute sets per metric stream**, unless overridden by the SDK or View configuration. This is a per-stream limit, not a 2,000-series budget for the entire application or backend. The OpenTelemetry Java SDK supports configuring this limit via View.

When the number of attribute sets exceeds the limit, the SDK avoids creating unbounded separate data points. Measurements beyond the cap are merged into an overflow attribute set marked with a special attribute:

```text
otel.metric.overflow = true
```

The overflow set holds the aggregation of measurements exceeding the cap instead of preserving each original attribute combination. This bounds data point counts while sacrificing per-value breakdown for collapsed attributes. Backends may display a single overflow series in place of many individual series.

Overflow is not an export failure. It is an SDK cardinality protection mechanism. If it appears frequently, review your attributes, instruments, and limits rather than blindly raising the limit to keep all series.

## Configuring Limits via View in the Java SDK

Views allow configuring how the SDK creates a metric stream from an instrument. You can set a cardinality limit for a specific instrument using `InstrumentSelector` and `View`:

```java
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.View;

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
        .registerView(
                InstrumentSelector.builder()
                        .setInstrumentName("http.server.request.duration")
                        .build(),
                View.builder()
                        .setCardinalityLimit(500)
                        .build())
        .build();
```

This example sets a limit of 500 attribute sets for the selected metric. The instrument name must match the actual name created by application code or instrumentation libraries. In production, configure Views where `SdkMeterProvider` is initialized, before the application emits metrics.

You can use a broader selector to apply a rule to a group of instruments. However, setting the limit too low can collapse useful dimensions into overflow; setting it too high undermines memory and backend protection. Choose a value based on attribute estimates, real traffic, and system ingestion limits.

## Reducing Cardinality Through Attribute Design

The first fix is usually changing the attribute set rather than increasing limits. Practical techniques:

1. **Use bounded value domains:** `order.channel=web|mobile|store` instead of `customer.id`.
2. **Use route templates:** `/orders/{orderId}` instead of URL paths containing real IDs.
3. **Normalize errors:** use `exception.type` or `error.category` instead of free-form error messages.
4. **Keep request identifiers out of metrics:** trace IDs and request IDs belong in traces/logs.
5. **Keep only necessary dimensions:** add attributes only when tied to a specific operational question.
6. **Use Views to restrict or drop unneeded dimensions:** shape streams to match query needs while checking API support in your SDK version.
7. **Separate metrics with different goals:** do not stuff every analytical dimension onto a single instrument.

For instance, instead of recording metrics by `user.id`, you can classify requests by `user.tier` using fixed values like `free`, `standard`, `enterprise`. Do this only if that grouping is meaningful and permitted for observability goals.

## Cardinality Across Instrument Types

Cardinality affects all instrument types because data points are distinguished by attributes:

| Instrument | Example | Cardinality risk |
| --- | --- | --- |
| Counter | `orders.created` | Every `order.id` creates a new combination. |
| Histogram | `http.server.request.duration` | Combining route, method, status, and tenant can create many streams/series. |
| UpDownCounter | `worker.active_tasks` | Attaching task ID or worker request ID as a dimension multiplies combinations. |
| ObservableGauge | `queue.depth` | Attaching arbitrary queue names or unbounded tenants raises cardinality. |
| ObservableCounter | `cache.evictions` | Cache key or item key labels can generate excessive series. |

Histograms may be stored by backends as multiple internal series such as buckets, sum, and count. Consequently, the actual cost of a histogram can exceed that of a counter with the same number of attribute combinations, depending on export format and backend. The SDK's cardinality limit bounds the attribute sets aggregated for the metric stream—not a guarantee on the final number of series stored by the backend.

## Monitoring Overflow and Backend Limits

When `otel.metric.overflow=true` appears on a data point, it signals that the SDK collapsed measurements due to hitting the cardinality limit. Locate which instrument triggered overflow and identify which attribute has an overly wide value domain.

Investigation workflow:

1. Find the metric stream containing overflow data points.
2. Inspect the instrument name, instrument type, Resource, and instrumentation scope.
3. List the metric's attributes and estimate value counts per dimension.
4. Identify attributes with unbounded values or combinations creating high cardinality.
5. Normalize/remove unneeded dimensions or apply an appropriate View.
6. Re-run with representative traffic and check data point/series counts in Collector and backend.

If the backend reports exceeding limits while the SDK shows no overflow, the cause may lie in total service instances, multiple metric streams, Resource dimensions, or backend policies. Never assume the SDK's per-stream cardinality limit acts as a global limit across the whole system.

## Testing Cardinality in Java/Spring Boot

You can test in a test environment using a metric and controlled value set. For example, create a counter with a `tenant` attribute having more values than the configured limit:

```java
LongCounter requests = meter.counterBuilder("app.requests")
        .build();

for (int i = 0; i < 1000; i++) {
    requests.add(1, Attributes.of(
            AttributeKey.stringKey("tenant"), "tenant-" + i));
}
```

If a View sets a cardinality limit lower than the generated combinations, the SDK keeps up to the capped number of attribute sets and merges excess measurements into the overflow aggregation. Tests should assert that total measurements remain preserved according to aggregation rules while excess individual attribute values are no longer broken out separately.

During testing, use test readers/exporters or the Collector debug exporter. Do not generate millions of series in production to test limits. Monitor memory, collection time, and actual data point counts.

## Checklist for Designing Safe-Cardinality Metrics

- Define the operational question the metric must answer.
- Estimate value counts and combinations for each attribute set.
- Do not use user ID, order ID, request ID, trace ID, or session ID as metric dimensions.
- Use route templates and normalized error categories instead of free-form strings.
- Distinguish Resource attributes from data point attributes.
- Set View cardinality limits in the SDK when metric streams need protection.
- Monitor `otel.metric.overflow=true` and investigate instruments triggering overflow.
- Also verify Collector and backend ingestion/series limits.
- Account for the impact of histograms, instance counts, and retention windows.
- Test with representative traffic before broad rollout.

Cardinality is a data design decision, not merely a configuration parameter. For Java/Spring Boot applications, favor attributes with bounded value domains, use traces/logs for per-request identifiers, and configure appropriate cardinality limits via View. Overflow lets the SDK enforce resource bounds when combinations exceed limits, though merged data cannot be broken back down by original values. Good upfront design keeps metrics useful, stable, and operationally cost-predictable.
