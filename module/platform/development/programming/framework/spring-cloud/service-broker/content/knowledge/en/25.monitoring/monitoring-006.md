# Actuator, Micrometer, and Exporting Monitoring Metrics

Spring Cloud Service Broker is a platform service handling requests that directly affect resources: reading the catalog, provisioning, updating, deprovisioning, creating bindings, revoking bindings, and tracking asynchronous operations. When the broker runs in production, operations teams need to know whether the application is alive, ready to accept requests, which endpoint is slow, which provider is failing, which operations are stuck, and whether queues are growing. Spring Boot Actuator and Micrometer provide the foundation for collecting and exporting these signals.

Actuator provides management endpoints such as `health`, `info`, `metrics`, and `prometheus`. Micrometer provides a unified measurement API for counters, gauges, timers, and distribution summaries. Registries convert those measurements into the monitoring system's format, such as a Prometheus scrape endpoint or OTLP sent to an OpenTelemetry Collector. Combined properly, the broker can track both application health and OSB business metrics without building a custom metrics system from scratch.

## 1. Three Layers: Actuator, Micrometer, and Monitoring System

The three components serve distinct roles:

| Component | Responsibility | Examples |
|---|---|---|
| Spring Boot Actuator | Exposes operational endpoints and application metadata | `health`, `info`, `metrics`, `prometheus` |
| Micrometer | API for recording metrics in code and integrating instrumentation | `Counter`, `Timer`, `Gauge`, `Observation` |
| Metrics registry/exporter | Converts metrics into the backend protocol | Prometheus registry, OTLP registry |
| Monitoring backend | Storage, querying, dashboards, and alerting | Prometheus, Grafana, OTLP receivers |

Actuator does not replace Prometheus or Grafana. Actuator's `metrics` endpoint primarily aids diagnosing a specific metric; the `prometheus` endpoint provides the exposition format for Prometheus scraping. Micrometer is the API application code uses to record measurements, while the registry determines how those measurements are exported.

Typical data flow:

```mermaid
flowchart LR
    APP[Spring Cloud Service Broker] --> ACT[Spring Boot Actuator]
    APP --> MIC[Micrometer meters]
    MIC --> REG[Prometheus or OTLP registry]
    ACT --> HEALTH[Health and info endpoints]
    REG -->|scrape / export| COL[Prometheus or OpenTelemetry Collector]
    COL --> STORE[Metrics backend]
    STORE --> DASH[Dashboards and alerts]
```

## 2. Adding Dependencies for Actuator and Prometheus

For a Spring Boot application using Maven, basic dependencies:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

Spring Boot dependency management should manage compatible Micrometer versions. Do not manually pick a registry version far removed from the Micrometer version managed by the Spring Boot BOM, as that can cause linkage errors or missing features.

If the project uses Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

When the application starts with the Prometheus registry, Actuator can provide `/actuator/prometheus` if the endpoint is exposed over the web. Do not add the Prometheus dependency just to call `/actuator/metrics`; that endpoint works with Actuator and Micrometer core alone, but does not output the Prometheus scrape format.

## 3. Configuring Actuator Endpoints

By default, Spring Boot exposes only a limited set of web endpoints. Expose only the endpoints truly needed:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
    info:
      access: read-only
  metrics:
    tags:
      application: service-broker
```

This is an illustrative configuration for modern Spring Boot versions; some endpoint access or health probe properties may differ by version. Check the reference documentation for the exact Spring Boot version in use before applying.

Common endpoints:

| Endpoint | Purpose | Recommendation |
|---|---|---|
| `/actuator/health` | Aggregated health status | Can be exposed in a controlled manner to health checkers |
| `/actuator/health/liveness` | Checks if process is alive | Use for liveness probes where deployment fits |
| `/actuator/health/readiness` | Checks readiness to receive traffic | Use for readiness probes |
| `/actuator/info` | Selected metadata | Include only non-sensitive information |
| `/actuator/metrics` | Lists and inspects individual meters | Restrict to internal diagnostics |
| `/actuator/prometheus` | Exports all metrics in Prometheus format | Allow access only to monitoring collectors |

The configuration above does not expose `/actuator/metrics`. If needed for diagnostics, enable it only in an internal profile or management network:

    management:
      endpoints:
        web:
          exposure:
            include: health,info,metrics,prometheus

It is not necessary to expose the `metrics` endpoint for Prometheus; collectors should scrape `/actuator/prometheus`. Enabling `metrics` only opens an API for querying individual meters and still requires access control.

Never expose wildcard `*` for all Actuator endpoints on a public interface. Endpoints such as `env`, `configprops`, `heapdump`, `threaddump`, `logfile`, or `mappings` can leak configuration, environment variables, paths, and internal details.

## 4. Health: Liveness, Readiness, and Dependency Status

Health answers whether the application can continue running and accepting requests. For a service broker, distinguish:

- **Liveness:** whether the process is alive and free from severe deadlocks.
- **Readiness:** whether the instance can accept new OSB requests.
- **Startup:** whether the application has finished starting up, loading configuration, and is ready to participate in health checks.

Kubernetes can consume health groups provided by Spring Boot Actuator:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
```

When probes are enabled, health group paths are typically `/actuator/health/liveness` and `/actuator/health/readiness`. Verify actual paths and cluster probe settings before deployment.

### 4.1. Liveness Should Not Depend on Providers

If a provider database or cloud API temporarily fails, that does not mean the broker process needs a restart. Putting every provider dependency into liveness can trigger a restart loop during a provider outage: the broker restarts, loses caches or transient worker state, and keeps failing.

Liveness should focus on process state and internal conditions from which the application cannot recover on its own. Readiness can check mandatory dependencies required to handle requests—for example, if the broker database is unreachable, the broker cannot persist operations durably and should not accept new mutations.

### 4.2. Functional Readiness

A broker may still serve the catalog from cache while a provider is temporarily unavailable, even though it cannot provision new resources. Therefore, readiness should not be designed too coarsely. Determine:

- Is the broker database available?
- Are platform configurations and credentials loaded?
- Is the operation store or queue functioning?
- Which providers are mandatory for the advertised services?
- Can the broker accept requests and return controlled errors when a provider fails?

If an individual provider fails, you can keep the broker ready while emitting per-provider metrics/alerts. If a core dependency such as the operation store database fails, readiness can switch to false so the load balancer stops sending mutations to that instance.

### 4.3. Custom HealthIndicator

You can write a `HealthIndicator` for critical dependencies:

```java
@Component
public class BrokerDatabaseHealthIndicator implements HealthIndicator {

    private final DataSource dataSource;

    public BrokerDatabaseHealthIndicator(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public Health health() {
        try (Connection connection = dataSource.getConnection()) {
            if (connection.isValid(2)) {
                return Health.up().build();
            }
            return Health.down().withDetail("database", "not-valid").build();
        } catch (SQLException ex) {
            return Health.down()
                    .withDetail("database", "unavailable")
                    .build();
        }
    }
}
```

Health checks must be lightweight, have short timeouts, and produce no side effects. Do not call provision/deprovision to test a provider. Avoid putting exception messages or connection strings into health details because they may expose hostnames, usernames, or internal details.

## 5. Info Endpoint and Build Metadata

The `/actuator/info` endpoint can display application version, commit ID, or build time to assist incident investigation. Example:

```yaml
management:
  info:
    env:
      enabled: false
    build:
      enabled: true
    git:
      enabled: true
```

Include only necessary information in `info`. Do not enable exposing full environment or system properties. Never include broker credentials, provider tokens, private URLs, tenant identifiers, or binding credentials in metadata.

You can configure static application info:

```yaml
info:
  app:
    name: spring-cloud-service-broker
    team: platform-engineering
```

Returned fields depend on enabled info contributors. The `info` endpoint should be exposed internally or via an authenticated monitoring system.

## 6. Micrometer Meters: Counter, Gauge, Timer, and DistributionSummary

Micrometer provides core meter types:

| Meter | When to Use | Broker Example |
|---|---|---|
| Counter | Counts cumulative events | Successful or failed provisions |
| Gauge | Reads current value | Number of pending operations |
| Timer | Measures duration and invocation count | Provisioning or provider request duration |
| DistributionSummary | Distribution of numeric values | Request parameter sizes or batch item counts |
| LongTaskTimer | Tracks long-running active tasks | Long-running provision operations |

Counters only increase; never use a counter to represent active operations because that value rises and falls. For current values, use a gauge or compute from a queryable data source.

Timers record count and total time; depending on the registry, they can publish histograms or percentiles. For latency, a `Timer` is generally better than recording timestamps manually into a `Gauge`.

## 7. Naming Metrics and Designing Tags

Metric names should express the measured quantity, stay stable, and follow Micrometer conventions. Examples:

- `broker.osb.requests`
- `broker.operations.completed`
- `broker.operation.duration`
- `broker.provider.requests`
- `broker.provider.duration`
- `broker.operation.pending`
- `broker.operation.retries`
- `broker.catalog.refresh`

Micrometer converts names according to registry rules. Prometheus typically renders snake_case names, such as `broker_osb_requests_total`.

Tags (labels) split metric series:

| Tag | Recommended Values | Values to Avoid |
|---|---|---|
| `operation` | `provision`, `update`, `bind`, `deprovision` | Arbitrary request-supplied operation names |
| `outcome` | `success`, `failure`, `retry` | Exception messages |
| `provider` | `postgres`, `redis`, `kubernetes` | Dynamic endpoint URLs |
| `status` | `2xx`, `4xx`, `5xx` | Individual response bodies/messages |
| `service` | Bounded catalog service ID | Unbounded user-entered names |
| `plan` | Bounded catalog plan ID | Arbitrary parameters |

Do not put `service_instance_id`, `binding_id`, `operation_id`, username, tenant ID, resource name, raw URL, or exception message into metric tags. Every new value creates a new time series; with millions of IDs, time series explode, consuming RAM and storage and slowing down Prometheus.

This is the cardinality problem. Use logs or traces to look up individual instances/operations; use metrics to observe trends and distributions across bounded groups.

## 8. Recording Custom Metrics for OSB Requests

Spring Boot and Micrometer automatically instrument HTTP server requests. Still, the broker should add business metrics to see whether specific OSB operations are succeeding or failing.

Example counting operation outcomes:

```java
@Service
public class BrokerOperationMetrics {

    private final MeterRegistry registry;

    public BrokerOperationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordCompleted(String operation, String outcome) {
        Counter.builder("broker.operations.completed")
                .description("Completed broker operations")
                .tag("operation", operation)
                .tag("outcome", outcome)
                .register(registry)
                .increment();
    }
}
```

Pass only normalized `operation` and `outcome` values from an enum or allowlist. Do not pull tags directly from request parameters.

Timing provider requests:

```java
public <T> T measureProviderCall(
        MeterRegistry registry,
        String provider,
        String operation,
        Supplier<T> action) {

    return Timer.builder("broker.provider.duration")
            .description("Duration of calls to service providers")
            .tag("provider", provider)
            .tag("operation", operation)
            .register(registry)
            .record(action);
}
```

In practice, place instrumentation in a shared provider adapter or decorator so no error branch misses recording metrics. `Timer.record(Supplier)` measures duration even when the supplier throws an exception; record the outcome with a separate counter or use `Observation` to attach result tags.

## 9. Tracking Asynchronous Operations

Asynchronous operations are central to a service broker. The platform may receive `202 Accepted` and poll `last_operation` while the broker worker continues provisioning, updating, or deprovisioning.

Useful metrics:

| Metric | Type | Meaning |
|---|---|---|
| `broker.operation.pending` | Gauge | Number of non-terminal operations |
| `broker.operation.duration` | Timer | Duration from receipt to terminal state |
| `broker.operation.retries` | Counter | Total worker retry attempts |
| `broker.operation.age` | Gauge or bucketed histogram | Age of waiting operations |
| `broker.operation.completed` | Counter | Succeeded/failed operations |
| `broker.operation.polls` | Counter | Platform `last_operation` polling count |

Do not create a separate gauge per operation ID. You can compute pending operations from the database or queue metrics, but avoid heavy queries on every scrape. A good approach is updating a gauge from event/worker state or using queue backend metrics.

Timing an operation:

```java
Timer.Sample sample = Timer.start(meterRegistry);
try {
    provisionService.provision(command);
    sample.stop(Timer.builder("broker.operation.duration")
            .tag("operation", "provision")
            .tag("outcome", "success")
            .register(meterRegistry));
} catch (RuntimeException ex) {
    sample.stop(Timer.builder("broker.operation.duration")
            .tag("operation", "provision")
            .tag("outcome", "failure")
            .register(meterRegistry));
    throw ex;
}
```

The snippet above works only if `provisionService.provision` covers the entire duration measured within the same process. If the operation is enqueued and picked up by a worker later, persist `startedAt` in the operation record and measure from receipt to terminal state; do not hold a `Timer.Sample` in memory across restarts. When the worker completes, record duration from the persisted timestamp.

Signals that help detect stuck operations:

- Pending operations by operation type.
- Maximum age or age histogram of pending operations.
- Operations exceeding deadline.
- Failed operation rate.
- Average retry count.
- Queue wait time and provider call duration.

## 10. Tracking Providers and Integration Errors

Provider errors can impact one service plan or the entire broker. Measure:

- Request count by provider and operation.
- Provider latency by p50/p95/p99 or histogram.
- Error count grouped by `4xx`, `429`, `5xx`, and `timeout`.
- Retry count and circuit breaker state.
- In-flight request count.
- Quota/capacity failures by provider group when operationally meaningful.

Do not attach raw provider error messages or resource identifiers as tags. Normalize error categories such as `timeout`, `rate_limited`, `unauthorized`, `not_found`, `conflict`, `unavailable`, or `invalid_response`.

When using Resilience4j or a similar circuit breaker, export metrics for breaker state, open/close transitions, rejected calls, and slow calls. These metrics help distinguish a provider outage from broker logic bugs.

## 11. Histograms and Percentiles for Latency

Latency percentiles reveal fast/slow request distributions, though calculation depends on the registry:

- Client-side percentiles are computed in-process and cannot be accurately aggregated across multiple instances.
- Histogram buckets can be aggregated in Prometheus to compute quantiles or the percentage of requests below a threshold.
- Histograms consume extra memory and time series; enable them only for necessary metrics.

Example enabling histograms for HTTP server requests:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
        broker.provider.duration: true
      slo:
        broker.provider.duration: 100ms,250ms,500ms,1s,3s
```

The SLO values in this example are illustrative; pick them based on your broker/provider latency budget. Do not enable histograms for every metric by default. With Prometheus, bucket boundaries are exported so the backend can compute aggregatable quantiles.

## 12. Exporting Metrics via Prometheus

Once the Prometheus registry and endpoint are exposed, Prometheus can scrape `/actuator/prometheus`.

Illustrative Prometheus scrape configuration:

```yaml
scrape_configs:
  - job_name: spring-cloud-service-broker
    metrics_path: /actuator/prometheus
    scheme: https
    static_configs:
      - targets:
          - broker.example.com:443
```

In production, target discovery typically uses Kubernetes service discovery, Cloud Foundry discovery, or a ServiceMonitor operator instead of static targets. If the endpoint requires Basic Authentication or a bearer token, configure credentials via Prometheus secret files or a secret manager; never commit passwords to `prometheus.yml`.

If Prometheus scrapes via an internal management port:

```yaml
management:
  server:
    port: 8081
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

A separate management port helps isolate administrative traffic from public OSB traffic. However, that port still requires firewall/network policies, authentication, or mTLS. Never expose the management port to the public Internet.

## 13. Exporting Metrics via OTLP

In environments already running an OpenTelemetry Collector, the broker can export metrics via OTLP instead of having Prometheus scrape directly. Spring Boot/Micrometer supports the corresponding registry; exact dependencies and properties depend on the Spring Boot version and telemetry architecture.

Example registry dependency:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-otlp</artifactId>
    <scope>runtime</scope>
</dependency>
```

An illustrative OTLP configuration:

```yaml
management:
  otlp:
    metrics:
      export:
        url: http://otel-collector:4318/v1/metrics
        step: 30s
```

Verify property names, endpoints, and protocols for your Micrometer/Spring Boot version. OTLP can run over HTTP or gRPC depending on registry/collector configuration. In production, use TLS and authentication when telemetry crosses untrusted networks.

Avoid exporting the same metrics through multiple pipelines without clear reason, as it creates duplicate data, higher cost, and reconciliation confusion. Choose one primary metrics path or design collector pipelines intentionally.

## 14. Metrics, Logs, and Traces Complement Each Other

The three telemetry signals answer different questions:

| Signal | Question | Example |
|---|---|---|
| Metrics | What trend is the system showing? | 5xx rate rising, p95 provision rising |
| Logs | What happened in a specific event? | Provider returned 429 for an operation |
| Traces | Which components did a request cross and where was it slow? | OSB request → broker service → provider client |

In a service broker, a trace can connect the platform HTTP request, operation persistence transaction, message queue, worker, and provider API. Use trace ID/correlation ID to link logs and traces; do not use trace ID as a metric label.

Micrometer `Observation` can unify metrics and tracing. Spring Boot automatically provides observation for many components; custom observations can wrap provider calls or operation handlers. When instrumenting custom flows, avoid overly large spans or attaching parameters/credentials to span attributes.

## 15. Securing Actuator and Metrics Endpoints

Metrics and health endpoints can reveal topology, dependency names, throughput, errors, and internal state. They must be protected like any other administrative endpoint.

Principles:

- Expose only necessary `health` and `prometheus` endpoints.
- Allow access only from authorized monitoring collectors and operator networks.
- Use a dedicated management port when appropriate for your topology.
- Apply Spring Security or mTLS to administrative endpoints where needed.
- Never expose `env`, `configprops`, `heapdump`, or `threaddump` publicly.
- Hide or restrict health details; never return connection strings or exception messages.
- Never place secrets, credentials, raw parameters, or tenant IDs into `info`/`metrics`.
- Audit reverse proxies so public traffic cannot route to the management port.

For example, restricting the `prometheus` endpoint to the monitoring network can be enforced via `NetworkPolicy`, firewalls, or separate ingress rules. Never rely on the `/actuator` path prefix alone as security.

## 16. Dashboards and Alerts for Service Broker

Dashboards should focus on metrics that drive operations and troubleshooting:

**Application health**

- Broker instances up/ready.
- HTTP request rate, 4xx/5xx, and latency.
- JVM heap/non-heap, garbage collection, thread pools.
- Database connection pool active/idle/pending.

**OSB lifecycle**

- Provision/update/deprovision/bind/unbind request rates.
- Operations succeeded/failed.
- Pending operation count and operation age.
- Operation duration and queue wait.
- Retried or deadline-exceeded operations.

**Provider**

- Request rate, latency, and error rate by provider.
- 429/5xx/timeouts.
- Circuit breaker state.
- In-flight requests and retry backlog.

**Catalog and platform**

- Catalog refresh successes/failures.
- Timestamp of last successful refresh.
- Authentication failure rate.
- `last_operation` polling rate.

Alerts should map to actions:

| Alert | Suggested Condition | Action |
|---|---|---|
| Broker unavailable | Zero ready instances or scrape target continuously down | Check deployment, network, database |
| Rising HTTP 5xx | 5xx rate exceeds threshold over time window | Inspect endpoints, exception categories, and traces |
| Operation pending too long | Operation age exceeds deadline for operation type | Check workers, queue, and provider operation |
| Provider error spike | 429/5xx/timeouts spiking per provider | Check quotas, rate limits, and provider health |
| Growing queue backlog | Queue depth rising continuously, low worker throughput | Check worker capacity and retry loops |
| Stale catalog sync | Too long without a successful refresh | Check broker endpoint, credentials, and TLS |
| DB pool exhausted | Pending connections rising, active near max | Inspect queries, pool sizing, and database |

Do not trigger alerts from a single error sample. Use time windows, ratios, and SLA-based thresholds to reduce false positives. For operations, thresholds should vary by resource type; provisioning a large database naturally takes longer than binding credentials.

## 17. Reference Configuration for the Broker

A combined illustrative configuration:

```yaml
spring:
  application:
    name: spring-cloud-service-broker

management:
  server:
    port: 8081
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
  metrics:
    tags:
      application: service-broker
    distribution:
      percentiles-histogram:
        http.server.requests: true
        broker.operation.duration: true
  info:
    env:
      enabled: false
    build:
      enabled: true
```

This is a starting point, not a copy-paste production configuration. Determine whether the management port is exposed only on a private network, authenticate collectors, enable histograms selectively, and verify exact endpoints for your Spring Boot version.

## 18. Testing Actuator and Metrics

Tests should verify both recorded measurements and how they are exposed:

1. The application starts and `/actuator/health` returns a valid status.
2. Liveness/readiness accurately reflects dependencies and does not restart the broker on transient provider outages.
3. `/actuator/info` contains only permitted metadata.
4. `/actuator/metrics` lists expected meters in diagnostic environments.
5. `/actuator/prometheus` returns Prometheus format when the registry is configured.
6. A successful provision increments the operation success counter exactly once.
7. A failed operation increments the failure counter and is not recorded as success.
8. The provider timer records both successful requests and exceptions.
9. Async operation duration measures from receipt to terminal state, even across worker restarts.
10. The pending operation gauge reflects the current count rather than growing monotonically like a counter.
11. Metric tags contain only bounded values and never instance/binding/operation IDs.
12. Histograms are enabled selectively and emit proper buckets.
13. Prometheus can scrape the endpoint from authorized networks.
14. Public network requests cannot reach the management port.
15. Sensitive Actuator endpoints are not exposed.
16. Logs, traces, and metrics contain no Basic credentials or binding secrets.
17. The OTLP exporter sends metrics to the collector and handles collector failures per policy.
18. Dashboards and alerts detect long-pending operations or provider error spikes.

You can use `MockMvc`/`WebTestClient` for health endpoints, integration tests with a test `MeterRegistry` implementation to verify meters, and scrape endpoint tests with the Prometheus registry. Do not check only HTTP 200; verify metric names, tags, and value increments when business logic executes.

## 19. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Exposing all Actuator endpoints | Leaks configuration and internal details | Expose only required endpoints |
| Scraping `/actuator/metrics` with Prometheus | Backend does not receive expected scrape format | Use `/actuator/prometheus` with the Prometheus registry |
| Missing Prometheus registry | `prometheus` endpoint unavailable | Add `micrometer-registry-prometheus` |
| Making liveness depend on providers | Broker continuously restarts during provider outages | Separate liveness and readiness |
| Using a `Counter` for pending operations | Value only grows, misrepresenting current count | Use a `Gauge` or queue/database metric |
| Attaching operation ID to tags | Cardinality explosion | Use logs/traces for detailed IDs |
| Enabling histograms on every meter | Wastes memory and time series | Enable only for critical latencies |
| Timing async operations with `Timer` in one request thread | Cannot measure across queues/restarts | Persist timestamps durably and record duration on terminal state |
| Putting exception messages into tags | High cardinality and potential data leak | Normalize error categories |
| Exposing the management port publicly | Exposes health/metrics and admin surface | Private network, auth, firewall/`NetworkPolicy` |
| Health details returning connection strings | Leaks dependency access details | Hide details or restrict to operators |
| Conflating metrics, logs, and traces | Dashboards become bloated or lack context | Metrics for trends, logs/traces for investigation |

## 20. Implementation Workflow

1. Add Spring Boot Actuator and the appropriate registry.
2. Select `health`/`info`/`prometheus` endpoints to expose.
3. Configure liveness/readiness for genuinely mandatory dependencies.
4. Secure the management port with network policies, firewalls, and authentication.
5. Identify OSB business metrics to track.
6. Design metric names and bounded-cardinality tags.
7. Add counters/timers/gauges in services or provider adapters.
8. Selectively enable histograms for key latencies.
9. Configure Prometheus scraping or OTLP export.
10. Build dashboards for HTTP, operations, providers, and queues.
11. Set alerts based on SLAs and operation deadlines.
12. Test metrics, endpoint exposure, and zero secret leakage before release.

## 21. Conclusion

Actuator equips Spring Cloud Service Broker with health, info, and management endpoints; Micrometer records standardized meters in code; Prometheus or OTLP registries deliver telemetry to monitoring backends. Separate liveness from readiness, protect management endpoints, and separately track HTTP requests, OSB lifecycles, asynchronous operations, and provider calls. Counters fit event counts, gauges fit current state, and timers fit latencies. Design bounded-cardinality tags, use logs/traces for detailed identifiers, enable histograms selectively, and align alerts to SLAs. With this structure, operations teams can spot broker slowdowns, provider errors, stuck operations, or growing backlogs before impact spreads to users.
