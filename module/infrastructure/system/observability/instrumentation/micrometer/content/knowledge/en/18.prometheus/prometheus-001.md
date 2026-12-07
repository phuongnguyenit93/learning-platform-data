# PrometheusMeterRegistry and how to serve scrape content

`PrometheusMeterRegistry` is the Micrometer implementation used to convert an application's meters into data in the exposition format that Prometheus can scrape. The application records measurements through the common Micrometer API; the registry manages the meters, applies Prometheus naming and label conventions, and serves the scrape content.

In a Spring Boot application, the common approach is to add the Prometheus registry and Spring Boot Actuator, then expose the `/actuator/prometheus` endpoint. Prometheus actively sends HTTP requests to this endpoint on a periodic schedule, reads the metrics snapshot, and stores samples over time. In a standalone Java application, you can call `PrometheusMeterRegistry.scrape()` to obtain the exposition content and serve that content yourself via an HTTP server.

## 1. Data flow from Micrometer to Prometheus

Micrometer decouples instrumentation code from the monitoring backend. Business components register `Counter`, `Gauge`, `Timer`, or `DistributionSummary` meters via `MeterRegistry`. When using the Prometheus registry, meters are converted into metric names and labels suitable for Prometheus.

```mermaid
flowchart LR
    A[Java application] --> B[Micrometer meters]
    B --> C[PrometheusMeterRegistry]
    C --> D[Scrape endpoint]
    E[Prometheus server] -->|HTTP scrape| D
    E --> F[Time series database]
    F --> G[PromQL and dashboards]
```

The steps proceed as follows:

1. Application code updates the meter when an event or operation occurs.
2. `PrometheusMeterRegistry` manages the registered meters and maps names, tags, and units to Prometheus conventions.
3. The scrape endpoint asks the registry to generate exposition content at the time it is called.
4. Prometheus sends an HTTP request to the endpoint according to the scrape configuration, reads the content, and stores samples along with timestamps.
5. Operators use PromQL to compute rates, aggregate histograms, and build dashboards and alerts.

Prometheus typically uses a pull model. The application does not need to actively send each event to Prometheus; it maintains meter state and provides a snapshot when scraped.

## 2. Adding the Prometheus registry to the application

With Maven and Spring Boot, the two commonly used dependencies are Actuator and the Prometheus registry:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

You should let Spring Boot dependency management handle compatible versions. Do not manually choose a Micrometer registry version that diverges from the Spring Boot version in use without checking compatibility.

When the registry is on the classpath, Spring Boot Actuator can auto-configure `PrometheusMeterRegistry` and the Prometheus endpoint. Business components only need to inject `MeterRegistry`, so they remain dependent only on the common Micrometer API:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {
    private final Counter ordersCreated;

    public OrderMetrics(MeterRegistry registry) {
        this.ordersCreated = Counter.builder("shop.orders.created")
                .description("Number of successfully created orders")
                .register(registry);
    }

    public void recordCreated() {
        ordersCreated.increment();
    }
}
```

Spring Boot injects the configured registry. When `recordCreated()` is called, the counter is updated in the registry; the next scrape will reflect the new value.

## 3. Exposing the /actuator/prometheus endpoint

The Prometheus Actuator endpoint needs to be exposed over the web endpoint. Example `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include:
          - health
          - info
          - prometheus
```

With the default configuration for an application running on port 8080, the endpoint is typically:

```text
http://localhost:8080/actuator/prometheus
```

You can quickly verify it with curl:

```bash
curl -i http://localhost:8080/actuator/prometheus
```

A successful response typically has HTTP status 200, a content type matching the exposition format, and a body containing metric lines. The endpoint may return multiple groups of metrics: business metrics registered by the application, JVM metrics, HTTP server metrics, datasource metrics, and other auto-configured binders if the corresponding dependencies are present.

If Actuator runs on a separate management port, has a different base path, or the application sits behind a reverse proxy, the scrape URL must reflect the actual deployment configuration. Verify the port, context path, base path, and network route instead of assuming every application uses `8080/actuator/prometheus`.

Only expose the endpoints that are needed. In production, restrict access to the metrics path to the internal network or configure appropriate authentication/authorization. Metrics content can reveal service names, routes, dependency states, and operational information.

## 4. How does PrometheusMeterRegistry provide scrape content?

`PrometheusMeterRegistry` is a specialized registry for Prometheus. When the scrape endpoint is called, the registry converts the current meter state into exposition content. The content typically includes `HELP` and `TYPE` metadata and one or more metric samples with labels.

Illustrative example for an order counter:

```text
# HELP shop_orders_created_total Number of successfully created orders
# TYPE shop_orders_created_total counter
shop_orders_created_total{application="order-service",channel="web"} 42.0
```

This is a condensed example to illustrate the structure. The actual metric name, suffix, common labels, and formatting depend on the naming convention, meter type, registry variant, and application configuration. Inspect the endpoint directly to see the names that Prometheus receives.

### 4.1. Calling scrape() in standalone Java

When not using an Actuator endpoint, you can call `scrape()` on `PrometheusMeterRegistry` to obtain the exposition content:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;

public class PrometheusScrapeExample {
    public static void main(String[] args) {
        try (PrometheusMeterRegistry registry =
                     new PrometheusMeterRegistry(PrometheusConfig.DEFAULT)) {
            Counter.builder("shop.orders.created")
                    .description("Number of successfully created orders")
                    .register(registry)
                    .increment(3.0);

            String exposition = registry.scrape();
            System.out.println(exposition);
        }
    }
}
```

The example uses the Prometheus Java client 1.x package. With integrations based on the legacy Prometheus simpleclient, the packages for `PrometheusConfig` and `PrometheusMeterRegistry` are different; use the package matching the Micrometer artifact installed. The API detail to note here is that the registry has a `scrape()` method to produce the exposition payload.

`scrape()` only generates content. It does not open an HTTP port, create a web endpoint, or configure a Prometheus server. A standalone application still needs an HTTP server or web framework to return the payload over a URL accessible to Prometheus.

### 4.2. Do not create a custom endpoint if Actuator already meets your needs

In Spring Boot, the Actuator endpoint already integrates the registry and handles serving the scrape content. There is no need to write a separate controller just to call `scrape()` if `/actuator/prometheus` already meets your requirements.

If there is a special requirement to serve the payload yourself, the HTTP handler needs to:

- Call `scrape()` on the exact Prometheus registry receiving the application's meters.
- Return the body intact, without wrapping it in JSON or HTML.
- Set the content type matching the exposition format generated by the registry.
- Not create a new registry inside each HTTP request.
- Apply appropriate timeouts, network policies, and endpoint protection.

Do not take a separate `SimpleMeterRegistry` to generate the payload, because the application's meters may be recorded into the Prometheus registry managed by Spring Boot.

## 5. Configuring the Prometheus scrape target

Once the endpoint is accessible from the Prometheus machine, add a job to the Prometheus configuration. Example `prometheus.yml`:

```yaml
scrape_configs:
  - job_name: order-service
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    static_configs:
      - targets:
          - order-service:8080
```

In the example:

- `job_name` identifies the target group in Prometheus.
- `metrics_path` points to the Actuator endpoint.
- `scrape_interval` specifies how often Prometheus collects data.
- `targets` is the host and port address that Prometheus can reach from its network.

If Prometheus runs in a container or Kubernetes, `localhost` may point to the Prometheus container or pod itself rather than the application. Use service DNS, Kubernetes service discovery, or the network address appropriate for the deployment topology.

When configuring multiple instances of the same service, each target needs to be uniquely identified by Prometheus. Target labels such as `job` and `instance` help distinguish data sources. Do not put `instance` into tags generated by application code if Prometheus already attaches the corresponding target label.

## 6. Reading the exposition structure and naming conventions

Prometheus represents metrics using a metric name, labels, and a sample value. Micrometer applies a naming convention to convert meter names and tags into the appropriate format.

Some common rules:

- Dots in Micrometer names are typically converted to underscores.
- Counters may be exported with the `_total` suffix.
- Timers export durations in the registry's base unit, typically seconds for Prometheus.
- Micrometer tags become Prometheus labels.
- Description is used for the `HELP` line; meter type is represented by `TYPE` when the format supports it.

For example, a timer can produce samples of the form:

```text
# TYPE shop_http_request_duration_seconds summary
shop_http_request_duration_seconds_count{method="GET"} 120.0
shop_http_request_duration_seconds_sum{method="GET"} 8.42
shop_http_request_duration_seconds_max{method="GET"} 0.31
```

This is an illustrative example of the count, sum, and max structure; the actual metric type and samples depend on the histogram/percentile configuration and the registry variant. If percentile histograms are enabled, the registry can also export buckets such as `_bucket` and the `le` label.

### 6.1. Counter and rate

A Counter is a cumulative count. You should not compare raw values between two instances or use a raw counter as an instantaneous rate. In Prometheus, `rate()` calculates the per-second average rate of increase over a time window:

```promql
sum(rate(shop_orders_created_total[5m]))
```

If you need the total increase in orders over 15 minutes:

```promql
sum(increase(shop_orders_created_total[15m]))
```

These functions can handle counter resets when a process restarts according to Prometheus semantics. They work best when the metric genuinely follows counter semantics and is not actively decremented by the application within the same lifecycle.

### 6.2. Gauge

A Gauge represents state at scrape time, such as the number of in-flight requests or queue depth:

```promql
app_queue_depth
```

A Gauge can go up or down. Do not apply `rate()` to an ordinary gauge to infer event rates; if you need to count changes or events, instrument them with a separate counter.

## 7. Histograms and percentiles in Prometheus

When you need to compute percentiles across multiple instances, configure histograms on a Timer or DistributionSummary. Histograms provide sample counts per bucket so Prometheus can aggregate them before calculating quantiles.

Example timer configuration:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import org.springframework.stereotype.Component;

@Component
public class HttpMetrics {
    private final Timer requestDuration;

    public HttpMetrics(MeterRegistry registry) {
        this.requestDuration = Timer.builder("shop.http.request.duration")
                .description("HTTP request duration")
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(300),
                        Duration.ofSeconds(1))
                .register(registry);
    }

    public <T> T record(java.util.function.Supplier<T> operation) {
        return requestDuration.record(operation);
    }
}
```

PromQL to calculate service-wide p95 from a classic histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(shop_http_request_duration_seconds_bucket[5m])
  )
)
```

To calculate p95 per route while aggregating across instances:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(shop_http_request_duration_seconds_bucket[5m])
  )
)
```

You must sum the corresponding buckets first before calculating the percentile. Do not average per-instance p95 values to derive the service-wide p95. Histograms create additional time series per bucket, so you must limit tag cardinality and only enable histograms for metrics that need distribution analysis.

## 8. Verifying the endpoint and troubleshooting scrape errors

When Prometheus fails to collect metrics, check in order from the application to the server:

1. Does the application have the Prometheus registry on the classpath and was the registry created successfully?
2. Is the Prometheus Actuator endpoint exposed?
3. Does the endpoint return HTTP 200 when called from the Prometheus machine or container?
4. Are the target address, port, scheme, and metrics path in `prometheus.yml` accurate?
5. Is a network policy, firewall, service routing, or reverse proxy blocking the request?
6. Does Prometheus report the target as `UP` on the Targets page?
7. Does the scrape content include the expected metrics with the right names and tags?

Some common errors:

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| HTTP 404 | Wrong path or endpoint not exposed | Check `management.endpoints.web.exposure.include` and the base path. |
| HTTP 401/403 | Endpoint requires authentication or lacks permissions | Check the security chain and metrics access configuration. |
| Connection refused | Wrong host/port or application not listening | Check the process, management port, and network namespace. |
| Timeout | Slow endpoint, expensive meter callback, or network error | Check scrape duration and gauge/function meter callbacks. |
| Target DOWN | Prometheus cannot reach the endpoint | View the scrape error in Targets and test from the Prometheus environment itself. |
| Endpoint has data but metric is missing | Meter not registered or no samples recorded yet | Check the instrumentation bean, activation conditions, and metric name. |
| Metric name differs from expected | Naming convention or registry unit normalization | Read the exposition directly and update the query. |

An endpoint returning HTTP 200 does not mean instrumentation is correct. Check the content, metric names, labels, and sample values as well.

## 9. Securing and operating the metrics endpoint

The metrics endpoint is usually scraped internally, yet it still needs access control:

- Only expose the Prometheus endpoint and operational endpoints that are genuinely needed.
- Restrict access by internal network, security group, network policy, or an appropriate authentication mechanism.
- Do not put passwords, tokens, emails, personal IDs, or sensitive data into metric names or labels.
- Do not use high-cardinality labels such as request ID, trace ID, or full URLs containing dynamic IDs.
- Monitor scrape duration, response size, and time series count to detect when the endpoint becomes too heavy.
- When running multiple instances, ensure Prometheus scrapes each target properly and does not duplicate scrapes across unexpected network paths.

The metrics endpoint should have low read cost. Gauge and FunctionCounter callbacks must be fast and must not call databases or HTTP clients on each scrape. If the scrape endpoint is slow, inspect the number of meters, cardinality, and callback logic.

## 10. Testing Prometheus exposition

You can test the registry directly in a unit test using the Prometheus registry and verify that the scrape output contains the registered metrics. The specific package and constructor depend on the registry variant used by the project.

Illustrative example with Prometheus Java client 1.x:

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.Counter;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import org.junit.jupiter.api.Test;

class PrometheusScrapeTest {
    @Test
    void scrapeContainsRegisteredCounter() {
        try (PrometheusMeterRegistry registry =
                     new PrometheusMeterRegistry(PrometheusConfig.DEFAULT)) {
            Counter.builder("shop.orders.created")
                    .tag("channel", "web")
                    .register(registry)
                    .increment(2.0);

            String exposition = registry.scrape();

            assertThat(exposition).contains("shop_orders_created_total");
            assertThat(exposition).contains("channel=\"web\"");
        }
    }
}
```

If using the simpleclient integration, change the import packages according to the corresponding artifact. Tests should verify the actual metrics and labels exported by the registry, because the naming convention can alter the spelling compared to the builder name.

With Spring Boot, you should have an integration test verifying that the `/actuator/prometheus` endpoint returns HTTP 200 and contains custom metrics after performing the corresponding business operation. Integration tests can also verify that the endpoint is not exposed outside the intended configuration.

## 11. Common pitfalls

- **Adding only the registry dependency while forgetting to expose the endpoint:** Prometheus has no URL to scrape.
- **Confusing `scrape()` with an HTTP server:** this method generates the payload; the application still must serve the payload over HTTP if not using Actuator.
- **Creating a new registry inside a controller:** the new registry does not contain the meters the application is updating.
- **Configuring targets with localhost in the wrong context:** localhost inside a Prometheus container is not the application host.
- **Using Micrometer-style metric names without checking exported names:** the naming convention can normalize dots, suffixes, and units.
- **Failing to serve the right content type or wrapping the payload in JSON:** Prometheus cannot parse the exposition as expected.
- **Using a raw counter to represent a rate:** use `rate()` or `increase()` instead.
- **Averaging percentiles across instances:** you need histogram buckets and to calculate quantiles after aggregation.
- **Enabling histograms on every metric:** increases time series count and storage cost.
- **Exposing the metrics endpoint publicly:** can leak internal operational information.

## 12. Prometheus scrape implementation checklist

- [ ] Add Actuator and Prometheus registry dependencies compatible with Spring Boot.
- [ ] Confirm Spring Boot creates `PrometheusMeterRegistry`.
- [ ] Expose the `prometheus` endpoint via Actuator.
- [ ] Call the endpoint and verify HTTP status, content type, and exposition body.
- [ ] Configure `scrape_configs` with the correct target and metrics path.
- [ ] Check that the target is `UP` from the Prometheus server.
- [ ] Verify metric names, labels, and units in the exported data.
- [ ] Use `rate()`/`increase()` for counters and histograms when aggregated percentiles are needed.
- [ ] Control cardinality and bucket count.
- [ ] Restrict endpoint access and monitor scrape duration.
- [ ] Have unit tests for registry output and integration tests for the Actuator endpoint.

`PrometheusMeterRegistry` is the bridge between Micrometer meters and the exposition format collected by Prometheus. In Spring Boot, Actuator provides a built-in scrape endpoint; in standalone applications, `scrape()` generates the payload for an HTTP server to serve. Once the endpoint is reachable, Prometheus scrapes periodically and stores data for querying. Verify target configuration, exposition content, meter type semantics, and endpoint security to keep the metrics pipeline operating reliably.
