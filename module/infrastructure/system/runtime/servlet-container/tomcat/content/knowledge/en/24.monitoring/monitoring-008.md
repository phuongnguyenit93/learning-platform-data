# Micrometer and Metrics Integration in Spring Boot Applications

In Java web applications running on **Apache Tomcat**, an application returning HTTP 200 is not enough to conclude the service is healthy. Tomcat could be nearly out of worker threads, the JDBC pool could be waiting far too long, the JVM could be garbage collecting continuously, or the 5xx error rate could be climbing while health checks still report `UP`. To observe those signals over time, a Spring Boot application can use **Micrometer** for instrumentation and **Spring Boot Actuator** to expose metrics to a monitoring system such as Prometheus.

The single most critical distinction is **knowing which scope each metric belongs to**. A Spring Boot application running **embedded Tomcat** can monitor HTTP requests, the JVM, and parts of the Connector/Tomcat state within the same process. When Spring Boot is packaged as a **WAR on a standalone Tomcat**, however, Actuator inside the WAR and container-level Tomcat MBeans do not automatically form the same measurement layer, and application configuration does not replace the external container's `server.xml`.

This lesson covers the measurement model from HTTP requests down to pools/threads/JVM, Gradle/Spring Boot configuration, Java examples declaring custom Counters/Timers/Gauges, Prometheus exposition, PromQL queries, dashboards, alerting, endpoint security, cardinality analysis, instrumentation troubleshooting, and production verification workflows.

Examples follow conventions common in **Spring Boot 3.x and Micrometer** with Tomcat 10.1 (Jakarta Servlet). Actual metric names, configuration properties, Actuator defaults, and Tomcat integration depend on the **Spring Boot, Micrometer, registry, JDK, and Tomcat versions** running; inspect the live endpoint rather than assuming every setup emits the exact same metrics.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain the differences between metrics, logs, traces, and health checks.
2. Describe the roles of `MeterRegistry`, Micrometer binders, Spring Boot Actuator, Prometheus, and Grafana.
3. Enable metrics for a Spring Boot application using embedded Tomcat.
4. Distinguish `/actuator/metrics` from `/actuator/prometheus`.
5. Identify key HTTP, JVM, Tomcat Connector, thread, session, and connection pool metrics to monitor.
6. Create business metrics using `Counter`, `Timer`, `Gauge`, and `DistributionSummary`.
7. Avoid high-cardinality labels that explode time series and monitoring costs.
8. Configure histograms and compute throughput, error ratio, and p95 latency in PromQL.
9. Understand the boundary between a WAR on external Tomcat and a Boot app owning an embedded server.
10. Design dashboards, alerts, access controls, and end-to-end metrics verification tests.

## 2. How monitoring differs from observability

**Monitoring** typically focuses on known conditions and thresholds—such as CPU too high, rising HTTP 5xx rates, or nearly full JVM memory. **Observability** extends the ability to infer internal system state from collected telemetry, especially when failure modes were not predicted beforehand.

Three telemetry signals typically work together:

| Signal | Primary question | Examples |
|---|---|---|
| **Metrics** | Are rates, levels, or distributions abnormal? | 5xx rate, p95 latency, active connections |
| **Logs** | What specific event occurred? | Stack trace, DB timeout, deploy error |
| **Traces** | Which components did a request traverse and where did time go? | Proxy → Tomcat → service → PostgreSQL |

A health check returning `UP` is only one signal—it does not guarantee business operations meet SLOs. For example, a node can report `UP` because the JVM is running while database queries take 10 seconds and 20% of users encounter errors.

```mermaid
flowchart LR
    USER["Client request"]
    PROXY["Load balancer / proxy"]
    TOMCAT["Tomcat + Spring Boot"]
    DB["Database"]
    METRICS["Micrometer metrics"]
    LOGS["Application / container logs"]
    TRACES["Distributed tracing"]
    DASH["Prometheus / dashboards / alerts"]
    USER --> PROXY --> TOMCAT --> DB
    TOMCAT --> METRICS --> DASH
    TOMCAT --> LOGS
    PROXY --> TRACES
    TOMCAT --> TRACES
    DB --> TRACES
```

With Tomcat, metrics are especially valuable for spotting **resource saturation** before overt failures appear.

## 3. Components in the Micrometer + Spring Boot stack

| Component | Role |
|---|---|
| **Micrometer Core** | API/abstraction for declaring Meters and recording measurements |
| **MeterRegistry** | Manages and exports measurements to one or more backends |
| **MeterBinder** | Automatically registers metric groups for JVM, Tomcat, datasources, or libraries |
| **Spring Boot Actuator** | Provides operational endpoints and auto-configuration for many metrics |
| **Micrometer Observation** | Unified observation API bridging metrics and traces |
| **Micrometer Prometheus registry** | Formats meters into Prometheus scrape exposition format |
| **Prometheus** | Periodically scrapes endpoints, stores time series, and executes PromQL |
| **Grafana** | Dashboards/visualization and alerting over data sources |
| **Alertmanager** | Groups, deduplicates, routes, and delivers Prometheus alerts |
| **JMX** | JVM/Tomcat MBean management interface, often needed for external Tomcat |

Typical flow:

```mermaid
flowchart LR
    REQUEST["HTTP request"]
    APP["Spring Boot application"]
    TIMER["Observation / HTTP Timer"]
    BINDER["JVM / Tomcat / pool binders"]
    REGISTRY["Micrometer MeterRegistry"]
    ACT["Actuator /prometheus"]
    PROM["Prometheus scrape"]
    GRAF["Grafana dashboard / alert"]
    REQUEST --> APP --> TIMER --> REGISTRY
    BINDER --> REGISTRY
    REGISTRY --> ACT --> PROM --> GRAF
```

Micrometer is **not a historical metric database**. The in-JVM registry holds current meter state; Prometheus or a corresponding backend scrapes and stores time series over time.

## 4. Pull vs. push metrics

A common Prometheus workflow uses **pull**:

1. Spring Boot updates meters in-process.
2. Actuator exposes `/actuator/prometheus`.
3. Prometheus sends scheduled HTTP GET scrapes to collect snapshots.
4. Prometheus stores timestamped samples tagged with target identity.
5. Grafana/alerting queries data from Prometheus.

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant B as Spring Boot on Tomcat
    participant P as Prometheus
    participant G as Grafana
    U->>B: GET /orders
    B->>B: Update http.server.requests
    P->>B: GET /actuator/prometheus
    B-->>P: Metric samples
    P->>P: Store time series
    G->>P: PromQL query
    P-->>G: Time-series data
```

Some monitoring backends use push/agents/remote write. However, **never write a loop inside a Servlet pushing every single request as a distinct metric event**; that wastes resources and breaks statistical aggregation.

Each scrape is a **point-in-time snapshot**. A missing metric does not necessarily mean zero: the binder might not be registered, the endpoint might not exist, no traffic may have hit it yet, the target may be unscrapable, or filters may have dropped the series.

## 5. Embedded Tomcat vs. external Tomcat: the decisive distinction

Spring Boot has two deployment models that are easy to confuse:

| Criterion | Boot JAR with embedded Tomcat | Boot WAR on standalone Tomcat |
|---|---|---|
| Who creates/controls the Tomcat Connector? | Spring Boot auto-configuration | External container, primarily via `server.xml` |
| `server.port` | Typically sets embedded HTTP port | Does not automatically change external Tomcat Connector port |
| `server.tomcat.*` | Applies to Boot-supported embedded Tomcat properties | Does not control external Tomcat by default |
| JVM metrics | App's registry inside the JVM | App's registry still measures the shared JVM |
| HTTP request metrics | Boot application instrumentation | Can measure requests entering the app if Actuator/instrumentation loads properly |
| Tomcat connector/MBeans | Boot can configure and bind corresponding MBeans | Must inspect container MBeans/registry and dedicated export mechanism |
| Where TLS/threads are configured | Boot/embedded server config | Tomcat administration at service/container level |
| Context path | Boot config and deployment | WAR/Context mapping governed by external Tomcat |

**This is the single most important boundary in this lesson:** adding `spring-boot-starter-actuator` to a WAR does not automatically monitor every Host, Connector, and sibling web application in an external Tomcat. You may need a dedicated JMX exporter/agent/container monitoring setup and configuration workflow.

When multiple WARs share one JVM, JVM meters exported by each app observe the **exact same JVM**, not per-WAR memory. Never sum `jvm.memory.used` across co-located WARs as if they were separate processes.

## 6. Preparing a Spring Boot web application with embedded Tomcat

In a Spring Boot Gradle build with proper BOM/dependency management, add dependencies:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

In this model:

- `spring-boot-starter-web` pulls in embedded Tomcat unless swapped out.
- `spring-boot-starter-actuator` provides Actuator endpoints and auto-configuration.
- `micrometer-registry-prometheus` provides the Prometheus registry and exposition format.
- You do not need to copy Prometheus registry JARs into Tomcat `CATALINA_HOME/lib` for an embedded JAR; dependencies live on the application classpath.
- Dependency versions should be aligned via the Spring Boot BOM rather than mixing untested versions arbitrarily.

After startup, verify both **Actuator exposure** and **the registry**. Having Actuator without the Prometheus registry means the Prometheus endpoint may not exist or function as expected.

## 7. Configuring Actuator in application.properties

Example configuration **for a network-controlled staging environment**:

```properties
spring.application.name=orders-web

management.endpoints.web.exposure.include=health,info,metrics,prometheus
management.endpoint.health.probes.enabled=true
management.metrics.tags.application=${spring.application.name}

# Enable histograms on HTTP Timer for Prometheus percentile queries.
management.metrics.distribution.percentiles-histogram.http.server.requests=true

# For embedded Tomcat on supporting Boot versions:
server.tomcat.mbeanregistry.enabled=true
```

Explanation:

| Property | Meaning |
|---|---|
| `spring.application.name` | Logical service name for grouping metrics |
| `management.endpoints.web.exposure.include` | Exposes selected Actuator HTTP endpoints |
| `management.endpoint.health.probes.enabled` | Enables health probe groups where version/infra applies |
| `management.metrics.tags.application` | Adds a low-cardinality common tag |
| `management.metrics.distribution.percentiles-histogram.http.server.requests` | Emits histogram buckets for HTTP server requests for quantile queries |
| `server.tomcat.mbeanregistry.enabled` | Enables embedded Tomcat MBean registry when supported |

**Warning:** exposing `metrics` and `prometheus` over HTTP **does not mean opening them to the Internet**. Enforce network boundaries, authentication/authorization, and controlled Prometheus scraping. Even without passwords, metrics disclose endpoints, service names, system state, and load.

Do not assume every Spring Boot version supports all properties identically. When Tomcat meters are missing, inspect **actual MBeans, registry binders, and Boot configuration properties** rather than guessing settings randomly.

## 8. /actuator/health, /actuator/metrics, and /actuator/prometheus

Three endpoints serve distinct purposes:

| Default endpoint | Purpose |
|---|---|
| `/actuator/health` | Evaluates health status from configured indicators |
| `/actuator/metrics` | Lists registered meter names in the Micrometer registry |
| `/actuator/metrics/{name}` | Shows measurements/tags for one meter in Actuator JSON format |
| `/actuator/prometheus` | Exports the registry in Prometheus exposition format |

Examples from an authorized management host:

```bash
curl -fsS http://127.0.0.1:8080/actuator/health

curl -fsS http://127.0.0.1:8080/actuator/metrics

curl -fsS \
  http://127.0.0.1:8080/actuator/metrics/http.server.requests

curl -fsS \
  http://127.0.0.1:8080/actuator/prometheus
```

These requests assume staging permits loopback access and the endpoints are exposed. Never assume production remote clients are permitted to call these URLs.

If a WAR is deployed under Context `/orders` on external Tomcat, the path may be `/orders/actuator/prometheus` rather than `/actuator/prometheus`, unless custom path/management routing is configured. Always verify live URLs from routing and logs.

## 9. Meter types: Counter, Timer, Gauge, DistributionSummary

Micrometer does not use one data type for every measurement.

| Meter | Use when | Do not use to |
|---|---|---|
| **Counter** | Counting monotonically increasing events: created orders, failed jobs | Store a current level that rises and falls |
| **Timer** | Counting and measuring durations: HTTP requests, order processing | Measure non-time quantities |
| **Gauge** | Sampling instantaneous state: queue size, active connections | Count total events occurring between scrapes |
| **DistributionSummary** | Measuring non-time size distributions: payload bytes, batch sizes | Measure durations where `Timer` fits better |
| **LongTaskTimer** | Tracking long-running active tasks and their elapsed duration | Replace `Timer` for all short requests |

Examples:

- `orders.created`: `Counter` incremented when an order is created.
- `orders.processing`: `Timer` measuring processing duration.
- `orders.queue.depth`: `Gauge` tracking queued items.
- `orders.payload.size`: `DistributionSummary` for payload bytes.
- `orders.import.active`: `LongTaskTimer` to observe long-running imports currently in flight.

Choosing the right meter ensures Prometheus receives proper count/sum/bucket series and avoids invalid dashboard math.

## 10. Counter: counting meaningful business events

Example service recording order creation outcomes with a tiny tag set:

```java
package com.example.orders;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderCounters {

    private final Counter createdSuccess;
    private final Counter createdFailure;

    public OrderCounters(MeterRegistry registry) {
        createdSuccess = Counter.builder("orders.created")
            .description("Completed order creation attempts")
            .tag("result", "success")
            .register(registry);

        createdFailure = Counter.builder("orders.created")
            .description("Completed order creation attempts")
            .tag("result", "failure")
            .register(registry);
    }

    public void recordSuccess() {
        createdSuccess.increment();
    }

    public void recordFailure() {
        createdFailure.increment();
    }
}
```

In business logic, call `recordSuccess()` only after the “order created successfully” condition actually holds (e.g., transaction committed). When requests retry multiple times, decide explicitly whether failures/successes count per attempt or per business transaction.

**Counters increase monotonically over the process lifetime**; after a restart, metrics reset to 0. Prometheus queries typically use `rate()` or `increase()` rather than adding raw Counter values directly across timestamps.

## 11. Timer: measuring business operation latency

`Timer` works well for Java operation durations, not only Servlet requests.

Example:

```java
package com.example.orders;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class OrderProcessingMetrics {

    private final MeterRegistry registry;

    public OrderProcessingMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void process(Runnable businessOperation) {
        Timer.Sample sample = Timer.start(registry);
        String result = "failure";

        try {
            businessOperation.run();
            result = "success";
        } finally {
            sample.stop(Timer.builder("orders.processing")
                .description("Order processing duration")
                .tag("result", result)
                .register(registry));
        }
    }
}
```

This example intentionally constrains `result` to `success/failure`. Never put exception messages into tags: every distinct message text spawns a new time series.

Timers typically emit count and total time; histograms/percentiles depend on registry and distribution statistics config. When exported to Prometheus, names and units convert to conventions such as `orders_processing_seconds_count` and `orders_processing_seconds_sum`.

## 12. Gauge: current state, not event totals

Suppose an application has an in-memory task queue and wants to observe queue depth:

```java
package com.example.orders;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

@Component
public class OrderQueue {

    private final BlockingQueue<String> queue =
        new LinkedBlockingQueue<>(1000);

    public OrderQueue(MeterRegistry registry) {
        Gauge.builder("orders.queue.depth", queue, BlockingQueue::size)
            .description("Pending order work in the local queue")
            .register(registry);
    }

    public boolean offer(String workId) {
        return queue.offer(workId);
    }

    public String poll() {
        return queue.poll();
    }
}
```

Key behaviors:

- A Gauge samples a value **at scrape time**; it does not remember peaks/troughs between scrapes.
- Here `queue` is strongly referenced by the long-lived Spring bean, preventing garbage collection of an object held only by the Gauge's weak reference.
- `LinkedBlockingQueue` is bounded to illustrate backpressure; if full, `offer()` returns `false` and must be handled in business logic.
- `orders.queue.depth` on node A does not represent cluster-wide backlog if each node holds its own local queue.
- To track accepted vs. rejected jobs, add dedicated Counters rather than inferring from the Gauge.

## 13. DistributionSummary and payload sizes

To measure batch sizes or payload sizes, use `DistributionSummary` instead of `Timer`:

```java
package com.example.orders;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class PayloadMetrics {

    private final DistributionSummary payloadSize;

    public PayloadMetrics(MeterRegistry registry) {
        payloadSize = DistributionSummary.builder("orders.payload")
            .baseUnit("bytes")
            .description("Incoming order payload size")
            .register(registry);
    }

    public void recordBytes(long bytes) {
        if (bytes >= 0) {
            payloadSize.record(bytes);
        }
    }
}
```

Never record raw payload content into metrics. Metrics capture numerical aggregates; request payloads may contain PII/tokens and have no place in labels or values.

For payload size percentiles, enable distribution/histogram settings supported by your registry. Base buckets on realistic API payload bounds rather than creating thousands of buckets.

## 14. HTTP server requests: Spring Boot's foundational metric

In properly configured Spring Boot apps, HTTP requests are measured under the Micrometer meter commonly named:

```text
http.server.requests
```

This meter is usually a **Timer**. Common tags include:

| Tag | Example | Meaning |
|---|---|---|
| `method` | GET, POST | HTTP method |
| `uri` | `/orders/{id}` | Route template, not concrete IDs |
| `status` | 200, 404, 500 | HTTP status |
| `outcome` | `SUCCESS`, `CLIENT_ERROR`, `SERVER_ERROR` | Outcome category |
| `exception` | Exception class or `none` per instrumentation | Error classification |
| `application` | `orders-web` | Common tag added via config |

Exact tag names depend on Spring Boot, Micrometer, and Observation versions. Never infer from this table that every server emits all of these tags.

In Prometheus, this Timer typically exports series like:

```text
http_server_requests_seconds_count
http_server_requests_seconds_sum
http_server_requests_seconds_bucket   # only when histograms are exported
```

Do not read `_sum` as “most recent processing time”; it is cumulative across measurements per Timer/registry semantics.

## 15. Why route templates matter more than raw URLs

Suppose an API serves paths like:

```text
GET /orders/10001
GET /orders/10002
GET /orders/10003
...
```

If each raw path becomes the `uri` tag, millions of order IDs generate millions of time series—driving up Micrometer and Prometheus memory, CPU, and storage rapidly.

Instead, request instrumentation should emit route templates:

```text
uri="/orders/{id}"
```

This produces bounded combinations such as `method=GET`, `status=200`, `uri=/orders/{id}`.

Never attach any of the following as per-request tags:

- User IDs, emails, session IDs.
- Order IDs, transaction IDs, request IDs.
- Raw URLs with query strings.
- JWTs, client IPs, or raw User-Agent strings.
- Exception messages containing dynamic text.
- Upload filenames or parameterized SQL statements.

High-cardinality identifiers belong in **controlled logs/traces**, never metric tags.

## 16. How cardinality is calculated

Time-series count scales roughly as the product of distinct values across tags times the number of series generated per meter.

Example for an HTTP Timer:

```text
10 route templates
× 5 HTTP methods
× 6 observed status codes/groups
× 3 application instances
= 900 tag combinations before counting histogram buckets
```

With 20 histogram buckets per combination, series for one metric group alone can reach tens of thousands across `_bucket`, `_sum`, and `_count`.

Do not treat simple multiplication as exact production series count; some combinations never occur and histogram layouts vary. Still, **cardinality grows multiplicatively with tag dimensions** as a core design principle.

Sound policy:

1. Add a tag only when it drives dashboards, SLOs, or alerts.
2. Bound maximum values per tag before shipping.
3. Enforce tag caps in ingress/instrumentation where supported.
4. Use templates/enums instead of free-form values.
5. Monitor active series counts, scrape payload sizes, Prometheus memory, and query latency.
6. Test endpoints under realistic traffic to catch unbounded tag growth.

## 17. Using MeterFilter to cap dynamic tags

Micrometer provides `MeterFilter` to accept, rename, enrich, or deny meters conditionally. Example capping distinct `uri` tag values accepted by the registry:

```java
package com.example.orders;

import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsCardinalityConfig {

    @Bean
    MeterFilter uriTagCardinalityLimit() {
        return MeterFilter.maximumAllowableTags(
            "http.server.requests",
            "uri",
            100,
            MeterFilter.deny()
        );
    }
}
```

This is a **damage-control safeguard**, not a substitute for fixing whatever emits raw URLs. Once the cap hits, meters with new tags are denied registration, blinding visibility for new routes. Monitor denied-meter indicators and verify caps whenever adding endpoints.

Better still, normalize route templates at the source (Servlet/Spring MVC) and never build custom metric names or tags directly from user input.

## 18. Tomcat metrics: threads, connections, sessions, and requests

Beyond application HTTP Timers, Tomcat exposes operational data at the container/Connector level.

Metric groups typically worth observing:

| Group | Meaning | Common Micrometer names (verify live) |
|---|---|---|
| Worker threads | Busy and current pool threads | `tomcat.threads.busy`, `tomcat.threads.current` |
| Connections | Sockets/connections on Connector | `tomcat.connections.current` or equivalent |
| Sessions | Active HTTP sessions | `tomcat.sessions.active.current` and related session meters |
| Global request processing | Connector request count, bytes, errors, processing time | `tomcat.global.*` group |
| Servlet/request instrumentation | Per-endpoint request latency/status | `http.server.requests` from Boot instrumentation |

**Do not claim all names above exist on every Boot or Tomcat version.** Tomcat MBeans are organized by Engine/Host/Connector and ObjectNames can change; some meters require enabling the MBean registry or binder.

Watching “Tomcat threads busy” shows container-level saturation, yet does not equal in-flight HTTP requests of **one** app if Tomcat hosts multiple WARs.

## 19. Role of embedded Tomcat's MBean registry

Tomcat exposes JMX MBeans for components like `ThreadPool`, `GlobalRequestProcessor`, and session managers. Micrometer can consume these via appropriate binders.

For Spring Boot embedded Tomcat, a key property to inspect is:

```properties
server.tomcat.mbeanregistry.enabled=true
```

When supported by the Boot/Tomcat version, this enables Tomcat MBean registration needed by certain binders. However:

- It **does not automatically guarantee** every `tomcat.*` meter will export.
- If the registry/exporter is absent or a binder is inactive, Tomcat metrics may still be missing.
- Some MBeans depend on runtime state: Connector started, Context deployed, session manager active.
- You do not need to open public remote JMX ports just to use MBeans in-process.

After enabling, send test requests and check live output:

```bash
curl -fsS \
  http://127.0.0.1:8080/actuator/metrics | grep tomcat
```

If absent, inspect classpath/auto-configuration, MBean registration, and Tomcat version rather than merely raising log verbosity.

## 20. External Tomcat: WAR metrics vs. container metrics

When building a Spring Boot WAR and deploying onto standalone Tomcat:

```mermaid
flowchart TB
    JVM["Single Tomcat JVM"]
    SERVER["Tomcat Server / Connectors / ThreadPools"]
    WAR1["orders.war<br/>Spring Boot Actuator + MeterRegistry"]
    WAR2["billing.war<br/>Spring Boot Actuator + MeterRegistry"]
    JMX["Tomcat JMX MBeans / exporter"]
    PROM["Prometheus"]
    JVM --> SERVER
    JVM --> WAR1
    JVM --> WAR2
    SERVER --> JMX --> PROM
    WAR1 -->|"Application metrics"| PROM
    WAR2 -->|"Application metrics"| PROM
```

Consequences:

1. Each WAR may expose its own `MeterRegistry` and `/actuator/prometheus`.
2. JVM/process metrics from two WARs observe the **same process** and must not be double-counted.
3. `server.tomcat.*` inside a WAR **does not replace** external Tomcat Connector configuration.
4. Tomcat-level MBeans can be scraped via a JMX exporter/agent configured at the container operations layer.
5. Different WARs may ship different loggers, metric tags, registries, and dependency versions.
6. A WAR lacking Actuator will not export metrics merely because a sibling WAR in the same Tomcat uses Micrometer.

Ideally establish clear ownership: **WARs own application metrics; infrastructure owns node/container-level Tomcat/JVM metrics**. If scraping process metrics from multiple WARs, deduplicate/filter by process identity before aggregating on dashboards.

## 21. WAR deployment and Actuator endpoint scope

For a Spring Boot WAR, an application class includes an initializer:

```java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder builder) {
        return builder.sources(OrdersApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

For external Tomcat, Gradle WAR packaging typically declares the Tomcat starter as `providedRuntime` per Boot version guidelines to avoid bundling duplicate Servlet/Tomcat APIs provided by the container. Conceptual snippet:

```kotlin
plugins {
    war
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    providedRuntime("org.springframework.boot:spring-boot-starter-tomcat")
}
```

This Gradle snippet **only illustrates dependency scopes**; projects still configure the Spring Boot Gradle plugin, BOM, and build conventions. For a WAR deployed at context `/orders`, the endpoint may be:

```text
http://tomcat.internal:8080/orders/actuator/prometheus
```

Never assume `management.server.port=9090` inside a WAR opens a separate Connector on external Tomcat like embedded Boot does. Ports, Hosts, TLS, and network limits are still governed by external Tomcat and proxies.

## 22. How HTTP request metrics differ from Tomcat connector metrics

One route `GET /orders/42` yields two complementary views:

- **Application HTTP metrics:** processing duration by method, URI template, and status; suited for API error rates and p95 latency.
- **Tomcat Connector metrics:** total connections, threads, bytes, and requests per Connector or Host; suited for infrastructure load and saturation.

Example:

```text
http.server.requests:
    method=GET, uri=/orders/{id}, status=200
    → request count and total duration

Tomcat ThreadPool MBean:
    connector=http-nio-8080
    → busy threads / current threads / configured max
```

Never divide `tomcat.threads.busy` by `http.server.requests` to compute “CPU percentage”; the two quantities have incompatible units and scopes.

When a Connector serves multiple WARs, `ThreadPool` busyness may come from another WAR; correlate with per-app HTTP metrics, thread dumps, and logs to isolate the culprit.

## 23. JVM metrics and signs of memory pressure

Micrometer/Spring Boot typically ships binders for JVM telemetry:

| Group | What to watch | Interpretation |
|---|---|---|
| Heap memory | Used, committed, max | Heap consumption and ceiling |
| Non-heap memory | Metaspace/code cache | Classloader leak risk across redeploys |
| Garbage collection | Pause count/time, heap churn | Long pauses degrade tail latency |
| Threads | Live, daemon, peak | Java thread counts and spikes |
| CPU/process | CPU usage, process uptime | Saturation indicators |
| Class loading | Loaded/unloaded classes | Redeploy/classloader lifecycle clues |
| File descriptors | Open/max on supported platforms | Remaining socket/file handles |

Common Micrometer names (examples):

```text
jvm.memory.used
jvm.memory.max
jvm.gc.pause
jvm.threads.live
process.cpu.usage
system.cpu.usage
process.uptime
```

Exact tags (like `area`, `id`, `action`) must be verified from live output. Never conclude a JVM memory leak solely because heap used rises: the JVM fills heap and reclaims it periodically. Watch post-full/major-GC trends, workload, metaspace, allocation rate, and secured heap dumps.

## 24. Datasource pool metrics and JDBC bottlenecks

Slow HTTP requests often stem from Tomcat threads waiting on the JDBC pool. With Spring Boot using HikariCP, common meters include:

```text
hikaricp.connections.active
hikaricp.connections.idle
hikaricp.connections.pending
hikaricp.connections.max
hikaricp.connections.timeout
```

Names and availability depend on HikariCP/Micrometer versions and auto-configuration. When using a **Tomcat-managed JNDI DataSource/DBCP 2** on external Tomcat, `hikaricp.*` metrics will not appear automatically; inspect the binder, JMX MBeans, or exporter for your actual pool.

Combined signals to monitor:

1. `http.server.requests` p95/p99 climbs.
2. Pool active nears max.
3. Pool pending/waiters climb.
4. DB query latency, locks, or CPU climb.
5. Tomcat busy threads also climb.
6. Connection borrow timeouts appear in application logs.

Never fix saturation by blindly bumping pool size from 20 to 200: total connections across nodes can overwhelm the database and degrade performance further.

## 25. Histograms, percentiles, and SLO compliance

**Average latency** masks tail latency. An API where 99 requests finish under 100 ms and 1 takes 15 seconds still looks fast on average compared to the worst user experience.

To compute multi-instance p95/p99 in Prometheus, enable appropriate **histogram buckets**:

```properties
management.metrics.distribution.percentiles-histogram.http.server.requests=true
```

You can also specify SLO bucket boundaries if supported by your Spring Boot version:

```properties
management.metrics.distribution.slo.http.server.requests=100ms,300ms,1s
```

Enabling histograms multiplies series counts. Pick buckets aligned with business SLOs rather than enabling histograms globally across every Timer.

Distinguish:

- **Client-side percentiles:** computed per JVM/window and exported; cannot be accurately combined into cluster-wide percentiles.
- **Histogram buckets:** allow Prometheus to sum bucket counts across instances and compute `histogram_quantile()` within bucket-boundary precision.
- **SLO compliance:** fraction of requests meeting a latency threshold, typically computed from matching histogram buckets or counters.

Without bucket series, `histogram_quantile` cannot invent p95 out of thin air.

## 26. PromQL: throughput, error rate, and latency

Suppose the Prometheus job is `orders-web`; exported metric names depend on the registry. First verify `http_server_requests_seconds_*` series actually appear on the endpoint.

**5-minute average throughput (requests/second):**

```promql
sum(
  rate(http_server_requests_seconds_count{job="orders-web"}[5m])
)
```

**5xx requests per second:**

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="orders-web",status=~"5.."
  }[5m])
)
```

**5xx error ratio (0 to 1 when traffic exists):**

```promql
sum(rate(http_server_requests_seconds_count{
  job="orders-web",status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    job="orders-web"
  }[5m])),
  0.001
)
```

`clamp_min` avoids division by zero in edge cases, yet **does not solve zero-traffic handling**: when traffic stops, a zero ratio is not proof of health. Pair with separate alerts for down targets or abnormal traffic drops.

**p95 HTTP duration from histogram (seconds):**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="orders-web"
    }[5m])
  )
)
```

With routes having distinct SLOs, group by `uri` or service instead of mixing heavy and lightweight endpoints into one aggregate percentile. Also exclude health/scrape endpoints from SLO queries when policy specifies, lest monitoring traffic skew distributions.

## 27. Configuring Prometheus scrape targets

Illustrative scrape configuration for an internal monitoring endpoint with valid TLS:

```yaml
scrape_configs:
  - job_name: orders-web
    scrape_interval: 30s
    metrics_path: /actuator/prometheus
    scheme: https
    static_configs:
      - targets:
          - orders-web-metrics.internal.example.test:9443
        labels:
          environment: production
          team: checkout
```

This only illustrates scrape structure. It assumes the metrics endpoint is isolated on an internal network, carries a valid TLS certificate for the hostname, and permits Prometheus connections. If the backend requires bearer tokens, basic auth, or mTLS, configure proper auth/secrets—never place real passwords in public files.

For an external Tomcat WAR at context `/orders`, adjust `metrics_path` (e.g., `/orders/actuator/prometheus`) or use a reverse proxy with a dedicated metrics route.

Avoid overly aggressive `scrape_interval` values when endpoints carry high series cardinality on constrained hosts. Measure scrape duration, response bytes, sample counts, and JVM impact.

## 28. Inspecting and verifying real exported data

Practical workflow:

```bash
# From a machine authorized to reach staging monitoring endpoints.
curl -fsS http://127.0.0.1:8080/actuator/metrics

curl -fsS \
  http://127.0.0.1:8080/actuator/metrics/http.server.requests

curl -fsS \
  http://127.0.0.1:8080/actuator/prometheus
```

In Prometheus, verify target health with:

```promql
up{job="orders-web"}
```

`up=1` means **Prometheus scraped the target successfully recently**, not that business flows succeed or the database is healthy. `up=0` can stem from a down service, network/firewall block, TLS/cert failure, auth rejection, wrong URL, scrape timeout, or endpoint errors.

Some counters only appear after an event fires. Send valid requests in staging to trigger `http.server.requests` or business counters, then observe updates across scrapes.

## 29. RED and USE dashboards for Tomcat

Two complementary frameworks:

**RED** for request-driven services:

- **Rate:** HTTP requests/second.
- **Errors:** failing request count/ratio, explicitly specifying 4xx vs. 5xx.
- **Duration:** processing time distribution, p50/p95/p99.

**USE** for infrastructure resources:

- **Utilization:** resource usage, e.g., busy threads vs. max threads or heap ratio.
- **Saturation:** queuing/waiting, e.g., JDBC pending or connector queues.
- **Errors:** resource-level failures like pool exhaustion or failed connections.

Dashboards work best in layers:

| Layer | Suggested panels |
|---|---|
| Service overview | Request rate, 5xx ratio, p95/p99, availability, and deploy markers |
| Tomcat/JVM | Busy/current threads, connections, heap/non-heap, GC pauses, CPU, FDs |
| Database | Pool active/idle/pending, borrow timeouts, DB query duration |
| Business | Orders created/failed, processing duration, queue depth |
| Infrastructure | Proxy 502/504, target `up`, scrape errors, node health |

Do not crowd an on-call dashboard with hundreds of unreadable lines. Prioritize panels answering “are users being harmed, and which layer should we inspect first?”.

## 30. Alert design: impact-driven, low noise

Do not page on-call on every instantaneous threshold blip. Base alerts on user impact and sustained duration.

Illustrative Prometheus rule for 5xx ratio with a minimum-traffic guard:

```yaml
groups:
  - name: orders-web.rules
    rules:
      - alert: OrdersHigh5xxRatio
        expr: |
          (
            sum(rate(http_server_requests_seconds_count{
              job="orders-web",status=~"5.."
            }[5m]))
            /
            clamp_min(
              sum(rate(http_server_requests_seconds_count{
                job="orders-web"
              }[5m])),
              0.001
            )
          ) > 0.05
          and
          sum(rate(http_server_requests_seconds_count{
            job="orders-web"
          }[5m])) > 1
        for: 10m
        labels:
          severity: warning
          service: orders-web
        annotations:
          summary: "HTTP 5xx ratio above 5% for 10 minutes"
```

Meaning: fire if the error ratio exceeds 5% for the required duration while the service handles significant request rate. **5%/10m/1 rps are example thresholds**, not mandatory SLOs.

Additional alerts to consider:

- Sustained `up=0` on scrape targets, separating single-target vs. all-replica loss.
- p95 latency breaching SLO.
- Tomcat busy threads stuck near max or abnormal connection counts.
- Climbing JDBC pending/timeouts.
- Prolonged JVM GC pauses and abnormal heap occupancy.
- Sudden jumps in cardinality/ingest size.
- Dropping business success rate even while HTTP returns 200.

Use `for` durations, grouping, silencing, and runbook links to curb alert fatigue. Never page off a brief CPU spike lasting a few seconds.

## 31. Tracing and Micrometer Observation: complementing metrics

Modern Spring Boot can use Micrometer Observation to instrument operations once; paired with tracing bridges/exporters, it links metrics and traces.

Conceptual layout:

```text
HTTP GET /orders/{id}
  ├── Observation: http.server.requests
  ├── Trace span: incoming HTTP request
  ├── JDBC span: SQL query (if instrumented)
  └── Logs: trace_id/request_id
```

Micrometer metrics **do not automatically turn into distributed tracing** just by adding Actuator. Tracing requires selecting a tracing implementation/exporter and managing sampling, context propagation, networking, and sensitive data.

Annotations like `@Observed` or `@Timed` work in certain setups, yet **not every annotation works automatically on every method**: AOP/aspects, auto-configuration, or framework support may be required. For critical paths, explicit `MeterRegistry`/Observation API calls are easier to verify than adding annotations blindly without checking exported output.

Never use `request_id` as a metric tag to “join” metrics and traces. High-cardinality IDs belong in traces and logs; metrics aggregate by route, status, and service.

## 32. Securing Actuator and metrics endpoints

Operational endpoints expose infrastructure details, route structures, runtime state, and configuration if over-exposed. Apply defense in depth:

1. Expose **only genuinely required endpoints**.
2. Restrict metrics ingress to monitoring networks or controlled internal paths.
3. Enforce authentication/authorization or mTLS per policy.
4. With Spring Security, audit your application's actual `SecurityFilterChain`.
5. Never treat a separate `management.server.port` as a firewall or isolation boundary.
6. Never expose Actuator `env`, `configprops`, `heapdump`, or `threaddump` publicly without strict need and tight controls.
7. Never leave metrics unauthenticated on the Internet just to simplify Prometheus setup.
8. Bound scrape rates and payload sizes to avoid oversized responses.
9. Store scrape credentials in secret managers or managed configuration.
10. Monitor metrics endpoint access logs for anomalous requests.

When configuring Spring Security, a custom security chain can override Actuator's default security auto-configuration. **Always verify that metrics/Actuator endpoints did not become public after adding a custom `SecurityFilterChain`.**

When external Tomcat hosts multiple WARs, also secure **Tomcat Manager/Host Manager/remote JMX** independently; one WAR's Actuator security does not protect container management apps.

## 33. Using JMX to supplement external Tomcat container metrics

External Tomcat exposes JMX MBeans for `ThreadPool`, `GlobalRequestProcessor`, Manager sessions, and container components. Where WAR-level Micrometer lacks container coverage, deploy an appropriate exporter to collect them.

Architecture:

```mermaid
flowchart LR
    JVM["External Tomcat JVM"]
    MBEANS["Tomcat / JVM JMX MBeans"]
    EXPORT["JMX exporter / secured agent"]
    PROM["Prometheus"]
    WAR["WAR Micrometer endpoint"]
    JVM --> MBEANS --> EXPORT --> PROM
    JVM --> WAR --> PROM
```

Key distinctions:

- JMX MBeans hold in-JVM management data; having MBeans does not automatically create a Prometheus HTTP endpoint.
- The exporter/agent needs read permissions on MBeans and sensible name/label filtering.
- Never open unauthenticated or unencrypted remote JMX ports on public networks.
- Avoid double-scraping JVM/process metrics across multiple apps and exporters when dashboards aggregate totals.
- Verify actual MBean-to-Prometheus metric mappings; never assume they match Micrometer's `tomcat.*` names.

When one JVM hosts multiple webapps, apply `instance`, `host`, `connector`, and `jvm_id` labels cleanly under governance—never user IDs or session IDs.

## 34. Instrumentation overhead and cardinality budgets

Metrics carry real costs:

- Every meter/tag combination consumes registry heap.
- Histograms generate many bucket series.
- Scrapes consume CPU and network bandwidth.
- Prometheus stores samples, indexes, and time series.
- Complex alerts/queries consume backend CPU.

Establish budgets for:

| Item | What to cap/alert on |
|---|---|
| Metric names | Prevent features from generating thousands of dynamic names |
| Tag values | Ban unbounded IDs, raw URLs, dynamic exception messages |
| Histograms | Enable only on Timers with explicit SLOs, never globally |
| Scrape interval | Match alerting needs and cost |
| Payload size | Track `/prometheus` response size |
| Active time series | Monitor growth in registry and Prometheus |
| Remote write/export buffers | Bound buffering when backends slow down |
| Retention | Define hot data vs. archival policies |

For example, a single Timer with 100 routes × 6 statuses × 5 methods × 20 buckets × 10 instances can yield massive series counts even if not all combinations fire. That is why **route template and tag policies** belong in performance reviews.

## 35. Missing metrics: troubleshooting layer by layer

If `/actuator/metrics` lacks `http.server.requests` or `tomcat.*`, avoid changing multiple settings at once.

| Symptom | Likely cause | What to check |
|---|---|---|
| `/actuator/prometheus` returns 404 | Prometheus registry missing or endpoint not exposed | Dependencies, exposure, context path |
| `/actuator/metrics` returns 404 | Actuator/endpoint not exposed or wrong URL | Spring Boot starter, management path |
| Requests return 401/403 | Security chain blocks endpoint | Credentials/roles/network policy |
| `http.server.requests` absent | No requests recorded yet or different instrumentation | Send staging traffic, inspect registry |
| No `tomcat.*` meters | MBean registry/binder disabled, or version difference | Embedded/external, MBeans, Boot config |
| No HikariCP metrics | App not using Hikari or datasource uninstrumented | DataSource implementation, binder |
| Prometheus `up=0` | Scrape failure, endpoint down, TLS/auth/path/timeout | Targets page, `curl` from Prometheus |
| Metrics present yet no buckets | Histograms not enabled for the meter | Distribution config, inspect exposition |
| Many series with dynamic URIs | Raw path used as tag | Route templates/`MeterFilter` |
| Multiplied counts after deploy | Duplicate scrape targets or multiple WARs per JVM | Target labels, exporter topology |
| JVM process metrics double-counted | Shared JVM reported by multiple WARs | Scope and unique process identity |
| Timer count climbs, p95 empty | No matching histogram buckets | `_bucket` existence and PromQL |
| Traffic present yet counters reset | Process restart/redeploy | `rate()`, process uptime/deploy markers |

Troubleshoot in order: **classpath/registry → Actuator exposure → HTTP routing/auth → meter registration → scrape → PromQL/dashboards**.

## 36. Verifying metric accuracy

A metric can exist yet be **semantically wrong**. Tests to run:

1. Send 10 valid requests and confirm Counter/Timer counts increment accurately after scraping.
2. Trigger intentional staging errors and verify `status=500` or the true status is recorded.
3. If a controller catches an exception and returns HTTP 200, HTTP 5xx error ratios **miss the business failure**; verify dedicated business error metrics catch it.
4. Generate bounded slow load and check Timer duration/histograms.
5. Exhaust the staging JDBC pool and verify pending/timeouts and HTTP duration move together.
6. Restart the app and verify Counters reset while `rate()` stays sensible once enough samples arrive.
7. Change the Context path and confirm metrics/Prometheus scrape paths update accordingly.
8. On external Tomcat with two WARs, verify container JVM metrics are not double-counted by dashboards.
9. Audit tags to ensure zero IDs, PII, raw SQL, or tokens appear.
10. Verify instrumentation adds negligible latency under load tests.

**No harmful payloads are needed** for testing. Use staging endpoints, feature flags, and synthetic fixtures.

## 37. Runbook: troubleshooting slow Tomcat with Micrometer

Suppose users report slow ordering APIs, with p95 jumping from 200 ms to 2 seconds.

Suggested workflow:

1. **Confirm scope:** which service, which route, onset time, any recent deploy?
2. **RED metrics:** did throughput jump, how did error ratio shift, which routes show high p95/p99?
3. **Tomcat threads:** are busy threads, current threads, and connector connections near limits?
4. **JVM:** are heap used, GC pauses, CPU, or file descriptors abnormal?
5. **JDBC:** are pool active/pending and query latency climbing?
6. **Proxy/LB:** any 502/504s, upstream latency, retries, or timeouts?
7. **Application logs/traces:** pull request IDs or trace IDs from the same window.
8. **Compare nodes:** are all replicas slow or just one node?
9. **Contain changes:** shed traffic, roll back a release, or adjust resources once root cause is proven.
10. **Post-incident review:** improve dashboards/alerts and never raise Tomcat `maxThreads` without addressing DB bottlenecks.

For example, high `tomcat.threads.busy` paired with low CPU and rising JDBC pending points to **waiting on DB connections**, not Tomcat CPU starvation. Raising worker threads would worsen DB contention.

Conversely, high CPU and GC pauses with an idle pool point to allocation/GC/application CPU profiling.

## 38. Lab exercise: deploying Actuator → Prometheus on staging

**Goal:** export Spring Boot app metrics on Tomcat, verify a custom meter, and observe external Tomcat differences.

### Part A: Embedded Tomcat

1. Create or reuse a staging Spring Boot 3.x web app with embedded Tomcat.
2. Add `spring-boot-starter-actuator` and `micrometer-registry-prometheus` aligned with the BOM.
3. Expose `health,metrics,prometheus` over an internal network.
4. Query `/actuator/metrics` and `/actuator/prometheus`.
5. Send 20–50 valid requests to a properly protected API.
6. Inspect `http.server.requests` and its Prometheus series.
7. Enable `server.tomcat.mbeanregistry.enabled=true` and check Tomcat MBeans/metrics for that version.
8. Add `OrderCounters` and `OrderProcessingMetrics` following the lesson examples.
9. Trigger success/failure business events and verify counts/timers update.
10. Selectively enable HTTP histograms and confirm `_bucket` series exist.

### Part B: Prometheus

11. Configure Prometheus to scrape the staging endpoint with the right path, port, and auth.
12. Query `up`, throughput, error ratio, and p95 across a traffic window.
13. Build a small dashboard with 5xx ratio, HTTP p95, Tomcat busy threads, and JVM heap.
14. Temporarily stop the staging metrics endpoint and observe `up=0` and alerting.
15. Audit scrape payload size, series cardinality, and endpoint protection.

### Part C: External WAR

16. Build a WAR with `SpringBootServletInitializer` and deploy onto external staging Tomcat.
17. Determine the actual Context path and update the scrape path if needed.
18. Compare app-level metrics against container-level Tomcat MBeans/metrics.
19. Deploy a second WAR and verify dashboards do not double-count shared JVM process metrics.
20. Document present meters, missing binders, reasons, and container exporter strategy.
21. Clean up test resources, restore configs, and record findings.

Never expose Actuator publicly, use production credentials, or overload shared environments during practice.

## 39. Production checklist for Micrometer and Spring Boot on Tomcat

- [ ] Distinguished Spring Boot embedded Tomcat from WAR on external Tomcat before configuring.
- [ ] Actuator/Micrometer/Prometheus dependencies match the Spring Boot BOM.
- [ ] Confirmed `/actuator/metrics` and `/actuator/prometheus` actually exist.
- [ ] Management endpoints expose the minimum needed, guarded by network restrictions and authentication.
- [ ] Do not assume `management.server.port` isolates endpoints on external Tomcat.
- [ ] If Tomcat MBeans are needed, enabled/verified the registry and binder on the live version.
- [ ] External container Tomcat/JVM metrics have an independent exporter/ownership strategy.
- [ ] Avoided double-counting JVM/process metrics when one Tomcat hosts multiple WARs.
- [ ] Tracked HTTP request count, error ratio, and p95 latency by route template.
- [ ] Histograms enabled only for Timers tied to actual SLOs.
- [ ] Business metrics capture domain failures hidden behind HTTP 200.
- [ ] Tags use bounded value sets; never user IDs, order IDs, IPs, or tokens.
- [ ] `MeterFilter`/tag policy enforced and series cardinality/scrape payload monitored.
- [ ] Tracked Tomcat threads/connections and JDBC pool active/pending where available.
- [ ] Tracked JVM heap/non-heap, GC, CPU, threads, and platform file descriptors.
- [ ] Prometheus scrape job uses correct path/port/TLS/auth/interval and monitors `up`.
- [ ] Alerts reflect user impact and sustained duration rather than single-sample spikes.
- [ ] RED/USE dashboards distinguish app, Tomcat, JVM, and DB failures.
- [ ] Metrics correlate with logs/traces via service, instance, and time—never `traceId` metric tags.
- [ ] Verified metrics across restarts, redeploys, config rotations, and scale-outs.
- [ ] Set budgets for cardinality, histograms, retention, and query cost.
- [ ] Runbooks exist for missing metrics, rising p95, saturated threads, and exhausted pools.
- [ ] Metrics and traces exclude secrets/PII; observability backends enforce ACLs.
- [ ] Verified proxy/TLS paths without exposing scrape endpoints to the open Internet.
- [ ] Assigned clear ownership for exporters, dashboards, alert rules, and version upgrades.
- [ ] Before production, ran controlled request/error tests proving metrics and alerts behave accurately.

**Micrometer is the Java measurement layer; Actuator is Spring Boot's operational gateway; Prometheus/Grafana handle time-series collection and visualization.** When monitoring Tomcat, success lies not in enabling every metric possible, but in **drawing clear app–container–JVM boundaries**, picking low-cardinality tags, measuring HTTP latency/errors alongside resource saturation, securing scrape paths, and connecting dashboards/alerts to real user impact. For WARs on standalone Tomcat, always track per-application metrics separately from shared-container metrics—that step prevents the most common misdiagnoses in Spring Boot/Tomcat production monitoring.
