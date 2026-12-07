# Roles of the Prometheus Java Client, Micrometer, and Spring Boot Actuator

## 1. The Big Picture: Three Components at Three Different Layers

When a development team wants to bring metrics from a Java/Spring Boot service into Prometheus, they often encounter several library names:

- **Prometheus Java client**: an instrumentation and metrics exposition library for Java applications, with its own API for creating Counters, Gauges, Histograms, and collectors.
- **Micrometer**: a backend-neutral instrumentation API (*metrics facade*). Applications record `Counter`, `Timer`, `Gauge`, and other meter types through `MeterRegistry`.
- **Spring Boot Actuator**: Spring Boot's operational feature set that auto-configures Micrometer, registers infrastructure/JVM/web metrics, and exposes HTTP endpoints for operators to inspect or for Prometheus to scrape.

These three names are **not three Prometheus servers** and are not necessarily three dependencies you must add directly to the application. In a typical Spring Boot application, the default flow is usually:

```mermaid
flowchart LR
    A["HTTP request / business logic"] --> B["Spring Observations and Micrometer meters"]
    B --> C["MeterRegistry"]
    C --> D["micrometer-registry-prometheus"]
    D --> E["Prometheus Java client under the registry"]
    E --> F["Actuator /actuator/prometheus"]
    F -->|"HTTP scrape"| G["Prometheus server"]
    G --> H["TSDB + PromQL + rules"]
    H --> I["Grafana / Alertmanager"]
```

The diagram above highlights a common integration pattern, not a claim that every metric from an application passes through all of these layers. You can use the **Prometheus Java client directly** without Micrometer; you can also use Micrometer with many monitoring backends other than Prometheus.

**The most important question of this lesson:** *What is each layer responsible for, which layer should you use to create metrics, which layer exposes the endpoint, and which layer actually collects, stores, and queries them?*

This lesson belongs to the **Java and Spring Boot** chapter of the Prometheus operations module. The focus is on understanding the exact boundaries between instrumentation, registry, HTTP exposition, scraping, labels, PromQL, and the TSDB storage system.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish the roles of the Prometheus Java client, Micrometer, Spring Boot Actuator, and the Prometheus server.
2. Explain the flow from application behavior to `/actuator/prometheus` and then into time series in Prometheus.
3. Identify which dependencies a Spring Boot application needs and why Actuator alone is not enough without the Prometheus registry.
4. Compare `/actuator/metrics` with `/actuator/prometheus`.
5. Use `MeterRegistry` to create business metrics and understand how names and tags translate to Prometheus.
6. Know when to consider using the Prometheus Java client directly and avoid registering duplicate metrics across two instrumentation paths.
7. Configure a scrape job, check `up`, and analyze HTTP latency metrics with PromQL.
8. Recognize cardinality risks, endpoint security concerns, and library version issues.

## 2. Dividing Responsibilities: Who Produces Data, Who Collects It, Who Stores It?

A metric typically goes through five stages:

1. **Measuring events**: application code records order counts, processing duration, or queue sizes.
2. **Managing measurements**: instrumentation/registry libraries hold counters, timers, gauges, and label sets.
3. **Exposing metrics over HTTP**: an endpoint returns data in an appropriate Prometheus/OpenMetrics format.
4. **Scraping**: the Prometheus server actively connects to the endpoint on a schedule.
5. **Storing and using**: Prometheus TSDB stores series for querying via PromQL, recording/alerting rules, and Grafana.

| Component | Primary Responsibility | Not Primary Responsibility |
| --- | --- | --- |
| **Prometheus Java client** | Creating and managing metrics inside the JVM; providing exposition/collector components | Not a Prometheus TSDB server; does not orchestrate scraping across all services |
| **Micrometer Core** | Backend-neutral meter API and `MeterRegistry`; application/framework instrumentation | Does not provide a Prometheus HTTP endpoint on its own without the appropriate integration |
| **Micrometer Prometheus Registry** | Translates Micrometer meters into Prometheus format for scraping; integrates the underlying Java client | Does not replace the Prometheus server |
| **Spring Boot Actuator** | Auto-configuration, built-in metrics integrations, management endpoints such as `health`, `metrics`, `prometheus` | Not a storage backend or PromQL execution engine |
| **Prometheus server** | Service discovery, scraping, relabeling, TSDB, PromQL, rules | Does not understand the business meaning of a metric on the application's behalf |
| **Grafana** | Dashboards, data source querying, visualization | Not an instrumentation library attached inside Spring Boot |
| **Alertmanager** | Receiving, grouping, routing, and forwarding alerts from Prometheus | Does not generate metrics inside the JVM |

A common misconception is "adding `spring-boot-starter-actuator` means data is already in Prometheus." In reality, you need **a metrics exposition path** on the application, **a scrape configuration** on Prometheus, and **network connectivity** between both sides.

### 2.1. The Pull Model

```text
Spring Boot instance
  GET /actuator/prometheus  ← Prometheus server polls every 15s/30s
        |
        └─ Returns metrics payload for that specific instance

Prometheus server
  scrape_configs → target instance
  TSDB → series by job, instance, method, uri, status, ...
  PromQL → rate(), sum(), histogram_quantile()
```

Applications typically **do not proactively push metrics to the Prometheus server**. Prometheus calls each instance's endpoint. That affects how you configure firewalls, Kubernetes Service Discovery, HTTP paths, and `job`/`instance` labels.

For very short-lived batch workloads, you can consider Pushgateway or other telemetry architectures when genuinely needed, but those are exceptions requiring explicit design; do not turn every Spring Boot service into a push client just because the scrape endpoint hasn't been configured yet.

## 3. Prometheus Java Client: Direct Java-Level Instrumentation

The **Prometheus Java client** refers to the Java libraries provided by the Prometheus ecosystem for creating and registering metrics, managing series, and serving data in a format Prometheus can scrape.

Common capabilities include:

- **Counter:** cumulative value, typically increasing on events.
- **Gauge:** value that can go up or down, such as the number of pending tasks.
- **Histogram:** distribution statistics for latency, payload sizes, etc.
- **JVM instrumentation:** collecting common runtime metrics with the appropriate integration module.
- **Exposition:** serving data from the registry over an HTTP endpoint or servlet, depending on the module used.

The strength of this approach is direct control over the metrics model using Prometheus's own API. When building a **plain Java application**, a custom exporter, or when specific client features are needed, this can be a fitting choice.

### 3.1. Distinguishing the New Client Generation from Legacy simpleclient

In documentation and libraries, you may encounter two API generations:

| Client Family | Example API | Notes |
| --- | --- | --- |
| **Prometheus Java client 1.x** | `io.prometheus.metrics.core.metrics.Counter` | New client generation, using the `prometheus-metrics-*` module suite |
| **Prometheus simpleclient 0.x** | `io.prometheus.client.Counter` | Legacy API family; should not be mixed with the new client by default without checking compatibility |

The two APIs have similar-looking class names, but they are **not completely equivalent**. When reading an example on the Internet, identify the dependency generation before copying imports, collector registration code, and HTTP endpoint setup.

Modern Micrometer guides also distinguish:

- `micrometer-registry-prometheus`: integrates with the **new Prometheus Java client 1.x**.
- `micrometer-registry-prometheus-simpleclient`: integrates with **legacy simpleclient 0.x**.

These are **two alternative registry choices**, not two dependencies to install simultaneously in the same application. Choose based on your BOM, Spring Boot version, and compatibility requirements.

### 3.2. Illustrative Example Using the Java Client Directly

In a plain Java application with the new client dependencies and corresponding HTTP exporter, the typical API looks like this:

```java
import io.prometheus.metrics.core.metrics.Counter;
import io.prometheus.metrics.exporter.httpserver.HTTPServer;

public class StandaloneMetricsDemo {
    public static void main(String[] args) throws Exception {
        Counter jobs = Counter.builder()
                .name("batch_jobs_processed_total")
                .help("Number of processed batch jobs")
                .register();

        jobs.inc();

        HTTPServer server = HTTPServer.builder()
                .port(9400)
                .buildAndStart();

        System.out.println("Metrics exporter started");
        Thread.currentThread().join();
    }
}
```

This example illustrates the **idea of using the Java client directly**: registering a counter manually and starting an HTTP exporter. In real use, API versions and exporter dependencies must match the guide for the client suite you are using. Always verify the endpoint, port, and format with `curl`. Do not paste this example verbatim into a Spring Boot application that already exposes `/actuator/prometheus` without a clear reason, as it easily creates two metrics exposition paths and multiple distinct registries.

**The Java client library does not install a Prometheus server.** It only creates and exposes data from the Java process.

## 4. Micrometer: A Facade Layer So Applications Are Not Locked Into One Backend

Micrometer provides a common set of metrics concepts:

- `MeterRegistry`: where meters are registered and managed.
- `Counter`: cumulative counter.
- `Gauge`: reads a value at observation time.
- `Timer`: measures the duration and count of an operation.
- `DistributionSummary`: measures the distribution of values that are not necessarily durations.
- `LongTaskTimer`: tracks long-running tasks that are still in progress.
- `MeterFilter`: accepts, denies, renames/retags, or limits meters at the registry layer.

Instead of calling a specific backend's API:

```text
Business code → Micrometer Counter/Timer/Gauge
                        ↓
                  MeterRegistry
                     /      \
        Prometheus Registry  Other backend registry
```

As a result, most business code **does not need to change instrumentation APIs** when the operations team adds or switches monitoring backends. However, backends differ in data capabilities (histograms, native histograms, export steps, naming conventions, tag handling), so API neutrality **does not mean identical output across every backend**.

### 4.1. MeterRegistry Is the Primary Integration Point

In Spring Boot, the common pattern is to inject the Spring-managed `MeterRegistry`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class PaymentMetrics {
    private final MeterRegistry registry;

    public PaymentMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void accepted() {
        registry.counter("payments.accepted",
                "channel", "api").increment();
    }
}
```

The meter name in the Micrometer API is `payments.accepted`; when exported to Prometheus, it is typically normalized to an appropriate name like `payments_accepted_total` for a counter. The actual exported name depends on the meter type, naming convention, and registry version; you should not infer names solely by replacing every dot with an underscore.

In Spring Boot, inject the container-managed registry instead of instantiating standalone registries across multiple beans. That way, auto-configuration, common tags, filters, and Actuator endpoints all observe the intended meters together.

### 4.2. How Counter Differs from Timer and Gauge

| Meter Type | Common Question | PromQL Hint |
| --- | --- | --- |
| Counter | How many events occurred, and at what rate? | `rate(counter_total[5m])` |
| Timer | How many calls, total duration, and latency distribution? | `rate(timer_seconds_count[5m])` and `_sum`/`_bucket` when present |
| Gauge | How much/many remain at observation time? | Instant query or `max_over_time` |
| DistributionSummary | Distribution of sizes, bytes per request, etc. | `_count`, `_sum`, `_bucket` depending on configuration |
| LongTaskTimer | How many long tasks are currently running and what is their current total duration? | Depends on the series generated by the exporter |

**Do not use a Gauge to count cumulative requests** if you need to compute `rate` with counter reset handling. And do not use a Counter to represent queue depth, which can decrease.

### 4.3. Timer and Histograms

A `Timer` typically records count and total duration. An expression like:

```promql
sum(rate(checkout_operation_duration_seconds_sum[5m]))
/
sum(rate(checkout_operation_duration_seconds_count[5m]))
```

can compute the **average duration**, provided the registry exports names matching the example. However, **p95 cannot be derived from count/sum**.

To compute p95 in PromQL with a classic histogram, you need `_bucket` series and the `le` label. Micrometer supports distribution configurations such as `publishPercentileHistogram()` or service-level objective (SLO) buckets. Enabling histograms increases series count, so enable them only for timers that genuinely need latency distribution/SLO tracking.

### 4.4. MeterFilter and Cardinality Governance

Micrometer provides `MeterFilter` to reduce the risk of creating meters with unbounded labels. For example:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MetricsPolicy {
    @Bean
    MeterFilter limitUriTagValues() {
        return MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                100,
                MeterFilter.deny()
        );
    }
}
```

This is an **illustrative guardrail**, not a substitute for route template design. When the tag value threshold is exceeded, new meters may be denied; if the filter is too strict, necessary data will be lost. For HTTP instrumentation, prefer capturing `uri`/route in **templated route form** like `/api/orders/{id}`, rather than raw paths or query strings.

## 5. Spring Boot Actuator: Auto-Configuration and the HTTP Operational Surface

Spring Boot Actuator provides endpoints and integrations to support application operations. When the appropriate dependencies are present, Spring Boot:

1. Detects Micrometer and configures an appropriate `MeterRegistry`.
2. Registers standard metric groups such as JVM memory, GC, threads, CPU/process, and certain framework components.
3. Integrates observation/instrumentation for HTTP servers, HTTP clients, and supported libraries.
4. Provides an endpoint to inspect metrics within the application and an endpoint for Prometheus scraping.
5. Supports configuring exposure, common tags, distribution settings, and filters via configuration properties or beans.

**Actuator does not replace the Prometheus server**: it does not collect across hundreds of Pods, manage a centralized TSDB, or execute PromQL recording/alerting rules the way Prometheus does.

### 5.1. Two Easily Confused Endpoints

| Spring Boot Endpoint | Output | Intended For |
| --- | --- | --- |
| `/actuator/metrics` | Diagnostic JSON listing meters/details under Micrometer names | Humans and tools checking which meters exist in the application |
| `/actuator/prometheus` | Registry-compatible Prometheus/OpenMetrics exposition | **Prometheus server scraping** |
| `/actuator/health` | Health status depending on configuration | Liveness/readiness checks, not a metrics store |

Example:

```text
GET http://127.0.0.1:8080/actuator/metrics
→ JSON list of meters such as jvm.memory.used, http.server.requests

GET http://127.0.0.1:8080/actuator/metrics/http.server.requests
→ JSON details of measurements + availableTags

GET http://127.0.0.1:8080/actuator/prometheus
→ Metric lines like jvm_..., process_..., http_server_requests_seconds_...
```

Prometheus scrapes must point to `/actuator/prometheus`, **not** `/actuator/metrics`. The `/actuator/metrics` API is not an exposition format for Prometheus to scrape directly.

Additionally, if the application changes `management.endpoints.web.base-path` or uses a separate management context path/port, the actual URL must be verified against that configuration.

### 5.2. Exposure Is a Required Step

The `prometheus` Actuator endpoint is not opened over HTTP by default merely because the registry is on the classpath. You must explicitly choose which endpoints are exposed.

Example exposing only the endpoints needed for this lesson:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,prometheus,metrics"
```

In production, `metrics` is a diagnostic endpoint that is usually unnecessary for Prometheus scraping; you may want to expose only `health,prometheus`. Do not use `include: "*"` carelessly, as other Actuator endpoints can contain sensitive information or operational actions.

**Exposure is not an authentication/authorization mechanism.** You must distinguish between "the endpoint is enabled over HTTP" and "only authorized callers can access it."

## 6. Choosing Dependencies for a Spring Boot Application

In the standard Spring Boot + Micrometer + Prometheus setup, two functional pieces are required:

- **Actuator** for management/metrics integration in Spring Boot.
- **Prometheus Micrometer registry** to produce Prometheus exposition data.

For Spring Boot applications using Spring Boot's dependency management/BOM, you generally do not need to pin individual Micrometer versions. Example Maven dependencies (inside `<dependencies>` of `pom.xml`):

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-prometheus</artifactId>
  <scope>runtime</scope>
</dependency>
```

Illustrative Gradle Groovy DSL:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

These examples assume the project already has the Spring Boot plugin/parent or BOM managing dependencies, Java/Spring Web, and an appropriate build setup. They are **not complete standalone `pom.xml`/`build.gradle` files**.

### 6.1. Pay Attention to Spring Boot Versions and Client Families

Different Spring Boot/Micrometer releases may change modules, API packages, export settings, and auto-configuration. Key distinctions:

- **Spring Boot 3.x**: the Actuator starter + Prometheus registry pattern is widely standard.
- **Spring Boot 4.x**: starters are further modularized (for example, a Micrometer metrics starter appears in the catalog); when creating or upgrading a project, follow the exact dependencies and configuration of the **minor/patch version in use**.
- **New Micrometer Prometheus registry**: `micrometer-registry-prometheus` pairs with the Prometheus Java client 1.x generation.
- **Legacy registry**: `micrometer-registry-prometheus-simpleclient` pairs with simpleclient 0.x; use only when there is a genuine compatibility requirement.

Do not add both the new and legacy Prometheus registries simultaneously "just to be safe." Having multiple exporter versions/clients on the classpath can cause compatibility issues, unexpected metric naming, or missing endpoints. Rely on the Spring Boot-managed BOM and inspect the dependency tree when errors occur.

### 6.2. What Happens If You Only Add Actuator?

The application may serve `/actuator/health` and diagnostic `/actuator/metrics` depending on exposure. However, `/actuator/prometheus` depends on the Prometheus registry. Without `micrometer-registry-prometheus`, the scrape endpoint may **not exist** or be unavailable even though Actuator is working.

Conversely, adding only the Micrometer registry without Actuator or a corresponding HTTP exposition mechanism also **does not guarantee** `/actuator/prometheus` will exist. In plain Java applications, you must use an appropriate HTTP server/servlet/exporter to publish the data.

## 7. Minimal Lab: Enabling Metrics for a Spring Boot Application

Assume you already have a Spring Boot Web application running on port `8080`. There is no need to spin up a Prometheus server inside the same process.

### 7.1. Step 1 — Add Dependencies

Use Actuator and `micrometer-registry-prometheus` as shown in the previous section, ensuring the build follows the project's official Spring Boot version.

### 7.2. Step 2 — Configure application.yml

```yaml
server:
  port: 8080

spring:
  application:
    name: checkout-api

management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"
  metrics:
    tags:
      application: checkout-api
      environment: lab
```

Meaning:

- `server.port`: HTTP port of the application in the lab.
- `spring.application.name`: logical application name; does not automatically equal the `job` label in Prometheus.
- `management.endpoints.web.exposure.include`: exposes the selected endpoints.
- `management.metrics.tags`: adds **common tags** to meters via Micrometer.

In production, `environment`, `region`, `cluster`, or `application` should have small, governed value sets. Avoid common tags containing `request_id`/`user_id` or arbitrary Pod names across all metrics.

### 7.3. Step 3 — Start the Application and Call the Endpoints

Once the application is running:

```bash
curl -i http://127.0.0.1:8080/actuator/health
curl -i http://127.0.0.1:8080/actuator/metrics
curl -i http://127.0.0.1:8080/actuator/prometheus
```

Verify:

- `/actuator/health` returns health information according to configuration.
- `/actuator/metrics` lists the registered meters.
- `/actuator/prometheus` returns metrics in appropriate text/OpenMetrics format with `jvm_...` or `process_...` samples depending on version/runtime.

An **illustrative** excerpt of exposition (not guaranteed verbatim across all versions):

```text
# HELP jvm_memory_used_bytes The amount of used memory
# TYPE jvm_memory_used_bytes gauge
jvm_memory_used_bytes{area="heap",application="checkout-api",environment="lab",id="G1 Eden Space"} 1234567
```

Actual metric names, label ordering, units, HELP descriptions, and JVM memory pools depend on JVM version, framework, registry, and current data. Check the real endpoint rather than copying expressions hardcoded to an arbitrary runtime name.

### 7.4. If the Prometheus Endpoint Returns 404

Check in order:

1. Is `spring-boot-starter-actuator` on the runtime classpath?
2. Is `micrometer-registry-prometheus` resolved to the right version via the BOM?
3. Does `management.endpoints.web.exposure.include` contain `prometheus`?
4. Is the endpoint blocked by `management.endpoint.prometheus.access`, exclude rules, or security rules?
5. Do `management.server.port` or `management.endpoints.web.base-path` alter the URL?
6. Are there auto-configuration errors or dependency conflicts in the startup logs?

If you receive **401/403** instead of 404, check authentication/authorization first rather than assuming a missing dependency.

## 8. Connecting the Prometheus Server to Spring Boot Actuator

The Prometheus server needs a `scrape_config` that knows where the application is listening:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: spring-checkout
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - "127.0.0.1:8080"
        labels:
          environment: lab
```

In this lab, Prometheus and Spring Boot run **directly on the same machine**, so `127.0.0.1:8080` is appropriate. If Prometheus runs inside Docker/Kubernetes/a VM, `127.0.0.1` refers to the Prometheus process's own network context; replace it with an actually reachable address and verify firewalls, Service Discovery, TLS, or credentials.

### 8.1. Meaning of Labels in Prometheus

After a successful scrape, you will typically see:

```promql
up{job="spring-checkout"}
```

The result may include labels:

```text
job="spring-checkout"
instance="127.0.0.1:8080"
environment="lab"
```

- `job` comes from Prometheus's `job_name`.
- `instance` usually comes from the target address after target relabeling if not overridden.
- `environment` is a target label added in `static_configs.labels`.
- `application` is added from the **Micrometer common tag** inside the application, so it appears on registry-generated metrics; it is not automatically present on `up`, which Prometheus generates itself.

Therefore, the expression:

```promql
up{application="checkout-api"}
```

may return no results if `application` is only attached on the Micrometer side while the `up` target metric does not carry it. When you need `application` consistently across `up` as well, design a corresponding **target label** in Prometheus.

### 8.2. Distinguishing UP from Business Health

`up=1` only indicates that Prometheus scraped the endpoint successfully. It **does not prove** the database is healthy, APIs are error-free, or business SLOs are met. The `/actuator/health` endpoint serves a different purpose, while error rates and latency require dedicated business/HTTP metrics and PromQL.

Conversely, `up=0` means the scrape of an active target failed; causes can include DNS, network, port, HTTP status, auth, timeout, parsing, or limit policies.

## 9. Creating Business Metrics with Micrometer in a Controller

Consider an API handling order creation requests. We need:

- A Counter tracking orders accepted by the system.
- A Timer measuring operation processing duration.
- Both using **stable** labels without customer IDs or order IDs.

```java
package example.checkout;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final MeterRegistry registry;
    private final Counter acceptedOrders;
    private final Timer processingTimer;

    public OrderController(MeterRegistry registry) {
        this.registry = registry;

        this.acceptedOrders = Counter.builder("checkout.orders.accepted")
                .description("Accepted order creation requests")
                .tag("channel", "api")
                .register(registry);

        this.processingTimer = Timer.builder("checkout.order.processing")
                .description("Duration of order processing")
                .tag("operation", "create")
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(300),
                        Duration.ofSeconds(1)
                )
                .register(registry);
    }

    @PostMapping
    public ResponseEntity<Map<String, String>> createOrder() {
        Timer.Sample sample = Timer.start(registry);
        try {
            // In a real application: validate input, call service, record transaction...
            acceptedOrders.increment();
            return ResponseEntity.ok(Map.of("status", "accepted"));
        } finally {
            sample.stop(processingTimer);
        }
    }
}
```

This is a Java example in Spring MVC illustrating the API and metrics exposition path, **not a complete business implementation**. In real systems, increment the counter **only when** the operation genuinely succeeds per the metric definition; here, requests are always accepted in the skeleton.

### 9.1. What Happens After Calling POST

Send a few requests:

```bash
curl -X POST http://127.0.0.1:8080/api/orders
curl -X POST http://127.0.0.1:8080/api/orders
```

Then fetch:

```bash
curl -fsS http://127.0.0.1:8080/actuator/prometheus
```

Following the registry's naming convention, you will see metrics related to:

- `checkout.orders.accepted` — Counter.
- `checkout.order.processing` — Timer.
- Spring Boot's automatic HTTP server meters, if appropriate instrumentation is configured.

The Prometheus format usually normalizes names to snake_case and appends appropriate units/suffixes, e.g., `checkout_orders_accepted_total` and timer series like `checkout_order_processing_seconds_count`, `_sum`, and `_bucket` if the corresponding histogram is exported.

**Actual names must be verified at `/actuator/prometheus`.** Do not author production dashboards based purely on guessed names, as naming conventions and configurations can vary across Micrometer versions.

### 9.2. A Counter Should Not Be Re-Created Arbitrarily

The constructor above registers the meters once and reuses them across requests. If every request calls:

```java
registry.counter("checkout.orders.accepted", "order_id", orderId).increment();
```

you can generate a huge number of meters/series per order. This is an **anti-pattern** because `order_id` typically has a very large value space. Use shared Counters per operation/channel or bounded segments; to investigate a specific order, switch to logs/traces while controlling sensitive information.

### 9.3. Timer and SLO Buckets in the Example

`serviceLevelObjectives(100ms, 300ms, 1s)` represents key latency thresholds. When the corresponding registry/bucket configuration exports `_bucket` series, you can measure the ratio of requests below a threshold and estimate quantiles.

Do not confuse SLO thresholds with a guarantee that "a histogram always has exactly three buckets." Exporters may provide additional buckets or behave differently depending on registry type and configuration. Always inspect the actual `le` values.

### 9.4. Interaction with Automatic HTTP Metrics

Spring Boot can automatically measure HTTP server requests under the `http.server.requests` meter. The custom timer `checkout.order.processing` measures the **operation scope** where your code starts and stops it inside the Controller. That is not necessarily identical to end-to-end HTTP duration from connection acceptance until the response completes.

When designing SLOs, clearly define:

- Does the SLI measure **end-to-end request latency** or operation processing time?
- Does it include failed requests, timeouts, and requests that never reach the controller?
- Is the framework-generated `uri` label normalized to a route template?
- Which timer's histogram buckets back percentile/SLO queries?

Do not treat two timers with different scopes as if they were the same metric.

## 10. Automatic HTTP Server Metrics: Names and Tags to Understand

In many Spring Boot setups with appropriate Micrometer/Observation support, the HTTP server metric is identified at the Micrometer level as:

```text
http.server.requests
```

When exported to Prometheus, series names may appear as:

```text
http_server_requests_seconds_count{method="POST",uri="/api/orders",status="200",...}
http_server_requests_seconds_sum{method="POST",uri="/api/orders",status="200",...}
```

This is an example for versions/settings exporting timers in classic format. **Exact meter count, tag names, and output must be checked on your specific runtime.** Do not assume every application has histogram buckets enabled by default or that every HTTP framework behaves identically.

Commonly important tags:

| Tag | Question Answered | Things to Watch |
| --- | --- | --- |
| `method` | GET, POST, PUT... | Relatively small value set |
| `uri` or `route` | Which endpoint is slow/failing? | Must be a **route template**, not a URL containing IDs |
| `status` | Which HTTP status? | Can be aggregated into status classes |
| `exception` / outcome | Which error category? | Depends on framework/observation convention |
| `application` | Which logical service? | Can be a controlled common tag |
| `instance` | Which replica? | Usually a Prometheus target label, no need to add per request |

### 10.1. Do Not Use Raw URIs as Tags

Two URLs:

```text
GET /api/orders/1001
GET /api/orders/1002
```

should share a single route template value:

```text
uri="/api/orders/{id}"
```

If replaced by `uri="/api/orders/1001"` and `uri="/api/orders/1002"`, cardinality grows with the number of orders. Putting `request_id`, `user_id`, IP, or query strings into tags carries even greater risk.

Spring MVC/frameworks usually retain route pattern metadata after matching. Prefer convention/framework instrumentation that extracts this pattern, and verify behavior for 404/unmatched routes because custom middleware sometimes falls back to the raw path.

### 10.2. Counters and Histograms Are Aggregated Data, Not Events

An HTTP timer/counter does not retain the full history of individual requests. To find out which specific request failed, use structured logs and tracing with correlation IDs.

When integrating Micrometer Tracing, metrics can link to traces via **exemplars** if the exporter version, format, tracing context, and Prometheus/Grafana support them. Exemplars do not mean adding `trace_id` to every time series labelset.

## 11. PromQL from Spring Boot Metrics

After confirming the actual names at `/actuator/prometheus`, assume the application exports classic series such as:

```text
http_server_requests_seconds_count
http_server_requests_seconds_sum
http_server_requests_seconds_bucket
```

### 11.1. Request Rate by Route

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{job="spring-checkout"}[5m])
)
```

This is the average HTTP requests/second over a 5-minute window, grouped by normalized `uri` value.

### 11.2. HTTP 5xx Error Ratio

Example grouping by job:

```promql
sum by (job) (
  rate(http_server_requests_seconds_count{
    job="spring-checkout",
    status=~"5.."
  }[5m])
)
/
sum by (job) (
  rate(http_server_requests_seconds_count{job="spring-checkout"}[5m])
)
```

The regex `5..` matches three-digit HTTP status codes starting with 5. Verify that the `status` label actually uses that format. The ratio may return no result when there are no requests or the denominator is missing/zero; apply explicit traffic thresholds and no-data handling when using it in alerts.

### 11.3. Average Latency

```promql
sum by (uri) (
  rate(http_server_requests_seconds_sum{job="spring-checkout"}[5m])
)
/
sum by (uri) (
  rate(http_server_requests_seconds_count{job="spring-checkout"}[5m])
)
```

The unit is seconds/request. This is the **mean**, not p95. If some routes have no traffic during the window, the expression may yield no meaningful result.

### 11.4. P95 from a Classic Histogram

Use only if the timer actually exports `_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (uri, le) (
    rate(http_server_requests_seconds_bucket{
      job="spring-checkout"
    }[5m])
  )
)
```

The `le` label must be preserved when aggregating a classic histogram. If histograms are not enabled or the metric name differs, an empty query does not mean Prometheus is broken—it may simply mean the application does not export bucket series yet.

### 11.5. Ratio Below an SLO Threshold

Assuming a `le="0.3"` bucket actually exists:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_bucket{
    job="spring-checkout",
    le="0.3"
  }[5m])
)
/
sum by (uri) (
  rate(http_server_requests_seconds_count{
    job="spring-checkout"
  }[5m])
)
```

The result is the fraction of requests in the histogram taking at most roughly 0.3 seconds per route, provided buckets are properly designed and label series are aggregated correctly.

For the custom timer `checkout.order.processing` with different bucket names, queries must be updated to match the actual metric. Do not mistakenly use the HTTP server histogram to answer questions about operation-specific timing.

## 12. How Observability, the Observation API, and Tracing Relate

In modern Spring Boot generations, many framework instrumentations integrate the **Micrometer Observation API**:

```text
HTTP request
    ↓
Observation start/stop + context
    ↓
Metrics observation handler → MeterRegistry
Tracing observation handler → tracing system (if configured)
    ↓
Metrics + traces correlated when appropriate context exists
```

This allows a single instrumentation point to produce both metrics and traces through their respective handlers. However:

- **Observation does not mean every event automatically gets a trace.** You still need a tracing implementation/exporter and a sampling policy.
- **Micrometer Tracing does not make Prometheus scraping succeed on its own.** Prometheus still needs target configuration and an endpoint.
- **Metric tags are not the same as trace attributes.** Traces can carry richer specific data; metrics require low-cardinality labels to avoid high cardinality.
- **Exemplars** allow linking from a histogram metric to a representative trace when supported by components, not by default across all setups.

If Spring Boot already uses Observation for the HTTP server, do not add a duplicate filter recording an identical full-request HTTP Timer just to "have metrics"; that can create semantically duplicate series and increase overhead. Add a custom metric only when it answers a new question.

## 13. When Should You Use the Prometheus Java Client Directly?

Most Spring Boot applications can start with **Micrometer + Actuator + Prometheus registry**. However, there are cases where teams deliberately choose the Prometheus Java client directly:

1. **Non-Spring Boot Java applications**: managing lifecycle, registry, and HTTP endpoints manually.
2. **Custom exporters** for third-party systems: reading external state and emitting metrics in the Prometheus model.
3. **Specific Prometheus Java client features** not yet fully supported by the facade/registry in use.
4. **Legacy systems** already instrumented with simpleclient with no immediate migration plan.
5. **Specialized format or metric type requirements** whose support has been verified across both the client and Prometheus server.

Decision table:

| Criterion | Micrometer + Actuator | Direct Prometheus Java client |
| --- | --- | --- |
| Standard Spring Boot HTTP service | **Preferred** | Usable, but requires extra integration effort |
| Business Counter/Timer/Gauge metrics | Convenient, vendor-neutral | Possible using direct client APIs |
| Automatic JVM/framework metrics | Included via Spring Boot/Micrometer binders | Possible using separate JVM instrumentation modules |
| HTTP endpoint in Spring | `/actuator/prometheus` auto-configured with proper dependencies and exposure | Requires custom endpoint/servlet/exporter or adapter |
| Multiple monitoring backends | Convenient via multiple registries | More focused on Prometheus |
| Client-only features | May be unsupported or mapped differently | Direct control |
| Risk of duplicates when added to Boot already using Micrometer | Low if using a single Spring-managed registry | Higher if creating a separate registry/endpoint and emitting identically named metrics |

### 13.1. Avoiding "Two Sources of Truth" Inside One JVM

A design flaw:

```text
Business code ─→ Micrometer MeterRegistry ─→ /actuator/prometheus
           └─→ Separate Prometheus Java client ─→ /metrics
```

If both emit `http_requests_total` for the same set of requests, Prometheus may scrape both endpoints and accidentally double-count traffic. If identical metric names/labelsets land on a single target series, collisions or unexpected ingestion behavior can occur.

In a system carrying both APIs for legacy compatibility:

- Define the **owner** of each metric group.
- Specify which endpoint Prometheus scrapes.
- Avoid emitting duplicate metric names and duplicate semantics.
- Test counts/sums/buckets and labels during upgrades.
- Maintain a clear migration path to a single unified API/registry.

Do not register a direct client Collector and assume it will automatically appear in the Actuator registry; that depends on the registry and corresponding bridge mechanism.

## 14. Distinguishing Micrometer Metric Names from Prometheus Names

Micrometer typically uses dot-separated meter names:

```text
jvm.memory.used
http.server.requests
checkout.order.processing
```

In Prometheus exposition, names are normalized according to the registry's naming convention, for example:

```text
jvm_memory_used_bytes
http_server_requests_seconds_count
checkout_order_processing_seconds_sum
```

These examples illustrate common defaults. Depending on meter type, unit, client, registry, and version, suffixes like `_seconds`, `_bytes`, `_total`, `_count`, `_sum`, and `_bucket` are generated according to specific rules.

### 14.1. Why Does /actuator/metrics Use Different Names?

`/actuator/metrics` is a **diagnostic endpoint for Micrometer meters**. To inspect a JVM meter there, the path uses forms like:

```text
GET /actuator/metrics/jvm.memory.used
```

Whereas PromQL might query:

```promql
jvm_memory_used_bytes{job="spring-checkout"}
```

Calling `/actuator/metrics/jvm_memory_used_bytes` may fail to find the meter because this endpoint expects the **original Micrometer name**, not the normalized Prometheus name.

### 14.2. Keeping Names and Units Consistent

Design principles:

- Do not create two metrics with different meanings that normalize to the same Prometheus name.
- Use `Timer` for durations with clear units; avoid exporting milliseconds under a `*_seconds` name.
- Use Counter for increasing events; do not use Gauge to fake a counter.
- Choose few, meaningful labels; a metric should be describable in one sentence.
- When changing schemas, evaluate the impact on dashboards, alerts, recording rules, and historical series.

Do not rely on regex renaming in Prometheus as the primary fix for flawed instrumentation. Fixing names and units at the source is always easier to maintain.

## 15. Endpoint Security and Network Access Control

`/actuator/prometheus` can expose:

- JVM/process memory and resource usage.
- Application names, versions, or deployment regions if tagged.
- Route names, statuses, and exception groups.
- Custom metrics containing internal details or inappropriate labels.

Therefore, **do not expose the endpoint on the public Internet by default**.

Common operational approaches:

| Environment | Typical Protection Approach |
| --- | --- |
| Local binary/localhost for learning | Listen only on the local interface or restrict via firewall |
| Kubernetes | Metrics Service/Pods accessible only inside the cluster, appropriate NetworkPolicy and RBAC |
| VM/bare metal | Management network, firewall, TLS, and authentication when the network path is untrusted |
| Spring Security present | Dedicated Actuator access rules tested for 401/403/200 |

You can separate the management port via `management.server.port`, but separating ports **does not secure** the endpoint by itself; network policies and authentication are still needed. If Prometheus and the application live in different network namespaces, ensure the endpoint is reachable from Prometheus.

Example defining a management port **strictly to illustrate configuration**:

```yaml
management:
  server:
    port: 9091
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
```

With this configuration, Prometheus must scrape `HOST:9091/actuator/prometheus` instead of the default `HOST:8080/actuator/prometheus`. Before applying, verify host/interface binding and auth policies.

### 15.1. Exposure Does Not Equal Discovery

Enabling `/actuator/prometheus` does not mean Prometheus knows the target exists. In Kubernetes, you need Service Discovery or `static_configs`/`file_sd_configs`; relabeling can be used to filter by namespace, service, port, and environment.

Similarly, Prometheus discovering a Pod does not guarantee the endpoint is accessible or that the registry is configured. Each layer must be verified.

## 16. Cardinality and Cost of Java Metrics

Micrometer can create many meters if invoked with the same name but different tag sets. Prometheus treats each unique label combination as a distinct time series.

Good example:

```text
checkout_orders_accepted_total{channel="api",application="checkout-api"} 1254
checkout_orders_accepted_total{channel="web",application="checkout-api"} 731
```

Bad example:

```text
checkout_orders_accepted_total{
  user_id="u-428193",
  order_id="o-918273",
  request_id="r-857392"
} 1
```

Every user/order/request can create a new labelset. From the Java application perspective:

- Micrometer/registry must manage a growing number of meter IDs.
- The exporter must generate an increasingly large `/actuator/prometheus` response.
- Prometheus must parse and ingest more series.
- TSDB, queries, remote write, and Grafana incur higher costs.
- Identifying data may appear in the endpoint and storage systems.

**Do not hash user IDs as a default workaround**: unique hashes per user still produce high cardinality and can pose data-linkage risks.

### 16.1. Three Tag Design Principles

1. **Clear operational question.** E.g., "What is the error rate per HTTP route?"
2. **Bounded/controlled value set.** E.g., `method`, `status_class`, route template.
3. **No request identifiers or sensitive information.** Move detailed data to logs/traces when appropriate.

### 16.2. Histograms Increase Series Count

When classic histograms are enabled, each tag combination adds multiple `_bucket` series plus `_sum` and `_count`. Consider:

- Number of distinct routes/methods/statuses.
- Number of replicas and environments.
- Number of buckets actually required for SLOs.
- PromQL query windows and percentile requirements.
- TSDB/remote storage capacity.

Do not enable `percentiles-histogram` for all timers across all tags without measuring impact. And do not directly average per-replica p95 values to compute "service-wide p95"; to aggregate across replicas, use appropriate histogram buckets and `histogram_quantile`.

## 17. Common Integration Errors and Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `/actuator/health` works but `/actuator/prometheus` returns 404 | Missing Prometheus registry, endpoint not exposed, or access restricted | Check dependencies, exposure, access, base path |
| `/actuator/prometheus` returns 401/403 | Security policy requires authentication | Check Spring Security and Prometheus credentials |
| `/actuator/metrics` has the meter but `/actuator/prometheus` does not | Registry/exporter misconfigured or meter incompatible | Check registry beans, runtime classpath, and actual response |
| Prometheus `up=0` | Wrong target/port/path, timeout, auth, network, TLS, or parse error | Check Targets `lastError` and test curl from the Prometheus machine |
| Prometheus `up=1` but custom metric missing | Meter not yet registered or code path not executed; wrong query name | Trigger business endpoint, check Actuator metrics and exposition |
| Querying `http.server.requests` in PromQL yields no results | Not using the normalized name | Inspect `/actuator/prometheus` and the corresponding `http_server_requests_*` name |
| p95 query is empty | `_bucket` not exported, wrong metric name, or insufficient samples in window | Check histogram config, buckets, scrape interval, and `rate` |
| Multiple series for the same function | Two registries/collectors or double instrumentation | Audit instrumentation sources, dependency tree, endpoints |
| JVM metrics differ from tutorial | Different JVM/runtime/framework or Micrometer version | Inspect actual endpoint and docs for your exact version |
| App memory grows after adding tags | Dynamic tags like user/order/request ID creating too many meters | Remove dynamic tags, use templates, and enforce cardinality limits |
| Slow target scrape | Exposition contains too many metrics or app is overloaded | Check `scrape_duration_seconds`, response size, and JVM CPU |
| Dashboard/alert breaks after upgrade | Naming convention or registry/client changed metric names | Diff exposition before/after rollout, update rules |
| Prometheus container cannot reach `127.0.0.1:8080` | Container loopback does not point to host running Spring Boot | Use proper DNS/Service/IP within the network |
| HTTP metrics contain real IDs in routes | Custom convention capturing raw path | Fix instrumentation to use route templates; check unmatched routes |
| HTTP Counter appears to reset repeatedly | Scraping through a load balancer hitting different Pods each time | Scrape each instance/Pod individually and aggregate in PromQL |

### 17.1. Verification Chain from Application to Prometheus

1. **Dependencies:** Are Actuator and Prometheus registry present? Are new and legacy clients mixed?
2. **Auto-configuration:** Does the Spring-managed `MeterRegistry` register meters?
3. **Application behavior:** Does the code execute the operation that creates the Counter/Timer?
4. **HTTP exposition:** Does `/actuator/prometheus` actually return metrics with expected names and tags?
5. **Network and security:** Can Prometheus reach the endpoint from its network context?
6. **Discovery and scrape config:** Are job/instance/path/port correct?
7. **Targets:** Is `up` 1 or 0, and what does `lastError` report?
8. **TSDB/PromQL:** Is the metric ingested and queried with the right name and labelset?
9. **Dashboards/rules:** Do expressions match the metric family, buckets, and time range?

Running `promtool check config` only validates the Prometheus configuration; it **cannot replace** verifying the Spring Boot endpoint and runtime dependencies.

## 18. Comprehensive Lab: From Java API to Grafana

This lab is intended for a lab environment. Assume a Spring Boot Web application with endpoint `POST /api/orders` and a local Prometheus server.

### 18.1. Execution

1. Add Actuator and `micrometer-registry-prometheus` dependencies managed by your Spring Boot BOM.
2. Configure exposure for `health,metrics,prometheus` in `application.yml`.
3. Inject `MeterRegistry`, creating one `Counter` and one `Timer` with bounded tags in the API.
4. Start the app and invoke the API several times.
5. Check `/actuator/metrics` to observe Micrometer meter names.
6. Check `/actuator/prometheus` to observe metric exposition and normalized names.
7. Configure Prometheus to scrape `/actuator/prometheus`.
8. Verify `up{job="spring-checkout"} == 1` after successful scrapes.
9. Query request rate and average latency, plus p95 if the timer exports histogram buckets.
10. Verify the Grafana dashboard reads the same Prometheus datasource, not `/actuator/metrics` as a Prometheus datasource.

### 18.2. Expectations and Checks

| Check | Pass Sign |
| --- | --- |
| Actuator configured | `GET /actuator/health` returns appropriate HTTP response |
| Prometheus registry on runtime | `GET /actuator/prometheus` returns metrics exposition |
| Custom Counter working | Value increments when calling the business endpoint; no `order_id` tags generated |
| Custom Timer working | Count and total duration series or meters appear |
| Prometheus scraping succeeds | Job/target appears in Targets with `up=1` |
| PromQL uses right names | Queries return matching series after several scrapes |
| Histogram p95 | Queried only when `_bucket`/`le` or another supported histogram type syntax is present |
| Reasonable security | Metrics endpoint is not exposed publicly without controls |

### 18.3. Self-Assessment Questions

**Q1.** Why does adding only `micrometer-registry-prometheus` not guarantee `/actuator/prometheus` exists?

*Hint:* The registry handles metric formatting/export, while the Actuator HTTP endpoint requires auto-configuration and proper exposure.

**Q2.** Why is Spring Boot Actuator not a Prometheus server?

*Hint:* Actuator runs inside the application and serves an endpoint; Prometheus server handles scraping, TSDB, and PromQL/rules.

**Q3.** When should you choose the Prometheus Java client directly over Micrometer?

*Hint:* Plain Java apps/custom exporters, client-specific features, or controlled legacy systems; typical Spring Boot apps prefer Micrometer/Actuator integration.

**Q4.** `http.server.requests` appears in `/actuator/metrics`, but querying `http.server.requests` in Prometheus returns empty. What do you check?

*Hint:* Normalized names, typically like `http_server_requests_seconds_*`; inspect actual exposition before writing PromQL.

**Q5.** You want HTTP p95 latency, but only `_count` and `_sum` exist. Can you compute exact p95?

*Hint:* No. Those two values only support event count, total duration, and mean; you need histogram buckets or an appropriate distribution solution.

**Q6.** What is the biggest problem with attaching `order_id` as a Counter tag?

*Hint:* Cardinality grows per order, increasing memory/exporter/scrape/TSDB load as well as data exposure risk.

**Q7.** Should you use both `micrometer-registry-prometheus` and `micrometer-registry-prometheus-simpleclient` simultaneously to ensure compatibility?

*Hint:* No. They integrate two different Prometheus client generations; pick one according to your BOM and migration plan.

**Q8.** Job `spring-checkout` has `up=1`, yet the HTTP error rate is high. Is that contradictory?

*Hint:* No. `up` only proves the scrape succeeded, not overall business health.

## 19. Key Takeaways

- **Prometheus Java client** is a library to create and export metrics directly in Java; the modern 1.x generation differs from legacy simpleclient 0.x.
- **Micrometer** provides `MeterRegistry`, `Counter`, `Timer`, `Gauge`, etc., allowing applications to instrument with minimal backend lock-in.
- **Spring Boot Actuator** auto-configures most JVM/framework metrics and exposes management endpoints. With the Prometheus registry and exposure enabled, `/actuator/prometheus` is the Prometheus scrape endpoint.
- `/actuator/metrics` is a JSON diagnostic endpoint for Micrometer meters; it **does not replace** `/actuator/prometheus`.
- Prometheus server must still discover/scrape each instance, attach `job`/`instance` labels, write to TSDB, and evaluate PromQL/rules. Grafana visualizes from the Prometheus datasource.
- For typical Spring Boot apps, **Micrometer + Actuator + Prometheus registry** is the sensible starting point; the direct Java client is for justified specific needs.
- Do not mix new and legacy client libraries or register semantically duplicate metrics without a migration design.
- To compute percentiles with histograms, enable appropriate buckets; `_count`/`_sum` are insufficient to derive p95.
- Keep tags/labels to **bounded value sets**; avoid `request_id`, `user_id`, `order_id`, and raw URLs. Control both exporter and TSDB overhead.
- Exposing an endpoint does not mean it is safe: use management networks, TLS/authentication where appropriate, and controlled access permissions.

### Official References

- [Prometheus Java client — Quickstart](https://prometheus.github.io/client_java/getting-started/quickstart/) — new client modules and how to instrument/export metrics in Java.
- [Prometheus Java client — Spring integration](https://prometheus.github.io/client_java/exporters/spring/) — choosing between Spring's built-in Micrometer integration and the direct Prometheus client.
- [Micrometer — Prometheus implementation](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html) — `micrometer-registry-prometheus` and `micrometer-registry-prometheus-simpleclient`.
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html) — MeterRegistry, Counter, Timer, Gauge, and meter types.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — auto-configuration, common tags, MeterRegistry, HTTP metrics, and the Prometheus endpoint.
- [Spring Boot — Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — endpoint exposure and access control.
- [Spring Boot 4 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide) — starter structure changes and upgrade notes.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `scrape_configs` and target configuration.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — bucket semantics, count, sum, and quantile queries.
