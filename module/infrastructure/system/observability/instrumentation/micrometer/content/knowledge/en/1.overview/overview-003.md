# Distinguishing Instrumentation Libraries, Collectors, Storage Systems, and Dashboards

In an observability system, a metric typically passes through multiple components before appearing on a chart. The application produces measurements; a collection component pulls or receives measurements; a storage system retains data over time; and a dashboard queries and presents data so operators understand service health. These four roles are closely related yet solve different problems.

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, the focus is on using Micrometer to instrument Java applications with **Counter**, **Gauge**, **Timer**, **Distribution Summary**, and controlled labels (tags). When integrated with Spring Boot, measurements are exported to monitoring systems for tracking, testing instrumentation, and interpreting application behavior. To design a metrics pipeline properly, you first need to know where Micrometer sits and what downstream components are responsible for.

## 1. Four Roles in a Metrics Pipeline

### Instrumentation Library: Creating Measurements Inside the Application

An instrumentation library is integrated into the application's source code or framework. It provides APIs to record meaningful events and states: number of requests processed, queued tasks, processing duration, payload size, or how many times a business operation failed.

**Micrometer** is a metrics facade for the JVM. Applications use Micrometer's consistent API to register and update meters, rather than coupling business logic to the specific format of a single monitoring system. Common meters include:

- **Counter**: counts cumulative events, such as completed orders. A counter only increases; to know the event rate, the increase over a time window is typically calculated.
- **Gauge**: observes the value at read time, such as tasks currently in a queue or active connections in use. The value can increase or decrease.
- **Timer**: measures the duration and number of times an operation is executed. A timer typically provides total duration, recording count, and can provide histograms or percentiles depending on configuration.
- **Distribution Summary**: records the distribution of values that are not necessarily durations, such as response sizes or bytes processed per execution.

Micrometer also manages **MeterRegistry** and registry implementations for each export target. The registry converts meters into a data format the export target understands. For instance, the Prometheus registry renders metrics in Prometheus format for a Prometheus server to read; the OTLP registry can send metrics over the OTLP protocol to a compatible endpoint.

Thus, Micrometer is responsible for measuring and standardizing metric export on the application side. It is neither a centralized place to store metrics for many days nor a dashboard-building tool.

### Collector: Gathering Metrics from Applications or Data Sources

A collector brings metrics from sources into a centralized monitoring pipeline. Depending on the architecture, it can actively read endpoints periodically (pull/scrape), receive data sent by applications or agents (push/receive), and then forward or process the data.

Two common examples:

- **Prometheus server** periodically scrapes the application's metrics endpoint. With Spring Boot and the Micrometer Prometheus registry, the endpoint is typically /actuator/prometheus. Prometheus reads the endpoint response and attaches timestamps to the collected samples.
- **OpenTelemetry Collector** can receive metrics via OTLP or configured receivers, apply processors to filter, rename, enrich attributes, or batch, and then send data to one or more backends via exporters.

A collector decouples data retrieval from individual applications. As a result, operations teams can manage collection intervals, routing, and certain processing steps at the infrastructure layer. However, the collector does not invent the business meaning of a metric: the application still needs to instrument at the right places and assign sensible names, units, and tags.

Not every architecture has a separate collector service. Prometheus server is an important example because the same process can both scrape metrics and store them in its built-in TSDB.

### Storage System: Retaining Time Series and Serving Queries

A metrics storage system retains metric samples over time. A time series is typically identified by a metric name and a set of labels, and each sample has a value associated with a timestamp. The storage system is responsible for writing data, indexing, enforcing retention periods, and providing query capabilities.

**Prometheus TSDB** is the time-series store built into Prometheus server. For larger scale or longer retention requirements, organizations can send data to dedicated or scalable backends such as Thanos, Grafana Mimir, or VictoriaMetrics. The concrete deployment determines where data is kept, how long it is retained, and how it is queried.

Distinguish **collection** from **storage**, even though one product can fulfill both roles. If Prometheus server scrapes an application and writes samples into its own TSDB, Prometheus is performing both roles. If OpenTelemetry Collector is used to receive and forward metrics to another backend, the Collector typically handles ingestion and forwarding, while the backend serves as long-term storage.

### Dashboard: Querying and Presenting Data to Humans

A dashboard turns query results into charts, tables, statistics, and operational views. Users can track trends, compare deployment versions, filter by service or environment, and spot anomalous changes.

**Grafana** is commonly used as a metrics dashboard. Grafana connects to a data source such as Prometheus, sends queries to that source, and displays results as panels. For instance, a payment service dashboard might include:

- Completed transaction rate per minute.
- Failed transaction rate.
- p95 or p99 latency.
- Active request count or queue depth.

Grafana does not measure processing duration inside Java code and is not inherently a metrics store. It displays results supplied by data sources. Grafana can support alerting, while metric generation and data storage still belong to other components in the pipeline.

## 2. Typical Data Flow with Micrometer, Prometheus, and Grafana

A common setup in a Spring Boot application using the Micrometer Prometheus registry has the following flow:

~~~mermaid
flowchart LR
    A["Java / Spring Boot Code"] --> B["Micrometer MeterRegistry"]
    B --> C["/actuator/prometheus Endpoint"]
    D["Prometheus server"] -->|"Periodic scrape"| C
    D --> E[("Prometheus TSDB")]
    F["Grafana"] -->|"PromQL query"| D
    D -->|"Query results"| F
~~~

The steps proceed in order:

1. Application code updates meters via the Micrometer API. For example, when a transaction succeeds, a Counter increments by one; when an operation finishes, a Timer records its duration.
2. The Prometheus registry converts meters into Prometheus format. When Spring Boot Actuator is enabled and the corresponding endpoint is configured, the application serves data at /actuator/prometheus.
3. Prometheus server actively calls the endpoint according to the configured scrape interval. If the scrape succeeds, metric samples are written into Prometheus's TSDB.
4. Grafana connects to the Prometheus data source and sends PromQL queries. Results are rendered as panels on a dashboard.

In this flow, the application does not need to call Grafana. Nor does Prometheus need to know how to draw charts. Each component exchanges data via interfaces or protocols suited to its role.

## 3. Example of Integrating Micrometer in Spring Boot

With Gradle, a Spring Boot application typically needs Actuator and the corresponding registry. Spring Boot manages compatible versions when using the project's dependency management:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
~~~

A small class can record successful transactions and processing time:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class PaymentMetrics {
    private final Counter paymentCompleted;
    private final Timer paymentProcessing;

    public PaymentMetrics(MeterRegistry registry) {
        this.paymentCompleted = Counter.builder("payment.completed")
                .description("Number of successful transactions")
                .tag("channel", "web")
                .register(registry);

        this.paymentProcessing = Timer.builder("payment.processing")
                .description("Transaction processing time")
                .publishPercentileHistogram()
                .register(registry);
    }

    public void recordSuccessfulPayment(Runnable operation) {
        paymentProcessing.record(operation);
        paymentCompleted.increment();
    }
}
~~~

The example above illustrates three points:

- The application interacts only with the Micrometer API and the MeterRegistry provided by Spring Boot.
- The Timer measures the execution time of the operation; the Counter only increments after the operation runs successfully.
- The channel tag has a bounded set of values. In a real system, tags should describe groups or states with a limited number of values.

So that Prometheus can scrape the endpoint, Actuator exposure configuration can include:

~~~properties
management.endpoints.web.exposure.include=health,prometheus
~~~

Whether the endpoint is reachable also depends on security configuration, management port, and deployment environment. Do not expose metrics endpoints to public networks without appropriate access controls.

Minimal scrape configuration example for Prometheus:

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout-service
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - checkout-service:8080
~~~

The host name and port must point to an address reachable by Prometheus from its runtime environment. When applications run in containers or Kubernetes, targets are usually configured via service DNS or an appropriate discovery mechanism instead of assuming localhost.

After adding Prometheus as a data source in Grafana, you can create panels with the following example queries. The metric names below follow the Prometheus format typically generated from the meter names in the example; the final names should be verified on the actual endpoint.

~~~promql
sum(rate(payment_completed_total[5m]))
~~~

This query calculates the average rate of completed transactions per second over a five-minute window, summed across time series.

If the Timer's histogram is exported, the following query estimates p95 latency:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (rate(payment_processing_seconds_bucket[5m]))
)
~~~

Percentile queries require histogram buckets. If only count and sum are exported, an accurate p95 cannot be inferred from those two values alone. Histogram configuration and bucket aggregation must be consistent across instances for results to be meaningful.

## 4. When Are Roles Combined Within a Single Product?

Product names do not always correspond one-to-one with architectural roles:

| Product or component | Primary role | Can also handle |
|---|---|---|
| Micrometer | Application-side instrumentation and registry | Exporting metrics via the registry's format or protocol |
| Prometheus server | Scraping and collecting metrics | Storing time series in built-in TSDB, querying via PromQL |
| OpenTelemetry Collector | Receiving, processing, and forwarding telemetry | Scraping some sources via configured receivers |
| Prometheus TSDB, Thanos, Mimir, VictoriaMetrics | Storing and querying metrics | Scaling, federation, or long-term retention depending on product |
| Grafana | Querying and visualization | Alerting and dashboard management |

Two common deployment patterns:

**Pull with Prometheus:** The Micrometer Prometheus registry exposes an endpoint; Prometheus actively scrapes and stores data; Grafana queries Prometheus. This is a straightforward way to get started with a Spring Boot application.

**Push via OpenTelemetry Collector:** The application uses an OTLP-compatible registry or exporter to send metrics to the Collector; the Collector receives, processes, and forwards data to a storage backend; Grafana queries that backend. This pattern is useful when standardizing or routing telemetry through an intermediate layer is needed.

When designing, clearly identify which component receives data, which component retains data, and which source the dashboard queries. Having multiple capabilities in one product does not erase the distinction between those responsibilities.

## 5. Controlling Cardinality at Instrumentation Time

Each distinct combination of metric name and tag set can create a separate time series. If a tag takes too many values, the number of time series grows rapidly, increasing memory, storage space, and query cost. This phenomenon is called high cardinality.

For example, tags with small value sets are usually appropriate:

- method: GET, POST, PUT, DELETE.
- status: success, failure.
- region: defined deployment regions.
- payment_type: card, bank_transfer, wallet.

Values such as userId, orderId, sessionId, email, requestId, or URLs containing identifiers are generally unsuitable as metric tags. They can create a new time series for almost every user or request. When individual event investigation is needed, logs or traces are usually better suited.

Micrometer allows attaching tags when registering meters or recording data, but cardinality control begins at instrumentation design time. Do not wait until the backend to deal with the consequences of unbounded tag values.

## 6. Pinpointing the Right Component When Metrics Do Not Show Up

When a panel is empty or numbers do not match expectations, checking along the data path helps isolate the issue faster:

1. **Is the application recording the meter?** Check instrumentation code, conditions updating Counter/Gauge/Timer, and measurement units.
2. **Is the registry exporting the metric?** Check the registry dependency, configuration, and the contents of the application's metrics endpoint.
3. **Is the collector able to retrieve data?** With Prometheus, check targets, scrape status, and connection errors. The target's up metric usually helps determine whether scraping succeeded.
4. **Is the data being stored?** Run a query directly on the backend to confirm the metric and time series exist within the inspected time range.
5. **Is the dashboard querying the right source?** Check the data source, time range, filter variables, metric name, and panel query expression.

Distinguish missing-data issues from display issues. If querying directly on the backend returns results while the panel is empty, check the Grafana configuration. If the backend has no data samples, trace back to the registry, endpoint, collector, or storage configuration.

## 7. A Way to Remember Responsibility Boundaries

Four questions can be used to identify the appropriate component:

- **What does the application measure and where?** Use Micrometer to instrument Counter, Gauge, Timer, Distribution Summary, and tags.
- **Who pulls or receives measurements?** Use Prometheus to scrape endpoints or OpenTelemetry Collector to receive and forward data.
- **Where is data retained and queried?** Identify the TSDB or metrics backend, retention, and query capability.
- **How do operators view the numbers?** Use Grafana or an equivalent dashboard connected to the backend.

When these boundaries are clear, integrating Micrometer in Java becomes easier to control: application code focuses on producing meaningful measurements, the collection layer handles data retrieval, the backend manages time series lifecycles, and the dashboard helps interpret operational figures.
