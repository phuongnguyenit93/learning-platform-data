# Relationship Between Micrometer, Spring Boot Actuator, and Prometheus

When operating a Java application, the development team needs to know how many requests the application is handling, how long an operation takes to complete, how many items are currently in a queue, and how JVM resources are changing. These measurements help detect performance degradation, identify bottlenecks, and configure alerts before an incident broadly affects users.

Micrometer, Spring Boot Actuator, and Prometheus often appear together in an observability system for a Spring Boot application. They are closely connected yet handle distinct responsibilities: Micrometer provides the API and measurement model, Actuator integrates those measurements into the Spring Boot application and exposes management endpoints, and Prometheus collects and stores time series for querying and alerting.

## 1. Role of Each Component

### Micrometer: Instrumentation API and Model

Micrometer is an instrumentation library for Java applications. The library provides a unified API for application code to record measurement types such as:

- **Counter** counts how many times an event occurs, such as orders accepted or failed processing attempts. A counter value increases monotonically over the lifetime of a process; when the process restarts, the in-memory counter can start over.
- **Gauge** represents a point-in-time value, such as items currently in a queue or active connections in use. The value can increase or decrease.
- **Timer** measures execution duration while also recording the number of times an operation occurs. Timers are commonly used to track latency of requests, queries, or background tasks.
- **Distribution Summary** records the distribution of values that are not necessarily durations, such as payload size or bytes processed.

Applications record measurements through APIs such as `MeterRegistry`, `Counter`, `Gauge`, `Timer`, and `DistributionSummary`. As a result, business code does not have to depend directly on the export format of a specific monitoring system. Micrometer forwards meters to the corresponding registry, such as Prometheus, StatsD, or another monitoring system.

Micrometer also defines conventions for meter names, measurement units, and tags. A meter is typically identified by a name together with a set of tags. For example, the `orders.accepted` meter can carry the tag `source=api` to distinguish the order intake source.

### Spring Boot Actuator: Integration and Exposing Operational Information

Spring Boot Actuator adds management and monitoring capabilities to a Spring Boot application. When Actuator and an appropriate registry are on the classpath, Spring Boot can auto-configure `MeterRegistry`, wire built-in binders, and provide endpoints to access operational information.

Common endpoints include:

| Endpoint | Purpose |
| --- | --- |
| `/actuator/health` | Reports application health status and checked components. |
| `/actuator/metrics` | Inspects meters by name and allows filtering by tags; useful for inspection or diagnostics. |
| `/actuator/prometheus` | Exports meters in a Prometheus-scrapeable format. This endpoint requires the corresponding Prometheus registry. |

Actuator is the integration layer on the Spring Boot application side. It exposes data from the registry over HTTP endpoints and provides mechanisms to configure paths, management ports, and which endpoints are exposed. Actuator does not replace Micrometer: meters are still created and managed according to Micrometer's model.

### Prometheus: Collection, Storage, and Time-Series Querying

Prometheus is a monitoring system that collects data using a pull model. According to a configured scrape schedule, Prometheus sends HTTP requests to the application's metrics endpoint, reads the measurement samples, and stores them as time series. Each time series is identified by a metric name and labels, along with a timestamp and value.

After collection, Prometheus provides PromQL to compute counter rates of increase, aggregate by labels, analyze percentiles, and build alert conditions. Grafana is commonly used at the visualization layer to build dashboards from Prometheus data; Grafana is a complementary component, not a prerequisite for Micrometer to export metrics.

Prometheus is not a library that applications call directly in business code. The application exposes an endpoint in Prometheus format, while Prometheus actively scrapes that endpoint.

## 2. How Do the Three Components Work Together?

A typical data flow in a Spring Boot application can be described as follows:

```mermaid
flowchart LR
    A[Business code and automatic instrumentation] --> B[Micrometer API]
    B --> C[PrometheusMeterRegistry]
    C --> D[Actuator endpoint /actuator/prometheus]
    D -->|Prometheus scheduled scrape| E[Prometheus]
    E --> F[PromQL and alert rules]
    E --> G[Grafana dashboard]
```

The process proceeds in steps:

1. **The application generates measurements.** Spring Boot's built-in instrumentation can record metrics for HTTP, JVM, process, system, or other components depending on configuration and dependencies. Business code can also explicitly create meters for domain-specific events and operations.
2. **Micrometer records measurements into the registry.** Instrumentation components use the Micrometer API. `PrometheusMeterRegistry` receives meters and manages converting them into Prometheus's metrics model.
3. **Actuator exposes the data.** The `/actuator/prometheus` endpoint reads data from the registry and returns content in Prometheus exposition format.
4. **Prometheus scrapes the endpoint.** Prometheus connects to the application address on the configured interval, retrieves metric samples, and stores them in its time-series database.
5. **Operators analyze the data.** PromQL uses stored data to calculate trends, rates, percentiles, or alert conditions. Dashboards can read data from Prometheus.

Because Prometheus uses a pull model, the fact that the application records a meter does not mean Prometheus has collected the data. The endpoint must be reachable from the machine or container running Prometheus, and the scrape configuration must point to the right address, port, and path.

## 3. Integrating in Spring Boot

### Adding Dependencies

For a Gradle project using Spring Boot dependency management, you can declare:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

The Actuator dependency provides management endpoints and integration with the Spring Boot ecosystem. The `micrometer-registry-prometheus` dependency provides the registry to convert Micrometer meters into Prometheus format. Let Spring Boot manage compatible dependency versions rather than manually picking separate Micrometer versions.

Without the Prometheus registry, the application can still use Micrometer and other registries, but the Prometheus export endpoint will not be configured via this integration.

### Configuring Endpoints and Common Labels

Example `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: orders-api
```

`management.endpoints.web.exposure.include` specifies which endpoints are exposed over HTTP. In this example, the `prometheus` endpoint is enabled for Prometheus scraping; `health` and `info` serve their respective management purposes. You can add `metrics` when the meter lookup endpoint is needed in test or diagnostic environments, but exposed endpoints should be restricted to actual needs.

The common label `application=orders-api` helps distinguish the application's time series when multiple services report to the same Prometheus instance. The application name should remain stable across deployments of the same service. If you need to distinguish environments or deployment regions, use labels with a bounded set of values and consistent conventions.

After the application starts, you can inspect the endpoint with:

```bash
curl http://localhost:8080/actuator/prometheus
```

Actuator's default path is `/actuator`; if the project changes the base path, management port, or web management configuration, the URL must be adjusted accordingly. The output is typically text containing metric names, metric types, values, and labels in Prometheus format.

### Creating Custom Meters with Micrometer

Spring Boot can automatically record many technical metrics, but business metrics must be designed around the application's observability goals. The following example creates a counter to count orders accepted via the API:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {

    private final Counter acceptedOrders;

    public OrderMetrics(MeterRegistry registry) {
        this.acceptedOrders = Counter.builder("orders.accepted")
                .description("Number of orders accepted by the API")
                .tag("source", "api")
                .register(registry);
    }

    public void markAccepted() {
        acceptedOrders.increment();
    }
}
```

The order-processing service can call `markAccepted()` after order acceptance succeeds. The meter is registered once when Spring creates the bean and is reused; do not create a new meter on every request. The `source` tag in the example has a fixed value, so the number of generated time series is controlled.

When exported to Prometheus, the meter name can be normalized according to the registry's naming convention—for example, dots in `orders.accepted` are converted to underscores and counters typically receive a `_total` suffix. The `source` tag becomes a label. The exact representation should be verified directly on the endpoint of the library version in use.

## 4. Configuring Prometheus to Scrape the Application

A simple Prometheus configuration can use `prometheus.yml` as follows:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: orders-api
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - localhost:8080
```

In this configuration:

- `scrape_interval` is the interval between Prometheus data collections.
- `job_name` names the group of scrape targets.
- `metrics_path` points to the endpoint exposed by Actuator.
- `targets` contains the address and port reachable by the Prometheus process.

`localhost:8080` is only suitable when Prometheus and the application see each other over the same network environment at that address. If Prometheus runs in Docker or Kubernetes, `localhost` usually refers to the Prometheus container or pod itself. In that case, use a service name, internal DNS, or a routable network address for the application.

After loading the configuration, check Prometheus's targets status page to confirm the `orders-api` target is in the `UP` state. This state indicates that the most recent scrape succeeded; it does not guarantee every business metric is designed properly.

## 5. Querying and Reading Measurements

Prometheus provides PromQL to analyze scraped data. For example, querying the average request rate over a five-minute window, grouped by method and status:

```promql
sum by (method, status) (
  rate(http_server_requests_seconds_count[5m])
)
```

The actual metric name depends on instrumentation and export conventions of the version in use. Inspect `/actuator/prometheus` to confirm metric names and labels before writing queries.

To compute the p95 latency percentile from a histogram, the application needs to export histogram buckets for the corresponding timer. You can enable histograms for HTTP request metrics with:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
```

Once buckets are present, you can query:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

The result is an estimate of the 95th percentile latency in the query window. Histograms create additional time series for buckets, so only enable them for metrics needing distribution analysis and evaluate storage cost before broad adoption.

## 6. Controlling Cardinality and Designing Labels

In Prometheus, each combination of metric name and label-value pairs forms a distinct time series. If a metric has many labels and each label has a huge number of values, the number of time series can grow rapidly. This phenomenon is called high cardinality; it increases memory, storage usage, and query cost.

For example, the following labels are generally unsuitable:

- `user_id` or `customer_id`, which can have millions of values.
- `order_id`, creating nearly one time series per order.
- Raw URLs containing UUIDs or resource IDs, causing nearly every request to create a new label.
- Emails, tokens, search terms, or personal data, which both increase cardinality and risk introducing sensitive information into the metrics system.

Prefer labels with bounded and controlled value sets, such as `method`, `status`, `operation`, `source`, or templated route names like `/orders/{id}`. For HTTP requests, use the route template provided by the framework rather than the full URL with identifier parameters.

If you need per-user or per-order analysis, use logs or traces that can store identifiers appropriately. Metrics are suited for aggregating behavior at large scale; do not turn every business entity into a label.

## 7. Securing the Metrics Endpoint

The metrics endpoint can reveal internal component names, request traffic, error states, service structure, and other operational information. Therefore, only expose necessary endpoints and restrict access.

In real deployment environments, consider:

- Restricting access to the Prometheus endpoint via internal network, firewall, ingress policy, or appropriate authentication mechanisms.
- Allowing only designated Prometheus servers or monitoring components to scrape the endpoint.
- Using a separate management port via management server configuration when the deployment architecture requires isolating management traffic from business traffic.
- Not exposing all Actuator endpoints to the Internet merely to serve metrics.
- Avoiding putting personal data, secrets, or sensitive identifiers into metric names and labels.

Including `prometheus` in the exposure list only permits the endpoint to be served over the web per Actuator configuration; final access control still needs to be enforced by security configuration and network infrastructure.

## 8. Diagnosing Missing Metrics

When Prometheus lacks expected data, check each layer of the integration pipeline:

| Symptom | Common cause | How to check |
| --- | --- | --- |
| `/actuator/prometheus` returns `404` | Missing Prometheus registry dependency, endpoint not exposed, or wrong URL/base path. | Check dependencies, exposure configuration, and Actuator path. |
| Endpoint returns `401` or `403` | Spring Security configuration or proxy protection layer blocks the request. | Check permissions for the scrape account and access policies. |
| Prometheus shows target `DOWN` | Prometheus cannot connect to the host, port, or endpoint. | Check `targets`, DNS, routing, firewall, and `metrics_path`. |
| Target `UP` but missing business metric | Meter not registered, code branch not executed, or wrong metric/label name queried. | Call endpoint directly, search for the metric name, and check the business flow producing the measurement. |
| Time series count grows abnormally | Label has too many values or raw URLs are used as labels. | Inspect label values, remove variable identifiers, and bound value sets. |

Checking layer by layer helps determine whether the fault lies in instrumentation, the registry, the Actuator endpoint, or Prometheus scrape configuration. Do not conclude that the application is not recording measurements simply because a dashboard is empty.

## 9. Dividing Responsibilities in System Design

| Component | Primary responsibility | Questions to answer |
| --- | --- | --- |
| Micrometer | Defines and records meters via a unified API; forwards measurements to the appropriate registry. | What does the application need to measure, with which meter type and which tags? |
| Spring Boot Actuator | Auto-configures built-in instrumentation, provides the registry, and exposes management endpoints. | Which endpoints are enabled, on what path/port, and who may access them? |
| Prometheus | Scrapes endpoints, stores time series, provides PromQL, and evaluates alert rules. | Which targets to collect, at what interval, and what queries/alerts are needed? |
| Grafana (optional) | Visualizes data from Prometheus as dashboards. | Which metrics do operators need to track and from what perspectives? |

When these boundaries are clear, changing the metrics backend usually has minimal impact on business code: most instrumentation continues using the Micrometer API, while the registry and collection method are configured for the target system. In the Spring Boot with Prometheus model, Actuator is the bridge exposing data on the application side, while Prometheus is responsible for collecting and storing that data.
