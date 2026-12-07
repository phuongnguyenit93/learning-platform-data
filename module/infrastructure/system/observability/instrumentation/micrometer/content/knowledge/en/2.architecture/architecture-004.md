# From One Meter in the Application to Multiple Series in the Receiving System

When adding a `Counter` or `Timer` to an application, we often assume we are creating a single metric. However, the data received by the monitoring system can consist of multiple time series for a single instrumentation point. One meter can be registered with multiple tag sets; moreover, distribution meters like `Timer` can export multiple statistics such as observation count, total time, maximum value, and histogram buckets.

To read operational metrics accurately, you need to follow the full path: application code creates a meter, `MeterRegistry` manages the meter, a specialized registry converts and exports the data, and the receiving system stores time series by metric name and labels. Understanding this path also helps control cardinality before a small code change causes a sharp spike in collected and stored data volume.

## Objectives

After this lesson, you will be able to:

- Distinguish meter, meter ID, measurement, and time series.
- Describe the roles of `MeterRegistry`, export registries, and the monitoring backend.
- Explain why one instrumentation point can produce multiple meter IDs or multiple time series.
- Identify factors that increase cardinality and choose tags with finite value domains.
- Trace data from Java code to a Prometheus endpoint or OTLP stream.

## Four Concepts to Separate

| Concept | Meaning | Example |
|---|---|---|
| Meter | Instrument measuring a meaningful quantity in the application | `Counter` counting orders; `Timer` measuring processing duration |
| Meter ID | Identity distinguishing a meter in the registry, primarily based on name and tag set | `orders.created` with `channel=web` |
| Measurement | Value or statistic provided by a meter upon collection | Counter value; count and total time of a timer |
| Time series | Sequence of timestamped data points distinguished by the backend via metric name and label set | `orders_created_total{channel="web"}` |

A meter is an instrumentation concept on the application side. A time series is how the receiving system stores and queries data. These two concepts are directly related, yet they do not have a one-to-one mapping.

## Path of a Meter

```mermaid
flowchart LR
    A[Java code creates or updates meter] --> B[MeterRegistry]
    B --> C[Specialized registry]
    C --> D[Format and export metrics]
    D --> E[Collector or receiving endpoint]
    E --> F[Time series store]
    F --> G[Query, dashboard, and alert]
    B --> H[MeterFilter and common tags]
    H --> C
```

### 1. Application code records events or state

The application selects a meter based on the semantics of the quantity to measure:

- `Counter` is for event occurrence counts and only increases.
- `Gauge` represents a current value that can go up or down, such as the number of queued tasks.
- `Timer` records the duration and count of an operation.
- `DistributionSummary` records the distribution of a quantity that is not necessarily time, such as payload size.

For example, an e-commerce application counts orders created by sales channel:

```java
@Component
public class OrderMetrics {
    private final MeterRegistry registry;

    public OrderMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void orderCreated(String channel) {
        registry.counter(
            "orders.created",
            "channel", normalizeChannel(channel)
        ).increment();
    }

    private String normalizeChannel(String channel) {
        if (channel == null) {
            return "other";
        }
        return switch (channel) {
            case "web", "store", "partner" -> channel;
            default -> "other";
        };
    }
}
```

`MeterRegistry` is provided by Spring Boot as a bean when the application integrates Actuator and a suitable registry. Business code only needs to use the common Micrometer API; it does not have to format Prometheus lines or send HTTP requests directly to the monitoring system.

The `registry.counter(...)` call looks up or registers a meter with the matching name and tag set. When the same name and tags are requested multiple times, the registry reuses the already registered meter. When the `channel` value differs, each tag combination creates a separate meter ID. In the example above, `web`, `store`, `partner`, and `other` are four finite values that can appear.

### 2. MeterRegistry manages meters

`MeterRegistry` is the point for registering and accessing the set of meters in the application. Micrometer's common API keeps instrumentation loosely coupled to backend vendors. The registry is also where rules applied to meters are configured, for example:

- Attaching common tags such as `application`, `environment`, or `region`.
- Rejecting disallowed meters or tags.
- Renaming meters or normalizing tags using `MeterFilter`.
- Configuring distribution collection for `Timer` and `DistributionSummary`.

An application can use `SimpleMeterRegistry` for in-memory testing, or a specialized registry to export data. `CompositeMeterRegistry` can forward the same recording to multiple child registries, such as serving Prometheus while also sending data to an OTLP receiver. In that case, the same instrumentation in code can appear at multiple destinations, following the naming and unit conventions of each registry.

### 3. Specialized registry converts and exports data

Micrometer provides a shared API and meter model; each registry implements a representation suited to its receiving system. For example:

- `PrometheusMeterRegistry` exposes data in Prometheus format for Prometheus to scrape.
- An OTLP registry converts data into the OpenTelemetry Protocol to send to a collector or compatible endpoint.
- Other registries may use periodic push mechanisms or proprietary protocols.

A registry may normalize names, units, and data types upon export. Thus a name written in Java like `orders.created` does not necessarily appear verbatim in the backend. Prometheus typically uses underscore-separated naming conventions and suffixes indicating metric type or unit. Inspect actual data at the endpoint or in the backend instead of inferring the final name solely from the name in code.

With Spring Boot, a common Prometheus setup requires the Actuator and Prometheus registry dependencies, followed by exposing the necessary endpoint:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

When the application runs, the `/actuator/prometheus` endpoint allows Prometheus to pull data if the endpoint is enabled and reachable by the monitoring network. With OTLP, the application typically sends data to a collector; the collector can process, route, or forward it to a storage backend.

### 4. Receiving system stores time series

On the Prometheus side, a time series is identified by a metric name and a set of labels. Each data point carries a value along with a timestamp. In other receiving systems, terminology and storage models may differ, but the principle of distinguishing data by metric name and accompanying attributes remains crucial.

Metrics with the same name but `channel="web"` and `channel="store"` are two separate time series. The backend can group them during queries by dropping or aggregating over labels, yet they remain two distinct series in stored data.

## Why Can One Meter Create Multiple Time Series?

There are two main causes to examine separately.

### Multiple tag combinations create multiple meter IDs

Returning to `orders.created`: if the application records orders from two channels, illustrative Prometheus output might look like this:

```text
# TYPE orders_created_total counter
orders_created_total{channel="web"} 12
orders_created_total{channel="store"} 7
```

This is one metric family with two time series because the label sets differ. In Micrometer, those two tag sets also correspond to two meter IDs. If the application subsequently adds a `region` tag, each channel can split into multiple series for each observed region.

Conceptually, meter identity is formed from the name and tag set. Tag order should not be relied upon to carry different meanings; `channel=web` and `region=apac` describe the same set of attributes regardless of declaration order. Meter type, description, and unit provide additional semantics for processing and exporting data.

### A distribution meter has multiple statistics

`Timer` is one meter, yet it does not emit just a single number. At a minimum, it tracks observation count and total duration. Depending on the registry and distribution configuration, exported data may also include max value, histogram buckets, or percentiles.

For example, a `Timer` measuring payment processing duration:

```java
Timer paymentTimer = Timer.builder("payment.processing")
    .description("Payment processing duration")
    .tag("provider", "card")
    .publishPercentileHistogram()
    .register(registry);

paymentTimer.record(() -> paymentGateway.charge(command));
```

With the same meter ID `payment.processing` and `provider=card`, Prometheus might receive series in the following illustrative form:

```text
payment_processing_seconds_count{provider="card"} 20
payment_processing_seconds_sum{provider="card"} 5.8
payment_processing_seconds_bucket{provider="card",le="0.1"} 8
payment_processing_seconds_bucket{provider="card",le="0.5"} 17
payment_processing_seconds_bucket{provider="card",le="+Inf"} 20
```

This is a simplified example showing the relationship between one timer and multiple series; exact names, bucket counts, and series depend on the registry, version, and actual configuration. `count` indicates the number of recordings, `sum` is the total duration, and buckets indicate how many recordings had a duration less than or equal to a threshold. If client-side percentiles are enabled, the registry may export additional percentile series; percentiles calculated per instance generally cannot be summed or averaged to produce accurate cluster-wide percentiles. Histogram buckets are better suited when aggregating distributions across multiple instances.

`DistributionSummary` follows a similar model but records arbitrary numeric values rather than durations. For instance, a summary measuring payload size can export count, sum, and a size histogram. Therefore, when estimating series count in the backend, account for both the number of tag combinations and the number of statistics produced by the meter.

A rough estimate can be made as:

```text
number of time series ≈ actual tag combinations × statistic series per meter ID
```

This estimates a single metric family; the application-wide total is the sum of contributions across all meter families, registries, and collected instances. Bucket counts, percentiles, common tags, and replica counts can all increase that number further.

## Cardinality: The Hidden Cost of Tags

Cardinality is the number of distinct time series. For a metric with multiple tags, each observed combination of tag values can create a series. If a metric has 100 routes, 5 methods, 10 status codes, and 20 instances, the maximum combinations by multiplying the value domains is:

```text
100 × 5 × 10 × 20 = 100,000 combinations
```

Not every combination will necessarily occur, but this multiplication shows how a single tag with a large value domain can amplify series counts very quickly. If the meter is a histogram, each combination also produces multiple buckets along with count and sum series.

Tags are generally safe when their value domains are small and stable:

- `method`: `GET`, `POST`, `PUT`, `DELETE`.
- `outcome`: `SUCCESS`, `CLIENT_ERROR`, `SERVER_ERROR`.
- `channel`: `web`, `store`, `partner`, `other`.
- `environment`: `dev`, `staging`, `prod`.

Values that typically cause high cardinality and should not go directly into tags:

- Order IDs, user IDs, session IDs, or request IDs.
- Email addresses, phone numbers, IP addresses, or tokens.
- Full URLs containing dynamic IDs, such as `/orders/849203`.
- Search queries, filenames, or arbitrary error messages.

For HTTP server metrics, use route templates such as `/orders/{id}` instead of URLs with real IDs substituted. If you need to investigate an individual request, logs or traces are usually a better fit than metrics; metrics should describe aggregated trends with a small label set.

### Setting limits right at the registry

In Spring Boot, you can configure common tags and filters for the registry. The example below caps the number of accepted `uri` values for `http.server.requests`:

```java
@Bean
MeterRegistryCustomizer<MeterRegistry> metricsConfiguration() {
    return registry -> registry.config()
        .commonTags(
            "application", "checkout",
            "environment", "prod"
        )
        .meterFilter(MeterFilter.maximumAllowableTags(
            "http.server.requests",
            "uri",
            100,
            MeterFilter.deny()
        ));
}
```

This limit acts as an extra safeguard when unexpected tag values appear. It does not replace designing tags properly from the start: if a metric is denied, dashboards or alerts relying on it may lose data. Choose finite value domains, normalize inputs, and monitor series counts before broad rollout.

## Reading Data Correctly in the Backend

A counter is a cumulative value and typically does not decrease during a process's lifetime. To view the rate of event generation, query the rate of increase instead of reading the cumulative value directly. PromQL example:

```promql
rate(orders_created_total[5m])
```

To compare sales channels, preserve the `channel` label in the grouping operation. When you need the total orders across all channels, aggregate and drop that label:

```promql
sum by (channel) (rate(orders_created_total[5m]))
```

For a timer with a histogram, you can estimate percentiles across multiple instances using bucket rates. Example application-wide p95:

```promql
histogram_quantile(
  0.95,
  sum by (le) (rate(payment_processing_seconds_bucket[5m]))
)
```

When breaking down by provider, add `provider` to the aggregation group. The percentile result is an estimate based on buckets and histogram resolution; it is not identical to an exact percentile computed independently inside each process.

Useful checks when a dashboard suddenly shows many series or missing data:

1. Inspect the metric name and all labels at the application's export endpoint.
2. Compare actual tag values against the designed value domain.
3. Check whether any dynamic IDs or URLs have been put into tags.
4. Check histogram, percentile, and bucket count settings on `Timer` or `DistributionSummary`.
5. Check common tags, replica count, and how many registries are exporting data.
6. Check whether a `MeterFilter` is denying new meters or tags.

## Testing the Path at the Application Level

`SimpleMeterRegistry` is useful for verifying that code creates the right meters and updates values properly without running a monitoring backend:

```java
SimpleMeterRegistry registry = new SimpleMeterRegistry();

Counter webOrders = registry.counter(
    "orders.created", "channel", "web"
);
webOrders.increment(2);

Counter storeOrders = registry.counter(
    "orders.created", "channel", "store"
);
storeOrders.increment();

assertEquals(2.0, webOrders.count());
assertEquals(1.0, storeOrders.count());
```

This test confirms that the two tag sets are kept distinct and each counter receives the expected increments. For `Timer`, you can record known durations and verify `count()` and `totalTime(...)`. These tests do not verify that a Prometheus endpoint or OTLP pipeline works; separate integration tests are needed to verify registry configuration, endpoints, collector connectivity, and actual metric names.

## Key Takeaways

- One instrumentation point in code does not equate to one time series in the backend.
- Same meter name with different tag sets produces separate meter IDs; repeatedly registering the same meter ID reuses it in the registry.
- A `Timer` or `DistributionSummary` can export multiple statistic series for a single meter ID.
- The specialized registry determines how names, units, statistics, and export protocols are translated.
- Cardinality grows with actual tag combinations, exported statistics, and collected instances.
- Tags should have small, stable value domains with aggregated meaning; per-request identifying data belongs in logs or traces.

When adding a new meter, answer three questions before release: which meter type should measure this quantity, which tags provide useful analytical dimensions, and which series will the registry export to the backend? Those three questions connect intent in code with the cost and usability of operational data.
