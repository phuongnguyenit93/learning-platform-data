# Initializing a Production Registry and Providing Connection Configuration

Micrometer provides a unified API for Java applications to record metrics, while a specific registry determines how those measurements are exported to a monitoring system. When moving from learning examples to a production environment, the application needs a registry matching the backend, endpoint or scrape configuration, service identity tags, and necessary operational settings.

In the **OBSERVABILITY_INSTRUMENTATION_MICROMETER** module, the registry bridges Counter, Gauge, Timer, and Distribution Summary in the application with the monitoring system. Initializing the right registry enables a Spring Boot application to export metrics reliably, control cardinality, test instrumentation, and interpret operational measurements.

## 1. Choosing a Registry Based on How the Monitoring System Receives Data

MeterRegistry is Micrometer's abstraction. PrometheusMeterRegistry, OtlpMeterRegistry, and registries for other backends are concrete implementations. Each implementation has its own protocol and connection configuration.

| Registry | Export Model | Where Is Connection Configuration? | Use Case |
|---|---|---|---|
| PrometheusMeterRegistry | Pull: application exposes a metrics endpoint | Application enables endpoint; Prometheus configures target address and scrape interval | Environment where Prometheus scrapes the application |
| OtlpMeterRegistry | Push: application sends metrics via OTLP | Application configures OTLP ingest URL, export interval, and auth details if needed | Environment with an OpenTelemetry Collector or OTLP-compatible backend |
| Other vendor registries | Backend-dependent, usually push or dedicated agent/exporter | Per endpoints, credentials, and properties supported by that registry | When the organization has selected a specific monitoring service |

There is no single connection URL common to all registries. With Prometheus, the application exposes an endpoint for Prometheus to read actively. With OTLP, the application actively sends data to an ingestion endpoint. Identify this model before writing configuration.

In local environments, SimpleMeterRegistry is useful for inspecting meters in memory. It does not export data to a monitoring system and data is lost when the process stops, so it should not be used as the sole target registry in production.

## 2. Adding the Registry Dependency

In a Spring Boot project, Actuator provides management endpoints and metrics integration; the registry dependency adds the specific exporter. Example with Gradle:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    // Choose the registry matching the backend in use.
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
    // runtimeOnly("io.micrometer:micrometer-registry-otlp")
}
~~~

The two registry lines in the example are alternatives. Enable the dependency matching your deployed architecture. If intentionally exporting the same set of metrics to multiple backends, you can configure multiple registries and explicitly verify that this fan-out is intended.

When the project uses Spring Boot dependency management or the Spring Boot Gradle plugin, let the Spring Boot BOM manage compatible Micrometer versions. If managing dependencies manually, keep the registry version aligned with micrometer-core and the Spring Boot version in use. Avoid upgrading a single registry module to a version incompatible with the remaining components.

## 3. Letting Spring Boot Initialize and Inject the Registry

When a registry dependency is on the classpath, Spring Boot can auto-configure the corresponding registry and provide MeterRegistry via dependency injection. This is the right approach for Spring Boot applications because the framework manages the registry lifecycle and wires it to meters registered across the application.

A component can receive MeterRegistry via its constructor and register meters:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final Counter completedOrders;
    private final Timer checkoutDuration;

    public CheckoutMetrics(MeterRegistry registry) {
        this.completedOrders = Counter.builder("checkout.orders.completed")
                .description("Number of completed checkout orders")
                .tag("channel", "web")
                .register(registry);

        this.checkoutDuration = Timer.builder("checkout.process")
                .description("Time spent processing a checkout")
                .register(registry);
    }

    public void recordCompletedOrder(Runnable operation) {
        checkoutDuration.record(operation);
        completedOrders.increment();
    }
}
~~~

In this example, the component depends only on MeterRegistry. When switching from Prometheus to OTLP, the instrumentation stays intact; the main changes are the dependency and registry configuration.

Do not instantiate SimpleMeterRegistry inside a production component and register meters into it, because those meters may not be managed by the registry Spring Boot exports. In Spring Boot applications, inject the configured MeterRegistry. Only instantiate a specific registry manually when the application does not use auto-configuration and you explicitly manage both its lifecycle and its endpoint or export task.

## 4. Configuring the Prometheus Registry in Pull Mode

With Prometheus, the application does not need to know the Prometheus server address. The application exposes a metrics endpoint; the Prometheus server is where you configure the application target address to scrape.

### Application-Side Configuration

Example application.yml:

~~~yaml
spring:
  application:
    name: checkout-service

management:
  endpoints:
    web:
      exposure:
        include: health,prometheus

  metrics:
    tags:
      application: ${spring.application.name}
      environment: ${APP_ENV:dev}
    distribution:
      percentiles-histogram:
        http.server.requests: true
~~~

This configuration does the following:

- Enables exposure for the Spring Boot Actuator Prometheus endpoint.
- Adds application and environment tags to distinguish services and environments.
- Enables histograms for the HTTP request timing metric so percentiles can be computed from buckets in backends supporting histogram queries.

With Actuator's default configuration, the metrics endpoint typically resides at /actuator/prometheus. If the application changes the management base path, uses a separate management port, or applies security rules, the scrape address must match the actual configuration. Expose endpoints only within controlled monitoring networks; do not expose management endpoints to the public Internet.

### Prometheus Server-Side Configuration

In prometheus.yml, declare the target reachable by Prometheus:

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

The name checkout-service here must resolve from the environment running Prometheus. In Docker Compose, this can be a service name; in Kubernetes, service DNS or service discovery is typically used. If Actuator runs on a different port or path, update targets and metrics_path accordingly.

Data flow:

~~~mermaid
flowchart LR
    A["Spring Boot App"] --> B["Micrometer Prometheus Registry"]
    B --> C["/actuator/prometheus"]
    D["Prometheus Server"] -->|"Periodic scrape"| C
    D --> E[("Prometheus TSDB")]
    F["Grafana"] -->|"PromQL"| D
    D -->|"Query results"| F
~~~

Prometheus scrapes the endpoint and stores samples in its TSDB. Grafana connects to the Prometheus data source and sends PromQL queries. If Prometheus cannot scrape the application, check target, DNS, port, path, firewall, TLS, and network authentication.

## 5. Configuring the OTLP Registry in Push Mode

If your infrastructure uses an OpenTelemetry Collector or an OTLP-capable backend, the application can send metrics directly to the OTLP endpoint. For the Micrometer OTLP registry, add the dependency:

~~~kotlin
runtimeOnly("io.micrometer:micrometer-registry-otlp")
~~~

Example Spring Boot configuration sending metrics over OTLP/HTTP:

~~~yaml
spring:
  application:
    name: checkout-service

management:
  metrics:
    tags:
      application: ${spring.application.name}
      environment: ${APP_ENV:prod}

  otlp:
    metrics:
      export:
        url: ${OTLP_METRICS_URL:http://otel-collector:4318/v1/metrics}
        step: 30s
~~~

In the configuration above:

- OTLP_METRICS_URL is the metrics ingestion endpoint supplied by the deployment environment.
- The example address uses OTLP/HTTP on port 4318 and path /v1/metrics. The collector or backend must enable a receiver on that exact protocol and address.
- step is the interval at which the registry aggregates and exports measurements. Choose a value balancing acceptable latency, network load, and backend ingestion capacity.

If the endpoint requires authentication, configure headers according to the mechanism supported by the backend and pull tokens from a secret manager or environment variables. Example header structure in application.yml:

~~~yaml
management:
  otlp:
    metrics:
      export:
        headers:
          Authorization: "Bearer ${OTLP_TOKEN}"
~~~

Never commit real tokens into configuration files stored in Git. Each environment should inject URLs, credentials, and TLS certificates via deployment configuration or a secrets management system. For HTTPS, verify the trust chain and certificate hostname; do not disable TLS verification to bypass connection errors.

On the OpenTelemetry Collector side, enable an OTLP receiver with the matching protocol, address, and port; the metrics pipeline must connect that receiver to processors and an exporter targeting the destination backend. The collector only receives data when the endpoint the application calls matches an active listening receiver.

~~~mermaid
flowchart LR
    A["Java Application"] --> B["Micrometer OTLP Registry"]
    B -->|"OTLP/HTTP export"| C["OpenTelemetry Collector"]
    C --> D["Metrics Backend"]
    D --> E["Grafana"]
~~~

Unlike Prometheus pull, in this model the application actively sends data. Therefore, monitor export errors, timeouts, authentication, and endpoint reachability from the network where the application runs.

## 6. Configuring Tags and Distributions for Useful Metrics

A successfully connected registry can still output hard-to-use data if metrics lack context or tags have excessive cardinality. Configure common tags with a finite set of values, such as:

- application: service name.
- environment: dev, staging, or production.
- region: defined deployment region.

Do not use userId, orderId, sessionId, email, or requestId as metric tags. Each new tag value can create an additional time series; values that are nearly unique per request can cause time series counts to spike, increasing memory, storage, and query cost.

For Timers or Distribution Summaries, enable histograms only when you need to query distributions and percentiles. Histograms generate additional bucket series, so consider the number of metrics, tags, and buckets. If the backend needs p95 or p99, verify that the registry actually emits appropriate histograms and the backend retains the necessary buckets.

Do not embed units into tag names as a substitute for defining measurement units. Choose consistent metric names and units, write clear descriptions, and keep naming stable across releases.

## 7. Verifying the Registry Connected and Exported Successfully

After deploying the configuration, verify end-to-end from application to backend in order:

1. **Verify application startup.** Check logs for registry creation errors, missing dependencies, invalid configuration, or connection failures.
2. **Verify the Prometheus registry side.** Call /actuator/prometheus from an authorized host. Look for baseline metrics such as JVM or HTTP and custom metrics like checkout_orders_completed_total. Final names may be normalized by the registry's conventions.
3. **Verify Prometheus scraping.** Open the Prometheus Targets page or query up{job="checkout-service"}. A value of 1 indicates the latest scrape succeeded; 0 or a DOWN target requires inspecting the scrape error.
4. **Verify the OTLP side.** Check application and Collector logs for export errors, timeouts, HTTP status codes, authentication issues, or wrong paths. Then query the metric in the receiving backend.
5. **Verify dashboards.** Confirm Grafana uses the right data source, time range, and query. If the backend has data yet panels are empty, inspect panel queries and filters.

Some common causes:

| Symptom | Causes to Check |
|---|---|
| No /actuator/prometheus endpoint | Missing Prometheus registry or Actuator, endpoint not exposed, wrong management path/port |
| Prometheus target DOWN | DNS or hostname not resolving, wrong port/path, firewall, TLS, or authentication |
| Application cannot send OTLP | Wrong URL, receiver not enabled, HTTP/gRPC mismatch, timeout, token, or certificate |
| Metrics exist but percentiles are missing | Histogram not enabled, wrong distribution config, or backend drops buckets |
| Abnormal growth in time series count | High-cardinality tags or meters registered repeatedly with many tag combinations |
| Dashboard shows no data despite backend having metrics | Wrong data source, query, time range, or filter variables |

You can test instrumentation using SimpleMeterRegistry in unit tests because it lets you read values directly in memory. However, those tests only verify that code records meters; they do not prove Prometheus scraping or OTLP export works. Real connectivity must be verified in an integration environment against the corresponding backend.

## 8. Registry Rollout Workflow for a Java Service

When introducing a registry into a new service, proceed step by step:

1. Choose the backend and protocol: Prometheus pull or OTLP push.
2. Add the right registry dependency and let Spring Boot manage compatible versions.
3. Inject the Spring Boot-configured MeterRegistry into instrumentation components.
4. Provide endpoints, scrape targets, or OTLP URLs per the chosen model; store credentials in secret management.
5. Set common tags with finite cardinality and configure histograms for metrics requiring distribution analysis.
6. Verify the endpoint or export, confirm data arrives in the backend, and then build queries and dashboards.

A registry is just one link in the metrics pipeline. A production configuration must ensure the application records accurate measurements, the registry exports in the right format, connectivity reaches the right destination, the backend ingests and retains data, and dashboards query the right source. Only when each link is verified do metrics become reliable enough to support monitoring and operational decisions.
